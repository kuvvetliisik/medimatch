import pytest

from app.etl.transform import (
    drug_to_search_document,
    transform_drug,
    transform_interaction,
)


def test_transform_drug_accepts_turkish_columns():
    document = transform_drug(
        {
            "Barkod": "869000000001",
            "İlaç Adı": "Örnek Tablet",
            "Etkin Madde": "Parasetamol; Kafein",
            "ATC Kodu": "N02BE01",
            "Doz": "500 mg",
            "Firma": "Neo Pharma",
        }
    )
    assert document["drug_id"] == "869000000001"
    assert document["name_normalized"] == "ornek tablet"
    assert [item["normalized"] for item in document["active_ingredients"]] == [
        "parasetamol",
        "kafein",
    ]
    assert document["atc_codes"] == ["N02BE01"]
    assert document["manufacturer"] == "Neo Pharma"


def test_transform_drug_builds_search_projection():
    document = transform_drug(
        {"name": "Aspirin", "active_ingredient": "Asetilsalisilik Asit", "atc": "B01AC06"}
    )
    search_document = drug_to_search_document(document)
    assert search_document["active_ingredient_keys"] == ["asetilsalisilik asit"]
    assert "metadata" not in search_document


def test_transform_drug_rejects_missing_name():
    with pytest.raises(ValueError, match="İlaç adı"):
        transform_drug({"atc": "N02BE01"})


def test_transform_interaction_creates_order_independent_pair():
    first = transform_interaction(
        {
            "drug_1": "Warfarin",
            "drug_2": "Aspirin",
            "interaction_type": "major",
            "description": "Kanama riski artabilir.",
        }
    )
    second = transform_interaction(
        {
            "drug_1": "Aspirin",
            "drug_2": "Warfarin",
            "interaction_type": "major",
            "description": "Kanama riski artabilir.",
        }
    )
    assert first["normalized_pair"] == second["normalized_pair"]
    assert first["interaction_id"] == second["interaction_id"]


def test_transform_interaction_accepts_mendeley_ddi_columns():
    document = transform_interaction(
        {
            "drug1_id": "DB00006",
            "drug2_id": "DB00346",
            "drug1_name": "Bivalirudin",
            "drug2_name": "Alfuzosin",
            "interaction_type": "serum concentration",
        }
    )
    assert document["drug_a"] == "Bivalirudin"
    assert document["drug_b"] == "Alfuzosin"
    assert document["drug_a_keys"] == ["bivalirudin", "db00006"]
    assert document["drug_b_keys"] == ["alfuzosin", "db00346"]
    assert document["interaction_type"] == "serum concentration"
    assert document["source"] == "DrugBank"
