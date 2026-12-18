# System Architecture — Banking Complaint Root-Cause Intelligence

## 1. End-to-End Data & Intelligence Flow

```text
[Intake: Single Form / CSV / JSON / Seeder]
                  │
                  ▼
      [Banking Domain NLP Engine]
  - Normalize narrative & preserve codes
  - Extract error codes, amounts, systems
  - Tag Reg E / Reg Z / RESPA / UDAAP / FCRA
  - Compute sentiment & urgency -> severity
                  │
                  ▼
     [SQLite Persistence (WAL Mode)]
   complaints -> complaint_clusters
                  │
                  ▼
    [ML Clustering & Velocity Engine]
  - Sublinear TF-IDF (1-2 grams)
  - TruncatedSVD (LSA) + L2 Normalization
  - Spherical K-Means++ across k=[min, max]
  - Cosine Silhouette optimal k selection
  - 7-day spike velocity vs. baseline
                  │
                  ▼
   [4-Agent Root-Cause Investigation]
  1. Signal & Anomaly Extractor Agent
  2. Causal Investigator (5-Whys + Ishikawa)
  3. Corrective Action Strategist Agent
  4. Regulatory & Executive Risk Reviewer
  (+ Optional OpenAI-compatible LLM synthesis)
                  │
                  ▼
[FastAPI REST API] ◄──► [React + TypeScript UI]
```

## 2. Database Schema (`backend/app/db.py`)

- **`complaints`**: Stores raw and normalized narratives, channel, product line, region, customer segment, extracted JSON entities (`error_codes`, `amounts`, `systems`), sentiment/urgency scores, regulatory flag, and foreign key `cluster_id`.
- **`complaint_clusters`**: Stores discovered clusters (`CLU-001`, ...), cohesion score, 7-day velocity delta, composite severity score (0–100), top keywords, channel breakdown, 14-day timeline JSON, and lifecycle status (`Active`, `Monitoring`, `Mitigated`).
- **`root_cause_analyses`**: Stores hypothesis title, operational category, executive summary, calibrated confidence score, timeline correlation, 5-Whys chain, 6-dimension Ishikawa factors, verbatim evidence quotes, regulatory assessment, and 4-agent execution trace.
- **`corrective_actions`**: Stores `ACT-...` remediation items linked to clusters and root causes, with owner department, action type, priority (`P0-Immediate` to `P3-Low`), due date, estimated complaint reduction %, KPI metric, lifecycle status (`Proposed` -> `Approved` -> `In Progress` -> `Implemented` -> `Verified`), and verification notes.
- **`pipeline_runs`** & **`audit_logs`**: Full operational telemetry and governance audit trail.

## 3. API Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check |
| `GET` | `/api/dashboard` | Executive KPIs, 14-day trend, breakdowns, top clusters |
| `GET` | `/api/complaints` | Paginated, filtered complaint ledger |
| `POST` | `/api/complaints` | Ingest single complaint with instant NLP + cluster match |
| `POST` | `/api/complaints/upload` | Bulk CSV/JSON upload with optional re-clustering |
| `GET` | `/api/complaints/sample-csv` | Download sample CSV upload template |
| `GET` | `/api/clusters` | List all discovered clusters |
| `GET` | `/api/clusters/{id}` | Cluster detail, RCA, actions, and member complaints |
| `POST` | `/api/clusters/{id}/investigate` | Re-run 4-agent RCA on a specific cluster |
| `PATCH` | `/api/clusters/{id}/status` | Update cluster lifecycle status |
| `GET` | `/api/actions` | List/filter corrective actions |
| `POST` | `/api/actions` | Create manual corrective action |
| `PATCH` | `/api/actions/{id}` | Transition status / update impact notes |
| `GET` | `/api/actions/export` | Export corrective actions CSV report |
| `POST` | `/api/pipeline/run` | Execute full ML clustering + Agentic RCA |
| `POST` | `/api/pipeline/reset-demo` | Re-seed 220 demo complaints & rebuild intelligence |
| `GET` | `/api/pipeline/runs` | Pipeline run history & audit logs |
| `GET/POST` | `/api/pipeline/llm-config` | Inspect or configure runtime LLM enrichment |
| `POST` | `/api/copilot/ask` | Query RAG Investigation Copilot |
