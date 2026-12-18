# Banking Complaint Root-Cause Intelligence

An end-to-end enterprise AI platform that ingests banking complaints (CSV/JSON or manual entry), clusters recurring operational failures, performs multi-agent root-cause investigations, and tracks recommended process-level solutions in MySQL.

---

## Key Capabilities

1. **Employee ID Authentication & Isolated Portals (`backend/app/auth.py`, `backend/app/routers/auth.py`)**
   - Whitelisted Employee ID sign-up (one registration per Employee ID), Employee ID sign-in, and MySQL-backed user sessions, profile photos, employee names, and Light/Dark mode preferences.
2. **Banking NLP & Entity Extraction (`backend/app/ml/nlp.py`)**
   - Extracts banking error/return codes (`ERR-409`, `ERR-504`, `ISO-91`), amounts (`₹`), affected systems, sentiment polarity, urgency score, and regulatory flags (`Reg E`, `Reg Z`, `RESPA`, `UDAAP`, `FCRA`).
3. **ML Clustering & Spike Velocity Detection (`backend/app/ml/clustering.py`, `backend/app/ml/vectorizer.py`)**
   - Vectorizes complaints using pure-NumPy **TF-IDF (unigrams + bigrams)** + **TruncatedSVD (LSA)** + **Spherical K-Means++** with automatic optimal `k` selection via **Cosine Silhouette Score**.
4. **4-Agent Root-Cause & Recommended Solution Engine (`backend/app/agents/investigator.py`)**
   - Generates a clear root-cause explanation (direct cause, technical gap, core root cause) and one prioritized primary recommended solution per cluster, with two-way status synchronization (`Solved` <-> `Solved`, `Monitoring` <-> `In Progress`).
5. **Full-Stack Enterprise UI (`frontend/`)**
   - **Dashboard**: Total complaints, problem clusters, corrective action counts, solved cluster progress, 14-day trend chart, cluster status table, and category share.
   - **Upload CSV**: Bulk CSV/JSON complaint ingestion with automatic clustering and root-cause discovery.
   - **Complaints**: Searchable/filterable ledger, manual complaint intake, pagination, and single/bulk delete.
   - **Root Causes**: Split-pane cluster explorer with root-cause summary, 3 key causes, and cluster status selector (`Active`, `Monitoring`, `Solved`).
   - **Recommended Solution**: Color-coded status tracking (`Proposed`, `In Progress`, `Solved`), CSV export, and custom action creation.
   - **Settings**: Employee name editor, SQL-stored profile picture upload, and Light/Dark appearance selector.

---

## Project Structure

```text
banking-complaint-intelligence/
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   └── investigator.py     # 4-agent RCA & Recommended Solution engine
│   │   ├── ml/
│   │   │   ├── nlp.py              # Domain entity, regulatory & sentiment scoring
│   │   │   ├── vectorizer.py       # NumPy TF-IDF, LSA SVD, K-Means++, Silhouette
│   │   │   └── clustering.py       # Clustering & 7-day spike velocity detection
│   │   ├── routers/                # FastAPI REST endpoints (auth, complaints, clusters, actions, pipeline)
│   │   ├── services/               # Pipeline orchestration & dashboard analytics
│   │   ├── auth.py                 # scrypt password hashing & MySQL/SQLite sessions
│   │   ├── config.py               # Runtime & .env settings
│   │   ├── db.py                   # MySQL primary & SQLite test connection manager
│   │   ├── main.py                 # FastAPI app & static frontend serving
│   │   └── schemas.py              # Pydantic request/response models
│   ├── tests/                      # Unit & API integration test suite
│   └── requirements.txt
├── docs/
│   ├── ARCHITECTURE.md
│   └── BankIntel_User_Guide.pdf    # Complete feature & workflow guide
├── frontend/
│   ├── src/
│   │   ├── api/client.ts           # Authenticated REST API client
│   │   ├── components/             # Dashboard, Upload CSV, Complaints, Root Causes, Recommended Solution, Settings, Auth
│   │   ├── types/index.ts          # Shared TypeScript interfaces
│   │   ├── App.tsx                 # Shell, sidebar navigation & theme handling
│   │   └── index.css               # Light & Dark mode editorial theme styles
│   └── package.json
├── samples/
│   └── banking_complaints_550.csv  # 550-complaint sample CSV dataset for testing
├── .env.example
├── start_prod.ps1                  # Run single-port production server (port 8000)
└── start_dev.ps1                   # Run backend (8000) + Vite dev server (5173)
```

---

## Quick Start

### 1. Run Production Bundle (Single Command)
Configured to connect to MySQL (`DB_ENGINE=mysql` in `.env`, database `banking_complaint_intelligence`). Serves the built React UI directly from FastAPI:
```powershell
.\start_prod.ps1
```
Open the printed URL (e.g. `http://127.0.0.1:8000`) to **Sign Up / Sign In** with an authorized Employee ID and upload complaint CSV files (e.g., `samples/banking_complaints_550.csv`).

### 2. Run in Development Mode (Hot Reload)
Starts FastAPI on port `8000` and Vite dev server on `http://localhost:5173`:
```powershell
.\start_dev.ps1
```

---

## Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v backend/tests
```
To type-check and build the frontend:
```powershell
Set-Location frontend; npm run build
```
