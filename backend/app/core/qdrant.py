import os
from functools import lru_cache

COLLECTION_NAME = "anime"
BATCH_SIZE = 200

_PAYLOAD_INDEXES = {
    "metadata.genres": "keyword",
    "metadata.studios": "keyword",
    "metadata.status": "keyword",
    "metadata.season": "keyword",
    "metadata.seasonYear": "integer",
    "metadata.averageScore": "integer",
    "metadata.popularity": "integer",
}


@lru_cache(maxsize=1)
def get_qdrant_client():
    """Return a shared Qdrant client, created on first use."""
    from app.core.qdrant_client import build_qdrant_client

    return build_qdrant_client(
        os.getenv("QDRANT_CLOUD_ENDPOINT"),
        os.getenv("QDRANT_CLOUD_API_KEY"),
    )


def _ensure_collection(client):
    from app.core.embeddings import get_embeddings
    from qdrant_client.http.models import Distance, VectorParams

    if client.collection_exists(COLLECTION_NAME):
        return

    vector_size = len(get_embeddings().embed_query("test"))
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
    )


def _ensure_payload_indexes(client):
    from qdrant_client.http.models import PayloadSchemaType

    schema_map = {
        "keyword": PayloadSchemaType.KEYWORD,
        "integer": PayloadSchemaType.INTEGER,
    }
    for field_name, schema_name in _PAYLOAD_INDEXES.items():
        try:
            client.create_payload_index(
                collection_name=COLLECTION_NAME,
                field_name=field_name,
                field_schema=schema_map[schema_name],
                wait=False,
            )
        except Exception as exc:
            print(f"Could not create payload index for {field_name}: {exc}")


@lru_cache(maxsize=1)
def get_vector_db():
    """Return a shared Qdrant vector store, initialized on first use."""
    from app.core.embeddings import get_embeddings
    from langchain_qdrant import QdrantVectorStore

    client = get_qdrant_client()
    _ensure_collection(client)
    _ensure_payload_indexes(client)

    return QdrantVectorStore(
        client=client,
        collection_name=COLLECTION_NAME,
        embedding=get_embeddings(),
    )
