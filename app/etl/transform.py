import re
from collections.abc import Mapping
from typing import Any

from app.utils import clean_text, normalize_atc, normalize_text, stable_id, unique_nonempty


DRUG_ALIASES = {
    "drug_id": ["drug_id", "ilac_id", "medicine_id", "product_id", "id"],
    "name": ["name", "drug_name", "medicine_name", "ilac_adi", "urun_adi", "ticari_ad"],
    "barcode": ["barcode", "barkod", "gtin"],
    "drugbank_id": ["drugbank_id", "drugbank", "db_id"],
    "active_ingredients": [
        "active_ingredients", "active_ingredient", "ingredient", "etkin_madde", "etken_madde"
    ],
    "atc_codes": ["atc_codes", "atc_code", "atc", "atc_kodu"],
    "strength": ["strength", "dose", "dosage", "doz", "miktar"],
    "dosage_form": ["dosage_form", "pharmaceutical_form", "form", "farmasotik_form"],
    "route": ["route", "administration_route", "uygulama_yolu"],
    "manufacturer": ["manufacturer", "company", "firma", "uretici"],
    "prescription_type": ["prescription_type", "recete_turu", "recete"],
}

INTERACTION_ALIASES = {
    "drug_a": [
        "drug_a",
        "drug1",
        "drug_1",
        "drug1_name",
        "drug_1_name",
        "ilac_a",
        "ilac_1",
        "source_drug",
    ],
    "drug_a_id": ["drug_a_id", "drug1_id", "drug_1_id", "source_drug_id"],
    "drug_b": [
        "drug_b",
        "drug2",
        "drug_2",
        "drug2_name",
        "drug_2_name",
        "ilac_b",
        "ilac_2",
        "target_drug",
    ],
    "drug_b_id": ["drug_b_id", "drug2_id", "drug_2_id", "target_drug_id"],
    "interaction_type": ["interaction_type", "type", "etkilesim_tipi", "category"],
    "description": ["description", "interaction", "aciklama", "etkilesim"],
    "severity": ["severity", "level", "siddet", "onem"],
    "source": ["source", "kaynak"],
}

_COLUMN_CLEANER = re.compile(r"[^a-z0-9]+")


def canonical_column(value: Any) -> str:
    normalized = normalize_text(value)
    return _COLUMN_CLEANER.sub("_", normalized).strip("_")


def canonicalize_row(row: Mapping[str, Any]) -> dict[str, Any]:
    return {canonical_column(key): value for key, value in row.items()}


def pick(row: Mapping[str, Any], aliases: list[str]) -> Any:
    for alias in aliases:
        value = row.get(alias)
        if clean_text(value) is not None:
            return value
    return None


def split_values(value: Any) -> list[str]:
    cleaned = clean_text(value)
    if not cleaned:
        return []
    separator = r"\s*[;|]\s*"
    if ";" not in cleaned and "|" not in cleaned and re.search(r",\s*[A-Z]\d{2}", cleaned):
        separator = r"\s*,\s*"
    return unique_nonempty([item.strip() for item in re.split(separator, cleaned) if item.strip()])


def transform_drug(raw_row: Mapping[str, Any]) -> dict[str, Any]:
    row = canonicalize_row(raw_row)
    values = {field: pick(row, aliases) for field, aliases in DRUG_ALIASES.items()}
    name = clean_text(values["name"])
    if not name:
        raise ValueError("İlaç adı boş olamaz.")

    ingredient_names = split_values(values["active_ingredients"])
    ingredients = [
        {"name": item, "normalized": normalize_text(item)} for item in ingredient_names
    ]
    atc_codes = unique_nonempty([normalize_atc(item) for item in split_values(values["atc_codes"])])
    barcode = clean_text(values["barcode"])
    drugbank_id = clean_text(values["drugbank_id"])
    drug_id = clean_text(values["drug_id"]) or barcode or drugbank_id
    if not drug_id:
        drug_id = stable_id(name, ingredient_names, atc_codes, values["manufacturer"], prefix="drug_")

    consumed = {alias for aliases in DRUG_ALIASES.values() for alias in aliases}
    metadata = {
        key: clean_text(value)
        for key, value in row.items()
        if key not in consumed and clean_text(value) is not None
    }
    return {
        "drug_id": drug_id,
        "name": name,
        "name_normalized": normalize_text(name),
        "barcode": barcode,
        "drugbank_id": drugbank_id,
        "active_ingredients": ingredients,
        "atc_codes": atc_codes,
        "strength": clean_text(values["strength"]),
        "dosage_form": clean_text(values["dosage_form"]),
        "route": clean_text(values["route"]),
        "manufacturer": clean_text(values["manufacturer"]),
        "prescription_type": clean_text(values["prescription_type"]),
        "metadata": metadata,
    }


def drug_to_search_document(document: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "drug_id": document["drug_id"],
        "name": document["name"],
        "name_normalized": document["name_normalized"],
        "barcode": document.get("barcode"),
        "drugbank_id": document.get("drugbank_id"),
        "active_ingredients": [item["name"] for item in document.get("active_ingredients", [])],
        "active_ingredient_keys": [
            item["normalized"] for item in document.get("active_ingredients", [])
        ],
        "atc_codes": document.get("atc_codes", []),
        "strength": document.get("strength"),
        "dosage_form": document.get("dosage_form"),
        "route": document.get("route"),
        "manufacturer": document.get("manufacturer"),
        "prescription_type": document.get("prescription_type"),
    }


def transform_interaction(raw_row: Mapping[str, Any]) -> dict[str, Any]:
    row = canonicalize_row(raw_row)
    values = {field: pick(row, aliases) for field, aliases in INTERACTION_ALIASES.items()}
    drug_a = clean_text(values["drug_a"] or values["drug_a_id"])
    drug_b = clean_text(values["drug_b"] or values["drug_b_id"])
    interaction_type = clean_text(values["interaction_type"])
    if not drug_a or not drug_b or not interaction_type:
        raise ValueError("Etkileşim satırında iki ilaç ve etkileşim tipi zorunludur.")

    drug_a_keys = unique_nonempty(
        [normalize_text(drug_a), normalize_text(values["drug_a_id"])]
    )
    drug_b_keys = unique_nonempty(
        [normalize_text(drug_b), normalize_text(values["drug_b_id"])]
    )
    normalized_pair = "|".join(sorted([drug_a_keys[0], drug_b_keys[0]]))
    description = clean_text(values["description"])
    return {
        "interaction_id": stable_id(
            normalized_pair, interaction_type, description, prefix="int_"
        ),
        "drug_a": drug_a,
        "drug_b": drug_b,
        "drug_a_keys": drug_a_keys,
        "drug_b_keys": drug_b_keys,
        "normalized_pair": normalized_pair,
        "interaction_type": interaction_type,
        "description": description,
        "severity": clean_text(values["severity"]),
        "source": clean_text(values["source"]) or "DrugBank",
    }
