"""Cluster intelligence & root-cause investigation endpoints scoped per user."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth import get_current_user
from ..db import get_db
from ..schemas import ClusterStatus
from ..services.pipeline_service import (
    _hydrate_cluster,
    _hydrate_complaint,
    _hydrate_rca,
    investigate_single_cluster,
)

router = APIRouter(prefix="/api/clusters", tags=["clusters"])


class ClusterStatusUpdate(BaseModel):
    status: ClusterStatus
    solved_reason_index: int | None = Field(default=None, ge=1, le=3)


@router.get("")
def list_clusters(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT cl.*,
                   (SELECT COUNT(*) FROM root_cause_analyses r WHERE r.cluster_id = cl.id AND r.owner_user_id = ?) AS has_root_cause,
                   (SELECT r.operational_category FROM root_cause_analyses r WHERE r.cluster_id = cl.id AND r.owner_user_id = ? ORDER BY r.id DESC LIMIT 1) AS root_cause_category,
                   (SELECT COUNT(*) FROM corrective_actions a WHERE a.cluster_id = cl.id AND a.owner_user_id = ? AND a.status NOT IN ('Implemented', 'Verified')) AS open_actions_count
            FROM complaint_clusters cl
            WHERE cl.owner_user_id = ?
            ORDER BY cl.severity_score DESC, cl.complaint_count DESC
            """,
            (user_id, user_id, user_id, user_id),
        ).fetchall()
    return {"items": [_hydrate_cluster(r) for r in rows]}


@router.get("/{cluster_id}")
def get_cluster_detail(
    cluster_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT cl.*,
                   (SELECT COUNT(*) FROM root_cause_analyses r WHERE r.cluster_id = cl.id AND r.owner_user_id = ?) AS has_root_cause,
                   (SELECT r.operational_category FROM root_cause_analyses r WHERE r.cluster_id = cl.id AND r.owner_user_id = ? ORDER BY r.id DESC LIMIT 1) AS root_cause_category,
                   (SELECT COUNT(*) FROM corrective_actions a WHERE a.cluster_id = cl.id AND a.owner_user_id = ? AND a.status NOT IN ('Implemented', 'Verified')) AS open_actions_count
            FROM complaint_clusters cl
            WHERE cl.id = ? AND cl.owner_user_id = ?
            """,
            (user_id, user_id, user_id, cluster_id, user_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Cluster not found")

        rca_row = conn.execute(
            "SELECT * FROM root_cause_analyses WHERE cluster_id = ? AND owner_user_id = ? ORDER BY id DESC LIMIT 1",
            (cluster_id, user_id),
        ).fetchone()
        actions_rows = conn.execute(
            "SELECT * FROM corrective_actions WHERE cluster_id = ? AND owner_user_id = ? ORDER BY priority ASC, id ASC",
            (cluster_id, user_id),
        ).fetchall()
        member_rows = conn.execute(
            "SELECT * FROM complaints WHERE cluster_id = ? AND owner_user_id = ? ORDER BY urgency_score DESC, received_at DESC LIMIT 60",
            (cluster_id, user_id),
        ).fetchall()

    return {
        "cluster": _hydrate_cluster(row),
        "root_cause": _hydrate_rca(rca_row) if rca_row else None,
        "actions": [dict(r) for r in actions_rows],
        "complaints": [_hydrate_complaint(r) for r in member_rows],
    }


@router.post("/{cluster_id}/investigate")
def trigger_cluster_investigation(
    cluster_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    rca = investigate_single_cluster(cluster_id, user_id=int(current_user["id"]))
    if not rca:
        raise HTTPException(status_code=404, detail="Cluster not found or has no member complaints")
    return {"root_cause": rca}


_CLUSTER_TO_ACTION_STATUS: dict[str, str] = {
    "Solved": "Solved",
    "Monitoring": "In Progress",
}


@router.patch("/{cluster_id}/status")
def update_cluster_status(
    cluster_id: int,
    payload: ClusterStatusUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    solved_reason = payload.solved_reason_index if payload.status == "Solved" else None
    synced_action_status = _CLUSTER_TO_ACTION_STATUS.get(payload.status)
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE complaint_clusters SET status = ?, solved_reason_index = ?, updated_at = ? WHERE id = ? AND owner_user_id = ?",
            (payload.status, solved_reason, now_iso, cluster_id, user_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Cluster not found")
        if synced_action_status:
            conn.execute(
                """
                UPDATE corrective_actions
                SET status = ?, updated_at = ?
                WHERE cluster_id = ? AND owner_user_id = ?
                """,
                (synced_action_status, now_iso, cluster_id, user_id),
            )
        detail_msg = (
            f"Set cluster status to {payload.status} (reason #{solved_reason})"
            if solved_reason is not None
            else f"Set cluster status to {payload.status}"
        )
        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, actor, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("cluster", str(cluster_id), "STATUS_UPDATE", current_user["email"], detail_msg, now_iso),
        )
        row = conn.execute(
            "SELECT * FROM complaint_clusters WHERE id = ? AND owner_user_id = ?",
            (cluster_id, user_id),
        ).fetchone()
    return {"cluster": _hydrate_cluster(row)}
