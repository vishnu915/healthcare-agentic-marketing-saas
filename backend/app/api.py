import asyncio
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db import SessionLocal, get_db
from app.models import Approval, Artifact, AuditLog, Clinic, KnowledgeChunk, KnowledgeDocument, Membership, User, Workflow, WorkflowEvent, WorkflowTask
from app.schemas import ClinicCreate, ClinicOut, DecisionIn, KnowledgeSearchIn, LoginIn, RegisterIn, TokenOut, UserOut, WorkflowCreate
from app.orchestration.persistence import audit, event
from app.workers.tasks import execute_workflow_task
from app.rag.embeddings import embed_documents, embed_query
from app.rag.ingestion import ingest
from app.rag.vector_store import remove_document, search_chunks, upsert_chunks
from app.llm.provider_factory import configured_model, provider_name

router = APIRouter()
bearer = HTTPBearer(auto_error=False)
Db = Annotated[Session, Depends(get_db)]


@dataclass
class Principal:
    user: User
    clinic_id: str
    role: str


def principal(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)], db: Db) -> Principal:
    if not credentials:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        data = jwt.decode(credentials.credentials, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        user_id, clinic_id = data.get("sub"), data.get("clinic_id")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired access token")
    user = db.get(User, user_id) if user_id else None
    membership = db.scalar(select(Membership).where(Membership.user_id == user_id, Membership.clinic_id == clinic_id))
    if not user or not membership:
        raise HTTPException(status_code=401, detail="The user no longer has access to this clinic")
    return Principal(user=user, clinic_id=clinic_id, role=membership.role)


Current = Annotated[Principal, Depends(principal)]


def require(principal: Principal, *roles: str):
    if principal.role not in roles:
        raise HTTPException(status_code=403, detail="Your clinic role does not permit this action")


def token_response(db: Session, user: User, membership: Membership) -> dict:
    return {"access_token": create_access_token(user.id, membership.clinic_id, membership.role), "token_type": "bearer", "user": UserOut.model_validate(user).model_dump(), "clinic_id": membership.clinic_id, "role": membership.role}


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, db: Db):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(email=email, full_name=body.full_name, password_hash=hash_password(body.password))
    clinic = Clinic(name=body.clinic_name, location=body.location, website=body.website, services=body.services, objective=body.objective, is_synthetic=False)
    db.add_all([user, clinic]); db.flush()
    membership = Membership(user_id=user.id, clinic_id=clinic.id, role="owner")
    db.add(membership); db.commit(); db.refresh(user); db.refresh(membership)
    return token_response(db, user, membership)


@router.post("/auth/login")
def login(body: LoginIn, db: Db):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    membership = db.scalar(select(Membership).where(Membership.user_id == user.id).order_by(Membership.id))
    if not membership:
        raise HTTPException(status_code=403, detail="No clinic workspace is assigned to this account")
    return token_response(db, user, membership)


@router.get("/auth/me")
def me(current: Current, db: Db):
    clinic = db.get(Clinic, current.clinic_id)
    return {"user": UserOut.model_validate(current.user), "clinic": ClinicOut.model_validate(clinic), "role": current.role}


@router.post("/clinics", response_model=ClinicOut, status_code=201)
def create_clinic(body: ClinicCreate, current: Current, db: Db):
    require(current, "owner")
    clinic = Clinic(**body.model_dump())
    db.add(clinic); db.flush()
    db.add(Membership(user_id=current.user.id, clinic_id=clinic.id, role="owner"))
    db.commit(); db.refresh(clinic)
    return clinic


@router.get("/clinics", response_model=list[ClinicOut])
def list_clinics(current: Current, db: Db):
    clinics = db.scalars(select(Clinic).join(Membership).where(Membership.user_id == current.user.id)).all()
    return clinics


@router.get("/clinics/{clinic_id}", response_model=ClinicOut)
def get_clinic(clinic_id: str, current: Current, db: Db):
    if clinic_id != current.clinic_id:
        raise HTTPException(status_code=404, detail="Clinic not found")
    clinic = db.get(Clinic, clinic_id)
    if not clinic: raise HTTPException(404, "Clinic not found")
    return clinic


