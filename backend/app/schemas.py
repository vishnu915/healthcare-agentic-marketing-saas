from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: EmailStr
    full_name: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    clinic_id: str
    role: str


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    clinic_name: str = Field(min_length=2, max_length=200)
    location: str = Field(min_length=2, max_length=200)
    website: str | None = None
    services: list[str] = Field(default_factory=list, max_length=30)
    objective: str = Field(min_length=10, max_length=1500)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class ClinicCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    location: str
    clinic_type: str = "Private GP Practice"
    website: str | None = None
    services: list[str] = Field(default_factory=list)
    objective: str = ""
    monthly_budget: Decimal = Field(default=Decimal("2000"), ge=0, le=1000000)
    brand_voice: str = "Warm, professional and clear"


class ClinicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    location: str
    clinic_type: str
    website: str | None
    services: list
    objective: str
    monthly_budget: Decimal
    brand_voice: str
    is_synthetic: bool


class WorkflowCreate(BaseModel):
    objective: str = Field(min_length=10, max_length=2000)
    include_advertising: bool = False


class DecisionIn(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)


class KnowledgeSearchIn(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    limit: int = Field(default=5, ge=1, le=20)


class WorkflowOut(BaseModel):
    id: str
    clinic_id: str
    objective: str
    status: str
    provider: str
    created_at: str
    updated_at: str


class AuditOut(BaseModel):
    id: str
    workflow_id: str | None
    actor_type: str
    action: str
    agent_key: str | None
    details: dict
    correlation_id: str
    created_at: str
