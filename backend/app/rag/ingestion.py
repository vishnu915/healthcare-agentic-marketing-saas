from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader
from docx import Document as DocxDocument

from app.core.config import settings
from app.db import SessionLocal
from app.models import KnowledgeChunk, KnowledgeDocument
from app.rag.chunking import chunk_text, normalize
from app.rag.embeddings import embed_documents
from app.rag.vector_store import upsert_chunks

ALLOWED_TYPES = {"pdf", "docx", "txt", "md", "csv"}
MAX_BYTES = 8 * 1024 * 1024

async def extract_document(filename: str, raw: bytes) -> list[tuple[int | None, str]]:
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension not in ALLOWED_TYPES: raise HTTPException(status_code=415, detail="Supported documents are PDF, DOCX, TXT, Markdown and CSV")
    if extension == "pdf":
        reader = PdfReader(BytesIO(raw), strict=True)
        return [(index + 1, page.extract_text() or "") for index, page in enumerate(reader.pages)]
    if extension == "docx":
        doc = DocxDocument(BytesIO(raw))
        return [(None, "\n\n".join(paragraph.text for paragraph in doc.paragraphs if paragraph.text.strip()))]
    return [(None, raw.decode("utf-8-sig", errors="strict"))]

async def ingest(clinic_id: str, user_id: str, upload: UploadFile) -> dict:
    source_name = Path(upload.filename or "").name.strip()
    if not source_name or len(source_name) > 255: raise HTTPException(status_code=422, detail="A valid filename is required")
    extension = Path(source_name).suffix.lower().lstrip(".")
    if extension not in ALLOWED_TYPES: raise HTTPException(status_code=415, detail="Supported documents are PDF, DOCX, TXT, Markdown and CSV")
    raw = await upload.read(MAX_BYTES + 1)
    if not raw: raise HTTPException(status_code=422, detail="The uploaded document is empty")
    if len(raw) > MAX_BYTES: raise HTTPException(status_code=413, detail="Documents are limited to 8 MB")
    try: pages = await extract_document(source_name, raw)
    except HTTPException: raise
    except Exception as exc: raise HTTPException(status_code=422, detail=f"Could not extract text from this document: {exc}")
    records = []
    for page_number, text in pages:
        for piece in chunk_text(normalize(text)):
            records.append({"id": str(uuid4()), "vector_id": str(uuid4()), "page_number": page_number, "chunk_text": piece})
    if not records: raise HTTPException(status_code=422, detail="No readable text was found in this document")
    import hashlib
    document_id = str(uuid4())
    content_hash = hashlib.sha256(raw).hexdigest()
    with SessionLocal() as db:
        existing = db.query(KnowledgeDocument).filter_by(clinic_id=clinic_id, content_hash=content_hash).first()
        if existing: raise HTTPException(status_code=409, detail="This exact document is already in the clinic knowledge base")
        document = KnowledgeDocument(id=document_id, clinic_id=clinic_id, source_name=source_name, file_type=extension, content_hash=content_hash, ingestion_status="processing", created_by=user_id)
        db.add(document)
        db.flush()
        for index, row in enumerate(records):
            db.add(KnowledgeChunk(id=row["id"], clinic_id=clinic_id, document_id=document_id, chunk_index=index, page_number=row["page_number"], chunk_text=row["chunk_text"], vector_id=row["vector_id"]))
        db.commit()
    try:
        vectors = await embed_documents([row["chunk_text"] for row in records])
        upsert_chunks(clinic_id, document_id, source_name, records, vectors)
        status = "indexed"; error = None
    except Exception as exc:
        status = "failed"; error = str(exc)[:1000]
    with SessionLocal() as db:
        document = db.query(KnowledgeDocument).filter_by(id=document_id, clinic_id=clinic_id).first()
        document.ingestion_status = status; document.chunk_count = len(records); document.error = error
        db.commit(); db.refresh(document)
        result = document_out(document)
    return result

def document_out(document: KnowledgeDocument) -> dict:
    return {"id": document.id, "clinic_id": document.clinic_id, "source_name": document.source_name, "file_type": document.file_type, "content_hash": document.content_hash, "ingestion_status": document.ingestion_status, "chunk_count": document.chunk_count, "error": document.error, "created_at": document.created_at.isoformat()}
