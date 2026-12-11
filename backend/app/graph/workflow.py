"""Stateful LangGraph workflow routing qualitative queries to pgvector+FTS RRF and quantitative queries to SQL+Python."""
from __future__ import annotations

import json
import time
from typing import Literal

from langgraph.graph import END, START, StateGraph

from app.graph.state import ResearchGraphState
from app.schemas import (
    GroundingCheckResult,
    IntentClassification,
    ResearchAnswer,
    SqlPlan,
)
from app.services.hybrid_search import hybrid_search
from app.services.llm import gemini_service
from app.services.sql_pipeline import (
    UnsafeSqlError,
    compute_deterministic_metrics,
    execute_readonly_sql,
)

DB_SCHEMA_PROMPT = """
PostgreSQL Tables Available (read-only):
1. companies(id, ticker, name, sector, cik, description)
   Available tickers: 'AAPL', 'MSFT', 'NVDA'
2. financial_metrics(id, company_id, ticker, fiscal_year, fiscal_quarter, period_end, metric_name, value, unit, source_filing, accession_number)
   - fiscal_year: integer (2024, 2025)
   - fiscal_quarter: 'Q1', 'Q2', 'Q3', 'Q4'
   - metric_name values:
     * 'revenue' (USD_MILLIONS)
     * 'gross_profit' (USD_MILLIONS)
     * 'operating_income' (USD_MILLIONS)
     * 'net_income' (USD_MILLIONS)
     * 'rd_expense' (USD_MILLIONS)
     * 'operating_cash_flow' (USD_MILLIONS)
     * 'capex' (USD_MILLIONS)
     * 'free_cash_flow' (USD_MILLIONS)
     * 'gross_margin_pct' (PERCENT, e.g. 46.22 means 46.22%)
     * 'operating_margin_pct' (PERCENT)
     * 'eps_diluted' (USD_PER_SHARE)
3. filings(id, company_id, ticker, doc_type, fiscal_year, fiscal_quarter, filing_date, accession_number, title)

SQL Guidelines:
- Return individual period rows (SELECT ticker, fiscal_year, fiscal_quarter, metric_name, value, unit, source_filing, accession_number FROM financial_metrics ...) when Python downstream calculations (YoY, QoQ, bps, annual totals) are helpful, OR perform exact SQL aggregations (SUM, AVG, GROUP BY) when summarizing across companies/years.
- Order chronologically by ticker, fiscal_year ASC, CASE fiscal_quarter WHEN 'Q1' THEN 1 WHEN 'Q2' THEN 2 WHEN 'Q3' THEN 3 WHEN 'Q4' THEN 4 ELSE 5 END ASC.
- Always include a LIMIT (<= 100).
- Only use SELECT or WITH ... SELECT. Never mutate data.
"""


def _append_trace(
    state: ResearchGraphState,
    node: str,
    status: str,
    started_at: float,
    summary: str,
) -> list[dict]:
    trace = list(state.get("trace", []))
    trace.append(
        {
            "node": node,
            "status": status,
            "duration_ms": int((time.perf_counter() - started_at) * 1000),
            "summary": summary,
        }
    )
    return trace


def _record_model(state: ResearchGraphState, model_name: str) -> list[str]:
    models = list(state.get("models_used", []))
    if model_name not in models:
        models.append(model_name)
    return models


