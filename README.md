# FinGraph — Hybrid SQL + RAG Financial Research Assistant

A stateful **LangGraph** financial research assistant powered by **FastAPI**, **PostgreSQL + pgvector (Neon)**, **Alembic**, **Google Gemini**, and a **React + Vite + TypeScript** terminal UI.

Pure semantic search struggles with multi-quarter financial math, aggregations, and margin bps deltas. FinGraph routes qualitative queries to hybrid vector + full-text search (Reciprocal Rank Fusion) and quantitative queries to deterministic SQL + Python execution, then verifies every claim against retrieved evidence before returning the answer.

---

## Architecture

```
User Query
   │
   ▼
[classify_intent]  ──(qualitative_rag)──► [hybrid_rag_search] ──┐
   │                                         (pgvector + FTS RRF) │
   ├──(quantitative_sql)──► [sql_pipeline] ───────────────────────┼──► [synthesise] ──► [verify_grounding]
   │                        (read-only SQL + Python Decimal math) │          ▲                    │
   └──(hybrid)────────────► [sql_pipeline] ──► [hybrid_rag_search]┘          └─(revision <= 1)────┘
```

### Key Components
- **Intent Router (`classify_intent`)**: Classifies queries into `quantitative_sql`, `qualitative_rag`, or `hybrid`, extracting target tickers and fiscal years.
- **Deterministic SQL + Python Engine (`sql_pipeline`)**:
  - Generates read-only PostgreSQL `SELECT` queries validated via `sqlparse` (blocks DDL/DML, multi-statements, and restricted tables; enforces `LIMIT`).
  - Executes queries in a 5s statement-timeout transaction against `financial_metrics` and `companies`.
  - Runs deterministic `Decimal` Python calculations for full-year totals, averages, YoY % growth, QoQ % growth, and margin basis-point (bps) deltas.
- **Hybrid Search (`hybrid_rag_search`)**:
  - Combines dense cosine similarity (`pgvector` HNSW index on 1536-dim `gemini-embedding-2` vectors) and PostgreSQL full-text search (`tsvector` + GIN index) using **Reciprocal Rank Fusion (RRF)**.
- **Synthesis & Grounding Verification (`synthesise` + `verify_grounding`)**:
  - Emits structured JSON (`summary`, evidence-backed `claims` with explicit SQL/accession citations, `limitations`).
  - Audits claims against supplied SQL rows, Python computed metrics, and filing chunks, triggering one automated revision loop if unverified and surfacing `grounding_status` + `grounding_issues`.

---

## Project Structure

```
.
├── backend/
│   ├── alembic/                  # Alembic migrations (pgvector, GIN tsvector, schema)
│   ├── app/
│   │   ├── db/                   # SQLAlchemy models, Neon session, idempotent seeder
│   │   ├── graph/                # LangGraph StateGraph & node implementations
│   │   ├── services/             # Gemini client, hybrid RRF search, SQL+Python math, ingest
│   │   ├── config.py             # Pydantic settings
│   │   ├── main.py               # FastAPI REST + SSE streaming endpoints
│   │   └── schemas.py            # API & structured output Pydantic schemas
│   ├── tests/                    # Unit tests for SQL safety & deterministic math
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── components/           # LangGraph stepper & SVG metrics chart
│   │   ├── api.ts                # REST + SSE client
│   │   ├── App.tsx               # Research Terminal, SQL Explorer, Filings/Ingest, History
│   │   └── types.ts
│   └── package.json
├── .env.example
└── .gitignore
```

---

## Setup & Running Locally

### 1. Environment Variables
Copy `.env.example` to `.env` in the repository root and set:
```bash
DATABASE_URL=postgresql://...
GEMINI_API_KEY=...
```

### 2. Backend (FastAPI + Alembic + LangGraph)
```bash
cd backend
uv venv --python python3 .venv
uv pip install --python .venv/bin/python -e ".[dev]"

# Apply Neon PostgreSQL + pgvector migrations
.venv/bin/alembic upgrade head

# Seed AAPL, MSFT, NVDA multi-quarter metrics and embedded 10-K/10-Q/earnings chunks
.venv/bin/python -m app.db.seed

# Run tests
.venv/bin/pytest -v

# Start FastAPI server
.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 3. Frontend (React + Vite + TypeScript)
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 (proxies `/api` to `http://127.0.0.1:8000`).
