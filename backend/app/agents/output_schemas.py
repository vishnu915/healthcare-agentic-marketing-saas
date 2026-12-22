from pydantic import BaseModel, Field

class ResearchFinding(BaseModel):
    theme: str
    insight: str
    confidence: str
    evidence_refs: list[str] = Field(default_factory=list)

class ResearchOutput(BaseModel):
    dataset_label: str
    audience_segments: list[str]
    findings: list[ResearchFinding]
    local_keywords: list[str]
    opportunities: list[str]
    assumptions_and_limits: list[str]
    sources: list[str]

class CalendarSlot(BaseModel):
    day: str
    theme: str
    format: str
    goal: str

class SocialPost(BaseModel):
    platform: str
    service: str
    caption: str
    hashtags: list[str]
    call_to_action: str
    research_refs: list[str]
    knowledge_refs: list[str]

class SocialOutput(BaseModel):
    calendar: list[CalendarSlot]
    posts: list[SocialPost]

class VideoScript(BaseModel):
    platform: str
    title: str
    hook: str
    duration_seconds: int
    scenes: list[str]
    caption: str
    call_to_action: str
    source_refs: list[str]

class VideoOutput(BaseModel):
    scripts: list[VideoScript]

class SeoRecommendation(BaseModel):
    topic: str
    intent: str
    title_tag: str
    meta_description: str
    outline: list[str]
    local_action: str
    source_refs: list[str]

class SeoOutput(BaseModel):
    recommendations: list[SeoRecommendation]

class DirectorPlan(BaseModel):
    strategy_summary: str
    workstreams: list[str]
    dependencies: list[str]
    guardrails: list[str]

class StrategyOutput(BaseModel):
    executive_summary: str
    objectives: list[str]
    priorities: list[str]
    first_30_days: list[str]
    budget_allocation: list[dict]
    measurement_plan: list[str]
    assumptions: list[str]
    artifact_refs: list[str]