@router.patch("/clinics/{clinic_id}", response_model=ClinicOut)
def update_clinic(clinic_id: str, body: ClinicCreate, current: Current, db: Db):
    require(current, "owner", "marketing_manager")
    if clinic_id != current.clinic_id: raise HTTPException(status_code=404, detail="Clinic not found")
    clinic = db.get(Clinic, clinic_id)
    for key, value in body.model_dump().items(): setattr(clinic, key, value)
    db.commit(); db.refresh(clinic)
    return clinic


@router.get("/clinics/{clinic_id}/dashboard")
def dashboard(clinic_id: str, current: Current, db: Db):
    if clinic_id != current.clinic_id: raise HTTPException(status_code=404, detail="Clinic not found")
    clinic = db.get(Clinic, clinic_id)
    workflow_count = db.scalar(select(func.count()).select_from(Workflow).where(Workflow.clinic_id == clinic_id)) or 0
    pending = db.scalar(select(func.count()).select_from(Approval).where(Approval.clinic_id == clinic_id, Approval.status == "pending")) or 0
    generated = db.scalar(select(func.count()).select_from(Artifact).where(Artifact.clinic_id == clinic_id)) or 0
    recent = db.scalars(select(Workflow).where(Workflow.clinic_id == clinic_id).order_by(desc(Workflow.created_at)).limit(5)).all()
    return {"clinic": ClinicOut.model_validate(clinic).model_dump(mode="json"), "metrics": {"monthly_budget_gbp": float(clinic.monthly_budget), "marketing_spend_gbp": 0, "enquiries": None, "confirmed_bookings": None, "cost_per_enquiry_gbp": None, "cost_per_booking_gbp": None, "content_awaiting_approval": pending, "workflow_count": workflow_count, "generated_artifact_count": generated, "data_label": "Operational metrics only; enquiry and booking data not connected"}, "recent_workflows": [_workflow_out(item) for item in recent]}


def _workflow_out(row: Workflow):
    return {"id": row.id, "clinic_id": row.clinic_id, "objective": row.objective, "status": row.status, "provider": row.provider, "created_at": row.created_at.isoformat(), "updated_at": row.updated_at.isoformat()}


@router.post("/workflows", status_code=202)
def create_workflow(body: WorkflowCreate, current: Current, db: Db):
    require(current, "owner", "marketing_manager")
    clinic = db.get(Clinic, current.clinic_id)
    workflow = Workflow(clinic_id=current.clinic_id, initiated_by=current.user.id, objective=body.objective, provider=provider_name(), model=configured_model(), state={"include_advertising": body.include_advertising})
    db.add(workflow); db.flush()
    db.add(WorkflowEvent(clinic_id=current.clinic_id, workflow_id=workflow.id, event_type="workflow.queued", message="Workflow queued for agent execution", payload={"objective": body.objective}))
    db.add(AuditLog(clinic_id=current.clinic_id, workflow_id=workflow.id, actor_id=current.user.id, actor_type="user", action="workflow.created", details={"objective": body.objective, "provider": provider_name(), "model": configured_model()}))
    db.commit(); db.refresh(workflow)
    try:
        execute_workflow_task.delay(workflow.id)
    except Exception as exc:
        workflow.status = "failed"; workflow.error = f"Could not queue workflow worker: {exc}"[:1000]; db.commit()
        raise HTTPException(status_code=503, detail="Workflow worker is unavailable")
    return {"workflow_id": workflow.id, "status": "queued", "events_url": f"/api/v1/workflows/{workflow.id}/events"}


def _scoped_workflow(workflow_id: str, current: Principal, db: Session) -> Workflow:
    workflow = db.scalar(select(Workflow).where(Workflow.id == workflow_id, Workflow.clinic_id == current.clinic_id))
    if not workflow: raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow


