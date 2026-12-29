"""Initialize the extra database schema required by the local API."""
from qdrant_client import models

from libs.embeddings.cpu import EMBEDDING_DIMENSIONS
from services.api.app.cache.semantic import CACHE_COLLECTION
from services.api.app.clients.neo4j import neo4j_client
from services.api.app.clients.qdrant import qdrant_client


async def initialize_local_stores() -> None:
    await neo4j_client.query(
        "CREATE FULLTEXT INDEX entity_index IF NOT EXISTS FOR (entity:Entity) ON EACH [entity.name]"
    )
    indexes = await neo4j_client.query(
        "SHOW FULLTEXT INDEXES YIELD name, labelsOrTypes, properties "
        "WHERE name = 'entity_index' RETURN labelsOrTypes, properties"
    )
    if indexes != [{"labelsOrTypes": ["Entity"], "properties": ["name"]}]:
        raise RuntimeError("entity_index must be a full-text index on :Entity(name)")
    await neo4j_client.query("CALL db.awaitIndex('entity_index', 60)")

    client = qdrant_client.client
    names = {collection.name for collection in (await client.get_collections()).collections}
    if CACHE_COLLECTION not in names:
        try:
            await client.create_collection(
                collection_name=CACHE_COLLECTION,
                vectors_config=models.VectorParams(
                    size=EMBEDDING_DIMENSIONS, distance=models.Distance.COSINE
                ),
            )
        except Exception:
            # Another process may have created the collection after the listing.
            names = {collection.name for collection in (await client.get_collections()).collections}
            if CACHE_COLLECTION not in names:
                raise

    info = await client.get_collection(CACHE_COLLECTION)
    vectors = info.config.params.vectors
    if (
        not isinstance(vectors, models.VectorParams)
        or vectors.size != EMBEDDING_DIMENSIONS
        or vectors.distance != models.Distance.COSINE
    ):
        raise RuntimeError(f"{CACHE_COLLECTION} must use {EMBEDDING_DIMENSIONS}-dimensional cosine vectors")