def classify_intent_node(state: ResearchGraphState) -> dict:
    t0 = time.perf_counter()
    query = state["query"]
    ticker_filter = state.get("ticker_filter")

    prompt = (
        f"User Research Query: {query}\n"
        f"Explicit Ticker Filter: {ticker_filter or 'None'}\n\n"
        "Classify this query into one of three routes:\n"
        "- 'quantitative_sql': Needs numbers, multi-quarter comparisons, totals, YoY/QoQ growth, margins, capex/FCF math, or rankings.\n"
        "- 'qualitative_rag': Needs management commentary, risk factors, product/AI strategy, supply chain, or narrative explanations from 10-K/10-Q/earnings calls.\n"
        "- 'hybrid': Needs BOTH exact financial metrics/math AND qualitative filing explanations/drivers.\n"
        "Available tickers in database: AAPL, MSFT, NVDA (fiscal years 2024 and 2025)."
    )

    classification, model_used = gemini_service.generate_structured(
        prompt=prompt,
        schema=IntentClassification,
        system_instruction="You are a financial research router. Return accurate structured JSON.",
        prefer_fast=True,
    )

    tickers = [t.upper() for t in classification.tickers]
    if ticker_filter and ticker_filter.upper() not in tickers:
        tickers.insert(0, ticker_filter.upper())

    return {
        "intent": classification.intent,
        "tickers": tickers,
        "fiscal_years": classification.fiscal_years,
        "route_reasoning": classification.reasoning,
        "trace": _append_trace(
            state,
            "classify_intent",
            "completed",
            t0,
            f"Routed to {classification.intent} (tickers={tickers or ['ALL']})",
        ),
        "models_used": _record_model(state, model_used),
    }


def sql_pipeline_node(state: ResearchGraphState) -> dict:
    t0 = time.perf_counter()
    db = state["db"]
    query = state["query"]
    tickers = state.get("tickers") or []
    fiscal_years = state.get("fiscal_years") or []

    base_prompt = (
        f"{DB_SCHEMA_PROMPT}\n\n"
        f"User Query: {query}\n"
        f"Relevant Tickers: {tickers or 'All (AAPL, MSFT, NVDA)'}\n"
        f"Relevant Fiscal Years: {fiscal_years or 'All available (2024, 2025)'}\n\n"
        "Write a clean, valid PostgreSQL SELECT query to retrieve the exact underlying rows needed to answer the quantitative part of this query."
    )

    sql_query: str | None = None
    sql_explanation: str | None = None
    rows: list[dict] = []
    sql_error: str | None = None
    models_used = list(state.get("models_used", []))
    status = "completed"

    for attempt in range(2):
        prompt = base_prompt
        if attempt == 1 and sql_error:
            status = "retried"
            prompt += (
                f"\n\nPrevious SQL failed:\nSQL: {sql_query}\nError: {sql_error}\n"
                "Fix the SQL syntax or column names strictly matching the schema above."
            )

        plan, model_used = gemini_service.generate_structured(
            prompt=prompt,
            schema=SqlPlan,
            system_instruction="You are a senior PostgreSQL financial data engineer. Emit valid read-only SQL only.",
            prefer_fast=False,
        )
        if model_used not in models_used:
            models_used.append(model_used)
        sql_query = plan.sql
        sql_explanation = plan.explanation

        try:
            rows = execute_readonly_sql(db, sql_query)
            sql_error = None
            break
        except (UnsafeSqlError, Exception) as exc:
            db.rollback()
            sql_error = str(exc)
            status = "failed"

    computed = compute_deterministic_metrics(rows) if rows else []
    computed_dicts = [c.model_dump() for c in computed]

    summary = (
        f"Executed SQL ({len(rows)} rows, {len(computed_dicts)} deterministic Python metrics)"
        if not sql_error
        else f"SQL failed after retry: {sql_error[:120]}"
    )

    return {
        "sql_query": sql_query,
        "sql_explanation": sql_explanation,
        "sql_results": rows,
        "computed_metrics": computed_dicts,
        "sql_error": sql_error,
        "trace": _append_trace(state, "sql_pipeline", status, t0, summary),
        "models_used": models_used,
    }


def hybrid_rag_node(state: ResearchGraphState) -> dict:
    t0 = time.perf_counter()
    db = state["db"]
    query = state["query"]
    ticker_filter = state.get("ticker_filter")
    tickers = state.get("tickers") or []

    chunks = hybrid_search(
        db=db,
        query=query,
        ticker_filter=ticker_filter,
        tickers=tickers if not ticker_filter else None,
        limit=6,
    )
    chunk_dicts = [c.model_dump() for c in chunks]

    return {
        "rag_results": chunk_dicts,
        "trace": _append_trace(
            state,
            "hybrid_rag_search",
            "completed",
            t0,
            f"Retrieved {len(chunk_dicts)} chunks via pgvector + tsvector RRF",
        ),
    }