@router.get("/workflows")
def list_workflows(current: Current, db: Db, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    rows = db.scalars(select(Workflow).where(Workflow.clinic_id == current.clinic_id).order_by(desc(Workflow.created_at)).offset(offset).limit(limit)).all()
    return {"items": [_workflow_out(row) for row in rows], "limit": limit, "offset": offset}


@router.get("/workflows/{workflow_id}")
def get_workflow(workflow_id: str, current: Current, db: Db):
    row = _scoped_workflow(workflow_id, current, db)
    approval = db.scalar(select(Approval).where(Approval.workflow_id == workflow_id, Approval.clinic_id == current.clinic_id).order_by(desc(Approval.created_at)))
    return {**_workflow_out(row), "error": row.error, "state": row.state or {}, "approval_id": approval.id if approval else None}


@router.get("/workflows/{workflow_id}/tasks")
def workflow_tasks(workflow_id: str, current: Current, db: Db):
    _scoped_workflow(workflow_id, current, db)
    rows = db.scalars(select(WorkflowTask).where(WorkflowTask.workflow_id == workflow_id, WorkflowTask.clinic_id == current.clinic_id).order_by(WorkflowTask.started_at)).all()
    return [{"id": r.id, "agent_key": r.agent_key, "status": r.status, "input": r.input_data, "upstream_artifact_ids": r.upstream_artifact_ids, "output_artifact_id": r.output_artifact_id, "tokens_in": r.tokens_in, "tokens_out": r.tokens_out, "latency_ms": r.latency_ms, "error": r.error, "started_at": r.started_at.isoformat() if r.started_at else None, "completed_at": r.completed_at.isoformat() if r.completed_at else None} for r in rows]


@router.get("/workflows/{workflow_id}/artifacts")
def workflow_artifacts(workflow_id: str, current: Current, db: Db):
    _scoped_workflow(workflow_id, current, db)
    rows = db.scalars(select(Artifact).where(Artifact.workflow_id == workflow_id, Artifact.clinic_id == current.clinic_id).order_by(Artifact.created_at)).all()
    return [_artifact_out(row) for row in rows]


def _artifact_out(row: Artifact):
    return {"id": row.id, "workflow_id": row.workflow_id, "agent_key": row.agent_key, "artifact_type": row.artifact_type, "title": row.title, "version": row.version, "content": row.content, "sources": row.sources, "created_at": row.created_at.isoformat()}


@router.get("/workflows/{workflow_id}/events")
async def workflow_events(workflow_id: str, current: Current, db: Db, last_event_id: int = Query(0, ge=0)):
    _scoped_workflow(workflow_id, current, db)
    clinic_id = current.clinic_id
    async def stream():
        cursor = last_event_id
        idle = 0
        while idle < 200:
            with SessionLocal() as session:
                rows = session.scalars(select(WorkflowEvent).where(WorkflowEvent.workflow_id == workflow_id, WorkflowEvent.clinic_id == clinic_id, WorkflowEvent.id > cursor).order_by(WorkflowEvent.id)).all()
                current_workflow = session.scalar(select(Workflow).where(Workflow.id == workflow_id, Workflow.clinic_id == clinic_id))
                terminal = not current_workflow or current_workflow.status in {"completed", "rejected", "failed", "cancelled"}
                for row in rows:
                    cursor = row.id; idle = 0
                    payload = {"id": row.id, "type": row.event_type, "message": row.message, "agent_key": row.agent_key, "payload": row.payload, "created_at": row.created_at.isoformat()}
                    yield f"id: {row.id}\nevent: {row.event_type}\ndata: {json.dumps(payload)}\n\n"
                if not rows: idle += 1
                if terminal and not rows: break
                if current_workflow and current_workflow.status == "awaiting_approval" and idle >= 12 and not rows: break
            if idle and idle % 4 == 0: yield ": keep-alive\n\n"
            await asyncio.sleep(0.6)
        yield "event: stream.end\ndata: {}\n\n"
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"})


@router.post("/workflows/{workflow_id}/cancel")
def cancel_workflow(workflow_id: str, current: Current, db: Db):
    require(current, "owner", "marketing_manager")
    workflow = _scoped_workflow(workflow_id, current, db)
    if workflow.status not in {"queued", "running"}: raise HTTPException(409, "Only queued or running workflows can be cancelled")
    workflow.status = "cancelled"; db.commit()
    event(workflow_id, current.clinic_id, "workflow.cancelled", "Workflow cancelled by user")
    audit(workflow_id, current.clinic_id, "workflow.cancelled", actor_id=current.user.id, actor_type="user")
    return {"status": "cancelled"}


@router.post("/workflows/{workflow_id}/retry", status_code=202)
def retry_workflow(workflow_id: str, current: Current, db: Db):
    require(current, "owner", "marketing_manager")
    workflow = _scoped_workflow(workflow_id, current, db)
    if workflow.status != "failed": raise HTTPException(status_code=409, detail="Only failed workflows can be retried")
    previous_error = workflow.error
    workflow.status = "queued"; workflow.error = None; workflow.updated_at = datetime.now(timezone.utc)
    db.add(WorkflowEvent(clinic_id=current.clinic_id, workflow_id=workflow.id, event_type="workflow.retry_queued", message="Authorized retry queued", payload={"requested_by": current.user.id}))
    db.add(AuditLog(clinic_id=current.clinic_id, workflow_id=workflow.id, actor_id=current.user.id, actor_type="user", action="workflow.retry_requested", details={"previous_error": previous_error}))
    db.commit()
    try: execute_workflow_task.delay(workflow.id)
    except Exception as exc:
        workflow.status = "failed"; workflow.error = f"Could not queue workflow retry: {exc}"[:1000]; db.commit()
        raise HTTPException(status_code=503, detail="Workflow worker is unavailable")
    return {"workflow_id": workflow.id, "status": "queued"}


@router.get("/approvals")
def approvals(current: Current, db: Db, status_filter: str | None = Query(default=None, alias="status")):
    query = select(Approval).where(Approval.clinic_id == current.clinic_id)
    if status_filter: query = query.where(Approval.status == status_filter)
    rows = db.scalars(query.order_by(desc(Approval.created_at))).all()
    return [_approval_detail(row, db) for row in rows]


def _approval_detail(row: Approval, db: Session):
    artifact = db.scalar(select(Artifact).where(Artifact.id == row.artifact_id, Artifact.clinic_id == row.clinic_id))
    workflow = db.scalar(select(Workflow).where(Workflow.id == row.workflow_id, Workflow.clinic_id == row.clinic_id))
    artifacts = db.scalars(select(Artifact).where(Artifact.workflow_id == row.workflow_id, Artifact.clinic_id == row.clinic_id).order_by(Artifact.created_at)).all()
    return {"id": row.id, "workflow_id": row.workflow_id, "status": row.status, "artifact_id": row.artifact_id, "artifact_version": row.artifact_version, "reviewer_comment": row.reviewer_comment, "potential_financial_impact": float(row.potential_financial_impact), "execution_result": row.execution_result, "created_at": row.created_at.isoformat(), "decision_at": row.decision_at.isoformat() if row.decision_at else None, "objective": workflow.objective if workflow else "", "artifact": _artifact_out(artifact) if artifact else None, "artifacts": [_artifact_out(a) for a in artifacts]}


def _approval(approval_id: str, current: Principal, db: Session) -> Approval:
    row = db.scalar(select(Approval).where(Approval.id == approval_id, Approval.clinic_id == current.clinic_id).with_for_update())
    if not row: raise HTTPException(status_code=404, detail="Approval request not found")
    if row.status != "pending": raise HTTPException(status_code=409, detail=f"Approval is already {row.status}")
    artifact = db.scalar(select(Artifact).where(Artifact.id == row.artifact_id, Artifact.clinic_id == current.clinic_id))
    if not artifact or artifact.version != row.artifact_version: raise HTTPException(status_code=409, detail="Approval is bound to a stale artifact version")
    return row


@router.get("/approvals/{approval_id}")
def get_approval(approval_id: str, current: Current, db: Db):
    row = db.scalar(select(Approval).where(Approval.id == approval_id, Approval.clinic_id == current.clinic_id))
    if not row: raise HTTPException(status_code=404, detail="Approval request not found")
    return _approval_detail(row, db)


@router.post("/approvals/{approval_id}/approve")
def approve(approval_id: str, body: DecisionIn, current: Current, db: Db):
    require(current, "owner", "marketing_manager", "content_reviewer")
    row = _approval(approval_id, current, db)
    row.status = "approved"; row.reviewer_id = current.user.id; row.reviewer_comment = body.comment; row.decision_at = datetime.now(timezone.utc); row.idempotency_key = str(uuid.uuid4())
    # The approval gateway is the sole path to external actions; this adapter is intentionally simulated.
    row.execution_result = {"status": "completed", "mode": "simulation", "action": "content package marked as approved for simulated publishing", "targets": ["Instagram (simulation)", "Website draft (simulation)"], "executed_at": datetime.now(timezone.utc).isoformat()}
    workflow = db.scalar(select(Workflow).where(Workflow.id == row.workflow_id, Workflow.clinic_id == current.clinic_id))
    if workflow: workflow.status = "completed"
    db.commit()
    event(row.workflow_id, row.clinic_id, "approval.granted", "Reviewer approved the content package", payload={"approval_id": row.id, "artifact_id": row.artifact_id, "version": row.artifact_version})
    event(row.workflow_id, row.clinic_id, "execution.completed", "Approved simulated publishing action completed", payload=row.execution_result)
    audit(row.workflow_id, row.clinic_id, "approval.approved", "content_reviewer", {"approval_id": row.id, "artifact_id": row.artifact_id, "version": row.artifact_version, "comment": body.comment, "execution_result": row.execution_result}, current.user.id, "user")
    return _approval_detail(row, db)


@router.post("/approvals/{approval_id}/reject")
def reject(approval_id: str, body: DecisionIn, current: Current, db: Db):
    require(current, "owner", "marketing_manager", "content_reviewer")
    row = _approval(approval_id, current, db)
    row.status = "rejected"; row.reviewer_id = current.user.id; row.reviewer_comment = body.comment; row.decision_at = datetime.now(timezone.utc)
    workflow = db.scalar(select(Workflow).where(Workflow.id == row.workflow_id, Workflow.clinic_id == current.clinic_id))
    if workflow: workflow.status = "rejected"
    db.commit()
    event(row.workflow_id, row.clinic_id, "approval.rejected", "Reviewer rejected the content package", payload={"approval_id": row.id})
    audit(row.workflow_id, row.clinic_id, "approval.rejected", actor_id=current.user.id, actor_type="user", details={"approval_id": row.id, "comment": body.comment})
    return _approval_detail(row, db)


@router.post("/approvals/{approval_id}/request-changes", status_code=202)
def request_changes(approval_id: str, body: DecisionIn, current: Current, db: Db):
    require(current, "owner", "marketing_manager", "content_reviewer")
    if not body.comment or not body.comment.strip(): raise HTTPException(status_code=422, detail="Reviewer feedback is required")
    row = _approval(approval_id, current, db)
    row.status = "changes_requested"; row.reviewer_id = current.user.id; row.reviewer_comment = body.comment; row.decision_at = datetime.now(timezone.utc)
    workflow = db.scalar(select(Workflow).where(Workflow.id == row.workflow_id, Workflow.clinic_id == current.clinic_id))
    workflow.revision += 1
    workflow.status = "queued"
    stale_keys = {"director_plan", "director_plan_artifact_id", "research", "research_artifact_id", "social_media", "social_artifact_id", "seo", "seo_artifact_id", "video", "video_artifact_id", "consolidated_strategy", "strategy_artifact_id", "approval_id", "validation_results", "output_artifact_refs"}
    workflow.state = {key: value for key, value in (workflow.state or {}).items() if key not in stale_keys}
    workflow.state["human_feedback"] = body.comment
    db.commit()
    event(row.workflow_id, row.clinic_id, "revision.started", "Reviewer feedback sent to the Marketing Director for a new version", payload={"approval_id": row.id, "feedback": body.comment, "revision": workflow.revision})
    audit(row.workflow_id, row.clinic_id, "approval.changes_requested", actor_id=current.user.id, actor_type="user", details={"approval_id": row.id, "comment": body.comment, "revision": workflow.revision})
    try:
        execute_workflow_task.delay(workflow.id)
    except Exception as exc:
        workflow.status = "failed"; workflow.error = f"Could not queue revision: {exc}"[:1000]; db.commit()
        raise HTTPException(status_code=503, detail="Workflow worker is unavailable")
    return {"approval_id": row.id, "workflow_id": workflow.id, "status": "revision_queued", "revision": workflow.revision}


@router.get("/audit/logs")
def audit_logs(current: Current, db: Db, workflow_id: str | None = None, limit: int = Query(50, ge=1, le=200)):
    query = select(AuditLog).where(AuditLog.clinic_id == current.clinic_id)
    if workflow_id: query = query.where(AuditLog.workflow_id == workflow_id)
    rows = db.scalars(query.order_by(desc(AuditLog.created_at)).limit(limit)).all()
    return [{"id": r.id, "workflow_id": r.workflow_id, "actor_id": r.actor_id, "actor_type": r.actor_type, "action": r.action, "agent_key": r.agent_key, "details": r.details, "correlation_id": r.correlation_id, "created_at": r.created_at.isoformat()} for r in rows]


@router.get("/agents")
def agents(current: Current, db: Db):
    names = {"marketing_director": "AI Marketing Director", "market_research": "Market Research Agent", "social_media": "Social Media Agent", "video_production": "Video Production Agent", "seo_geo": "SEO and GEO Agent", "advertising": "Advertising Agent", "lead_conversion": "Lead Conversion Agent", "analytics_growth": "Analytics and Growth Agent"}
    tasks = db.scalars(select(WorkflowTask).where(WorkflowTask.clinic_id == current.clinic_id).order_by(desc(WorkflowTask.completed_at)).limit(100)).all()
    return [{"id": key, "name": label, "status": next((t.status for t in tasks if t.agent_key == key), "idle"), "completed_tasks": sum(1 for t in tasks if t.agent_key == key and t.status == "completed"), "last_execution": next((t.completed_at.isoformat() for t in tasks if t.agent_key == key and t.completed_at), None), "average_latency_ms": round(sum(t.latency_ms for t in tasks if t.agent_key == key and t.latency_ms) / max(1, sum(1 for t in tasks if t.agent_key == key and t.latency_ms))), "tokens_used": sum(t.tokens_in + t.tokens_out for t in tasks if t.agent_key == key), "tools": ["tenant context", "structured outputs", "approval gateway"]} for key, label in names.items()]


@router.get("/settings/ai-provider")
def ai_provider_settings(current: Current):
    active = provider_name()
    return {"provider": active, "model": configured_model(), "simulation_mode": active == "simulation", "live_publishing_enabled": False}


@router.get("/analytics/overview")
def analytics_overview(current: Current, db: Db):
    base = dashboard(current.clinic_id, current, db)
    return {**base["metrics"], "series": [], "note": "No analytics provider is connected; unmeasured values remain null rather than simulated."}


@router.post("/knowledge/documents", status_code=201)
async def upload_knowledge_document(current: Current, file: UploadFile = File(...)):
    require(current, "owner", "marketing_manager")
    if file.size is not None and file.size > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Documents are limited to 8 MB")
    result = await ingest(current.clinic_id, current.user.id, file)
    if result["ingestion_status"] == "indexed":
        audit(workflow_id=None, clinic_id=current.clinic_id, action="knowledge.document_indexed", details={"document_id": result["id"], "source_name": result["source_name"], "chunk_count": result["chunk_count"]}, actor_id=current.user.id, actor_type="user")
    return result


@router.get("/knowledge/documents")
def list_knowledge_documents(current: Current, db: Db):
    rows = db.scalars(select(KnowledgeDocument).where(KnowledgeDocument.clinic_id == current.clinic_id).order_by(desc(KnowledgeDocument.created_at))).all()
    return [{"id": row.id, "source_name": row.source_name, "file_type": row.file_type, "ingestion_status": row.ingestion_status, "chunk_count": row.chunk_count, "error": row.error, "created_at": row.created_at.isoformat()} for row in rows]


@router.delete("/knowledge/documents/{document_id}", status_code=204)
def delete_knowledge_document(document_id: str, current: Current, db: Db):
    require(current, "owner", "marketing_manager")
    document = db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.id == document_id, KnowledgeDocument.clinic_id == current.clinic_id))
    if not document: raise HTTPException(status_code=404, detail="Knowledge document not found")
    try: remove_document(current.clinic_id, document_id)
    except Exception: raise HTTPException(status_code=503, detail="Knowledge vector store is temporarily unavailable; document was not deleted")
    name = document.source_name
    db.query(KnowledgeChunk).filter_by(clinic_id=current.clinic_id, document_id=document_id).delete(synchronize_session=False)
    db.delete(document); db.commit()
    audit(workflow_id=None, clinic_id=current.clinic_id, action="knowledge.document_deleted", details={"document_id": document_id, "source_name": name}, actor_id=current.user.id, actor_type="user")


