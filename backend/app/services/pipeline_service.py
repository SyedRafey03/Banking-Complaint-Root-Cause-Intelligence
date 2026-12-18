"""Orchestration service connecting database storage, ML clustering, and Agentic RCA per user."""

from __future__ import annotations

import json
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ..agents.investigator import investigate_cluster
from ..db import get_db
from ..ml.clustering import cluster_complaints
from ..ml.nlp import extract_banking_signals
from ..ml.vectorizer import TfidfEmbedder


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _hydrate_complaint(row: Any) -> dict[str, Any]:
    d = dict(row)
    d["extracted_entities"] = json.loads(d.pop("extracted_entities_json", "{}") or "{}")
    return d


def _hydrate_cluster(row: Any) -> dict[str, Any]:
    d = dict(row)
    d["top_keywords"] = json.loads(d.pop("top_keywords_json", "[]") or "[]")
    d["channel_breakdown"] = json.loads(d.pop("channel_breakdown_json", "{}") or "{}")
    d["timeline"] = json.loads(d.pop("timeline_json", "[]") or "[]")
    d["has_root_cause"] = bool(d.get("has_root_cause", 0))
    return d


def _hydrate_rca(row: Any) -> dict[str, Any]:
    d = dict(row)
    d["affected_systems"] = json.loads(d.pop("affected_systems_json", "[]") or "[]")
    d["five_whys"] = json.loads(d.pop("five_whys_json", "[]") or "[]")
    d["ishikawa_factors"] = json.loads(d.pop("ishikawa_factors_json", "{}") or "{}")
    d["evidence_quotes"] = json.loads(d.pop("evidence_quotes_json", "[]") or "[]")
    d["regulatory_assessment"] = json.loads(d.pop("regulatory_assessment_json", "{}") or "{}")
    d["agent_trace"] = json.loads(d.pop("agent_trace_json", "[]") or "[]")
    return d


