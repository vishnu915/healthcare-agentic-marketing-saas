from typing import Annotated, TypedDict
import operator

def merge_dicts(left: dict | None, right: dict | None) -> dict:
    return {**(left or {}), **(right or {})}

class MarketingWorkflowState(TypedDict, total=False):
    tenant_id: str
    clinic_id: str
    campaign_id: str | None
    workflow_id: str
    objective: str
    clinic: dict
    marketing_budget: float
    retrieved_context: list[dict]
    director_plan: dict
    research: dict
    research_artifact_id: str
    social_media: dict
    social_artifact_id: str
    seo: dict
    seo_artifact_id: str
    video: dict
    video_artifact_id: str
    consolidated_strategy: dict
    strategy_artifact_id: str
    output_artifact_refs: Annotated[list[str], operator.add]
    approval_id: str
    human_feedback: str
    validation_results: list[dict]
    error_history: list[str]
    include_advertising: bool
    revision: int
    provider: str
    model: str
    token_usage: Annotated[dict, merge_dicts]
