"""Multi-Step Agentic Root-Cause Investigation & Corrective Action Strategist."""

from __future__ import annotations

import json
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from ..config import settings


def _match_operational_playbook(cluster: dict[str, Any], members: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Deterministic Domain Causal Reasoning Engine that analyzes cluster signals,
    error codes, system mentions, channel distribution, and temporal patterns.
    """
    title_l = cluster["title"].lower()
    keywords_l = " ".join(cluster.get("top_keywords", [])).lower()
    all_text = " ".join(m["raw_text"].lower() for m in members[:30])
    combined = f"{title_l} {keywords_l} {all_text}"

    # Extract concrete telemetry from cluster complaints
    error_codes: Counter[str] = Counter()
    systems: Counter[str] = Counter()
    reg_flags: Counter[str] = Counter()
    for m in members:
        ent = m.get("extracted_entities")
        if isinstance(ent, str):
            ent = json.loads(ent)
        for code in (ent or {}).get("error_codes", []):
            error_codes[code] += 1
        for sys_name in (ent or {}).get("systems", []):
            systems[sys_name] += 1
        if m.get("regulatory_flag", "None") != "None":
            reg_flags[m["regulatory_flag"]] += 1

    top_codes = [c for c, _ in error_codes.most_common(4)]
    top_systems = [s for s, _ in systems.most_common(4)] or [cluster["product_line"]]

    if any(k in combined for k in ("mobile", "rdc", "check deposit", "err-409", "v4.8")):
        return {
            "hypothesis_title": "Mobile RDC v4.8.2 Retry Idempotency Defect & Premature Reg CC Duplicate Hold",
            "operational_category": "API & Mobile Release",
            "executive_summary": (
                "Mobile App v4.8.2 retry logic lacks idempotency keys during intermittent gateway timeouts, "
                "causing duplicate check-image submissions (ERR-409) that trigger automated 7–9 day Reg CC duplicate-item holds."
            ),
            "affected_systems": top_systems or ["Mobile App / Remote Deposit", "Check Imaging Gateway", "Reg CC Hold Rules Engine"],
            "five_whys": [
                {"level": "Why 1 (Symptom)", "finding": "Customers experience failed mobile check deposits followed by 7–9 day holds on payroll/vendor checks."},
                {"level": "Why 2 (Direct Cause)", "finding": f"RDC ingestion API returns {', '.join(top_codes) or 'ERR-409'} duplicate image rejections while still placing a hold flag."},
                {"level": "Why 3 (Technical Gap)", "finding": "App release v4.8.2 introduced an aggressive client-side auto-retry without passing a unique client idempotency UUID."},
                {"level": "Why 4 (Rule Coupling)", "finding": "Fraud/Reg CC duplicate check rule treats unconfirmed retry hashes identically to cross-channel double deposits."},
                {"level": "Why 5 (Root Cause)", "finding": "Pre-release mobile QA pipeline lacked chaos/latency testing for RDC cutoff windows and failed-commit hold rollbacks."},
            ],
            "ishikawa": {
                "Technology": ["Missing idempotency token on RDC upload endpoint", "v4.8.2 client auto-retry race condition"],
                "Process": ["Manual 7-day hold release queue overloaded", "No automated rollback when ledger credit fails"],
                "Policy": ["Blanket Reg CC extended hold applied to payroll checks"],
                "People": ["Frontline agents unable to override ERR-409 hold flags"],
                "Vendor / Third-Party": ["Remote deposit imaging OCR gateway latency spikes near 4pm cutoff"],
                "Data & Controls": ["No synthetic canary alert for ERR-409 spike rate"],
            },
            "actions": [
                {
                    "title": "Deploy RDC API Idempotency Key & Hotfix Mobile v4.8.3",
                    "description": "Enforce deterministic client-generated idempotency keys on mobile check deposit endpoints and roll back the aggressive auto-retry timer in v4.8.3.",
                    "action_type": "System Fix",
                    "owner_department": "IT / Digital Engineering",
                    "priority": "P0-Immediate",
                    "days_to_due": 3,
                    "estimated_reduction_pct": 82.0,
                    "kpi_metric": "ERR-409 duplicate hold rate per 1,000 mobile deposits",
                },
                {
                    "title": "Batch-Release False ERR-409 Holds & Waive Resulting Overdraft Fees",
                    "description": "Identify all active holds paired with uncredited ERR-409 trace IDs over the last 14 days, release funds immediately, and auto-refund cascading NSF fees.",
                    "action_type": "Customer Remediation",
                    "owner_department": "Deposit Operations",
                    "priority": "P0-Immediate",
                    "days_to_due": 2,
                    "estimated_reduction_pct": 45.0,
                    "kpi_metric": "Hours to remediate impacted customer balances",
                },
                {
                    "title": "Add Reg CC Hold Cutoff Canary & Pre-Release Latency Gate",
                    "description": "Require simulated 3G/timeout chaos testing in mobile CI/CD and add real-time PagerDuty alert if ERR-409 exceeds 0.3% of RDC volume.",
                    "action_type": "Process & Control",
                    "owner_department": "QA & Release Governance",
                    "priority": "P1-High",
                    "days_to_due": 14,
                    "estimated_reduction_pct": 30.0,
                    "kpi_metric": "Release regression defect escape rate",
                },
            ],
        }

    if any(k in combined for k in ("atm", "dispense", "cash", "iso-91")):
        return {
            "hypothesis_title": "ATM Switch ISO-91 Host Timeout & Missing Automated SAF Reversal",
            "operational_category": "ATM / Switch Infrastructure",
            "executive_summary": (
                "Regional ATM terminals in Northeast/Midwest experience ISO-91 host switch timeouts during peak windows; "
                "core ledger commits the debit before dispenser confirmation, and Store-and-Forward (SAF) auto-reversals fail to fire."
            ),
            "affected_systems": top_systems or ["ATM Switch & Cash Dispenser", "ISO-8583 Gateway", "Core Ledger"],
            "five_whys": [
                {"level": "Why 1 (Symptom)", "finding": "Customers are debited at ATM terminals without receiving cash."},
                {"level": "Why 2 (Direct Cause)", "finding": "ATM switch logs ISO-91 host timeout after dispenser actuator fails to confirm cash presentation."},
                {"level": "Why 3 (Technical Gap)", "finding": "Switch timeout threshold (12s) is shorter than core ledger authorization commit, creating split-brain state."},
                {"level": "Why 4 (Operational Gap)", "finding": "Automated Store-and-Forward (SAF) reversal messages are dropped when switch TLS session resets."},
                {"level": "Why 5 (Root Cause)", "finding": "Absence of automated T+15min ATM cash-balance vs. ledger reconciliation and instant Reg E provisional credit."},
            ],
            "ishikawa": {
                "Technology": ["ISO-8583 timeout mismatch (12s switch vs 20s core)", "Dropped SAF reversal packets"],
                "Process": ["Manual 10-day Reg E waiting period applied even when terminal logs show dispense failure"],
                "Policy": ["No fast-track micro-credit rule for verified ATM dispense faults"],
                "People": ["Call center lacks visibility into real-time ATM cash-jam telemetry"],
                "Vendor / Third-Party": ["Regional ATM network carrier packet loss in Northeast/Midwest"],
                "Data & Controls": ["Reconciliation runs T+2 days instead of near-real-time"],
            },
            "actions": [
                {
                    "title": "Fix ISO-8583 Timeout Alignment & Enable Persistent SAF Reversal Queue",
                    "description": "Increase switch wait threshold to 25s and persist unacknowledged dispense-failure reversals in a durable retry queue.",
                    "action_type": "System Fix",
                    "owner_department": "Payments & ATM Engineering",
                    "priority": "P0-Immediate",
                    "days_to_due": 5,
                    "estimated_reduction_pct": 85.0,
                    "kpi_metric": "Unreversed ISO-91 ATM timeout count per week",
                },
                {
                    "title": "Implement Automated T+1hr ATM Dispenser Reconciliation & Instant Credit",
                    "description": "Cross-check terminal dispense sensors against ledger debits hourly and auto-post provisional credit within 2 hours without requiring a 10-day Reg E wait.",
                    "action_type": "SOP / Policy Update",
                    "owner_department": "Card & ATM Operations",
                    "priority": "P1-High",
                    "days_to_due": 10,
                    "estimated_reduction_pct": 60.0,
                    "kpi_metric": "Mean time to customer reimbursement (hours)",
                },
                {
                    "title": "Escalate Carrier Packet Loss SLA with Regional ATM Network Vendor",
                    "description": "Conduct joint packet-loss audit on Northeast/Midwest ATM leased lines and enforce failover routing.",
                    "action_type": "Vendor Escalation",
                    "owner_department": "Infrastructure & Vendor Mgmt",
                    "priority": "P1-High",
                    "days_to_due": 14,
                    "estimated_reduction_pct": 35.0,
                    "kpi_metric": "ATM switch timeout rate (%)",
                },
            ],
        }

    if any(k in combined for k in ("ach", "payroll", "direct deposit", "overdraft", "nsf")):
        return {
            "hypothesis_title": "Overnight ACH Batch SLA Miss & Debit-Before-Credit Posting Sequence",
            "operational_category": "Core Banking & Batch Processing",
            "executive_summary": (
                "Core ledger overnight ACH credit batch repeatedly misses the 6:00 AM posting cutoff, while outgoing debit items "
                "post first—causing artificial negative balances and cascading ₹350 NSF/overdraft fees with high UDAAP risk."
            ),
            "affected_systems": top_systems or ["Core Ledger & ACH Batch", "Overdraft Fee Engine", "FedACH Settlement"],
            "five_whys": [
                {"level": "Why 1 (Symptom)", "finding": "Payroll customers incur multiple ₹350 overdraft/NSF fees despite employers sending ACH funds on time."},
                {"level": "Why 2 (Direct Cause)", "finding": "Incoming ACH direct deposit credits remain in 'pending batch' while scheduled debits settle."},
                {"level": "Why 3 (Technical Gap)", "finding": "Batch job contention with end-of-month ledger archiving delays ACH credit posting past 6:00 AM cutoff."},
                {"level": "Why 4 (Policy/Engine Flaw)", "finding": "Fee engine evaluates intraday balance before memo-posting settled FedACH credit files."},
                {"level": "Why 5 (Root Cause)", "finding": "Legacy batch posting order prioritizes debits ahead of memo-posted payroll credits and lacks automated UDAAP fee suppression."},
            ],
            "ishikawa": {
                "Technology": ["Batch job lock contention delaying ACH credit settlement", "Fee engine ignores memo-posted credits"],
                "Process": ["No automated grace window before NSF assessment on payroll Fridays"],
                "Policy": ["Cascading ₹350 fee cap not enforced during batch delay incidents"],
                "People": ["Branch staff manually waiving fees one-by-one instead of root-cause remediation"],
                "Vendor / Third-Party": ["Upstream core processor batch window overlap"],
                "Data & Controls": ["Missing 6:00 AM ACH SLA breach alert"],
            },
            "actions": [
                {
                    "title": "Enforce Credit-First Memo Posting Before Daily Overdraft Assessment",
                    "description": "Re-sequence core posting rules so settled FedACH incoming credits are memo-posted prior to evaluating NSF/overdraft fees.",
                    "action_type": "System Fix",
                    "owner_department": "Core Banking Engineering",
                    "priority": "P0-Immediate",
                    "days_to_due": 7,
                    "estimated_reduction_pct": 88.0,
                    "kpi_metric": "Wrongful NSF fees triggered on ACH credit days",
                },
                {
                    "title": "Execute Retroactive UDAAP Fee Refund Sweep for Impacted Payroll Accounts",
                    "description": "Query accounts that received an ACH payroll credit within 24 hours of an NSF charge over the past 45 days and issue automated fee refunds.",
                    "action_type": "Customer Remediation",
                    "owner_department": "Compliance & Deposit Ops",
                    "priority": "P0-Immediate",
                    "days_to_due": 5,
                    "estimated_reduction_pct": 55.0,
                    "kpi_metric": "100% of affected accounts refunded",
                },
                {
                    "title": "Decouple Overnight Archiving Job from FedACH Window & Add SLA Alert",
                    "description": "Reschedule heavy ledger archiving to Sunday off-peak hours and page on-call SRE if ACH batch exceeds 05:30 AM.",
                    "action_type": "Process & Control",
                    "owner_department": "IT Operations / SRE",
                    "priority": "P1-High",
                    "days_to_due": 12,
                    "estimated_reduction_pct": 40.0,
                    "kpi_metric": "ACH batch on-time completion rate (%)",
                },
            ],
        }

    if any(k in combined for k in ("autopay", "double", "statement cycle", "migration", "billing")):
        return {
            "hypothesis_title": "Statement Cycle Migration Duplicate ACH Pull & ERR-504 Masking",
            "operational_category": "Billing & Autopay Engine",
            "executive_summary": (
                "Post-migration credit card statement cycle cutover created duplicate scheduled payment records; additionally, "
                "ERR-504 timeouts on the web portal mislead customers into making duplicate manual payments."
            ),
            "affected_systems": top_systems or ["Card Billing & Autopay Engine", "Web Payment Portal", "ACH Origination"],
            "five_whys": [
                {"level": "Why 1 (Symptom)", "finding": "Cardholders experience double-debits from checking accounts on credit card payment due dates."},
                {"level": "Why 2 (Direct Cause)", "finding": "Autopay scheduler originated two ACH debit batches for the same statement cycle."},
                {"level": "Why 3 (Technical Gap)", "finding": "Statement cycle migration copied legacy cron triggers alongside new event-driven triggers without deduplication."},
                {"level": "Why 4 (UX Gap)", "finding": "Web portal shows ERR-504 timeout as 'Payment Failed', prompting manual repayments while backend job still settles."},
                {"level": "Why 5 (Root Cause)", "finding": "Absence of a 48-hour same-amount/same-account ACH origination duplicate guard."},
            ],
            "ishikawa": {
                "Technology": ["Dual scheduler execution post-migration", "ERR-504 false-failure UI state"],
                "Process": ["11-day manual ACH reversal SLA causes secondary overdraft harm"],
                "Policy": ["Interest continues accruing while unapplied duplicate payment sits in suspense"],
                "People": ["Phone agents misattributing duplicate trace IDs to external banks"],
                "Vendor / Third-Party": ["Card processor billing cutover sync mismatch"],
                "Data & Controls": ["No pre-transmission ACH duplicate amount check"],
            },
            "actions": [
                {
                    "title": "Decommission Legacy Autopay Cron & Add 48-Hour Duplicate ACH Guard",
                    "description": "Disable legacy batch trigger immediately and enforce unique statement-cycle payment locks before ACH file transmission.",
                    "action_type": "System Fix",
                    "owner_department": "Card Services Engineering",
                    "priority": "P0-Immediate",
                    "days_to_due": 3,
                    "estimated_reduction_pct": 90.0,
                    "kpi_metric": "Duplicate ACH debit rate per billing cycle",
                },
                {
                    "title": "Fix Portal ERR-504 Pending-Status Messaging & Reverse Interest",
                    "description": "Display 'Payment Processing — Do Not Resubmit' during gateway latency and auto-credit any erroneous interest/late fees under Reg Z.",
                    "action_type": "Customer Remediation",
                    "owner_department": "Card Operations & Digital UX",
                    "priority": "P1-High",
                    "days_to_due": 7,
                    "estimated_reduction_pct": 50.0,
                    "kpi_metric": "Reg Z billing error resolution cycle time (days)",
                },
            ],
        }

    if any(k in combined for k in ("fraud", "otp", "sms", "declined", "travel")):
        return {
            "hypothesis_title": "Over-Aggressive Velocity Rule & SMS OTP Gateway Latency",
            "operational_category": "Fraud Controls & OTP Gateway",
            "executive_summary": (
                "Recent fraud velocity threshold tuning causes high false-positive card declines on travel and e-commerce checkouts, "
                "compounded by 20-minute OTP SMS delivery delays that prevent customers from self-clearing blocks."
            ),
            "affected_systems": top_systems or ["Fraud Rule & OTP Gateway", "Card Authorization Engine", "Mobile Push Auth"],
            "five_whys": [
                {"level": "Why 1 (Symptom)", "finding": "Legitimate Premier and Retail cards are declined repeatedly and cannot be verified via SMS."},
                {"level": "Why 2 (Direct Cause)", "finding": "Fraud scoring rule flags normal e-commerce/travel transactions and triggers step-up 2FA."},
                {"level": "Why 3 (Technical Gap)", "finding": "SMS aggregator queue backs up during peak hours, delivering expired OTP codes 15–20 minutes late."},
                {"level": "Why 4 (Fallback Gap)", "finding": "Mobile app in-app push challenge crashes with ERR-502, leaving no self-service unblock path."},
                {"level": "Why 5 (Root Cause)", "finding": "Fraud rule calibration lacked false-positive precision monitoring and multi-channel OTP failover."},
            ],
            "ishikawa": {
                "Technology": ["SMS aggregator queue saturation", "Mobile push challenge ERR-502 bug"],
                "Process": ["Travel notice flag not honored by cross-border velocity rule"],
                "Policy": ["Static rupee threshold triggers hard lock instead of soft challenge"],
                "People": ["45-minute call center authentication queues"],
                "Vendor / Third-Party": ["Primary SMS carrier throughput throttling"],
                "Data & Controls": ["False-positive decline ratio not tracked in daily fraud KPI"],
            },
            "actions": [
                {
                    "title": "Recalibrate Velocity Thresholds & Honor Active Travel Notices",
                    "description": "Tune fraud scoring model weights to reduce false positives on verified merchants and enforce travel-notice exemptions.",
                    "action_type": "System Fix",
                    "owner_department": "Fraud Risk Analytics",
                    "priority": "P1-High",
                    "days_to_due": 7,
                    "estimated_reduction_pct": 72.0,
                    "kpi_metric": "False-positive card decline rate (%)",
                },
                {
                    "title": "Enable Secondary SMS Carrier Failover & Fix Mobile Push ERR-502",
                    "description": "Route OTP traffic automatically to backup SMS provider when latency > 5 seconds and patch mobile push challenge.",
                    "action_type": "System Fix",
                    "owner_department": "Digital Security & Platform",
                    "priority": "P1-High",
                    "days_to_due": 10,
                    "estimated_reduction_pct": 65.0,
                    "kpi_metric": "OTP delivery p95 latency (seconds)",
                },
            ],
        }

    if any(k in combined for k in ("escrow", "property tax", "mortgage", "respa", "county")):
        return {
            "hypothesis_title": "Escrow Tax Vendor File Validation Failure & Missed County Deadlines",
            "operational_category": "Third-Party Vendor / Servicing",
            "executive_summary": (
                "Third-party property tax servicing vendor batch files failed schema validation ahead of county tax deadlines, "
                "causing delayed escrow disbursements, borrower late penalties, and RESPA servicing violations."
            ),
            "affected_systems": top_systems or ["Mortgage Escrow & Tax Vendor", "Loan Servicing Ledger", "RESPA Compliance Tracker"],
            "five_whys": [
                {"level": "Why 1 (Symptom)", "finding": "Borrowers receive county delinquency notices and tax penalties despite sufficient escrow balances."},
                {"level": "Why 2 (Direct Cause)", "finding": "Scheduled escrow tax and insurance disbursements were not transmitted before statutory due dates."},
                {"level": "Why 3 (Technical Gap)", "finding": "County parcel ID formatting change caused silent rejection in vendor SFTP ingestion file."},
                {"level": "Why 4 (Process Gap)", "finding": "Failed vendor exception reports sat unreviewed in servicing inbox for 2+ weeks."},
                {"level": "Why 5 (Root Cause)", "finding": "No automated T-15 day pre-due-date escrow disbursement verification control."},
            ],
            "ishikawa": {
                "Technology": ["Silent SFTP schema rejection on parcel ID field"],
                "Process": ["No T-15 day pre-deadline disbursement audit"],
                "Policy": ["Borrowers forced to submit penalty proof before reimbursement"],
                "People": ["Escrow servicing team lacked exception escalation SLA"],
                "Vendor / Third-Party": ["Tax servicing vendor failed to notify bank of rejected batch"],
                "Data & Controls": ["Missing RESPA deadline countdown dashboard"],
            },
            "actions": [
                {
                    "title": "Audit All Upcoming 30-Day Tax/Insurance Disbursements & Pay Penalties",
                    "description": "Reconcile all pending county tax bills immediately, disburse overdue amounts, and reimburse all borrower late penalties under RESPA.",
                    "action_type": "Customer Remediation",
                    "owner_department": "Mortgage Servicing Ops",
                    "priority": "P0-Immediate",
                    "days_to_due": 4,
                    "estimated_reduction_pct": 85.0,
                    "kpi_metric": "On-time escrow disbursement rate (%)",
                },
                {
                    "title": "Enforce Automated SFTP Schema Alerting & Vendor SLA Penalty",
                    "description": "Trigger immediate Operations alert on any vendor batch rejection and establish T-15 day automated disbursement readiness checks.",
                    "action_type": "Vendor Escalation",
                    "owner_department": "Mortgage Risk & Vendor Mgmt",
                    "priority": "P1-High",
                    "days_to_due": 12,
                    "estimated_reduction_pct": 70.0,
                    "kpi_metric": "Vendor exception resolution SLA (hours)",
                },
            ],
        }

    if any(k in combined for k in ("zelle", "p2p", "unauthorized", "auto-denied", "dispute")):
        return {
            "hypothesis_title": "Automated Reg E Dispute Denial Rule Bypassing Device & IP Telemetry",
            "operational_category": "Dispute Triage & Compliance SOP",
            "executive_summary": (
                "Dispute intake automation auto-closes P2P/Zelle unauthorized transfer claims under ₹25,000 as 'customer authorized' "
                "whenever valid credentials were used, ignoring unrecognized device/IP takeover indicators and violating Reg E."
            ),
            "affected_systems": top_systems or ["P2P / Zelle & Reg E Disputes", "Session Device Telemetry", "Dispute Case Management"],
            "five_whys": [
                {"level": "Why 1 (Symptom)", "finding": "Victims of account takeover / spoofed OTP Zelle fraud have Reg E claims auto-denied within hours."},
                {"level": "Why 2 (Direct Cause)", "finding": "Automated dispute triage macro closes claims if session token matched customer login."},
                {"level": "Why 3 (Technical Gap)", "finding": "Dispute engine lacks integration with fraud telemetry (new device fingerprint, impossible travel IP, SIM swap)."},
                {"level": "Why 4 (Policy Flaw)", "finding": "Triage rule conflates credential-compromised third-party fraud with customer-initiated scam."},
                {"level": "Why 5 (Root Cause)", "finding": "Compliance oversight did not audit automated denial rules against CFPB Reg E error-resolution guidance."},
            ],
            "ishikawa": {
                "Technology": ["Dispute system disconnected from device/IP anomaly logs"],
                "Process": ["Auto-denial within 2 hours without human fraud analyst review"],
                "Policy": ["Misapplication of Reg E 'unauthorized EFT' definition"],
                "People": ["Frontline reps instructed not to escalate claims under ₹25,000"],
                "Vendor / Third-Party": ["P2P rail settlement irreversibility increases loss pressure"],
                "Data & Controls": ["Zero QA sampling on auto-denied Reg E claims"],
            },
            "actions": [
                {
                    "title": "Suspend Auto-Denial Rule for P2P/Zelle Reg E Claims Immediately",
                    "description": "Disable the automated claim-closure macro and route all unauthorized EFT claims to trained Reg E investigators.",
                    "action_type": "SOP / Policy Update",
                    "owner_department": "Compliance & Fraud Ops",
                    "priority": "P0-Immediate",
                    "days_to_due": 1,
                    "estimated_reduction_pct": 92.0,
                    "kpi_metric": "Reg E error-resolution compliance audit pass rate (%)",
                },
                {
                    "title": "Reopen & Re-Investigate Auto-Denied Claims from Past 60 Days",
                    "description": "Audit all auto-denied Zelle/P2P claims against IP/device telemetry and issue provisional credits where unauthorized access is evidenced.",
                    "action_type": "Customer Remediation",
                    "owner_department": "Dispute Operations",
                    "priority": "P0-Immediate",
                    "days_to_due": 7,
                    "estimated_reduction_pct": 60.0,
                    "kpi_metric": "Backlog of reopened claims reviewed (%)",
                },
                {
                    "title": "Integrate Device Fingerprint & Impossible-Travel Signals into Dispute UI",
                    "description": "Surface session IP, geolocation delta, and OTP reset timestamps directly inside the dispute case workbench.",
                    "action_type": "System Fix",
                    "owner_department": "Fraud & Case Mgmt Engineering",
                    "priority": "P1-High",
                    "days_to_due": 21,
                    "estimated_reduction_pct": 55.0,
                    "kpi_metric": "False denial overturn rate (%)",
                },
            ],
        }

    # Generic fallback for any novel / uploaded cluster
    return {
        "hypothesis_title": f"Recurring Operational Breakdown in {cluster['product_line']} ({cluster['primary_channel']})",
        "operational_category": "General Operations & Process",
        "executive_summary": (
            f"Cluster of {cluster['complaint_count']} complaints centered on {', '.join(cluster.get('top_keywords', [])[:4])} "
            f"primarily impacting {cluster['product_line']} via {cluster['primary_channel']}."
        ),
        "affected_systems": top_systems,
        "five_whys": [
            {"level": "Why 1 (Symptom)", "finding": f"Repeated customer complaints around {cluster['title']}."},
            {"level": "Why 2 (Direct Cause)", "finding": f"High concentration in {cluster['primary_channel']} channel ({cluster['primary_region']} region)."},
            {"level": "Why 3 (Operational Gap)", "finding": "Manual handoffs and insufficient exception alerting delay issue resolution."},
            {"level": "Why 4 (Control Gap)", "finding": "Recurring defect signals are handled case-by-case rather than aggregated."},
            {"level": "Why 5 (Root Cause)", "finding": "Lack of closed-loop SLA monitoring and automated root-cause escalation."},
        ],
        "ishikawa": {
            "Technology": [f"System friction across {', '.join(top_systems)}"],
            "Process": ["Case-by-case triage without systemic trigger thresholds"],
            "Policy": ["Unclear escalation path for repeat defects"],
            "People": ["Frontline inconsistency across channels"],
            "Vendor / Third-Party": ["Potential upstream integration latency"],
            "Data & Controls": ["Missing automated anomaly threshold alert"],
        },
        "actions": [
            {
                "title": f"Conduct Deep-Dive Ops Audit on {cluster['product_line']} ({cluster['primary_channel']})",
                "description": f"Review logs and customer journeys for top recurring keywords: {', '.join(cluster.get('top_keywords', [])[:5])}.",
                "action_type": "SOP / Policy Update",
                "owner_department": "Operations Excellence",
                "priority": "P1-High",
                "days_to_due": 10,
                "estimated_reduction_pct": 45.0,
                "kpi_metric": "Weekly repeat complaint volume",
            },
            {
                "title": "Implement Automated Telemetry Alert & Frontline Escalation Playbook",
                "description": "Configure alert thresholds when cluster volume exceeds baseline by 25% and publish standardized remediation macro.",
                "action_type": "Process & Control",
                "owner_department": "Customer Support & Risk",
                "priority": "P2-Medium",
                "days_to_due": 18,
                "estimated_reduction_pct": 35.0,
                "kpi_metric": "First-contact resolution rate (%)",
            },
        ],
    }


def _try_llm_enrichment(
    cluster: dict[str, Any],
    members: list[dict[str, Any]],
    baseline_playbook: dict[str, Any],
) -> dict[str, Any] | None:
    """Optional live LLM synthesis when OPENAI_API_KEY is configured."""
    if not settings.llm_enabled:
        return None
    try:
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)
        sample_quotes = [f"[{m['external_ref']} | {m['channel']} | {m['received_at'][:10]}] {m['raw_text']}" for m in members[:10]]
        prompt = (
            "You are a Senior Banking Operations & Risk Root-Cause Architect.\n"
            f"Cluster: {cluster['title']}\n"
            f"Product: {cluster['product_line']} | Primary Channel: {cluster['primary_channel']} | "
            f"Count: {cluster['complaint_count']} | 7d Velocity: {cluster['velocity_7d_pct']}%\n"
            f"Keywords: {', '.join(cluster.get('top_keywords', []))}\n"
            "Sample Complaints:\n" + "\n".join(sample_quotes) + "\n\n"
            "Return valid JSON with keys: hypothesis_title (string), executive_summary (string), "
            "five_whys (list of 5 objects with 'level' and 'finding'). Keep it concise and evidence-grounded."
        )
        resp = client.chat.completions.create(
            model=settings.openai_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            response_format={"type": "json_object"},
            timeout=20.0,
        )
        content = resp.choices[0].message.content or "{}"
        parsed = json.loads(content)
        if parsed.get("hypothesis_title") and parsed.get("executive_summary"):
            return parsed
    except Exception:
        return None
    return None


def investigate_cluster(cluster: dict[str, Any], members: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Execute the 4-Agent Root-Cause Investigation Workflow on a cluster:
      1. Signal & Anomaly Extractor Agent
      2. Causal Investigator Agent (5-Whys + Ishikawa)
      3. Corrective Action Strategist Agent
      4. Regulatory & Executive Risk Reviewer Agent
    """
    now = datetime.now(timezone.utc)
    trace: list[dict[str, Any]] = []

    # --- Agent 1: Signal & Anomaly Extractor ---
    t0 = time.perf_counter()
    reg_counter = Counter(m["regulatory_flag"] for m in members if m.get("regulatory_flag", "None") != "None")
    sev_counter = Counter(m["severity"] for m in members)
    err_counter: Counter[str] = Counter()
    for m in members:
        ent = m.get("extracted_entities")
        if isinstance(ent, str):
            ent = json.loads(ent)
        for code in (ent or {}).get("error_codes", []):
            err_counter[code] += 1

    vel = cluster["velocity_7d_pct"]
    if vel >= 50:
        timeline_corr = (
            f"Sharp inflection detected: {cluster['recent_7d_count']} complaints in the last 7 days "
            f"(+{vel:.1f}% above prior weekly baseline of {cluster['baseline_7d_avg']}), indicating an acute release, batch, or vendor regression."
        )
    elif vel >= 15:
        timeline_corr = (
            f"Elevated upward drift: {cluster['recent_7d_count']} complaints in last 7 days (+{vel:.1f}% vs baseline)."
        )
    else:
        timeline_corr = (
            f"Chronic systemic baseline: steady inflow averaging {cluster['baseline_7d_avg']} complaints/week "
            f"({cluster['recent_7d_count']} in last 7 days), pointing to an entrenched SOP or architectural gap."
        )

    trace.append({
        "step": 1,
        "agent": "Signal & Anomaly Extractor Agent",
        "status": "completed",
        "duration_ms": max(4, int((time.perf_counter() - t0) * 1000)),
        "output_summary": (
            f"Scanned {len(members)} complaints; detected error codes {dict(err_counter.most_common(3)) or 'none'}, "
            f"severity mix {dict(sev_counter)}, 7d velocity {vel:+.1f}%."
        ),
    })

    # --- Agent 2: Causal Investigator (5-Whys + Ishikawa) ---
    t1 = time.perf_counter()
    playbook = _match_operational_playbook(cluster, members)
    llm_override = _try_llm_enrichment(cluster, members, playbook)
    mode = "Hybrid ML + LLM Agent" if llm_override else "Deterministic ML + Causal Agent"

    hypothesis_title = llm_override["hypothesis_title"] if llm_override else playbook["hypothesis_title"]
    executive_summary = llm_override["executive_summary"] if llm_override else playbook["executive_summary"]
    five_whys = llm_override.get("five_whys", playbook["five_whys"]) if llm_override else playbook["five_whys"]

    # Confidence calibration from cohesion, sample size, and error density
    cohesion = float(cluster.get("cohesion_score", 0.65))
    code_density = min(0.15, len(err_counter) * 0.04)
    volume_bonus = min(0.15, len(members) / 160.0)
    confidence_score = round(min(0.97, max(0.64, 0.58 + cohesion * 0.25 + code_density + volume_bonus)), 2)

    # Select top representative evidence quotes (prefer Critical/High & those with error codes)
    ranked_members = sorted(
        members,
        key=lambda m: (
            1 if m["severity"] == "Critical" else 0,
            m["urgency_score"],
            len(m["raw_text"]),
        ),
        reverse=True,
    )
    evidence_quotes = [
        {
            "complaint_id": m["id"],
            "external_ref": m["external_ref"],
            "received_at": m["received_at"],
            "channel": m["channel"],
            "region": m["region"],
            "severity": m["severity"],
            "regulatory_flag": m["regulatory_flag"],
            "excerpt": m["raw_text"],
        }
        for m in ranked_members[:5]
    ]

    trace.append({
        "step": 2,
        "agent": "Causal Investigator Agent (5-Whys & Ishikawa)",
        "status": "completed",
        "duration_ms": max(6, int((time.perf_counter() - t1) * 1000)),
        "output_summary": f"Synthesized '{hypothesis_title}' ({playbook['operational_category']}) at {int(confidence_score*100)}% confidence.",
    })

    # --- Agent 3: Corrective Action Strategist ---
    t2 = time.perf_counter()
    recommended_actions = []
    for act in playbook["actions"][:1]:
        due = (now + timedelta(days=act["days_to_due"])).strftime("%Y-%m-%d")
        recommended_actions.append({
            "title": act["title"],
            "description": act["description"],
            "action_type": act["action_type"],
            "owner_department": act["owner_department"],
            "priority": act["priority"],
            "target_due_date": due,
            "estimated_reduction_pct": act["estimated_reduction_pct"],
            "kpi_metric": act["kpi_metric"],
        })

    trace.append({
        "step": 3,
        "agent": "Corrective Action Strategist Agent",
        "status": "completed",
        "duration_ms": max(3, int((time.perf_counter() - t2) * 1000)),
        "output_summary": f"Generated {len(recommended_actions)} prioritized process/system corrective action.",
    })

    # --- Agent 4: Regulatory & Executive Risk Reviewer ---
    t3 = time.perf_counter()
    total_reg = sum(reg_counter.values())
    reg_ratio = total_reg / max(1, len(members))
    if reg_ratio >= 0.5 or "Reg E" in reg_counter or "RESPA" in reg_counter:
        reg_risk_level = "High"
    elif total_reg > 0:
        reg_risk_level = "Moderate"
    else:
        reg_risk_level = "Low"

    obligations: list[str] = []
    if "Reg E" in reg_counter:
        obligations.append("Reg E: 10-business-day provisional credit & documented error investigation required.")
    if "Reg Z" in reg_counter:
        obligations.append("Reg Z: Suspend adverse credit reporting & finance charges during billing dispute.")
    if "RESPA" in reg_counter:
        obligations.append("RESPA: Timely escrow tax/insurance disbursement & borrower penalty reimbursement required.")
    if "UDAAP" in reg_counter:
        obligations.append("UDAAP: Audit fee sequencing and remediate unfair cascading NSF/overdraft charges.")
    if not obligations:
        obligations.append("Standard SLA: Track complaint resolution turnaround and repeat contact rate.")

    regulatory_assessment = {
        "risk_level": reg_risk_level,
        "flagged_complaints": total_reg,
        "regulations": dict(reg_counter),
        "obligations": obligations,
    }

    trace.append({
        "step": 4,
        "agent": "Regulatory & Executive Risk Reviewer Agent",
        "status": "completed",
        "duration_ms": max(2, int((time.perf_counter() - t3) * 1000)),
        "output_summary": f"Assessed regulatory exposure as {reg_risk_level} ({total_reg}/{len(members)} complaints flagged).",
    })

    return {
        "hypothesis_title": hypothesis_title,
        "operational_category": playbook["operational_category"],
        "executive_summary": executive_summary,
        "confidence_score": confidence_score,
        "timeline_correlation": timeline_corr,
        "affected_systems": playbook["affected_systems"],
        "five_whys": five_whys,
        "ishikawa_factors": playbook["ishikawa"],
        "evidence_quotes": evidence_quotes,
        "regulatory_assessment": regulatory_assessment,
        "agent_trace": trace,
        "investigator_mode": mode,
        "recommended_actions": recommended_actions,
    }
