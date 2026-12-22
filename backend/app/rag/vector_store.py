from uuid import uuid4

from qdrant_client import QdrantClient, models as qm
from app.core.config import settings
from app.rag.embeddings import DIMENSIONS

COLLECTION = "clinic_knowledge"

def client() -> QdrantClient:
    return QdrantClient(url=settings.qdrant_url, timeout=5)

def ensure_collection(store: QdrantClient):
    if not store.collection_exists(COLLECTION):
        store.create_collection(collection_name=COLLECTION, vectors_config=qm.VectorParams(size=DIMENSIONS, distance=qm.Distance.COSINE))
        try: store.create_payload_index(COLLECTION, "clinic_id", qm.PayloadSchemaType.KEYWORD)
        except Exception: pass
        try: store.create_payload_index(COLLECTION, "document_id", qm.PayloadSchemaType.KEYWORD)
        except Exception: pass

def upsert_chunks(clinic_id: str, document_id: str, source_name: str, chunks: list[dict], vectors: list[list[float]]):
    store = client()
    ensure_collection(store)
    points = []
    for chunk, vector in zip(chunks, vectors, strict=True):
        chunk_id = chunk["id"]
        points.append(qm.PointStruct(id=chunk["vector_id"], vector=vector, payload={"tenant_id": clinic_id, "clinic_id": clinic_id, "document_id": document_id, "chunk_id": chunk_id, "source_name": source_name, "page_number": chunk.get("page_number"), "chunk_text": chunk["chunk_text"]}))
    if points: store.upsert(collection_name=COLLECTION, points=points, wait=True)

def search_chunks(clinic_id: str, query_vector: list[float], limit: int = 5) -> list[dict]:
    store = client()
    if not store.collection_exists(COLLECTION): return []
    result = store.query_points(collection_name=COLLECTION, query=query_vector, query_filter=qm.Filter(must=[qm.FieldCondition(key="tenant_id", match=qm.MatchValue(value=clinic_id)), qm.FieldCondition(key="clinic_id", match=qm.MatchValue(value=clinic_id))]), limit=limit, with_payload=True, score_threshold=0.05)
    return [{**(point.payload or {}), "score": point.score} for point in result.points]

def remove_document(clinic_id: str, document_id: str):
    store = client()
    if not store.collection_exists(COLLECTION): return
    store.delete(collection_name=COLLECTION, points_selector=qm.FilterSelector(filter=qm.Filter(must=[qm.FieldCondition(key="tenant_id", match=qm.MatchValue(value=clinic_id)), qm.FieldCondition(key="clinic_id", match=qm.MatchValue(value=clinic_id)), qm.FieldCondition(key="document_id", match=qm.MatchValue(value=document_id))])), wait=True)
