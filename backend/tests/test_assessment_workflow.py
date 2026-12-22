import asyncio
from sqlalchemy import select
from fastapi.testclient import TestClient

from app import models  # noqa: F401
from app.db import Base, SessionLocal, engine
from app.main import app
from app.models import Approval, Artifact, KnowledgeChunk, KnowledgeDocument, Workflow
from app.orchestration.graph import execute_workflow


def test_assessment_vertical_slice(monkeypatch):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr("app.api.execute_workflow_task.delay", lambda workflow_id: None)
    with TestClient(app) as client:
        registration = client.post("/api/v1/auth/register", json={
            "email": "owner@example.com", "password": "A-strong-demo-pass-2026", "full_name": "Clinic Owner",
            "clinic_name": "Synthetic GP Clinic", "location": "London, United Kingdom", "website": "https://example.test",
            "services": ["General consultations", "Health screening", "Travel vaccinations"],
            "objective": "Increase local patient enquiries and appointment bookings this quarter.",
        })
        assert registration.status_code == 201, registration.text
        token = registration.json()["access_token"]
        clinic_id = registration.json()["clinic_id"]
        headers = {"Authorization": f"Bearer {token}"}

        monkeypatch.setattr("app.rag.ingestion.upsert_chunks", lambda *args: None)
        uploaded = client.post("/api/v1/knowledge/documents", headers=headers, files={"file": ("brand-guidance.md", b"Use clear, warm, plain-language copy. The practice team answers booking and service questions. Do not make clinical claims.", "text/markdown")})
        assert uploaded.status_code == 201, uploaded.text
        document = uploaded.json()
        assert document["ingestion_status"] == "indexed"
        with SessionLocal() as db:
            chunk = db.scalar(select(KnowledgeChunk).where(KnowledgeChunk.document_id == document["id"], KnowledgeChunk.clinic_id == clinic_id))
            knowledge_document = db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.id == document["id"], KnowledgeDocument.clinic_id == clinic_id))
            assert chunk and knowledge_document
            match = {"tenant_id": clinic_id, "clinic_id": clinic_id, "document_id": document["id"], "chunk_id": chunk.id, "source_name": document["source_name"], "page_number": None, "chunk_text": chunk.chunk_text, "score": 0.91}
        async def fake_embedding(_query): return [0.0] * 128
        def fake_search(query_clinic_id, _vector, _limit=5): return [match] if query_clinic_id == clinic_id else []
        monkeypatch.setattr("app.rag.retrieval.embed_query", fake_embedding)
        monkeypatch.setattr("app.rag.retrieval.search_chunks", fake_search)
        monkeypatch.setattr("app.api.embed_query", fake_embedding)
        monkeypatch.setattr("app.api.search_chunks", fake_search)
        semantic = client.post("/api/v1/knowledge/search", headers=headers, json={"query": "approved brand guidance"})
        assert semantic.status_code == 200
        assert semantic.json()["items"][0]["reference"] == f"document:{document['id']}#chunk:{chunk.id}"

        created = client.post("/api/v1/workflows", headers=headers, json={"objective": "Increase local enquiries and bookings within a £2,000 monthly budget."})
        assert created.status_code == 202, created.text
        workflow_id = created.json()["workflow_id"]
        asyncio.run(execute_workflow(workflow_id))

        workflow = client.get(f"/api/v1/workflows/{workflow_id}", headers=headers)
        assert workflow.status_code == 200
        assert workflow.json()["status"] == "awaiting_approval"
        artifacts = client.get(f"/api/v1/workflows/{workflow_id}/artifacts", headers=headers).json()
        by_type = {artifact["artifact_type"]: artifact for artifact in artifacts}
        assert set(by_type) >= {"task_plan", "research", "social_content", "video_scripts", "seo_recommendations", "strategy"}
        assert len(by_type["social_content"]["content"]["calendar"]) == 7
        assert len(by_type["social_content"]["content"]["posts"]) == 3
        assert len(by_type["video_scripts"]["content"]["scripts"]) == 2
        assert len(by_type["seo_recommendations"]["content"]["recommendations"]) == 3
        research_id = by_type["research"]["id"]
        assert all(research_id in post["research_refs"] for post in by_type["social_content"]["content"]["posts"])
        assert all(research_id in rec["source_refs"] for rec in by_type["seo_recommendations"]["content"]["recommendations"])
        assert "synthetic" in by_type["research"]["content"]["dataset_label"].casefold()
        knowledge_ref = f"document:{document['id']}#chunk:{chunk.id}"
        assert knowledge_ref in by_type["research"]["content"]["sources"]
        assert all(knowledge_ref in post["knowledge_refs"] for post in by_type["social_content"]["content"]["posts"])
        assert all(knowledge_ref in script["source_refs"] for script in by_type["video_scripts"]["content"]["scripts"])
        assert all(knowledge_ref in item["source_refs"] for item in by_type["seo_recommendations"]["content"]["recommendations"])

        tasks = client.get(f"/api/v1/workflows/{workflow_id}/tasks", headers=headers).json()
        research_task = next(task for task in tasks if task["agent_key"] == "market_research")
        social_task = next(task for task in tasks if task["agent_key"] == "social_media")
        seo_task = next(task for task in tasks if task["agent_key"] == "seo_geo")
        video_task = next(task for task in tasks if task["agent_key"] == "video_production")
        assert research_task["status"] == "completed"
        assert social_task["upstream_artifact_ids"] == [research_id]
        assert seo_task["upstream_artifact_ids"] == [research_id]
        assert video_task["upstream_artifact_ids"] == [research_id]

        approval = client.get("/api/v1/approvals?status=pending", headers=headers).json()[0]
        revised = client.post(f"/api/v1/approvals/{approval['id']}/request-changes", headers=headers, json={"comment": "Shorten the captions and make the booking next step clearer."})
        assert revised.status_code == 202, revised.text
        asyncio.run(execute_workflow(workflow_id))
        revision_state = client.get(f"/api/v1/workflows/{workflow_id}", headers=headers).json()
        assert revision_state["status"] == "awaiting_approval"
        assert revision_state["state"]["human_feedback"] == "Shorten the captions and make the booking next step clearer."
        pending = client.get("/api/v1/approvals?status=pending", headers=headers).json()
        assert len(pending) == 1
        assert pending[0]["artifact_version"] == 2
        revised_artifacts = client.get(f"/api/v1/workflows/{workflow_id}/artifacts", headers=headers).json()
        revised_social = next(artifact for artifact in reversed(revised_artifacts) if artifact["artifact_type"] == "social_content")
        assert "booking details" in revised_social["content"]["posts"][0]["caption"]
        assert "how to book" in revised_social["content"]["posts"][0]["call_to_action"]
        decision = client.post(f"/api/v1/approvals/{pending[0]['id']}/approve", headers=headers, json={"comment": "Reviewed for accuracy."})
        assert decision.status_code == 200, decision.text
        assert decision.json()["execution_result"]["mode"] == "simulation"
        assert client.get(f"/api/v1/workflows/{workflow_id}", headers=headers).json()["status"] == "completed"

        # A separate run demonstrates rejection with no publishing result.
        second = client.post("/api/v1/workflows", headers=headers, json={"objective": "Improve service information and local visibility over the next month."}).json()
        asyncio.run(execute_workflow(second["workflow_id"]))
        second_approval = next(item for item in client.get("/api/v1/approvals?status=pending", headers=headers).json() if item["workflow_id"] == second["workflow_id"])
        rejected = client.post(f"/api/v1/approvals/{second_approval['id']}/reject", headers=headers, json={"comment": "Needs clinician review before use."})
        assert rejected.status_code == 200
        assert rejected.json()["execution_result"] is None
        assert client.get(f"/api/v1/workflows/{second['workflow_id']}", headers=headers).json()["status"] == "rejected"

        # Tenant scoping hides another clinic's workflow from this user.
        foreign = client.post("/api/v1/auth/register", json={"email":"other@example.net","password":"Another-strong-demo-pass-2026","full_name":"Other Owner","clinic_name":"Another GP","location":"Bristol","services":["Consultations"],"objective":"Grow local clinic enquiries and bookings."})
        assert foreign.status_code == 201
        foreign_headers = {"Authorization": f"Bearer {foreign.json()['access_token']}"}
        assert client.get(f"/api/v1/workflows/{workflow_id}", headers=foreign_headers).status_code == 404
        assert client.get("/api/v1/knowledge/documents", headers=foreign_headers).json() == []
        assert client.delete(f"/api/v1/knowledge/documents/{document['id']}", headers=foreign_headers).status_code == 404

        audit = client.get(f"/api/v1/audit/logs?workflow_id={workflow_id}", headers=headers).json()
        actions = {row["action"] for row in audit}
        assert {"artifact.generated", "approval.requested", "approval.changes_requested", "approval.approved"} <= actions
        with SessionLocal() as db:
            assert db.scalar(select(Workflow).where(Workflow.id == workflow_id)).clinic_id == clinic_id
            assert db.scalar(select(Approval).where(Approval.workflow_id == workflow_id, Approval.status == "approved")) is not None
            assert db.scalar(select(Artifact).where(Artifact.workflow_id == workflow_id, Artifact.artifact_type == "strategy")) is not None
