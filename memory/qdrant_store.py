# memory/qdrant_store.py
"""
Qdrant memory layer:
  - is_duplicate(post_id)      → skip already-seen posts
  - upsert_job(job)            → store embedding of primary_skills
  - search_similar_skills(q)   → semantic search across stored jobs
"""
import uuid
from typing import Optional

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct,
    Filter, FieldCondition, MatchValue
)

from memory.embedder import embed
from config.settings import (
    QDRANT_URL, QDRANT_API_KEY,
    COLLECTION_NAME, VECTOR_SIZE
)


def _client() -> QdrantClient:
    if QDRANT_API_KEY:
        return QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)
    return QdrantClient(url=QDRANT_URL)


def ensure_collection():
    client = _client()
    existing = [c.name for c in client.get_collections().collections]
    if COLLECTION_NAME not in existing:
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )
        print(f"[Qdrant] Created collection: {COLLECTION_NAME}")
    else:
        print(f"[Qdrant] Collection ready: {COLLECTION_NAME}")


def is_duplicate(post_id: str) -> bool:
    """Check by post_id payload filter — O(1) lookup."""
    client = _client()
    results, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=Filter(
            must=[FieldCondition(key="post_id", match=MatchValue(value=post_id))]
        ),
        limit=1,
        with_payload=False,
        with_vectors=False,
    )
    return len(results) > 0


def upsert_job(job) -> None:
    """Store job with skill embedding. post_id used as dedup key."""
    client = _client()
    skill_text = " ".join(filter(None, [
        job.primary_skills,
        job.secondary_skills,
        job.role,
    ])) or "general job"

    vector = embed(skill_text)
    payload = {
        "post_id":      job.post_id,
        "role":         job.role,
        "company":      job.company_name,
        "location":     job.location,
        "skills":       job.primary_skills,
        "platform":     job.source_platform,
        "keyword":      job.keyword_matched,
        "date_processed": job.date_processed,
    }

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=[PointStruct(
            id=str(uuid.uuid4()),
            vector=vector,
            payload=payload,
        )],
    )


def search_similar_skills(query: str, top_k: int = 5) -> list:
    """Semantic search — find stored jobs with similar skill profiles."""
    client = _client()
    vector = embed(query)
    hits = client.search(
        collection_name=COLLECTION_NAME,
        query_vector=vector,
        limit=top_k,
        with_payload=True,
    )
    return [h.payload for h in hits]


def collection_stats() -> dict:
    client = _client()
    info = client.get_collection(COLLECTION_NAME)
    return {
        "total_vectors": info.vectors_count,
        "indexed":       info.indexed_vectors_count,
        "status":        str(info.status),
    }
