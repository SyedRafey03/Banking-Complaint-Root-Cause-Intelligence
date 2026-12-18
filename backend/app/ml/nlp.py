"""Banking domain NLP: text normalization, entity extraction, regulatory tagging, and sentiment/urgency scoring."""

from __future__ import annotations

import re
from typing import Any

NEGATIVE_LEXICON: dict[str, float] = {
    "failed": -0.5,
    "error": -0.45,
    "timeout": -0.55,
    "charged twice": -0.85,
    "double": -0.6,
    "duplicate": -0.65,
    "overdraft": -0.7,
    "nsf": -0.7,
    "fee": -0.4,
    "fees": -0.45,
    "unauthorized": -0.9,
    "fraud": -0.85,
    "scam": -0.85,
    "stolen": -0.9,
    "denied": -0.75,
    "rejected": -0.65,
    "locked": -0.75,
    "frozen": -0.75,
    "blocked": -0.65,
    "missing": -0.7,
    "never arrived": -0.8,
    "not dispensed": -0.85,
    "zero cash": -0.85,
    "no cash": -0.8,
    "timed out": -0.6,
    "debited": -0.5,
    "late": -0.6,
    "penalty": -0.75,
    "bounced": -0.85,
    "unacceptable": -0.7,
    "ridiculous": -0.6,
    "frustrated": -0.65,
    "escalate": -0.7,
    "cfpb": -0.95,
    "attorney": -0.9,
    "regulator": -0.9,
    "lawsuit": -0.95,
    "credit score": -0.8,
    "delinquent": -0.8,
    "delay": -0.55,
    "delayed": -0.6,
    "stuck": -0.6,
    "pending": -0.35,
    "hold": -0.45,
    "hours": -0.3,
    "weeks": -0.55,
    "days": -0.35,
    "broken": -0.7,
    "crash": -0.65,
    "crashes": -0.65,
    "useless": -0.7,
    "wrong": -0.55,
    "incorrect": -0.55,
}

URGENCY_TRIGGERS: list[tuple[str, float]] = [
    (r"\b(cfpb|occ|fdic|attorney|lawyer|regulator|complaint bureau|ombudsman)\b", 0.35),
    (r"\b(unauthorized|fraudulent|stolen|account takeover|scammed)\b", 0.30),
    (r"\b(rent|mortgage|payroll|utilities|medical|eviction|foreclosure)\b", 0.25),
    (r"\b(bounced|cascading|multiple fees|overdrafted|negative balance)\b", 0.22),
    (r"\b(no cash|zero cash|not dispensed|still debited|was debited|missing funds|locked out)\b", 0.25),
    (r"\b(\d+\s*(business\s*)?days|\d+\s*weeks|third\s*time|fourth\s*call|no\s*response)\b", 0.18),
    (r"\b(tax\s*lien|late\s*penalty|credit\s*report|delinquency)\b", 0.25),
]

SYSTEM_PATTERNS: dict[str, list[str]] = {
    "Mobile App / Remote Deposit": [r"mobile app", r"check deposit", r"rdc", r"v4\.\d", r"ios", r"android", r"biometric", r"face\s*id"],
    "ATM Switch & Cash Dispenser": [r"\batm\b", r"dispense", r"cash dispenser", r"switch timeout", r"terminal"],
    "Core Ledger & ACH Batch": [r"\bach\b", r"direct deposit", r"payroll", r"batch", r"posting", r"ledger", r"cutoff"],
    "Card Billing & Autopay Engine": [r"autopay", r"auto-pay", r"statement cycle", r"billing cycle", r"double[- ]debit", r"duplicate charge"],
    "Fraud Rule & OTP Gateway": [r"false positive", r"fraud block", r"card declined", r"travel", r"otp", r"sms code", r"2fa", r"verification code"],
    "Mortgage Escrow & Tax Vendor": [r"escrow", r"property tax", r"homeowners insurance", r"county tax", r"mortgage servicer"],
    "P2P / Zelle & Reg E Disputes": [r"zelle", r"\bp2p\b", r"dispute", r"claim", r"provisional credit", r"auto[- ]denied", r"wire"],
}

