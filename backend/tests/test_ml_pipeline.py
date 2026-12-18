"""Unit tests for banking NLP signal extraction, ML clustering, and Agentic RCA."""

from __future__ import annotations

from backend.app.agents.investigator import investigate_cluster
from backend.app.ml.clustering import cluster_complaints
from backend.app.ml.nlp import extract_banking_signals


def test_extract_banking_signals_detects_reg_e_and_error_codes() -> None:
    text = (
        "ATM timed out with ISO-91 and dispensed zero cash, yet ₹4,000 was debited. "
        "Support said Reg E provisional credit takes 10 business days."
    )
    sig = extract_banking_signals(text, product_line="Checking & Savings", channel="ATM")
    assert "ISO-91" in sig["entities"]["error_codes"]
    assert "₹4,000" in sig["entities"]["amounts"]
    assert "ATM Switch & Cash Dispenser" in sig["entities"]["systems"]
    assert sig["regulatory_flag"] == "Reg E"
    assert sig["severity"] in ("High", "Critical")
    assert sig["sentiment_score"] < 0
    assert 0.5 <= sig["urgency_score"] <= 1.0


def test_extract_banking_signals_detects_respa_escrow() -> None:
    text = (
        "Mortgage escrow property tax disbursement of ₹24,000 was missed before county deadline, "
        "resulting in a delinquency penalty under RESPA."
    )
    sig = extract_banking_signals(text, product_line="Mortgage", channel="Email")
    assert sig["regulatory_flag"] == "RESPA"
    assert "Mortgage Escrow & Tax Vendor" in sig["entities"]["systems"]


def test_clustering_groups_distinct_operational_issues() -> None:
    samples = []
    for i in range(10):
        txt = (
            f"Mobile check deposit failed with ERR-409 on app v4.8.2 and placed a 7-day hold on ${200+i} check."
            if i < 5
            else f"ATM cash dispenser timed out with ISO-91 and debited ${100+i} without dispensing cash."
        )
        prod = "Digital Banking" if i < 5 else "Checking & Savings"
        chan = "Mobile App" if i < 5 else "ATM"
        sig = extract_banking_signals(txt, prod, chan)
        samples.append({
            "id": i + 1,
            "external_ref": f"CMP-TEST-{i+1}",
            "received_at": "2026-12-10T10:00:00Z",
            "channel": chan,
            "product_line": prod,
            "region": "West",
            "customer_segment": "Retail",
            "severity": sig["severity"],
            "regulatory_flag": sig["regulatory_flag"],
            "raw_text": txt,
            "normalized_text": sig["normalized_text"],
            "extracted_entities": sig["entities"],
            "sentiment_score": sig["sentiment_score"],
            "urgency_score": sig["urgency_score"],
        })

    clusters, sil = cluster_complaints(samples, min_clusters=2, max_clusters=3)
    assert len(clusters) >= 2
    assert sil > 0.1
    titles = " | ".join(c.title for c in clusters)
    assert "Mobile Check Deposit" in titles
    assert "ATM Cash Dispense" in titles


def test_agentic_investigator_produces_five_whys_ishikawa_and_actions() -> None:
    txt = "Mobile check deposit failed with ERR-409 on app v4.8.2 and froze ₹12,000 payroll check."
    sig = extract_banking_signals(txt, "Digital Banking", "Mobile App")
    members = [
        {
            "id": 1,
            "external_ref": "CMP-100",
            "received_at": "2026-12-12T09:00:00Z",
            "channel": "Mobile App",
            "region": "West",
            "severity": sig["severity"],
            "regulatory_flag": sig["regulatory_flag"],
            "raw_text": txt,
            "extracted_entities": sig["entities"],
            "urgency_score": sig["urgency_score"],
        }
    ]
    cluster = {
        "id": 1,
        "cluster_code": "CLU-001",
        "title": "Mobile Check Deposit Duplicate Hold & Cutoff Issues",
        "product_line": "Digital Banking",
        "primary_channel": "Mobile App",
        "primary_region": "West",
        "complaint_count": 1,
        "recent_7d_count": 1,
        "baseline_7d_avg": 0.2,
        "velocity_7d_pct": 400.0,
        "cohesion_score": 0.88,
        "top_keywords": ["err-409", "mobile", "check deposit", "v4.8.2"],
    }
    rca = investigate_cluster(cluster, members)
    assert "Mobile RDC" in rca["hypothesis_title"]
    assert len(rca["five_whys"]) == 5
    assert len(rca["ishikawa_factors"]) == 6
    assert len(rca["agent_trace"]) == 4
    assert len(rca["recommended_actions"]) == 1
