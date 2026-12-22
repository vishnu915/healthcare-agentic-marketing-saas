from datetime import datetime, timezone
from typing import Any
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select

from app.agents import marketing_director, market_research, seo_geo, social_media, video_production
from app.agents.output_schemas import ResearchOutput, SocialOutput, SeoOutput, VideoOutput, StrategyOutput
from app.core.config import settings
from app.db import SessionLocal
from app.models import Approval, Artifact, Clinic, Workflow
from app.orchestration.persistence import audit, event, persist_artifact, start_task, update_state
from app.orchestration.state import MarketingWorkflowState
from app.llm.provider_factory import configured_model, provider_name
from app.rag.retrieval import retrieve_context
from app.orchestration.exceptions import WorkflowCancelled


def assert_workflow_active(workflow_id: str):
    with SessionLocal() as db:
        status = db.scalar(select(Workflow.status).where(Workflow.id == workflow_id))
    if status == "cancelled": raise WorkflowCancelled(workflow_id)


def _clinic_dict(clinic: Clinic) -> dict:
    return {"id": clinic.id, "name": clinic.name, "location": clinic.location, "clinic_type": clinic.clinic_type, "website": clinic.website, "services": clinic.services or [], "objective": clinic.objective, "monthly_budget": float(clinic.monthly_budget), "brand_voice": clinic.brand_voice, "is_synthetic": clinic.is_synthetic}


def _validate_refs(references: list[str], allowed: set[str], agent: str):
    invalid = set(references) - allowed
    if invalid:
        raise ValueError(f"{agent} returned unverified source references: {sorted(invalid)}")


def _existing_artifact(state: MarketingWorkflowState, state_key: str, agent_key: str) -> Artifact | None:
    artifact_id = state.get(state_key)
    if not artifact_id: return None
    with SessionLocal() as db:
        return db.scalar(select(Artifact).where(Artifact.id == artifact_id, Artifact.workflow_id == state["workflow_id"], Artifact.clinic_id == state["clinic_id"], Artifact.agent_key == agent_key))


async def validate_context(state: MarketingWorkflowState) -> dict:
    assert_workflow_active(state["workflow_id"])
    event(state["workflow_id"], state["clinic_id"], "workflow.started", "Marketing workflow started")
    if len(state.get("objective", "").strip()) < 10:
        raise ValueError("Marketing objective is too short")
    with SessionLocal() as db:
        clinic = db.scalar(select(Clinic).where(Clinic.id == state["clinic_id"]))
    if not clinic:
        raise ValueError("Clinic context could not be loaded")
    context = _clinic_dict(clinic)
    event(state["workflow_id"], state["clinic_id"], "context.loaded", "Tenant-scoped clinic context loaded", payload={"service_count": len(context["services"]), "synthetic": context["is_synthetic"]})
    retrieval_error = None
    try:
        retrieved = await retrieve_context(state["clinic_id"], f"{state['objective']} Services: {', '.join(context['services'])}. Brand: {context['brand_voice']}")
    except Exception as exc:
        retrieved = []
        retrieval_error = str(exc)[:300]
        event(state["workflow_id"], state["clinic_id"], "knowledge.retrieval_failed", "Knowledge retrieval could not reach the vector store; the workflow will use clinic profile facts only", payload={"error": retrieval_error})
    if retrieved:
        event(state["workflow_id"], state["clinic_id"], "knowledge.retrieved", f"Retrieved {len(retrieved)} tenant-scoped knowledge chunks", payload={"references": [item["reference"] for item in retrieved]})
    else:
        event(state["workflow_id"], state["clinic_id"], "knowledge.empty", "No relevant approved clinic documents were found", payload={"tenant_filter": state["clinic_id"]})
    update_state(state["workflow_id"], {"clinic": context, "retrieved_context": retrieved, "knowledge_gap": None if retrieved else "No approved knowledge documents matched this workflow.", "knowledge_retrieval_error": retrieval_error})
    return {"clinic": context, "marketing_budget": context["monthly_budget"], "retrieved_context": retrieved}