def synthesise_node(state: ResearchGraphState) -> dict:
    t0 = time.perf_counter()
    query = state["query"]
    intent = state["intent"]
    sql_results = state.get("sql_results") or []
    computed_metrics = state.get("computed_metrics") or []
    rag_results = state.get("rag_results") or []
    grounding_issues = state.get("grounding_issues") or []
    revision_count = state.get("revision_count", 0)

    evidence_blocks = {
        "sql_query": state.get("sql_query"),
        "sql_rows": sql_results[:40],
        "deterministic_python_metrics": computed_metrics,
        "rag_filing_chunks": [
            {
                "chunk_id": c["id"],
                "ticker": c["ticker"],
                "doc_type": c["doc_type"],
                "period": f"FY{c['fiscal_year']} {c['fiscal_quarter']}",
                "section": c["section"],
                "accession_number": c["accession_number"],
                "rrf_score": c["rrf_score"],
                "content": c["content"],
            }
            for c in rag_results
        ],
    }

    revision_note = ""
    if grounding_issues:
        revision_note = (
            "\n\nCRITICAL REVISION REQUIRED — Prior draft failed grounding verification with these issues:\n"
            + "\n".join(f"- {issue}" for issue in grounding_issues)
            + "\nFix every issue: only state numbers directly present in sql_rows, deterministic_python_metrics, or rag_filing_chunks, and provide explicit citations for every claim."
        )

    prompt = (
        f"User Query: {query}\n"
        f"Route Taken: {intent}\n\n"
        f"Verified Evidence Payload (JSON):\n{json.dumps(evidence_blocks, indent=2)}\n"
        f"{revision_note}\n\n"
        "Instructions:\n"
        "1. Answer the user's question concisely and thoroughly using ONLY the verified evidence above.\n"
        "2. NEVER invent or mentally compute numbers—use exact values from sql_rows and deterministic_python_metrics (note units: USD_MILLIONS, PERCENT, BPS, USD_PER_SHARE).\n"
        "3. Every claim in `claims` MUST include non-empty `citations` referencing exact SQL periods/metrics (e.g. 'SQL: NVDA FY2025 Q4 revenue = 39331 USD_MILLIONS') or filing accession numbers (e.g. '10-K 0001045810-25-000021').\n"
        "4. List any scope limits or missing data honestly in `limitations`."
    )

    answer, model_used = gemini_service.generate_structured(
        prompt=prompt,
        schema=ResearchAnswer,
        system_instruction=(
            "You are an institutional equity research analyst. Zero hallucinations, zero ungrounded numbers, "
            "strictly cite SQL rows, Python computed metrics, and SEC/earnings filing accession numbers."
        ),
        prefer_fast=False,
    )

    return {
        "draft_answer": answer.model_dump(),
        "revision_count": revision_count + (1 if grounding_issues else 0),
        "trace": _append_trace(
            state,
            "synthesise",
            "retried" if grounding_issues else "completed",
            t0,
            f"Synthesised {len(answer.claims)} cited claims"
            + (" (grounding revision)" if grounding_issues else ""),
        ),
        "models_used": _record_model(state, model_used),
    }


