"""Convert the Tıp Atlası phpMyAdmin JSON export to MediMatch CSV format."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd


COLUMN_MAPPING = {
    "ID": "drug_id",
    "barcode": "barcode",
    "ATC_code": "atc_codes",
    "Active_Ingredient": "active_ingredients",
    "Product_Name": "name",
    "Category_1": "category_1",
    "Category_2": "category_2",
    "Category_3": "category_3",
    "Category_4": "category_4",
    "Category_5": "category_5",
    "Description": "description",
}


def find_records(payload: Any) -> list[dict[str, Any]]:
    """Find the medicine table inside a phpMyAdmin JSON export."""
    if isinstance(payload, list):
        for section in payload:
            if (
                isinstance(section, dict)
                and section.get("type") == "table"
                and section.get("name") == "ilac"
                and isinstance(section.get("data"), list)
            ):
                return section["data"]
        if payload and all(isinstance(item, dict) for item in payload):
            return payload
    if isinstance(payload, dict):
        for key in ("data", "records", "drugs", "medicines"):
            if isinstance(payload.get(key), list):
                return payload[key]
    raise ValueError("JSON içinde ilaç kayıt listesi bulunamadı.")


def clean_frame(records: list[dict[str, Any]]) -> tuple[pd.DataFrame, dict[str, int]]:
    frame = pd.DataFrame.from_records(records)
    missing_columns = [column for column in COLUMN_MAPPING if column not in frame.columns]
    if missing_columns:
        raise ValueError(f"Zorunlu kaynak sütunları eksik: {', '.join(missing_columns)}")

    frame = frame[list(COLUMN_MAPPING)].rename(columns=COLUMN_MAPPING)
    for column in frame.columns:
        frame[column] = (
            frame[column]
            .fillna("")
            .astype(str)
            .str.replace("\r\n", "\n", regex=False)
            .str.replace("\r", "\n", regex=False)
            .str.strip()
            .replace({"NULL": "", "null": "", "None": "", "nan": ""})
        )

    input_rows = len(frame)
    missing_name_rows = int(frame["name"].eq("").sum())
    duplicate_id_rows = int(frame["drug_id"].duplicated(keep="first").sum())
    frame = frame.loc[frame["name"].ne("")]
    frame = frame.drop_duplicates(subset=["drug_id"], keep="first")

    stats = {
        "input_rows": input_rows,
        "output_rows": len(frame),
        "missing_name_rows": missing_name_rows,
        "duplicate_id_rows": duplicate_id_rows,
        "missing_barcode_rows": int(frame["barcode"].eq("").sum()),
        "missing_atc_rows": int(frame["atc_codes"].eq("").sum()),
        "missing_ingredient_rows": int(frame["active_ingredients"].eq("").sum()),
        "unique_atc_codes": int(frame["atc_codes"].replace("", pd.NA).nunique()),
        "unique_active_ingredients": int(
            frame["active_ingredients"].replace("", pd.NA).nunique()
        ),
    }
    return frame, stats


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Tıp Atlası ilaç JSON'unu CSV'ye çevir")
    parser.add_argument("--input", type=Path, default=Path("data/ilac.json"))
    parser.add_argument("--output", type=Path, default=Path("data/drugs.csv"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.input.is_file():
        raise SystemExit(f"JSON dosyası bulunamadı: {args.input}")

    with args.input.open("r", encoding="utf-8-sig") as handle:
        payload = json.load(handle)
    records = find_records(payload)
    frame, stats = clean_frame(records)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(args.output, index=False, encoding="utf-8-sig", lineterminator="\n")

    print(f"CSV oluşturuldu: {args.output.resolve()}")
    print(f"Kaynak kayıt: {stats['input_rows']:,}")
    print(f"Çıktı kayıt: {stats['output_rows']:,}")
    print(f"Boş ad: {stats['missing_name_rows']:,}")
    print(f"Tekrarlı ID: {stats['duplicate_id_rows']:,}")
    print(f"Barkodsuz: {stats['missing_barcode_rows']:,}")
    print(f"ATC kodsuz: {stats['missing_atc_rows']:,}")
    print(f"Etkin maddesiz: {stats['missing_ingredient_rows']:,}")
    print(f"Benzersiz ATC: {stats['unique_atc_codes']:,}")
    print(f"Benzersiz etkin madde: {stats['unique_active_ingredients']:,}")


if __name__ == "__main__":
    main()
