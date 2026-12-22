from types import SimpleNamespace

from app.rag.chunking import chunk_text, normalize
from app.rag.embeddings import DIMENSIONS, local_embedding
from app.rag import vector_store

def test_chunking_normalizes_and_splits_long_sources():
    text = normalize("  Approved   services\r\n\r\nBooking information.  ")
    chunks = chunk_text(text, max_chars=32, overlap=5)
    assert chunks
    assert all(len(chunk) <= 32 for chunk in chunks)
    assert "Approved services" in " ".join(chunks)

def test_local_embeddings_are_fixed_size_and_deterministic():
    first = local_embedding("approved service booking guidance")
    second = local_embedding("approved service booking guidance")
    assert len(first) == DIMENSIONS
    assert first == second

def test_qdrant_search_always_filters_by_tenant(monkeypatch):
    class FakeQdrant:
        def collection_exists(self, _collection): return True
        def query_points(self, **kwargs):
            self.query = kwargs
            return SimpleNamespace(points=[])
    fake = FakeQdrant()
    monkeypatch.setattr(vector_store, "client", lambda: fake)
    assert vector_store.search_chunks("clinic-tenant-a", [0.0] * DIMENSIONS) == []
    conditions = fake.query["query_filter"].must
    assert [(condition.key, condition.match.value) for condition in conditions] == [("tenant_id", "clinic-tenant-a"), ("clinic_id", "clinic-tenant-a")]