async def director_node(state: MarketingWorkflowState) -> dict:
    assert_workflow_active(state["workflow_id"])
    saved = _existing_artifact(state, "director_plan_artifact_id", "marketing_director")
    if saved and saved.artifact_type == "task_plan":
        event(state["workflow_id"], state["clinic_id"], "task.recovered", "Restored the persisted Marketing Director plan", "marketing_director", {"artifact_id": saved.id})
        return {"director_plan": saved.content, "output_artifact_refs": [saved.id]}
    task_id = start_task(state["workflow_id"], state["clinic_id"], "marketing_director", {"objective": state["objective"], "include_advertising": state.get("include_advertising", False)})
    try:
        result, usage = await marketing_director.plan(state["clinic"], state["objective"], state.get("include_advertising", False))
        assert_workflow_active(state["workflow_id"])
        payload = result.model_dump(mode="json")
        artifact_id = persist_artifact(state["workflow_id"], state["clinic_id"], "marketing_director", "task_plan", "Director task plan", payload, [], task_id, usage)
        update_state(state["workflow_id"], {"director_plan": payload, "director_plan_artifact_id": artifact_id, "provider": usage["provider"], "model": usage["model"]})
        return {"director_plan": payload, "output_artifact_refs": [artifact_id], "provider": usage["provider"], "model": usage["model"], "token_usage": {"tokens_in": usage["tokens_in"], "tokens_out": usage["tokens_out"]}}
    except Exception as exc:
        from app.orchestration.persistence import mark_task_failed
        mark_task_failed(task_id, str(exc)); raise


async def research_node(state: MarketingWorkflowState) -> dict:
    assert_workflow_active(state["workflow_id"])
    saved = _existing_artifact(state, "research_artifact_id", "market_research")
    if saved and saved.artifact_type == "research":
        event(state["workflow_id"], state["clinic_id"], "task.recovered", "Restored the persisted market research artifact", "market_research", {"artifact_id": saved.id})
        return {"research": saved.content, "research_artifact_id": saved.id, "output_artifact_refs": [saved.id]}
    task_id = start_task(state["workflow_id"], state["clinic_id"], "market_research", {"objective": state["objective"], "clinic_id": state["clinic_id"]})
    try:
        knowledge = state.get("retrieved_context", [])
        result, usage = await market_research.run(state["clinic"], state["objective"], knowledge)
        assert_workflow_active(state["workflow_id"])
        payload = result.model_dump(mode="json")
        if not payload.get("sources") or not payload.get("findings"):
            raise ValueError("Research output requires findings and source references")
        allowed = {"synthetic://clinic-profile", *[item["reference"] for item in knowledge]}
        _validate_refs(payload["sources"], allowed, "Market Research Agent")
        for finding in payload["findings"]: _validate_refs(finding.get("evidence_refs", []), allowed, "Market Research Agent")
        artifact_id = persist_artifact(state["workflow_id"], state["clinic_id"], "market_research", "research", "Local market research", payload, payload["sources"], task_id, usage)
        update_state(state["workflow_id"], {"research": payload, "research_artifact_id": artifact_id})
        return {"research": payload, "research_artifact_id": artifact_id, "output_artifact_refs": [*(state.get("output_artifact_refs") or []), artifact_id]}
    except Exception as exc:
        from app.orchestration.persistence import mark_task_failed
        mark_task_failed(task_id, str(exc)); raise


