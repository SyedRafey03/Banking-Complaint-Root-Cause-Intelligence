"""Complaints ingestion, search, and CSV/JSON bulk upload endpoints scoped per user."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse

from ..auth import get_current_user
from ..db import get_db
from ..schemas import ComplaintCreate
from ..services.pipeline_service import (
    _hydrate_complaint,
    ingest_complaints_batch,
    run_full_intelligence_pipeline,
)

router = APIRouter(prefix="/api/complaints", tags=["complaints"])


@router.get("")
def list_complaints(
    search: str = Query(default="", max_length=200),
    product_line: str = Query(default=""),
    channel: str = Query(default=""),
    severity: str = Query(default=""),
    regulatory_flag: str = Query(default=""),
    cluster_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    clauses: list[str] = ["c.owner_user_id = ?"]
    params: list[Any] = [user_id]

    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(c.raw_text LIKE ? OR c.external_ref LIKE ? OR c.product_line LIKE ?)")
        params.extend([like, like, like])
    if product_line:
        clauses.append("c.product_line = ?")
        params.append(product_line)
    if channel:
        clauses.append("c.channel = ?")
        params.append(channel)
    if severity:
        clauses.append("c.severity = ?")
        params.append(severity)
    if regulatory_flag:
        clauses.append("c.regulatory_flag = ?")
        params.append(regulatory_flag)
    if cluster_id is not None:
        clauses.append("c.cluster_id = ?")
        params.append(cluster_id)

    where_sql = f"WHERE {' AND '.join(clauses)}"

    with get_db() as conn:
        total = conn.execute(
            f"SELECT COUNT(*) FROM complaints c {where_sql}",
            params,
        ).fetchone()[0]

        rows = conn.execute(
            f"""
            SELECT c.*, cl.cluster_code, cl.title AS cluster_title
            FROM complaints c
            LEFT JOIN complaint_clusters cl ON c.cluster_id = cl.id
            {where_sql}
            ORDER BY c.received_at DESC, c.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ).fetchall()

    items = [_hydrate_complaint(r) for r in rows]
    return {"total": total, "limit": limit, "offset": offset, "items": items}


