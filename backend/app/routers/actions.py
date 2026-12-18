"""Corrective action management, status transitions, and executive export endpoints scoped per user."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse

from ..auth import get_current_user
from ..db import get_db
from ..schemas import CorrectiveActionCreate, CorrectiveActionUpdate

router = APIRouter(prefix="/api/actions", tags=["actions"])


@router.get("")
def list_actions(
    status: str = Query(default=""),
    priority: str = Query(default=""),
    owner_department: str = Query(default=""),
    cluster_id: int | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    clauses: list[str] = ["a.owner_user_id = ?"]
    params: list[Any] = [user_id]
    if status:
        clauses.append("a.status = ?")
        params.append(status)
    if priority:
        clauses.append("a.priority = ?")
        params.append(priority)
    if owner_department:
        clauses.append("a.owner_department = ?")
        params.append(owner_department)
    if cluster_id is not None:
        clauses.append("a.cluster_id = ?")
        params.append(cluster_id)

    where_sql = f"WHERE {' AND '.join(clauses)}"
    with get_db() as conn:
        rows = conn.execute(
            f"""
            SELECT a.*, cl.cluster_code, cl.title AS cluster_title
            FROM corrective_actions a
            LEFT JOIN complaint_clusters cl ON a.cluster_id = cl.id
            {where_sql}
            ORDER BY
                cl.severity_score DESC,
                cl.cluster_code ASC,
                a.id ASC
            """,
            params,
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("", status_code=201)
def create_action(
    payload: CorrectiveActionCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with get_db() as conn:
        clu = conn.execute(
            "SELECT id FROM complaint_clusters WHERE id = ? AND owner_user_id = ?",
            (payload.cluster_id, user_id),
        ).fetchone()
        if not clu:
            raise HTTPException(status_code=404, detail="Target cluster not found")
        seq = (
            conn.execute(
                "SELECT COALESCE(MAX(id), 0) FROM corrective_actions WHERE owner_user_id = ?",
                (user_id,),
            ).fetchone()[0]
            + 1
        )
        code = f"ACT-M{seq:04d}"
        cur = conn.execute(
            """
            INSERT INTO corrective_actions (
                owner_user_id, action_code, cluster_id, root_cause_id, title, description,
                action_type, owner_department, priority, target_due_date,
                estimated_reduction_pct, kpi_metric, status, impact_notes,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                code,
                payload.cluster_id,
                payload.root_cause_id,
                payload.title,
                payload.description,
                payload.action_type,
                payload.owner_department,
                payload.priority,
                payload.target_due_date,
                payload.estimated_reduction_pct,
                payload.kpi_metric,
                "Proposed",
                "",
                now_iso,
                now_iso,
            ),
        )
        new_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, actor, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("corrective_action", code, "CREATE", current_user["email"], f"Created action: {payload.title}", now_iso),
        )
        row = conn.execute(
            """
            SELECT a.*, cl.cluster_code, cl.title AS cluster_title
            FROM corrective_actions a
            LEFT JOIN complaint_clusters cl ON a.cluster_id = cl.id
            WHERE a.id = ? AND a.owner_user_id = ?
            """,
            (new_id, user_id),
        ).fetchone()
    return {"action": dict(row)}


_ACTION_TO_CLUSTER_STATUS: dict[str, str] = {
    "In Progress": "Monitoring",
    "Solved": "Solved",
}


@router.patch("/{action_id}")
def update_action(
    action_id: int,
    payload: CorrectiveActionUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    updates: list[str] = []
    params: list[Any] = []
    for field in ("status", "priority", "owner_department", "target_due_date", "impact_notes"):
        val = getattr(payload, field)
        if val is not None:
            updates.append(f"{field} = ?")
            params.append(val)

    if not updates:
        raise HTTPException(status_code=400, detail="No fields supplied for update")

    updates.append("updated_at = ?")
    params.append(now_iso)
    params.extend([action_id, user_id])

    with get_db() as conn:
        existing = conn.execute(
            "SELECT action_code, status, cluster_id FROM corrective_actions WHERE id = ? AND owner_user_id = ?",
            (action_id, user_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Corrective action not found")

        conn.execute(
            f"UPDATE corrective_actions SET {', '.join(updates)} WHERE id = ? AND owner_user_id = ?",
            params,
        )
        synced_cluster_status = _ACTION_TO_CLUSTER_STATUS.get(payload.status or "")
        if synced_cluster_status and existing["cluster_id"]:
            conn.execute(
                """
                UPDATE complaint_clusters
                SET status = ?, updated_at = ?
                WHERE id = ? AND owner_user_id = ?
                """,
                (synced_cluster_status, now_iso, existing["cluster_id"], user_id),
            )
        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, actor, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                "corrective_action",
                existing["action_code"],
                "UPDATE",
                current_user["email"],
                f"Updated fields: {', '.join(u.split(' = ')[0] for u in updates[:-1])}",
                now_iso,
            ),
        )
        row = conn.execute(
            """
            SELECT a.*, cl.cluster_code, cl.title AS cluster_title
            FROM corrective_actions a
            LEFT JOIN complaint_clusters cl ON a.cluster_id = cl.id
            WHERE a.id = ? AND a.owner_user_id = ?
            """,
            (action_id, user_id),
        ).fetchone()
    return {"action": dict(row)}


@router.get("/export")
def export_actions_csv(current_user: dict[str, Any] = Depends(get_current_user)) -> PlainTextResponse:
    user_id = int(current_user["id"])
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT a.action_code, cl.cluster_code, cl.title AS cluster_title,
                   a.title, a.action_type, a.owner_department, a.priority,
                   a.status, a.target_due_date, a.estimated_reduction_pct, a.kpi_metric, a.impact_notes
            FROM corrective_actions a
            LEFT JOIN complaint_clusters cl ON a.cluster_id = cl.id
            WHERE a.owner_user_id = ?
            ORDER BY a.priority ASC, a.id ASC
            """,
            (user_id,),
        ).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "action_code",
        "cluster_code",
        "cluster_title",
        "action_title",
        "action_type",
        "owner_department",
        "priority",
        "status",
        "target_due_date",
        "estimated_reduction_pct",
        "kpi_metric",
        "impact_notes",
    ])
    for r in rows:
        writer.writerow([
            r["action_code"],
            r["cluster_code"],
            r["cluster_title"],
            r["title"],
            r["action_type"],
            r["owner_department"],
            r["priority"],
            r["status"],
            r["target_due_date"],
            r["estimated_reduction_pct"],
            r["kpi_metric"],
            r["impact_notes"],
        ])

    return PlainTextResponse(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=corrective_actions_report.csv"},
    )
