from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


IntentType = Literal["quantitative_sql", "qualitative_rag", "hybrid"]
EvidenceType = Literal["sql", "rag", "hybrid"]


class ResearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=2000)
    ticker_filter: Optional[str] = Field(default=None, max_length=16)


class IntentClassification(BaseModel):
    intent: IntentType = Field(
        description=(
            "Route to 'quantitative_sql' for numeric metrics, sums, margins, YoY/QoQ growth, or rankings; "
            "'qualitative_rag' for management commentary, risks, strategy, or narrative filings; "
            "'hybrid' when both numeric metrics/math AND qualitative explanations/drivers are needed."
        )
    )
    tickers: list[str] = Field(
        default_factory=list,
        description="Upper-case stock tickers relevant to the query, e.g. ['AAPL', 'NVDA']. Empty if all/unspecified.",
    )
    fiscal_years: list[int] = Field(
        default_factory=list,
        description="Fiscal years referenced, e.g. [2024, 2025]. Empty if unspecified.",
    )
    reasoning: str = Field(description="Concise explanation of why this route was selected.")


class SqlPlan(BaseModel):
    sql: str = Field(
        description="Safe read-only PostgreSQL SELECT query against companies, financial_metrics, or filings."
    )
    explanation: str = Field(description="Brief description of what the SQL query retrieves.")


class Claim(BaseModel):
    statement: str = Field(description="Factual financial claim grounded in SQL output or filing chunks.")
    evidence_type: EvidenceType = Field(description="Whether supported by 'sql', 'rag', or 'hybrid'.")
    citations: list[str] = Field(
        description="Non-empty list of citations, e.g. 'SQL: NVDA FY2025 Q4 revenue = 39331' or '10-K 0001045810-25-000021'."
    )


class ResearchAnswer(BaseModel):
    summary: str = Field(description="Executive summary answering the user's question directly.")
    claims: list[Claim] = Field(description="Evidence-backed claims with explicit citations.")
    limitations: list[str] = Field(
        default_factory=list,
        description="Any data gaps, scope caveats, or forward-looking disclaimers.",
    )


class GroundingCheckResult(BaseModel):
    is_grounded: bool = Field(description="True only if every numeric figure and factual claim is directly supported by the supplied evidence.")
    issues: list[str] = Field(default_factory=list, description="Specific unsupported numbers or missing citations, if any.")


class RagChunkResult(BaseModel):
    id: int
    ticker: str
    doc_type: str
    fiscal_year: int
    fiscal_quarter: str
    section: str
    content: str
    accession_number: str
    title: str
    dense_rank: Optional[int] = None
    fts_rank: Optional[int] = None
    cosine_similarity: float = 0.0
    fts_score: float = 0.0
    rrf_score: float = 0.0


class TraceStep(BaseModel):
    node: str
    status: Literal["completed", "retried", "skipped", "failed"]
    duration_ms: int
    summary: str


class ComputedMetric(BaseModel):
    label: str
    ticker: str
    metric_name: str
    value: float
    unit: str
    formula: str


class ResearchResponse(BaseModel):
    run_id: Optional[int] = None
    query: str
    ticker_filter: Optional[str] = None
    intent: IntentType
    route_reasoning: str
    sql_query: Optional[str] = None
    sql_explanation: Optional[str] = None
    sql_results: list[dict[str, Any]] = Field(default_factory=list)
    computed_metrics: list[ComputedMetric] = Field(default_factory=list)
    rag_results: list[RagChunkResult] = Field(default_factory=list)
    answer: ResearchAnswer
    grounding_status: Literal["verified", "unverified"]
    grounding_issues: list[str] = Field(default_factory=list)
    unverified_draft: Optional[ResearchAnswer] = None
    trace: list[TraceStep] = Field(default_factory=list)
    model_used: str
    latency_ms: int


class DocumentIngestRequest(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=16)
    doc_type: Literal["10-K", "10-Q", "EARNINGS_CALL", "RESEARCH_NOTE"] = "RESEARCH_NOTE"
    fiscal_year: int = Field(..., ge=2000, le=2035)
    fiscal_quarter: Literal["Q1", "Q2", "Q3", "Q4", "FY"] = "Q4"
    filing_date: date = Field(default_factory=date.today)
    title: str = Field(..., min_length=3, max_length=256)
    section: str = Field(default="Analyst Note", min_length=2, max_length=128)
    content: str = Field(..., min_length=20, max_length=30000)


class DocumentIngestResponse(BaseModel):
    filing_id: int
    accession_number: str
    chunks_created: int
    ticker: str
    title: str


class CompanyOut(BaseModel):
    ticker: str
    name: str
    sector: str
    cik: str
    description: str


class MetricOut(BaseModel):
    ticker: str
    fiscal_year: int
    fiscal_quarter: str
    period_end: date
    metric_name: str
    value: float
    unit: str
    source_filing: str
    accession_number: str


class FilingOut(BaseModel):
    id: int
    ticker: str
    doc_type: str
    fiscal_year: int
    fiscal_quarter: str
    filing_date: date
    accession_number: str
    title: str
    chunk_count: int


class RunHistoryItem(BaseModel):
    id: int
    query: str
    ticker_filter: Optional[str]
    intent: str
    grounding_status: str
    sql_rows_count: int
    rag_chunks_count: int
    model_used: str
    latency_ms: int
    created_at: datetime
