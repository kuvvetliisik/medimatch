from typing import Any

from pydantic import BaseModel, Field, field_validator


class Drug(BaseModel):
    drug_id: str
    name: str
    barcode: str | None = None
    drugbank_id: str | None = None
    active_ingredients: list[str] = Field(default_factory=list)
    atc_codes: list[str] = Field(default_factory=list)
    strength: str | None = None
    dosage_form: str | None = None
    route: str | None = None
    manufacturer: str | None = None
    prescription_type: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class SearchResult(BaseModel):
    total: int
    page: int
    size: int
    items: list[Drug]


class EquivalentDrug(Drug):
    match_score: int
    match_reasons: list[str]


class Interaction(BaseModel):
    interaction_id: str
    drug_a: str
    drug_b: str
    interaction_type: str
    description: str | None = None
    severity: str | None = None
    source: str | None = None


class InteractionCheckRequest(BaseModel):
    drugs: list[str] = Field(min_length=2, max_length=20)

    @field_validator("drugs")
    @classmethod
    def remove_empty_and_duplicate_drugs(cls, values: list[str]) -> list[str]:
        result = list(dict.fromkeys(value.strip() for value in values if value.strip()))
        if len(result) < 2:
            raise ValueError("En az iki farklı ilaç girilmelidir.")
        return result


class InteractionPairResult(BaseModel):
    drug_a: str
    drug_b: str
    interactions: list[Interaction]


class InteractionCheckResponse(BaseModel):
    checked_pairs: int
    interacting_pairs: int
    results: list[InteractionPairResult]


class HealthResponse(BaseModel):
    status: str
    mongodb: str
    elasticsearch: str

