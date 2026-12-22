from sqlalchemy import select
from app.db import SessionLocal
from app.models import KnowledgeChunk, KnowledgeDocument
from app.rag.embeddings import embed_query
from app.rag.vector_store import search_chunks

async def retrieve_context(clinic_id: str, query: str, limit: int = 5) -> list[dict]:
    if not query.strip(): return []
    vector = await embed_query(query)
    matches = search_chunks(clinic_id, vector, limit)
    if not matches: return []
    ids = [match.get("chunk_id") for match in matches if match.get("chunk_id")]
    with SessionLocal() as db:
        valid = set(db.scalars(select(KnowledgeChunk.id).join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id).where(KnowledgeChunk.id.in_(ids), KnowledgeChunk.clinic_id == clinic_id, KnowledgeDocument.clinic_id == clinic_id, KnowledgeDocument.ingestion_status == "indexed")).all())
    return [{**match, "reference": f"document:{match['document_id']}#chunk:{match['chunk_id']}"} for match in matches if match.get("chunk_id") in valid]