def verify_grounding_node(state: ResearchGraphState) -> dict:
    t0 = time.perf_counter()
    draft = state.get("draft_answer") or {}
    claims = draft.get("claims") or []
    summary = draft.get("summary") or ""
    sql_results = state.get("sql_results") or []
    computed_metrics = state.get("computed_metrics") or []
    rag_results = state.get("rag_results") or []

    deterministic_issues: list[str] = []
    if not summary.strip():
        deterministic_issues.append("Summary is empty.")
    if not claims:
        deterministic_issues.append("No evidence-backed claims were generated.")
    for idx, claim in enumerate(claims):
        if not claim.get("citations"):
            deterministic_issues.append(f"Claim #{idx + 1} is missing required citations.")

    # Verify grounding against retrieved evidence using fast structured check
    evidence_summary = {
        "sql_rows": sql_results[:40],
        "computed_metrics": computed_metrics,
        "rag_chunks": [
            {
                "accession_number": c["accession_number"],
                "ticker": c["ticker"],
                "period": f"FY{c['fiscal_year']} {c['fiscal_quarter']}",
                "content": c["content"],
            }
            for c in rag_results
        ],
    }

    verify_prompt = (
        f"Draft Answer:\n{json.dumps(draft, indent=2)}\n\n"
        f"Supplied Evidence:\n{json.dumps(evidence_summary, indent=2)}\n\n"
        "Audit the Draft Answer strictly against the Supplied Evidence:\n"
        "- Check that every numeric figure and growth rate in `summary` and `claims` is supported by `sql_rows`, `computed_metrics`, or `rag_chunks` (allowing standard unit formatting like $39,331M = $39.33B).\n"
        "- Check that citations actually match accession numbers or SQL data in Supplied Evidence.\n"
        "Return is_grounded=true if fully supported, or is_grounded=false with specific issues."
    )

    check, model_used = gemini_service.generate_structured(
        prompt=verify_prompt,
        schema=GroundingCheckResult,
        system_instruction="You are a strict financial compliance auditor verifying factual grounding.",
        prefer_fast=True,
    )

    all_issues = deterministic_issues + (check.issues if not check.is_grounded else [])
    is_verified = len(all_issues) == 0

    return {
        "grounding_status": "verified" if is_verified else "unverified",
        "grounding_issues": all_issues,
        "unverified_draft": None if is_verified else draft,
        "trace": _append_trace(
            state,
            "verify_grounding",
            "completed" if is_verified else "failed",
            t0,
            "All claims verified against SQL/RAG evidence"
            if is_verified
            else f"Found {len(all_issues)} grounding issue(s)",
        ),
        "models_used": _record_model(state, model_used),
    }


def route_after_classify(
    state: ResearchGraphState,
) -> Literal["sql_pipeline", "hybrid_rag_search"]:
    if state["intent"] in ("quantitative_sql", "hybrid"):
        return "sql_pipeline"
    return "hybrid_rag_search"


def route_after_sql(
    state: ResearchGraphState,
) -> Literal["hybrid_rag_search", "synthesise"]:
    if state["intent"] == "hybrid":
        return "hybrid_rag_search"
    return "synthesise"


def route_after_verify(
    state: ResearchGraphState,
) -> Literal["synthesise", "__end__"]:
    if state.get("grounding_status") == "unverified" and state.get("revision_count", 0) < 1:
        return "synthesise"
    return "__end__"


def build_research_graph():
    builder = StateGraph(ResearchGraphState)

    builder.add_node("classify_intent", classify_intent_node)
    builder.add_node("sql_pipeline", sql_pipeline_node)
    builder.add_node("hybrid_rag_search", hybrid_rag_node)
    builder.add_node("synthesise", synthesise_node)
    builder.add_node("verify_grounding", verify_grounding_node)

    builder.add_edge(START, "classify_intent")
    builder.add_conditional_edges(
        "classify_intent",
        route_after_classify,
        {
            "sql_pipeline": "sql_pipeline",
            "hybrid_rag_search": "hybrid_rag_search",
        },
    )
    builder.add_conditional_edges(
        "sql_pipeline",
        route_after_sql,
        {
            "hybrid_rag_search": "hybrid_rag_search",
            "synthesise": "synthesise",
        },
    )
    builder.add_edge("hybrid_rag_search", "synthesise")
    builder.add_edge("synthesise", "verify_grounding")
    builder.add_conditional_edges(
        "verify_grounding",
        route_after_verify,
        {
            "synthesise": "synthesise",
            "__end__": END,
        },
    )

    return builder.compile()


research_graph = build_research_graph()
