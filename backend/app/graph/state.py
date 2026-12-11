from __future__ import annotations

from typing import Any, Literal, Optional, TypedDict
from sqlalchemy.orm import Session


class ResearchGraphState(TypedDict, total=False):
    # Input
    query: str
    ticker_filter: Optional[str]
    db: Session

    # Classification
    intent: Literal["quantitative_sql", "qualitative_rag", "hybrid"]
    tickers: list[str]
    fiscal_years: list[int]
    route_reasoning: str

    # SQL + Python pipeline
    sql_query: Optional[str]
    sql_explanation: Optional[str]
    sql_results: list[dict[str, Any]]
    computed_metrics: list[dict[str, Any]]
    sql_error: Optional[str]

    # Hybrid RAG pipeline
    rag_results: list[dict[str, Any]]

    # Synthesis & Grounding
    draft_answer: Optional[dict[str, Any]]
    grounding_status: Literal["verified", "unverified"]
    grounding_issues: list[str]
    unverified_draft: Optional[dict[str, Any]]
    revision_count: int

    # Observability
    trace: list[dict[str, Any]]
    models_used: list[str]