REGULATORY_RULES: list[tuple[str, list[str]]] = [
    ("Reg E", [r"unauthorized", r"atm", r"not dispensed", r"debit card", r"zelle", r"p2p", r"provisional credit", r"electronic transfer", r"dispute denied"]),
    ("Reg Z", [r"credit card", r"billing error", r"autopay", r"double[- ]debit", r"duplicate charge", r"apr", r"statement credit", r"interest charge"]),
    ("RESPA", [r"escrow", r"property tax", r"mortgage", r"tax disbursement", r"insurance disbursement", r"servicing"]),
    ("UDAAP", [r"overdraft", r"nsf", r"hidden fee", r"cascading fee", r"unfair", r"promised refund", r"waive", r"re-sequencing"]),
    ("FCRA", [r"credit bureau", r"credit report", r"equifax", r"experian", r"transunion", r"delinquent mark"]),
]

ERROR_CODE_RE = re.compile(r"\b(?:ERR[-_]?\d+|HTTP\s*\d{3}|R\d{2}|v\d+\.\d+(?:\.\d+)?|ISO[-_]?\d+)\b", re.IGNORECASE)
AMOUNT_RE = re.compile(r"(?:₹|Rs\.?\s*|INR\s*)[0-9]{1,3}(?:,[0-9]{2,3})*(?:\.[0-9]{2})?|(?:₹|Rs\.?\s*|INR\s*)[0-9]+(?:\.[0-9]{2})?", re.IGNORECASE)


def normalize_text(text: str) -> str:
    cleaned = text.lower().strip()
    cleaned = re.sub(r"https?://\S+", " ", cleaned)
    cleaned = re.sub(r"[^a-z0-9\s\.\-\_₹]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def extract_banking_signals(raw_text: str, product_line: str = "", channel: str = "") -> dict[str, Any]:
    """Extract banking entities, regulatory risk, sentiment, urgency, and severity."""
    norm = normalize_text(raw_text)
    combined = f"{norm} {product_line.lower()} {channel.lower()}"

    error_codes = sorted({m.group(0).upper() for m in ERROR_CODE_RE.finditer(raw_text)})
    amounts = AMOUNT_RE.findall(raw_text)

    detected_systems: list[str] = []
    for system_name, patterns in SYSTEM_PATTERNS.items():
        if any(re.search(pat, combined) for pat in patterns):
            detected_systems.append(system_name)

    reg_scores: dict[str, int] = {}
    for reg_name, patterns in REGULATORY_RULES:
        hits = sum(1 for pat in patterns if re.search(pat, combined))
        if hits > 0:
            reg_scores[reg_name] = hits

    regulatory_flag = "None"
    if reg_scores:
        # Prioritize Reg E / RESPA / FCRA / Reg Z when strong match exists
        regulatory_flag = max(reg_scores.items(), key=lambda kv: kv[1])[0]
        if reg_scores[regulatory_flag] == 1 and "fee" not in combined and "unauthorized" not in combined:
            # Weak single-keyword match unless high-signal keyword
            if not any(k in combined for k in ("escrow", "zelle", "provisional credit", "credit bureau", "autopay")):
                regulatory_flag = "None"

    # Sentiment score in [-1.0, 0.2]
    neg_hits = []
    for term, weight in NEGATIVE_LEXICON.items():
        if term in norm:
            neg_hits.append(weight)
    if neg_hits:
        raw_sent = sum(neg_hits) / max(1.8, len(neg_hits) ** 0.65)
        sentiment_score = round(max(-0.98, min(-0.15, raw_sent)), 3)
    else:
        sentiment_score = -0.15

    # Urgency score in [0.1, 1.0]
    urgency = 0.22 + abs(sentiment_score) * 0.35
    for pat, boost in URGENCY_TRIGGERS:
        if re.search(pat, norm):
            urgency += boost
    if regulatory_flag != "None":
        urgency += 0.12
    urgency_score = round(min(0.99, max(0.10, urgency)), 3)

    if urgency_score >= 0.80 or (regulatory_flag != "None" and urgency_score >= 0.68):
        severity = "Critical"
    elif urgency_score >= 0.62:
        severity = "High"
    elif urgency_score >= 0.42:
        severity = "Medium"
    else:
        severity = "Low"

    return {
        "normalized_text": norm,
        "entities": {
            "error_codes": error_codes,
            "amounts": amounts[:5],
            "systems": detected_systems,
            "regulatory_signals": list(reg_scores.keys()),
        },
        "regulatory_flag": regulatory_flag,
        "sentiment_score": sentiment_score,
        "urgency_score": urgency_score,
        "severity": severity,
    }
