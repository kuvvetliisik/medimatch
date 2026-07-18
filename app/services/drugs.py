from itertools import combinations
from typing import Any

from elasticsearch import NotFoundError

from app.config import Settings
from app.db import Resources
from app.models import (
    Drug,
    EquivalentDrug,
    Interaction,
    InteractionCheckResponse,
    InteractionPairResult,
    SearchResult,
)
from app.utils import normalize_atc, normalize_text, unique_nonempty


def _to_drug(source: dict[str, Any]) -> Drug:
    ingredients = source.get("active_ingredients", [])
    if ingredients and isinstance(ingredients[0], dict):
        ingredients = [item["name"] for item in ingredients]
    return Drug(
        drug_id=source["drug_id"],
        name=source["name"],
        barcode=source.get("barcode"),
        drugbank_id=source.get("drugbank_id"),
        active_ingredients=ingredients,
        atc_codes=source.get("atc_codes", []),
        strength=source.get("strength"),
        dosage_form=source.get("dosage_form"),
        route=source.get("route"),
        manufacturer=source.get("manufacturer"),
        prescription_type=source.get("prescription_type"),
        metadata=source.get("metadata", {}),
    )


def _to_interaction(source: dict[str, Any]) -> Interaction:
    return Interaction(**{key: source.get(key) for key in Interaction.model_fields})


class DrugService:
    def __init__(self, resources: Resources, settings: Settings):
        self.db = resources.database
        self.es = resources.elasticsearch
        self.settings = settings

    async def search(
        self,
        query: str | None,
        atc_code: str | None,
        active_ingredient: str | None,
        page: int,
        size: int,
    ) -> SearchResult:
        filters: list[dict[str, Any]] = []
        if atc_code:
            normalized_atc = normalize_atc(atc_code)
            filters.append({"prefix": {"atc_codes": normalized_atc}})
        if active_ingredient:
            filters.append(
                {"term": {"active_ingredient_keys": normalize_text(active_ingredient)}}
            )

        must: list[dict[str, Any]] = []
        if query:
            must.append(
                {
                    "multi_match": {
                        "query": query,
                        "fields": [
                            "name^5",
                            "active_ingredients^3",
                            "manufacturer",
                            "drug_id^4",
                            "barcode^4",
                            "drugbank_id^4",
                        ],
                        "type": "best_fields",
                        "fuzziness": "AUTO",
                        "prefix_length": 2,
                    }
                }
            )

        body = {
            "query": {"bool": {"must": must or [{"match_all": {}}], "filter": filters}},
            "from": (page - 1) * size,
            "size": size,
            "sort": [{"_score": "desc"}, {"name.keyword": "asc"}],
            "track_total_hits": True,
        }
        result = await self.es.search(
            index=self.settings.elasticsearch_drug_index,
            body=body,
        )
        total = result["hits"]["total"]["value"]
        return SearchResult(
            total=total,
            page=page,
            size=size,
            items=[_to_drug(hit["_source"]) for hit in result["hits"]["hits"]],
        )

    async def get_by_id(self, drug_id: str) -> Drug | None:
        try:
            result = await self.es.get(
                index=self.settings.elasticsearch_drug_index, id=drug_id
            )
            return _to_drug(result["_source"])
        except NotFoundError:
            document = await self.db.drugs.find_one({"drug_id": drug_id}, {"_id": 0})
            return _to_drug(document) if document else None

    async def equivalents(self, drug_id: str, limit: int = 20) -> list[EquivalentDrug] | None:
        source = await self.db.drugs.find_one({"drug_id": drug_id}, {"_id": 0})
        if not source:
            return None

        ingredient_keys = [item["normalized"] for item in source.get("active_ingredients", [])]
        atc_codes = source.get("atc_codes", [])
        query: dict[str, Any] = {
            "drug_id": {"$ne": drug_id},
            "$or": [],
        }
        if ingredient_keys:
            query["$or"].append({"active_ingredients.normalized": {"$all": ingredient_keys}})
        if atc_codes:
            query["$or"].append({"atc_codes": {"$in": atc_codes}})
        if not query["$or"]:
            return []

        candidates = self.db.drugs.find(query, {"_id": 0}).limit(limit * 4)
        equivalents: list[EquivalentDrug] = []
        source_ingredients = set(ingredient_keys)
        source_atcs = set(atc_codes)
        async for candidate in candidates:
            candidate_ingredients = {
                item["normalized"] for item in candidate.get("active_ingredients", [])
            }
            candidate_atcs = set(candidate.get("atc_codes", []))
            score = 0
            reasons: list[str] = []
            if source_ingredients and source_ingredients == candidate_ingredients:
                score += 70
                reasons.append("Etkin madde eşleşmesi")
            elif source_ingredients & candidate_ingredients:
                score += 30
                reasons.append("Kısmi etkin madde eşleşmesi")
            if source_atcs & candidate_atcs:
                score += 30
                reasons.append("ATC kodu eşleşmesi")
            if source.get("strength") and source.get("strength") == candidate.get("strength"):
                score += 5
                reasons.append("Doz eşleşmesi")
            if source.get("dosage_form") and source.get("dosage_form") == candidate.get("dosage_form"):
                score += 5
                reasons.append("Farmasötik form eşleşmesi")
            if score:
                equivalents.append(
                    EquivalentDrug(**_to_drug(candidate).model_dump(), match_score=score, match_reasons=reasons)
                )

        equivalents.sort(key=lambda item: (-item.match_score, item.name))
        return equivalents[:limit]

    async def _identifier_keys(self, identifier: str) -> list[str]:
        normalized = normalize_text(identifier)
        document = await self.db.drugs.find_one(
            {
                "$or": [
                    {"drug_id": identifier},
                    {"barcode": identifier},
                    {"drugbank_id": identifier},
                    {"name_normalized": normalized},
                ]
            },
            {"_id": 0, "drug_id": 1, "barcode": 1, "drugbank_id": 1, "name_normalized": 1, "active_ingredients.normalized": 1},
        )
        if not document:
            return [normalized]
        values = [
            normalized,
            normalize_text(document.get("drug_id")),
            normalize_text(document.get("barcode")),
            normalize_text(document.get("drugbank_id")),
            document.get("name_normalized", ""),
        ]
        values.extend(
            item.get("normalized", "") for item in document.get("active_ingredients", [])
        )
        return unique_nonempty(values)

    async def interactions_between(self, drug_a: str, drug_b: str) -> list[Interaction]:
        keys_a = await self._identifier_keys(drug_a)
        keys_b = await self._identifier_keys(drug_b)
        cursor = self.db.interactions.find(
            {
                "$or": [
                    {"drug_a_keys": {"$in": keys_a}, "drug_b_keys": {"$in": keys_b}},
                    {"drug_a_keys": {"$in": keys_b}, "drug_b_keys": {"$in": keys_a}},
                ]
            },
            {"_id": 0},
        )
        return [_to_interaction(item) async for item in cursor]

    async def check_interactions(self, drugs: list[str]) -> InteractionCheckResponse:
        results: list[InteractionPairResult] = []
        checked_pairs = 0
        for drug_a, drug_b in combinations(drugs, 2):
            checked_pairs += 1
            interactions = await self.interactions_between(drug_a, drug_b)
            if interactions:
                results.append(
                    InteractionPairResult(
                        drug_a=drug_a,
                        drug_b=drug_b,
                        interactions=interactions,
                    )
                )
        return InteractionCheckResponse(
            checked_pairs=checked_pairs,
            interacting_pairs=len(results),
            results=results,
        )