async def social_node(state: MarketingWorkflowState) -> dict:
    assert_workflow_active(state["workflow_id"])
    saved = _existing_artifact(state, "social_artifact_id", "social_media")
    if saved and saved.artifact_type == "social_content":
        event(state["workflow_id"], state["clinic_id"], "task.recovered", "Restored the persisted social content artifact", "social_media", {"artifact_id": saved.id})
        return {"social_media": saved.content, "social_artifact_id": saved.id}
    upstream = [state["research_artifact_id"]]
    task_id = start_task(state["workflow_id"], state["clinic_id"], "social_media", {"objective": state["objective"], "research": state["research"], "retrieved_context": state.get("retrieved_context", []), "reviewer_feedback": state.get("human_feedback", "")}, upstream)
    try:
        knowledge = state.get("retrieved_context", [])
        result, usage = await social_media.run(state["clinic"], state["objective"], state["research"], state["research_artifact_id"], knowledge, state.get("human_feedback", ""))
        assert_workflow_active(state["workflow_id"])
        payload = result.model_dump(mode="json")
        allowed_research = {state["research_artifact_id"]}
        allowed_knowledge = {item["reference"] for item in knowledge}
        for post in payload["posts"]:
            if not allowed_research.issubset(set(post.get("research_refs", []))): raise ValueError("Social post omitted its validated research artifact reference")
            _validate_refs(post.get("knowledge_refs", []), allowed_knowledge, "Social Media Agent")
        artifact_id = persist_artifact(state["workflow_id"], state["clinic_id"], "social_media", "social_content", "Seven-day social calendar and posts", payload, [*upstream, *[item["reference"] for item in knowledge]], task_id, usage)
        update_state(state["workflow_id"], {"social_media": payload, "social_artifact_id": artifact_id})
        return {"social_media": payload, "social_artifact_id": artifact_id}
    except Exception as exc:
        from app.orchestration.persistence import mark_task_failed
        mark_task_failed(task_id, str(exc)); raise


async def seo_node(state: MarketingWorkflowState) -> dict:
    assert_workflow_active(state["workflow_id"])
    saved = _existing_artifact(state, "seo_artifact_id", "seo_geo")
    if saved and saved.artifact_type == "seo_recommendations":
        event(state["workflow_id"], state["clinic_id"], "task.recovered", "Restored the persisted SEO artifact", "seo_geo", {"artifact_id": saved.id})
        return {"seo": saved.content, "seo_artifact_id": saved.id}
    upstream = [state["research_artifact_id"]]
    task_id = start_task(state["workflow_id"], state["clinic_id"], "seo_geo", {"objective": state["objective"], "research": state["research"], "retrieved_context": state.get("retrieved_context", []), "reviewer_feedback": state.get("human_feedback", "")}, upstream)
    try:
        knowledge = state.get("retrieved_context", [])
        result, usage = await seo_geo.run(state["clinic"], state["objective"], state["research"], state["research_artifact_id"], knowledge, state.get("human_feedback", ""))
        assert_workflow_active(state["workflow_id"])
        payload = result.model_dump(mode="json")
        allowed_refs = {state["research_artifact_id"], *[item["reference"] for item in knowledge]}
        for recommendation in payload["recommendations"]: _validate_refs(recommendation.get("source_refs", []), allowed_refs, "SEO and GEO Agent")
        artifact_id = persist_artifact(state["workflow_id"], state["clinic_id"], "seo_geo", "seo_recommendations", "SEO and GEO recommendations", payload, [*upstream, *[item["reference"] for item in knowledge]], task_id, usage)
        update_state(state["workflow_id"], {"seo": payload, "seo_artifact_id": artifact_id})
        return {"seo": payload, "seo_artifact_id": artifact_id}
    except Exception as exc:
        from app.orchestration.persistence import mark_task_failed
        mark_task_failed(task_id, str(exc)); raise


async def video_node(state: MarketingWorkflowState) -> dict:
    assert_workflow_active(state["workflow_id"])
    saved = _existing_artifact(state, "video_artifact_id", "video_production")
    if saved and saved.artifact_type == "video_scripts":
        event(state["workflow_id"], state["clinic_id"], "task.recovered", "Restored the persisted video script artifact", "video_production", {"artifact_id": saved.id})
        return {"video": saved.content, "video_artifact_id": saved.id}
    upstream = [state["research_artifact_id"]]
    task_id = start_task(state["workflow_id"], state["clinic_id"], "video_production", {"objective": state["objective"], "research": state["research"], "retrieved_context": state.get("retrieved_context", []), "reviewer_feedback": state.get("human_feedback", "")}, upstream)
    try:
        knowledge = state.get("retrieved_context", [])
        result, usage = await video_production.run(state["clinic"], state["objective"], state["research"], state["research_artifact_id"], knowledge, state.get("human_feedback", ""))
        assert_workflow_active(state["workflow_id"])
        payload = result.model_dump(mode="json")
        allowed_refs = {state["research_artifact_id"], *[item["reference"] for item in knowledge]}
        for script in payload["scripts"]: _validate_refs(script.get("source_refs", []), allowed_refs, "Video Production Agent")
        artifact_id = persist_artifact(state["workflow_id"], state["clinic_id"], "video_production", "video_scripts", "Two short-form video scripts", payload, [*upstream, *[item["reference"] for item in knowledge]], task_id, usage)
        update_state(state["workflow_id"], {"video": payload, "video_artifact_id": artifact_id})
        return {"video": payload, "video_artifact_id": artifact_id}
    except Exception as exc:
        from app.orchestration.persistence import mark_task_failed
        mark_task_failed(task_id, str(exc)); raise


