"""ML Clustering & Operational Spike Detection Engine using TF-IDF + LSA + Spherical K-Means++."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np

from .vectorizer import (
    TfidfEmbedder,
    cosine_silhouette_score,
    kmeans_cosine,
    truncated_svd_lsa,
)

BANKING_STOP_WORDS = {
    "bank",
    "banking",
    "account",
    "accounts",
    "customer",
    "customers",
    "support",
    "called",
    "told",
    "days",
    "day",
    "times",
    "twice",
    "using",
    "got",
    "still",
    "never",
    "even",
    "yet",
    "said",
    "checking",
    "credit",
    "card",
}


@dataclass
class ClusterResult:
    cluster_index: int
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
    member_ids: list[int]


def _parse_iso(ts: str) -> datetime:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return datetime.now(timezone.utc)


def _derive_cluster_title(
    keywords: list[str],
    product_line: str,
    system_counts: Counter[str],
    sample_text: str = "",
) -> str:
    corpus = (" ".join(keywords) + " " + sample_text).lower()

    themes: list[tuple[str, int]] = [
        (
            "Mobile Check Deposit Duplicate Hold & Cutoff Issues",
            sum(3 for w in ("rdc", "err-409", "check deposit", "mobile check", "v4.8") if w in corpus),
        ),
        (
            "ATM Cash Dispense Timeouts Without Reversal",
            sum(3 for w in ("atm", "dispense", "dispensed", "no cash", "iso-91", "terminal") if w in corpus),
        ),
        (
            "ACH Direct Deposit Posting Delays & Cascading NSF Fees",
            sum(3 for w in ("direct deposit", "nsf", "overdraft", "friday ach", "overnight batch") if w in corpus),
        ),
        (
            "Credit Card Autopay Double-Debit & Billing Cutover",
            sum(3 for w in ("autopay", "auto-pay", "double-debit", "statement cycle", "err-504", "charged twice") if w in corpus),
        ),
        (
            "False-Positive Fraud Blocks & OTP SMS Delivery Failures",
            sum(3 for w in ("otp", "sms", "travel notice", "false-positive", "fraud block", "2fa") if w in corpus),
        ),
        (
            "Mortgage Escrow Tax & Insurance Disbursement Delays",
            sum(3 for w in ("escrow", "property tax", "mortgage", "county", "respa") if w in corpus),
        ),
        (
            "Unauthorized P2P / Zelle Dispute Auto-Denials",
            sum(3 for w in ("zelle", "p2p", "auto-denied", "auto-denies", "reg e", "account takeover") if w in corpus)
            + (2 if "unauthorized" in corpus and "wire" in corpus else 0),
        ),
    ]
    best_title, best_score = max(themes, key=lambda kv: kv[1])
    if best_score >= 3:
        return best_title

    top_sys = system_counts.most_common(1)[0][0] if system_counts else product_line
    phrase = ", ".join(k.title() for k in keywords[:3]) if keywords else "Recurring Operational Failures"
    return f"{product_line}: {top_sys} ({phrase})"


def cluster_complaints(
    complaints: list[dict[str, Any]],
    min_clusters: int = 4,
    max_clusters: int = 10,
) -> tuple[list[ClusterResult], float]:
    """
    Cluster banking complaints using TF-IDF + SVD (LSA) + Spherical K-Means++
    with automatic k-selection via Cosine Silhouette Score.
    """
    n = len(complaints)
    if n == 0:
        return [], 0.0

    docs = [
        f"{c['normalized_text']} {c['normalized_text']} {c['product_line'].lower()}"
        for c in complaints
    ]

    if n < 6:
        groups: dict[str, list[int]] = {}
        for idx, c in enumerate(complaints):
            groups.setdefault(c["product_line"], []).append(idx)
        labels = np.zeros(n, dtype=int)
        for cid, idxs in enumerate(groups.values()):
            for i in idxs:
                labels[i] = cid
        embedder = TfidfEmbedder(max_features=300, min_df=1, ngram_max=2)
        tfidf_matrix = embedder.fit_transform(docs)
        vectors = tfidf_matrix
        feature_names = embedder.feature_names
        best_sil = 0.5
    else:
        embedder = TfidfEmbedder(max_features=1200, min_df=2, ngram_max=2)
        tfidf_matrix = embedder.fit_transform(docs)
        feature_names = embedder.feature_names
        vectors = truncated_svd_lsa(tfidf_matrix, n_components=32)

        low_k = max(2, min(min_clusters, n - 1))
        high_k = max(low_k, min(max_clusters, n - 1))

        best_sil = -1.0
        best_labels = np.zeros(n, dtype=int)

        for cand_k in range(low_k, high_k + 1):
            cand_labels = kmeans_cosine(vectors, n_clusters=cand_k, seed=42)
            if len(set(cand_labels)) < 2:
                continue
            sil = cosine_silhouette_score(vectors, cand_labels)
            if sil > best_sil:
                best_sil = sil
                best_labels = cand_labels

        if len(set(best_labels)) >= 2:
            best_sil = cosine_silhouette_score(vectors, best_labels)
        else:
            best_sil = 0.0
        labels = best_labels

    now = max(_parse_iso(c["received_at"]) for c in complaints)
    seven_days_ago = now - timedelta(days=7)
    oldest = min(_parse_iso(c["received_at"]) for c in complaints)
    total_days = max(14.0, (now - oldest).total_seconds() / 86400.0)
    baseline_weeks = max(1.0, (total_days - 7.0) / 7.0)

    results: list[ClusterResult] = []
    for cluster_idx in sorted(set(int(x) for x in labels)):
        idxs = [i for i, lbl in enumerate(labels) if int(lbl) == cluster_idx]
        if not idxs:
            continue
        members = [complaints[i] for i in idxs]

        cluster_vecs = vectors[idxs]
        centroid = np.mean(cluster_vecs, axis=0)
        norm = np.linalg.norm(centroid)
        if norm > 0:
            centroid = centroid / norm
            sims = cluster_vecs @ centroid
            cohesion = float(np.clip(np.mean(sims), 0.0, 1.0))
        else:
            cohesion = 0.65

        top_keywords: list[str] = []
        if feature_names:
            mean_tfidf = np.mean(tfidf_matrix[idxs], axis=0)
            top_indices = mean_tfidf.argsort()[::-1]
            for feat_i in top_indices:
                term = str(feature_names[int(feat_i)])
                tokens = term.split()
                if all(t in BANKING_STOP_WORDS for t in tokens):
                    continue
                if term not in top_keywords:
                    top_keywords.append(term)
                if len(top_keywords) >= 8:
                    break

        product_counts = Counter(m["product_line"] for m in members)
        channel_counts = Counter(m["channel"] for m in members)
        region_counts = Counter(m["region"] for m in members)
        system_counts: Counter[str] = Counter()
        for m in members:
            entities = m.get("extracted_entities")
            if isinstance(entities, str):
                entities = json.loads(entities)
            for sys_name in (entities or {}).get("systems", []):
                system_counts[sys_name] += 1

        primary_product = product_counts.most_common(1)[0][0]
        primary_channel = channel_counts.most_common(1)[0][0]
        primary_region = region_counts.most_common(1)[0][0]

        recent_7d = 0
        prior_count = 0
        day_buckets: Counter[str] = Counter()
        for m in members:
            dt = _parse_iso(m["received_at"])
            day_buckets[dt.strftime("%Y-%m-%d")] += 1
            if dt >= seven_days_ago:
                recent_7d += 1
            else:
                prior_count += 1

        baseline_7d_avg = round(prior_count / baseline_weeks, 2)
        if baseline_7d_avg > 0:
            velocity_7d_pct = round(((recent_7d - baseline_7d_avg) / baseline_7d_avg) * 100.0, 1)
        else:
            velocity_7d_pct = round(recent_7d * 100.0, 1)

        avg_sentiment = round(float(np.mean([m["sentiment_score"] for m in members])), 3)
        avg_urgency = float(np.mean([m["urgency_score"] for m in members]))
        regulatory_count = sum(1 for m in members if m["regulatory_flag"] != "None")
        crit_high_ratio = sum(1 for m in members if m["severity"] in ("Critical", "High")) / len(members)
        reg_ratio = regulatory_count / len(members)

        severity_score = round(
            min(
                99.5,
                max(
                    15.0,
                    avg_urgency * 45.0
                    + crit_high_ratio * 22.0
                    + reg_ratio * 18.0
                    + min(15.0, max(0.0, velocity_7d_pct) / 15.0)
                    + min(10.0, len(members) / 4.0),
                ),
            ),
            1,
        )

        timeline: list[dict[str, Any]] = []
        for offset in range(13, -1, -1):
            day_str = (now - timedelta(days=offset)).strftime("%Y-%m-%d")
            timeline.append({"date": day_str, "count": day_buckets.get(day_str, 0)})

        sample_text = " ".join(m["raw_text"] for m in members[:8])
        title = _derive_cluster_title(top_keywords, primary_product, system_counts, sample_text)
        summary = (
            f"{len(members)} complaints clustered around {primary_product} ({primary_channel} primary channel, "
            f"{primary_region} primary region). Key signals: {', '.join(top_keywords[:5])}. "
            f"{regulatory_count} complaints carry regulatory indicators."
        )

        results.append(
            ClusterResult(
                cluster_index=cluster_idx,
                title=title,
                summary=summary,
                product_line=primary_product,
                primary_channel=primary_channel,
                primary_region=primary_region,
                complaint_count=len(members),
                recent_7d_count=recent_7d,
                baseline_7d_avg=baseline_7d_avg,
                velocity_7d_pct=velocity_7d_pct,
                cohesion_score=round(cohesion, 3),
                severity_score=severity_score,
                avg_sentiment=avg_sentiment,
                regulatory_count=regulatory_count,
                top_keywords=top_keywords,
                channel_breakdown=dict(channel_counts),
                timeline=timeline,
                member_ids=[m["id"] for m in members],
            )
        )

    results.sort(key=lambda r: (r.severity_score, r.complaint_count), reverse=True)
    return results, round(best_sil, 3)