def run_full_intelligence_pipeline(
    user_id: int,
    db_path: Path | None = None,
    min_clusters: int = 4,
    max_clusters: int = 10,
    regenerate_root_causes: bool = True,
) -> dict[str, Any]:
    """Execute full ML clustering + Agentic RCA + Corrective Action generation for one user's portal."""
    t0 = time.perf_counter()
    now_iso = _now_iso()

    with get_db(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM complaints WHERE owner_user_id = ? ORDER BY received_at DESC",
            (user_id,),
        ).fetchall()
        complaints = [_hydrate_complaint(r) for r in rows]

    if not complaints:
        return {
            "complaints_processed": 0,
            "clusters_discovered": 0,
            "silhouette_score": 0.0,
            "root_causes_generated": 0,
            "actions_recommended": 0,
            "duration_ms": 0,
            "mode": "empty",
        }

    cluster_results, sil_score = cluster_complaints(
        complaints, min_clusters=min_clusters, max_clusters=max_clusters
    )

    rca_count = 0
    action_count = 0
    modes_used: set[str] = set()

    with get_db(db_path) as conn:
        if regenerate_root_causes:
            conn.execute("DELETE FROM corrective_actions WHERE owner_user_id = ?", (user_id,))
            conn.execute("DELETE FROM root_cause_analyses WHERE owner_user_id = ?", (user_id,))
        conn.execute("UPDATE complaints SET cluster_id = NULL WHERE owner_user_id = ?", (user_id,))
        conn.execute("DELETE FROM complaint_clusters WHERE owner_user_id = ?", (user_id,))

        complaint_by_id = {c["id"]: c for c in complaints}

        for idx, cr in enumerate(cluster_results, start=1):
            cluster_code = f"CLU-{idx:03d}"
            cur = conn.execute(
                """
                INSERT INTO complaint_clusters (
                    owner_user_id, cluster_code, title, summary, product_line, primary_channel,
                    primary_region, complaint_count, recent_7d_count, baseline_7d_avg,
                    velocity_7d_pct, cohesion_score, severity_score, avg_sentiment,
                    regulatory_count, top_keywords_json, channel_breakdown_json,
                    timeline_json, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    cluster_code,
                    cr.title,
                    cr.summary,
                    cr.product_line,
                    cr.primary_channel,
                    cr.primary_region,
                    cr.complaint_count,
                    cr.recent_7d_count,
                    cr.baseline_7d_avg,
                    cr.velocity_7d_pct,
                    cr.cohesion_score,
                    cr.severity_score,
                    cr.avg_sentiment,
                    cr.regulatory_count,
                    json.dumps(cr.top_keywords),
                    json.dumps(cr.channel_breakdown),
                    json.dumps(cr.timeline),
                    "Active",
                    now_iso,
                    now_iso,
                ),
            )
            cluster_id = int(cur.lastrowid)

            conn.executemany(
                "UPDATE complaints SET cluster_id = ?, status = ? WHERE id = ? AND owner_user_id = ?",
                [(cluster_id, "Clustered", mid, user_id) for mid in cr.member_ids],
            )

            if regenerate_root_causes:
                members = [complaint_by_id[mid] for mid in cr.member_ids if mid in complaint_by_id]
                cluster_dict = {
                    "id": cluster_id,
                    "cluster_code": cluster_code,
                    "title": cr.title,
                    "product_line": cr.product_line,
                    "primary_channel": cr.primary_channel,
                    "primary_region": cr.primary_region,
                    "complaint_count": cr.complaint_count,
                    "recent_7d_count": cr.recent_7d_count,
                    "baseline_7d_avg": cr.baseline_7d_avg,
                    "velocity_7d_pct": cr.velocity_7d_pct,
                    "cohesion_score": cr.cohesion_score,
                    "top_keywords": cr.top_keywords,
                }
                rca = investigate_cluster(cluster_dict, members)
                modes_used.add(rca["investigator_mode"])

                rca_cur = conn.execute(
                    """
                    INSERT INTO root_cause_analyses (
                        owner_user_id, cluster_id, hypothesis_title, operational_category, executive_summary,
                        confidence_score, timeline_correlation, affected_systems_json,
                        five_whys_json, ishikawa_factors_json, evidence_quotes_json,
                        regulatory_assessment_json, agent_trace_json, investigator_mode, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        cluster_id,
                        rca["hypothesis_title"],
                        rca["operational_category"],
                        rca["executive_summary"],
                        rca["confidence_score"],
                        rca["timeline_correlation"],
                        json.dumps(rca["affected_systems"]),
                        json.dumps(rca["five_whys"]),
                        json.dumps(rca["ishikawa_factors"]),
                        json.dumps(rca["evidence_quotes"]),
                        json.dumps(rca["regulatory_assessment"]),
                        json.dumps(rca["agent_trace"]),
                        rca["investigator_mode"],
                        now_iso,
                    ),
                )
                rca_id = int(rca_cur.lastrowid)
                rca_count += 1

                for act_idx, act in enumerate(rca["recommended_actions"], start=1):
                    action_count += 1
                    action_code = f"ACT-{idx:02d}{act_idx:02d}"
                    conn.execute(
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
                            action_code,
                            cluster_id,
                            rca_id,
                            act["title"],
                            act["description"],
                            act["action_type"],
                            act["owner_department"],
                            act["priority"],
                            act["target_due_date"],
                            act["estimated_reduction_pct"],
                            act["kpi_metric"],
                            "Proposed",
                            "",
                            now_iso,
                            now_iso,
                        ),
                    )

                conn.execute(
                    "UPDATE complaints SET status = 'Actioned' WHERE cluster_id = ? AND owner_user_id = ?",
                    (cluster_id, user_id),
                )

        duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
        mode_str = ", ".join(sorted(modes_used)) if modes_used else "ML Clustering Only"
        conn.execute(
            """
            INSERT INTO pipeline_runs (
                owner_user_id, run_type, complaints_processed, clusters_discovered, silhouette_score,
                root_causes_generated, actions_recommended, duration_ms, mode, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                "FULL_PIPELINE" if regenerate_root_causes else "CLUSTERING_ONLY",
                len(complaints),
                len(cluster_results),
                sil_score,
                rca_count,
                action_count,
                duration_ms,
                mode_str,
                f"K-Means+LSA across k=[{min_clusters},{max_clusters}]",
                now_iso,
            ),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (entity_type, entity_id, action, actor, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "pipeline",
                str(user_id),
                "RUN_PIPELINE",
                f"user:{user_id}",
                f"Processed {len(complaints)} complaints -> {len(cluster_results)} clusters, {rca_count} RCAs, {action_count} actions",
                now_iso,
            ),
        )

    return {
        "complaints_processed": len(complaints),
        "clusters_discovered": len(cluster_results),
        "silhouette_score": sil_score,
        "root_causes_generated": rca_count,
        "actions_recommended": action_count,
        "duration_ms": duration_ms,
        "mode": mode_str,
    }


def investigate_single_cluster(
    cluster_id: int, user_id: int, db_path: Path | None = None
) -> dict[str, Any] | None:
    """Run the 4-agent RCA pipeline on a single user-owned cluster and refresh its analysis."""
    now_iso = _now_iso()
    with get_db(db_path) as conn:
        clu_row = conn.execute(
            "SELECT * FROM complaint_clusters WHERE id = ? AND owner_user_id = ?",
            (cluster_id, user_id),
        ).fetchone()
        if not clu_row:
            return None
        cluster = _hydrate_cluster(clu_row)
        member_rows = conn.execute(
            "SELECT * FROM complaints WHERE cluster_id = ? AND owner_user_id = ? ORDER BY received_at DESC",
            (cluster_id, user_id),
        ).fetchall()
        members = [_hydrate_complaint(r) for r in member_rows]
        if not members:
            return None

        rca = investigate_cluster(cluster, members)
        conn.execute(
            "DELETE FROM root_cause_analyses WHERE cluster_id = ? AND owner_user_id = ?",
            (cluster_id, user_id),
        )
        rca_cur = conn.execute(
            """
            INSERT INTO root_cause_analyses (
                owner_user_id, cluster_id, hypothesis_title, operational_category, executive_summary,
                confidence_score, timeline_correlation, affected_systems_json,
                five_whys_json, ishikawa_factors_json, evidence_quotes_json,
                regulatory_assessment_json, agent_trace_json, investigator_mode, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                cluster_id,
                rca["hypothesis_title"],
                rca["operational_category"],
                rca["executive_summary"],
                rca["confidence_score"],
                rca["timeline_correlation"],
                json.dumps(rca["affected_systems"]),
                json.dumps(rca["five_whys"]),
                json.dumps(rca["ishikawa_factors"]),
                json.dumps(rca["evidence_quotes"]),
                json.dumps(rca["regulatory_assessment"]),
                json.dumps(rca["agent_trace"]),
                rca["investigator_mode"],
                now_iso,
            ),
        )
        rca_id = int(rca_cur.lastrowid)

        existing_actions = conn.execute(
            "SELECT COUNT(*) FROM corrective_actions WHERE cluster_id = ? AND owner_user_id = ?",
            (cluster_id, user_id),
        ).fetchone()[0]
        if existing_actions == 0:
            max_seq = conn.execute(
                "SELECT COUNT(*) FROM corrective_actions WHERE owner_user_id = ?",
                (user_id,),
            ).fetchone()[0]
            for offset, act in enumerate(rca["recommended_actions"], start=1):
                code = f"ACT-R{cluster_id:02d}{max_seq + offset:02d}"
                conn.execute(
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
                        cluster_id,
                        rca_id,
                        act["title"],
                        act["description"],
                        act["action_type"],
                        act["owner_department"],
                        act["priority"],
                        act["target_due_date"],
                        act["estimated_reduction_pct"],
                        act["kpi_metric"],
                        "Proposed",
                        "",
                        now_iso,
                        now_iso,
                    ),
                )

        conn.execute(
            "UPDATE complaints SET status = 'Actioned' WHERE cluster_id = ? AND owner_user_id = ?",
            (cluster_id, user_id),
        )
        new_row = conn.execute(
            "SELECT * FROM root_cause_analyses WHERE id = ?", (rca_id,)
        ).fetchone()
        return _hydrate_rca(new_row)