@router.post("/knowledge/documents/{document_id}/reindex")
async def reindex_knowledge_document(document_id: str, current: Current, db: Db):
    require(current, "owner", "marketing_manager")
    document = db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.id == document_id, KnowledgeDocument.clinic_id == current.clinic_id))
    if not document: raise HTTPException(status_code=404, detail="Knowledge document not found")
    chunks = db.scalars(select(KnowledgeChunk).where(KnowledgeChunk.clinic_id == current.clinic_id, KnowledgeChunk.document_id == document_id).order_by(KnowledgeChunk.chunk_index)).all()
    if not chunks: raise HTTPException(status_code=409, detail="No extracted text is available to re-index")
    try:
        vectors = await embed_documents([chunk.chunk_text for chunk in chunks])
        upsert_chunks(current.clinic_id, document.id, document.source_name, [{"id": chunk.id, "vector_id": chunk.vector_id, "page_number": chunk.page_number, "chunk_text": chunk.chunk_text} for chunk in chunks], vectors)
    except Exception as exc:
        document.ingestion_status = "failed"; document.error = str(exc)[:1000]; db.commit()
        raise HTTPException(status_code=503, detail="Document indexing is temporarily unavailable")
    document.ingestion_status = "indexed"; document.error = None; db.commit()
    audit(workflow_id=None, clinic_id=current.clinic_id, action="knowledge.document_reindexed", details={"document_id": document.id, "source_name": document.source_name, "chunk_count": len(chunks)}, actor_id=current.user.id, actor_type="user")
    return {"id": document.id, "ingestion_status": document.ingestion_status, "chunk_count": len(chunks)}


@router.post("/knowledge/search")
async def search_knowledge(body: KnowledgeSearchIn, current: Current, db: Db):
    vector = await embed_query(body.query)
    try: matches = search_chunks(current.clinic_id, vector, body.limit)
    except Exception: raise HTTPException(status_code=503, detail="Knowledge retrieval is temporarily unavailable")
    ids = [item.get("chunk_id") for item in matches if item.get("chunk_id")]
    valid = set(db.scalars(select(KnowledgeChunk.id).join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id).where(KnowledgeChunk.id.in_(ids), KnowledgeChunk.clinic_id == current.clinic_id, KnowledgeDocument.clinic_id == current.clinic_id, KnowledgeDocument.ingestion_status == "indexed")).all()) if ids else set()
    return {"query": body.query, "items": [{"source_name": item.get("source_name"), "document_id": item.get("document_id"), "chunk_id": item.get("chunk_id"), "reference": f"document:{item.get('document_id')}#chunk:{item.get('chunk_id')}", "page_number": item.get("page_number"), "score": item.get("score"), "text": item.get("chunk_text")} for item in matches if item.get("chunk_id") in valid]}


@router.get("/health/live")
def health_live():
    return {"status": "ok"}