@router.post("", status_code=201)
def create_complaint(
    payload: ComplaintCreate,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    result = ingest_complaints_batch(
        [payload.model_dump()], user_id=user_id, auto_assign_cluster=True
    )
    new_id = result["inserted_ids"][0]
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT c.*, cl.cluster_code, cl.title AS cluster_title
            FROM complaints c
            LEFT JOIN complaint_clusters cl ON c.cluster_id = cl.id
            WHERE c.id = ? AND c.owner_user_id = ?
            """,
            (new_id, user_id),
        ).fetchone()
    return {"complaint": _hydrate_complaint(row), "ingestion": result}


@router.post("/upload")
async def upload_complaints(
    file: UploadFile = File(...),
    recluster: bool = Form(default=True),
    mode: str = Form(default="append"),
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    text = raw_bytes.decode("utf-8-sig", errors="replace")
    filename = (file.filename or "").lower()
    records: list[dict[str, Any]] = []

    if filename.endswith(".json") or text.lstrip().startswith("["):
        try:
            parsed = json.loads(text)
            if not isinstance(parsed, list):
                raise ValueError("JSON root must be an array of complaint objects.")
            for row in parsed:
                raw_text = row.get("raw_text") or row.get("complaint_text") or row.get("description") or row.get("text")
                if raw_text and len(str(raw_text).strip()) >= 8:
                    records.append({
                        "external_ref": row.get("external_ref") or row.get("id"),
                        "received_at": row.get("received_at") or row.get("date"),
                        "channel": row.get("channel") or "Web Portal",
                        "product_line": row.get("product_line") or row.get("product") or "Digital Banking",
                        "region": row.get("region") or "National",
                        "customer_segment": row.get("customer_segment") or row.get("segment") or "Retail",
                        "raw_text": str(raw_text).strip(),
                    })
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid JSON payload: {exc}") from exc
    else:
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            norm_row = {str(k).strip().lower(): (v or "").strip() for k, v in row.items() if k is not None}
            raw_text = (
                norm_row.get("raw_text")
                or norm_row.get("complaint_text")
                or norm_row.get("narrative")
                or norm_row.get("description")
                or norm_row.get("text")
            )
            if raw_text and len(raw_text) >= 8:
                records.append({
                    "external_ref": norm_row.get("external_ref") or norm_row.get("complaint_id") or None,
                    "received_at": norm_row.get("received_at") or norm_row.get("date") or None,
                    "channel": norm_row.get("channel") or "Web Portal",
                    "product_line": norm_row.get("product_line") or norm_row.get("product") or "Digital Banking",
                    "region": norm_row.get("region") or "National",
                    "customer_segment": norm_row.get("customer_segment") or norm_row.get("segment") or "Retail",
                    "raw_text": raw_text,
                })

    if not records:
        raise HTTPException(
            status_code=400,
            detail="No valid complaints found. Include a 'raw_text' (or 'complaint_text'/'narrative') column.",
        )

    replace_existing = mode.strip().lower() == "replace"
    ingest_res = ingest_complaints_batch(
        records,
        user_id=user_id,
        auto_assign_cluster=(not recluster and not replace_existing),
        replace_existing=replace_existing,
    )
    pipeline_res = None
    discovered_clusters: list[dict[str, Any]] = []
    if recluster or replace_existing:
        with get_db() as conn:
            total_now = conn.execute(
                "SELECT COUNT(*) FROM complaints WHERE owner_user_id = ?", (user_id,)
            ).fetchone()[0]
        min_k = min(5, max(2, total_now // 5))
        max_k = min(9, max(min_k + 1, total_now // 3))
        pipeline_res = run_full_intelligence_pipeline(
            user_id=user_id,
            min_clusters=min_k,
            max_clusters=max_k,
            regenerate_root_causes=True,
        )
        with get_db() as conn:
            rows = conn.execute(
                """
                SELECT cl.id, cl.cluster_code, cl.title, cl.product_line, cl.complaint_count,
                       cl.severity_score, r.hypothesis_title, r.operational_category,
                       (SELECT COUNT(*) FROM corrective_actions a WHERE a.cluster_id = cl.id AND a.owner_user_id = ?) AS actions_count
                FROM complaint_clusters cl
                LEFT JOIN root_cause_analyses r ON r.cluster_id = cl.id
                WHERE cl.owner_user_id = ?
                ORDER BY cl.severity_score DESC
                """,
                (user_id, user_id),
            ).fetchall()
            discovered_clusters = [dict(r) for r in rows]

    return {
        "filename": file.filename,
        "mode": "replace" if replace_existing else "append",
        "ingestion": ingest_res,
        "pipeline": pipeline_res,
        "discovered_clusters": discovered_clusters,
    }


@router.delete("/{complaint_id}")
def delete_complaint(
    complaint_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id, external_ref, cluster_id FROM complaints WHERE id = ? AND owner_user_id = ?",
            (complaint_id, user_id),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Complaint not found")

        cluster_id = existing["cluster_id"]
        conn.execute(
            "DELETE FROM complaints WHERE id = ? AND owner_user_id = ?",
            (complaint_id, user_id),
        )

        if cluster_id is not None:
            remaining = conn.execute(
                "SELECT COUNT(*) FROM complaints WHERE cluster_id = ? AND owner_user_id = ?",
                (cluster_id, user_id),
            ).fetchone()[0]
            if remaining == 0:
                conn.execute(
                    "DELETE FROM complaint_clusters WHERE id = ? AND owner_user_id = ?",
                    (cluster_id, user_id),
                )
            else:
                conn.execute(
                    "UPDATE complaint_clusters SET complaint_count = ?, updated_at = ? WHERE id = ? AND owner_user_id = ?",
                    (remaining, now_iso, cluster_id, user_id),
                )

        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, actor, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("complaint", existing["external_ref"], "DELETE", current_user["email"], f"Deleted complaint {existing['external_ref']}", now_iso),
        )

    return {"deleted": True, "id": complaint_id}


@router.delete("")
def delete_all_complaints(
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    user_id = int(current_user["id"])
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with get_db() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE owner_user_id = ?",
            (user_id,),
        ).fetchone()[0]
        conn.execute("DELETE FROM corrective_actions WHERE owner_user_id = ?", (user_id,))
        conn.execute("DELETE FROM root_cause_analyses WHERE owner_user_id = ?", (user_id,))
        conn.execute("DELETE FROM complaints WHERE owner_user_id = ?", (user_id,))
        conn.execute("DELETE FROM complaint_clusters WHERE owner_user_id = ?", (user_id,))
        conn.execute(
            "INSERT INTO audit_logs (entity_type, entity_id, action, actor, details, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            ("complaint", str(user_id), "DELETE_ALL", current_user["email"], f"Deleted all {count} complaints", now_iso),
        )
    return {"deleted_count": count}


@router.get("/sample-csv")
def download_sample_csv() -> PlainTextResponse:
    sample = (
        "channel,product_line,region,customer_segment,raw_text\n"
        "Mobile App,Digital Banking,West,Retail,\"Mobile check deposit failed with ERR-409 on v4.8.2 and placed a 7-day Reg CC hold on ₹14,500 salary cheque.\"\n"
        "Mobile App,Digital Banking,Midwest,SMB,\"Remote check deposit on mobile app v4.8.2 triggered ERR-409 duplicate hold on ₹9,500 cheque.\"\n"
        "ATM,Checking & Savings,Northeast,Retail,\"ATM timed out with ISO-91 and dispensed no cash, yet ₹3,000 was debited from savings account.\"\n"
        "ATM,Checking & Savings,Northeast,Retail,\"ATM cash dispenser jammed with ISO-91 error and debited ₹4,000 without cash.\"\n"
        "Call Center,Wire & ACH Transfers,South,Premier,\"Unauthorized Zelle transfer of ₹18,000 from unknown IP was auto-denied within 2 hours under Reg E.\"\n"
        "Web Portal,Wire & ACH Transfers,West,Retail,\"Unauthorized P2P Zelle debit of ₹12,500 auto-denied without reviewing IP or device logs.\"\n"
    )
    return PlainTextResponse(
        content=sample,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=banking_complaints_sample.csv"},
    )
