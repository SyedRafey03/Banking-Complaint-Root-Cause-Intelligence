"""Pydantic request and response schemas for the API."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


SeverityLevel = Literal["Low", "Medium", "High", "Critical"]
ActionStatus = Literal["Proposed", "Solved", "In Progress", "Implemented", "Verified"]
ClusterStatus = Literal["Active", "Monitoring", "Solved"]


class ComplaintCreate(BaseModel):
    external_ref: str | None = Field(default=None, max_length=64)
    received_at: str | None = Field(default=None)
    channel: str = Field(..., min_length=2, max_length=64)
    product_line: str = Field(..., min_length=2, max_length=64)
    region: str = Field(default="National", min_length=2, max_length=64)
    customer_segment: str = Field(default="Retail", min_length=2, max_length=64)
    raw_text: str = Field(..., min_length=4, max_length=5000)


class ComplaintOut(BaseModel):
    id: int
    external_ref: str
    received_at: str
    channel: str
    product_line: str
    region: str
    customer_segment: str
    severity: str
    regulatory_flag: str
    raw_text: str
    extracted_entities: dict[str, Any]
    sentiment_score: float
    urgency_score: float
    status: str
    cluster_id: int | None
    cluster_code: str | None = None
    cluster_title: str | None = None
    created_at: str


class ClusterOut(BaseModel):
    id: int
    cluster_code: str
    title: str
    summary: str
    product_line: str
    primary_channel: str
    primary_region: str
    complaint_count: int
    recent_7d_count: int
    baseline_7d_avg: float
    velocity_7d_pct: float
    cohesion_score: float
    severity_score: float
    avg_sentiment: float
    regulatory_count: int
    top_keywords: list[str]
    channel_breakdown: dict[str, int]
    timeline: list[dict[str, Any]]
    status: str
    solved_reason_index: int | None = None
    has_root_cause: bool = False
    root_cause_category: str | None = None
    open_actions_count: int = 0
    created_at: str
    updated_at: str


class RootCauseOut(BaseModel):
    id: int
    cluster_id: int
    hypothesis_title: str
    operational_category: str
    executive_summary: str
    confidence_score: float
    timeline_correlation: str
    affected_systems: list[str]
    five_whys: list[dict[str, str]]
    ishikawa_factors: dict[str, list[str]]
    evidence_quotes: list[dict[str, Any]]
    regulatory_assessment: dict[str, Any]
    agent_trace: list[dict[str, Any]]
    investigator_mode: str
    created_at: str


class CorrectiveActionCreate(BaseModel):
    cluster_id: int
    root_cause_id: int | None = None
    title: str = Field(..., min_length=4, max_length=200)
    description: str = Field(..., min_length=10, max_length=2000)
    action_type: str = Field(..., min_length=2, max_length=64)
    owner_department: str = Field(..., min_length=2, max_length=64)
    priority: Literal["P0-Immediate", "P1-High", "P2-Medium", "P3-Low"] = "P1-High"
    target_due_date: str
    estimated_reduction_pct: float = Field(default=25.0, ge=0.0, le=100.0)
    kpi_metric: str = Field(default="Repeat complaint rate per 10k transactions")


class CorrectiveActionUpdate(BaseModel):
    status: ActionStatus | None = None
    priority: Literal["P0-Immediate", "P1-High", "P2-Medium", "P3-Low"] | None = None
    owner_department: str | None = None
    target_due_date: str | None = None
    impact_notes: str | None = None


class CorrectiveActionOut(BaseModel):
    id: int
    action_code: str
    cluster_id: int
    cluster_code: str | None = None
    cluster_title: str | None = None
    root_cause_id: int | None
    title: str
    description: str
    action_type: str
    owner_department: str
    priority: str
    target_due_date: str
    estimated_reduction_pct: float
    kpi_metric: str
    status: str
    impact_notes: str
    created_at: str
    updated_at: str


class PipelineRunRequest(BaseModel):
    min_clusters: int = Field(default=4, ge=2, le=15)
    max_clusters: int = Field(default=10, ge=3, le=20)
    regenerate_root_causes: bool = True


class LLMConfigRequest(BaseModel):
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
