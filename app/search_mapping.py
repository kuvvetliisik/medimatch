DRUG_INDEX_MAPPING = {
    "settings": {
        "analysis": {
            "analyzer": {
                "medimatch_text": {
                    "tokenizer": "standard",
                    "filter": ["lowercase", "asciifolding"],
                }
            }
        }
    },
    "mappings": {
        "dynamic": "strict",
        "properties": {
            "drug_id": {"type": "keyword"},
            "name": {
                "type": "text",
                "analyzer": "medimatch_text",
                "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
            },
            "name_normalized": {"type": "keyword"},
            "barcode": {"type": "keyword"},
            "drugbank_id": {"type": "keyword"},
            "active_ingredients": {
                "type": "text",
                "analyzer": "medimatch_text",
                "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
            },
            "active_ingredient_keys": {"type": "keyword"},
            "atc_codes": {"type": "keyword"},
            "strength": {"type": "keyword"},
            "dosage_form": {"type": "keyword"},
            "route": {"type": "keyword"},
            "manufacturer": {"type": "keyword"},
            "prescription_type": {"type": "keyword"},
        },
    },
}

INTERACTION_INDEX_MAPPING = {
    "settings": {
        "analysis": {
            "analyzer": {
                "medimatch_text": {
                    "tokenizer": "standard",
                    "filter": ["lowercase", "asciifolding"],
                }
            }
        }
    },
    "mappings": {
        "dynamic": "strict",
        "properties": {
            "interaction_id": {"type": "keyword"},
            "drug_a": {"type": "keyword"},
            "drug_b": {"type": "keyword"},
            "drug_a_keys": {"type": "keyword"},
            "drug_b_keys": {"type": "keyword"},
            "normalized_pair": {"type": "keyword"},
            "interaction_type": {"type": "keyword"},
            "description": {"type": "text", "analyzer": "medimatch_text"},
            "severity": {"type": "keyword"},
            "source": {"type": "keyword"},
        },
    },
}


async def ensure_async_indices(es, drug_index: str, interaction_index: str) -> None:
    for index, mapping in (
        (drug_index, DRUG_INDEX_MAPPING),
        (interaction_index, INTERACTION_INDEX_MAPPING),
    ):
        if not await es.indices.exists(index=index):
            await es.indices.create(index=index, **mapping)


def ensure_sync_indices(es, drug_index: str, interaction_index: str) -> None:
    for index, mapping in (
        (drug_index, DRUG_INDEX_MAPPING),
        (interaction_index, INTERACTION_INDEX_MAPPING),
    ):
        if not es.indices.exists(index=index):
            es.indices.create(index=index, **mapping)
