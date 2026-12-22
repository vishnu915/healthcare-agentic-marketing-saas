"""Advertising recommendations remain draft-only; execution requires approval."""
from pydantic import BaseModel

class AdvertisingDraft(BaseModel):
    channel: str
    objective: str
    draft_copy: str
    suggested_budget_gbp: float
    assumptions: list[str]
    requires_financial_approval: bool = True
