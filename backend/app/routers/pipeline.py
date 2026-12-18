"""Dashboard analytics, ML pipeline execution, audit logs, and LLM configuration endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from ..auth import get_current_user
from ..config import settings
from ..db import get_db
from ..schemas import LLMConfigRequest, PipelineRunRequest
from ..services.pipeline_service import (
    get_dashboard_analytics,
    run_full_intelligence_pipeline,
)

router = APIRouter(prefix="/api", tags=["pipeline"])


@router.get("/dashboard")
def get_dashboard(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return get_dashboard_analytics(user_id=int(current_user["id"]))


@router.post("/pipeline/run")
def execute_pipeline(
    payload: PipelineRunRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    result = run_full_intelligence_pipeline(
        user_id=int(current_user["id"]),
        min_clusters=payload.min_clusters,
        max_clusters=payload.max_clusters,
        regenerate_root_causes=payload.regenerate_root_causes,
    )
    return {"result": result}


@router.get("/pipeline/runs")
def list_pipeline_runs(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_db() as conn:
        runs = conn.execute(
            "SELECT * FROM pipeline_runs WHERE owner_user_id = ? ORDER BY id DESC LIMIT 20",
            (user_id,),
        ).fetchall()
        logs = conn.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT 40"
        ).fetchall()
    return {
        "runs": [dict(r) for r in runs],
        "audit_logs": [dict(l) for l in logs],
    }


@router.get("/pipeline/llm-config")
def get_llm_config() -> dict[str, Any]:
    return {
        "llm_enabled": settings.llm_enabled,
        "openai_base_url": settings.openai_base_url,
        "openai_model": settings.openai_model,
        "has_api_key": bool(settings.openai_api_key),
    }


@router.post("/pipeline/llm-config")
def update_llm_config(payload: LLMConfigRequest) -> dict[str, Any]:
    settings.openai_api_key = payload.openai_api_key.strip()
    if payload.openai_base_url.strip():
        settings.openai_base_url = payload.openai_base_url.strip()
    if payload.openai_model.strip():
        settings.openai_model = payload.openai_model.strip()
    return {
        "llm_enabled": settings.llm_enabled,
        "openai_base_url": settings.openai_base_url,
        "openai_model": settings.openai_model,
        "has_api_key": bool(settings.openai_api_key),
    }