async def consolidate_node(state: MarketingWorkflowState) -> dict:
    assert_workflow_active(state["workflow_id"])
    saved = _existing_artifact(state, "strategy_artifact_id", "marketing_director")
    if saved and saved.artifact_type == "strategy":
        event(state["workflow_id"], state["clinic_id"], "task.recovered", "Restored the persisted consolidated strategy", "marketing_director", {"artifact_id": saved.id})
        return {"consolidated_strategy": saved.content, "strategy_artifact_id": saved.id}
    refs = [state["research_artifact_id"], state["social_artifact_id"], state["seo_artifact_id"], state["video_artifact_id"]]
    task_id = start_task(state["workflow_id"], state["clinic_id"], "marketing_director", {"task": "consolidate", "objective": state["objective"]}, refs)
    result, usage = await marketing_director.consolidate(state["clinic"], state["objective"], state["director_plan"], state["research"], state["social_media"], state["seo"], state["video"], refs, state.get("human_feedback", ""))
    assert_workflow_active(state["workflow_id"])
    payload = result.model_dump(mode="json")
    artifact_id = persist_artifact(state["workflow_id"], state["clinic_id"], "marketing_director", "strategy", "Consolidated marketing strategy", payload, refs, task_id, usage)
    update_state(state["workflow_id"], {"consolidated_strategy": payload, "strategy_artifact_id": artifact_id})
    return {"consolidated_strategy": payload, "strategy_artifact_id": artifact_id, "output_artifact_refs": [*refs, artifact_id]}


async def policy_node(state: MarketingWorkflowState) -> dict:
    assert_workflow_active(state["workflow_id"])
    warnings = []
    joined = str(state["social_media"]) + str(state["video"]) + str(state["seo"])
    banned = ["guaranteed cure", "guaranteed result", "patient testimonial", "diagnose you", "prescribe you"]
    for phrase in banned:
        if phrase.casefold() in joined.casefold():
            warnings.append(f"Potentially unsupported or clinical claim detected: {phrase}")
    checks = [{"check": "human_review_required", "passed": True}, {"check": "medical_claim_scan", "passed": not warnings, "warnings": warnings}, {"check": "synthetic_research_label", "passed": "Synthetic" in state["research"].get("dataset_label", "") or "synthetic" in state["research"].get("dataset_label", "").casefold()}]
    update_state(state["workflow_id"], {"validation_results": checks})
    event(state["workflow_id"], state["clinic_id"], "validation.completed", "Policy checks completed; human review required", payload={"checks": checks})
    if warnings:
        event(state["workflow_id"], state["clinic_id"], "compliance.warning", "Potential content issue requires reviewer attention", payload={"warnings": warnings})
    return {"validation_results": checks}


