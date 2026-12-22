from datetime import datetime, timezone
from sqlalchemy import select
from app.db import SessionLocal
from app.models import Artifact, AuditLog, Workflow, WorkflowEvent, WorkflowTask

def event(workflow_id: str, clinic_id: str, event_type: str, message: str, agent_key: str | None = None, payload: dict | None = None):
    with SessionLocal() as db:
        db.add(WorkflowEvent(workflow_id=workflow_id, clinic_id=clinic_id, event_type=event_type, message=message, agent_key=agent_key, payload=payload or {}))
        db.commit()

def audit(workflow_id: str | None, clinic_id: str, action: str, agent_key: str | None = None, details: dict | None = None, actor_id: str | None = None, actor_type: str = "agent"):
    with SessionLocal() as db:
        db.add(AuditLog(clinic_id=clinic_id, workflow_id=workflow_id, action=action, agent_key=agent_key, details=details or {}, actor_id=actor_id, actor_type=actor_type))
        db.commit()

def update_state(workflow_id: str, patch: dict, status: str | None = None):
    with SessionLocal() as db:
        with db.begin():
            row = db.scalar(select(Workflow).where(Workflow.id == workflow_id).with_for_update())
            if row:
                row.state = {**(row.state or {}), **patch}
                if status:
                    row.status = status
                row.updated_at = datetime.now(timezone.utc)

def start_task(workflow_id: str, clinic_id: str, agent_key: str, input_data: dict, upstream: list[str] | None = None) -> str:
    with SessionLocal() as db:
        row = WorkflowTask(workflow_id=workflow_id, clinic_id=clinic_id, agent_key=agent_key, status="running", input_data=input_data, upstream_artifact_ids=upstream or [], started_at=datetime.now(timezone.utc))
        db.add(row)
        db.commit()
        db.refresh(row)
        task_id = row.id
    event(workflow_id, clinic_id, "task.started", f"{agent_key.replace('_', ' ').title()} started", agent_key, {"task_id": task_id, "upstream_artifact_ids": upstream or []})
    return task_id

def persist_artifact(workflow_id: str, clinic_id: str, agent_key: str, artifact_type: str, title: str, content: dict, sources: list[str], task_id: str | None = None, usage: dict | None = None) -> str:
    with SessionLocal() as db:
        workflow = db.get(Workflow, workflow_id)
        version = (workflow.revision if workflow else 0) + 1
        artifact = Artifact(clinic_id=clinic_id, workflow_id=workflow_id, agent_key=agent_key, artifact_type=artifact_type, title=title, version=version, content=content, sources=sources)
        db.add(artifact)
        db.flush()
        artifact_id = artifact.id
        if task_id:
            task = db.get(WorkflowTask, task_id)
            if task:
                task.output_artifact_id = artifact_id
                task.status = "completed"
                task.tokens_in = int((usage or {}).get("tokens_in", 0))
                task.tokens_out = int((usage or {}).get("tokens_out", 0))
                task.completed_at = datetime.now(timezone.utc)
                if task.started_at:
                    started_at = task.started_at
                    if started_at.tzinfo is None:
                        started_at = started_at.replace(tzinfo=timezone.utc)
                    task.latency_ms = int((task.completed_at - started_at).total_seconds() * 1000)
        db.commit()
    event(workflow_id, clinic_id, f"{agent_key}.completed", f"{title} is ready", agent_key, {"artifact_id": artifact_id})
    audit(workflow_id, clinic_id, "artifact.generated", agent_key, {"artifact_id": artifact_id, "artifact_type": artifact_type, "sources": sources, "output": content, "provider": (usage or {}).get("provider", "simulation"), "model": (usage or {}).get("model", "synthetic-agent"), "tokens_in": (usage or {}).get("tokens_in", 0), "tokens_out": (usage or {}).get("tokens_out", 0)})
    return artifact_id

def mark_task_failed(task_id: str, error: str):
    with SessionLocal() as db:
        task = db.get(WorkflowTask, task_id)
        if task:
            task.status = "failed"
            task.error = error[:2000]
            task.completed_at = datetime.now(timezone.utc)
            db.commit()