def _match_nearest_cluster(
    conn: Any, user_id: int, norm_text: str, product_line: str, channel: str
) -> int | None:
    clusters = conn.execute(
        "SELECT id, title, summary, product_line, top_keywords_json FROM complaint_clusters WHERE owner_user_id = ?",
        (user_id,),
    ).fetchall()
    if not clusters:
        return None
    docs = [
        f"{c['title']} {c['summary']} {c['product_line']} {' '.join(json.loads(c['top_keywords_json'] or '[]'))}"
        for c in clusters
    ]
    query = f"{norm_text} {product_line} {channel}"
    vec = TfidfEmbedder(max_features=800, min_df=1, ngram_max=2)
    mat = vec.fit_transform(docs + [query])
    sims = (mat[:-1] @ mat[-1]).ravel()
    best_idx = int(sims.argmax())
    if sims[best_idx] >= 0.14:
        return int(clusters[best_idx]["id"])
    return None


def ingest_complaints_batch(
    items: list[dict[str, Any]],
    user_id: int,
    auto_assign_cluster: bool = True,
    replace_existing: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Ingest one or more complaints for a specific user, score NLP signals, and optionally match clusters."""
    now_iso = _now_iso()
    inserted_ids: list[int] = []
    assigned_clusters: Counter[int] = Counter()

    with get_db(db_path) as conn:
        if replace_existing:
            conn.execute("DELETE FROM corrective_actions WHERE owner_user_id = ?", (user_id,))
            conn.execute("DELETE FROM root_cause_analyses WHERE owner_user_id = ?", (user_id,))
            conn.execute("DELETE FROM complaints WHERE owner_user_id = ?", (user_id,))
            conn.execute("DELETE FROM complaint_clusters WHERE owner_user_id = ?", (user_id,))

        base_seq = (
            conn.execute(
                "SELECT COALESCE(MAX(id), 0) FROM complaints WHERE owner_user_id = ?",
                (user_id,),
            ).fetchone()[0]
            + 2000
        )

        for idx, item in enumerate(items, start=1):
            raw_text = str(item["raw_text"]).strip()
            channel = str(item.get("channel") or "Web Portal").strip()
            product_line = str(item.get("product_line") or "Digital Banking").strip()
            region = str(item.get("region") or "National").strip()
            segment = str(item.get("customer_segment") or "Retail").strip()
            received_at = str(item.get("received_at") or now_iso).strip()
            ext_ref = str(item.get("external_ref") or f"CMP-{user_id}-{base_seq + idx:05d}").strip()

            signals = extract_banking_signals(raw_text, product_line, channel)
            matched_cluster_id = (
                _match_nearest_cluster(conn, user_id, signals["normalized_text"], product_line, channel)
                if auto_assign_cluster
                else None
            )
            status = "Clustered" if matched_cluster_id else "New"

            cur = conn.execute(
                """
                INSERT INTO complaints (
                    owner_user_id, external_ref, received_at, channel, product_line, region,
                    customer_segment, severity, regulatory_flag, raw_text,
                    normalized_text, extracted_entities_json, sentiment_score,
                    urgency_score, status, cluster_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    ext_ref,
                    received_at,
                    channel,
                    product_line,
                    region,
                    segment,
                    signals["severity"],
                    signals["regulatory_flag"],
                    raw_text,
                    signals["normalized_text"],
                    json.dumps(signals["entities"]),
                    signals["sentiment_score"],
                    signals["urgency_score"],
                    status,
                    matched_cluster_id,
                    now_iso,
                ),
            )
            inserted_ids.append(int(cur.lastrowid))
            if matched_cluster_id:
                assigned_clusters[matched_cluster_id] += 1

        for clu_id, added in assigned_clusters.items():
            conn.execute(
                """
                UPDATE complaint_clusters
                SET complaint_count = complaint_count + ?,
                    recent_7d_count = recent_7d_count + ?,
                    updated_at = ?
                WHERE id = ? AND owner_user_id = ?
                """,
                (added, added, now_iso, clu_id, user_id),
            )

        conn.execute(
            """
            INSERT INTO audit_logs (entity_type, entity_id, action, actor, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("complaint", str(user_id), "INGEST", f"user:{user_id}", f"Ingested {len(inserted_ids)} complaints", now_iso),
        )

    return {
        "inserted_count": len(inserted_ids),
        "inserted_ids": inserted_ids,
        "assigned_to_existing_clusters": sum(assigned_clusters.values()),
    }


def get_dashboard_analytics(user_id: int, db_path: Path | None = None) -> dict[str, Any]:
    """Compute live KPIs, 14-day trend, channel/product distribution, and top clusters for one user."""
    with get_db(db_path) as conn:
        total_complaints = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE owner_user_id = ?", (user_id,)
        ).fetchone()[0]
        clustered_count = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE owner_user_id = ? AND cluster_id IS NOT NULL",
            (user_id,),
        ).fetchone()[0]
        critical_high_count = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE owner_user_id = ? AND severity IN ('Critical', 'High')",
            (user_id,),
        ).fetchone()[0]
        reg_flagged_count = conn.execute(
            "SELECT COUNT(*) FROM complaints WHERE owner_user_id = ? AND regulatory_flag != 'None'",
            (user_id,),
        ).fetchone()[0]

        clusters_rows = conn.execute(
            "SELECT * FROM complaint_clusters WHERE owner_user_id = ? ORDER BY severity_score DESC",
            (user_id,),
        ).fetchall()
        clusters = [_hydrate_cluster(r) for r in clusters_rows]
        solved_complaints = conn.execute(
            """
            SELECT COUNT(*) FROM complaints
            WHERE owner_user_id = ?
              AND cluster_id IN (
                  SELECT id FROM complaint_clusters
                  WHERE owner_user_id = ? AND status = 'Solved'
              )
            """,
            (user_id, user_id),
        ).fetchone()[0]

        open_p0_p1 = conn.execute(
            """
            SELECT COUNT(*) FROM corrective_actions
            WHERE owner_user_id = ? AND priority IN ('P0-Immediate', 'P1-High')
              AND status NOT IN ('Implemented', 'Verified')
            """,
            (user_id,),
        ).fetchone()[0]
        total_actions = conn.execute(
            "SELECT COUNT(*) FROM corrective_actions WHERE owner_user_id = ?", (user_id,)
        ).fetchone()[0]
        completed_actions = conn.execute(
            "SELECT COUNT(*) FROM corrective_actions WHERE owner_user_id = ? AND status IN ('Implemented', 'Verified')",
            (user_id,),
        ).fetchone()[0]

        product_rows = conn.execute(
            "SELECT product_line, COUNT(*) as cnt FROM complaints WHERE owner_user_id = ? GROUP BY product_line ORDER BY cnt DESC",
            (user_id,),
        ).fetchall()
        channel_rows = conn.execute(
            "SELECT channel, COUNT(*) as cnt FROM complaints WHERE owner_user_id = ? GROUP BY channel ORDER BY cnt DESC",
            (user_id,),
        ).fetchall()
        reg_rows = conn.execute(
            "SELECT regulatory_flag, COUNT(*) as cnt FROM complaints WHERE owner_user_id = ? AND regulatory_flag != 'None' GROUP BY regulatory_flag ORDER BY cnt DESC",
            (user_id,),
        ).fetchall()

        all_dates = conn.execute(
            "SELECT received_at, severity FROM complaints WHERE owner_user_id = ?",
            (user_id,),
        ).fetchall()
        latest_run_row = conn.execute(
            "SELECT * FROM pipeline_runs WHERE owner_user_id = ? ORDER BY id DESC LIMIT 1",
            (user_id,),
        ).fetchone()

    if all_dates:
        parsed_dates = []
        for r in all_dates:
            try:
                dt = datetime.fromisoformat(r["received_at"].replace("Z", "+00:00"))
            except ValueError:
                dt = datetime.now(timezone.utc)
            parsed_dates.append((dt, r["severity"]))
        anchor = max(d for d, _ in parsed_dates)
    else:
        parsed_dates = []
        anchor = datetime.now(timezone.utc)

    daily_total: Counter[str] = Counter()
    daily_critical: Counter[str] = Counter()
    for dt, sev in parsed_dates:
        key = dt.strftime("%Y-%m-%d")
        daily_total[key] += 1
        if sev in ("Critical", "High"):
            daily_critical[key] += 1

    trend_14d = []
    for offset in range(13, -1, -1):
        day_str = (anchor - timedelta(days=offset)).strftime("%Y-%m-%d")
        trend_14d.append({
            "date": day_str,
            "total": daily_total.get(day_str, 0),
            "high_critical": daily_critical.get(day_str, 0),
        })

    surging_clusters = [c for c in clusters if c["velocity_7d_pct"] >= 25.0]
    solved_clusters = sum(1 for c in clusters if c["status"] == "Solved")

    return {
        "kpis": {
            "total_complaints": total_complaints,
            "clustered_complaints": clustered_count,
            "clustering_coverage_pct": round((clustered_count / max(1, total_complaints)) * 100.0, 1)
            if total_complaints > 0
            else 0.0,
            "critical_high_complaints": critical_high_count,
            "regulatory_flagged_complaints": reg_flagged_count,
            "active_clusters": len(clusters),
            "surging_clusters": len(surging_clusters),
            "solved_clusters": solved_clusters,
            "solved_complaints": solved_complaints,
            "open_p0_p1_actions": open_p0_p1,
            "total_actions": total_actions,
            "completed_actions": completed_actions,
        },
        "trend_14d": trend_14d,
        "by_product": [{"name": r["product_line"], "count": r["cnt"]} for r in product_rows],
        "by_channel": [{"name": r["channel"], "count": r["cnt"]} for r in channel_rows],
        "by_regulation": [{"name": r["regulatory_flag"], "count": r["cnt"]} for r in reg_rows],
        "top_clusters": clusters,
        "latest_pipeline_run": dict(latest_run_row) if latest_run_row else None,
    }
