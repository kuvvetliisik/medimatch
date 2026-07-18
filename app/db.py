from dataclasses import dataclass

from elasticsearch import AsyncElasticsearch
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.config import Settings
from app.search_mapping import ensure_async_indices


@dataclass
class Resources:
    mongo_client: AsyncIOMotorClient
    database: AsyncIOMotorDatabase
    elasticsearch: AsyncElasticsearch


async def create_resources(settings: Settings) -> Resources:
    mongo_client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
    await mongo_client.admin.command("ping")
    database = mongo_client[settings.mongodb_database]

    await database.drugs.create_index("drug_id", unique=True)
    await database.drugs.create_index("name_normalized")
    await database.drugs.create_index("barcode", sparse=True)
    await database.drugs.create_index("drugbank_id", sparse=True)
    await database.drugs.create_index("active_ingredients.normalized")
    await database.drugs.create_index("atc_codes")
    await database.interactions.create_index("interaction_id", unique=True)
    await database.interactions.create_index("normalized_pair")
    interaction_indexes = await database.interactions.index_information()
    parallel_array_index = "drug_a_keys_1_drug_b_keys_1"
    if parallel_array_index in interaction_indexes:
        await database.interactions.drop_index(parallel_array_index)
    await database.interactions.create_index("drug_a_keys")
    await database.interactions.create_index("drug_b_keys")

    elasticsearch = AsyncElasticsearch(
        settings.elasticsearch_url,
        verify_certs=settings.elasticsearch_verify_certs,
        request_timeout=10,
    )
    if not await elasticsearch.ping():
        mongo_client.close()
        await elasticsearch.close()
        raise RuntimeError("Elasticsearch bağlantısı kurulamadı.")

    await ensure_async_indices(
        elasticsearch,
        settings.elasticsearch_drug_index,
        settings.elasticsearch_interaction_index,
    )
    return Resources(mongo_client, database, elasticsearch)


async def close_resources(resources: Resources) -> None:
    resources.mongo_client.close()
    await resources.elasticsearch.close()