async def approval_node(state: MarketingWorkflowState) -> dict:
    assert_workflow_active(state["workflow_id"])
    with SessionLocal() as db:
        workflow = db.scalar(select(Workflow).where(Workflow.id == state["workflow_id"]).with_for_update())
        existing = db.scalar(select(Approval).where(Approval.workflow_id == state["workflow_id"], Approval.artifact_id == state["strategy_artifact_id"], Approval.status == "pending"))
        if existing:
            approval_id = existing.id
        else:
            strategy_artifact = db.scalar(select(Artifact).where(Artifact.id == state["strategy_artifact_id"], Artifact.workflow_id == state["workflow_id"], Artifact.clinic_id == state["clinic_id"]))
            if not strategy_artifact: raise ValueError("Consolidated strategy artifact was not found in the current clinic")
            approval = Approval(clinic_id=state["clinic_id"], workflow_id=state["workflow_id"], artifact_id=state["strategy_artifact_id"], artifact_version=strategy_artifact.version, status="pending")
            db.add(approval); db.flush(); approval_id = approval.id
        if workflow:
            workflow.status = "awaiting_approval"
            workflow.state = {**(workflow.state or {}), "approval_id": approval_id, "validation_results": state.get("validation_results", [])}
            workflow.updated_at = datetime.now(timezone.utc)
        db.commit()
    event(state["workflow_id"], state["clinic_id"], "approval.required", "Strategy package is awaiting human review", payload={"approval_id": approval_id, "artifact_id": state["strategy_artifact_id"]})
    version = existing.artifact_version if existing else strategy_artifact.version
    audit(state["workflow_id"], state["clinic_id"], "approval.requested", "marketing_director", {"approval_id": approval_id, "artifact_id": state["strategy_artifact_id"], "version": version, "warnings": state.get("validation_results", [])})
    return {"approval_id": approval_id}


def build_graph():
    graph = StateGraph(MarketingWorkflowState)
    graph.add_node("validate_and_load", validate_context)
    graph.add_node("director_plan", director_node)
    graph.add_node("market_research", research_node)
    graph.add_node("social_media", social_node)
    graph.add_node("seo_geo", seo_node)
    graph.add_node("video_production", video_node)
    graph.add_node("consolidate", consolidate_node)
    graph.add_node("policy_validation", policy_node)
    graph.add_node("await_human_review", approval_node)
    graph.add_edge(START, "validate_and_load")
    graph.add_edge("validate_and_load", "director_plan")
    graph.add_edge("director_plan", "market_research")
    graph.add_edge("market_research", "social_media")
    graph.add_edge("market_research", "seo_geo")
    graph.add_edge("market_research", "video_production")
    graph.add_edge(["social_media", "seo_geo", "video_production"], "consolidate")
    graph.add_edge("consolidate", "policy_validation")
    graph.add_edge("policy_validation", "await_human_review")
    graph.add_edge("await_human_review", END)
    return graph.compile()


async def execute_workflow(workflow_id: str):
    with SessionLocal() as db:
        workflow = db.get(Workflow, workflow_id)
        if not workflow:
            return
        if workflow.status in {"cancelled", "completed", "rejected", "awaiting_approval"}: return
        clinic = db.get(Clinic, workflow.clinic_id)
        if not clinic:
            raise ValueError("Clinic for workflow was deleted")
        saved_state = workflow.state or {}
        state: MarketingWorkflowState = {**saved_state, "tenant_id": workflow.clinic_id, "clinic_id": workflow.clinic_id, "workflow_id": workflow.id, "campaign_id": workflow.campaign_id, "objective": workflow.objective, "include_advertising": bool(saved_state.get("include_advertising", False)), "output_artifact_refs": [], "human_feedback": saved_state.get("human_feedback", ""), "provider": provider_name(), "model": configured_model(), "token_usage": {}}
        workflow.status = "running"; workflow.provider = provider_name(); workflow.model = configured_model()
        workflow.updated_at = datetime.now(timezone.utc)
        db.commit()
    event(workflow_id, state["clinic_id"], "workflow.running", "Agent workflow is running")
    await build_graph().ainvoke(state)


def handle_workflow_failure(workflow_id: str, error: str):
    with SessionLocal() as db:
        workflow = db.get(Workflow, workflow_id)
        if workflow and workflow.status != "cancelled":
            workflow.status = "failed"
            workflow.error = error[:2000]
            workflow.updated_at = datetime.now(timezone.utc)
            db.commit()
            event(workflow.id, workflow.clinic_id, "workflow.failed", "Workflow failed; an authorized user can retry", payload={"error": error[:500]})
            audit(workflow.id, workflow.clinic_id, "workflow.failed", details={"error": error[:1000]}, actor_type="system")
