import argparse
import logging
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pandas as pd
from elasticsearch import Elasticsearch, helpers
from pymongo import MongoClient, ReplaceOne

from app.config import get_settings
from app.etl.transform import (
    drug_to_search_document,
    transform_drug,
    transform_interaction,
)
from app.search_mapping import ensure_sync_indices


LOGGER = logging.getLogger("medimatch.importer")


def read_frames(path: Path, chunk_size: int) -> Iterator[pd.DataFrame]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        yield from pd.read_csv(path, chunksize=chunk_size, dtype=str, keep_default_na=False)
    elif suffix in {".xlsx", ".xls"}:
        frame = pd.read_excel(path, dtype=str, keep_default_na=False)
        for start in range(0, len(frame), chunk_size):
            yield frame.iloc[start : start + chunk_size]
    else:
        raise ValueError(f"Desteklenmeyen dosya biçimi: {suffix}. CSV/XLSX kullanın.")


def import_file(
    path: Path,
    collection,
    es: Elasticsearch,
    index: str,
    transformer: Callable[[dict[str, Any]], dict[str, Any]],
    id_field: str,
    chunk_size: int,
    search_transformer: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> tuple[int, int]:
    imported = 0
    rejected = 0
    for frame_number, frame in enumerate(read_frames(path, chunk_size), start=1):
        documents: list[dict[str, Any]] = []
        for row_number, row in frame.iterrows():
            try:
                documents.append(transformer(row.to_dict()))
            except ValueError as exc:
                rejected += 1
                LOGGER.warning("Satır atlandı (%s:%s): %s", path.name, row_number + 2, exc)

        if not documents:
            continue
        operations = [
            ReplaceOne({id_field: document[id_field]}, document, upsert=True)
            for document in documents
        ]
        collection.bulk_write(operations, ordered=False)
        actions = [
            {
                "_op_type": "index",
                "_index": index,
                "_id": document[id_field],
                "_source": search_transformer(document) if search_transformer else document,
            }
            for document in documents
        ]
        helpers.bulk(es.options(request_timeout=60), actions, chunk_size=chunk_size)
        imported += len(documents)
        LOGGER.info("%s parça %s: %s kayıt", path.name, frame_number, len(documents))
    es.indices.refresh(index=index)
    return imported, rejected


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="MediMatch Excel/CSV veri aktarımı")
    parser.add_argument("--drugs", type=Path, help="İlaç CSV/XLSX dosyası")
    parser.add_argument("--interactions", type=Path, help="Etkileşim CSV/XLSX dosyası")
    parser.add_argument("--chunk-size", type=int, default=1000)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.drugs and not args.interactions:
        raise SystemExit("--drugs ve/veya --interactions parametresi gereklidir.")
    for path in (args.drugs, args.interactions):
        if path and not path.is_file():
            raise SystemExit(f"Dosya bulunamadı: {path}")

    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    mongo_client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
    mongo_client.admin.command("ping")
    database = mongo_client[settings.mongodb_database]
    database.drugs.create_index("drug_id", unique=True)
    database.interactions.create_index("interaction_id", unique=True)
    database.interactions.create_index("normalized_pair")
    interaction_indexes = database.interactions.index_information()
    parallel_array_index = "drug_a_keys_1_drug_b_keys_1"
    if parallel_array_index in interaction_indexes:
        database.interactions.drop_index(parallel_array_index)
    database.interactions.create_index("drug_a_keys")
    database.interactions.create_index("drug_b_keys")

    es = Elasticsearch(
        settings.elasticsearch_url,
        verify_certs=settings.elasticsearch_verify_certs,
        request_timeout=30,
    )
    ensure_sync_indices(
        es,
        settings.elasticsearch_drug_index,
        settings.elasticsearch_interaction_index,
    )
    try:
        if args.drugs:
            imported, rejected = import_file(
                args.drugs,
                database.drugs,
                es,
                settings.elasticsearch_drug_index,
                transform_drug,
                "drug_id",
                args.chunk_size,
                drug_to_search_document,
            )
            LOGGER.info("İlaç aktarımı tamamlandı: %s başarılı, %s hatalı", imported, rejected)
        if args.interactions:
            imported, rejected = import_file(
                args.interactions,
                database.interactions,
                es,
                settings.elasticsearch_interaction_index,
                transform_interaction,
                "interaction_id",
                args.chunk_size,
            )
            LOGGER.info(
                "Etkileşim aktarımı tamamlandı: %s başarılı, %s hatalı", imported, rejected
            )
    finally:
        es.close()
        mongo_client.close()


if __name__ == "__main__":
    main()
