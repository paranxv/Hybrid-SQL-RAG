from __future__ import annotations

import json
import time
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import Company, DocumentChunk, Filing, FinancialMetric, ResearchRun
from app.db.session import SessionLocal, get_db
from app.graph.workflow import research_graph
from app.schemas import (
    CompanyOut,
    DocumentIngestRequest,
    DocumentIngestResponse,
    FilingOut,
    MetricOut,
    ResearchAnswer,
    ResearchRequest,
    ResearchResponse,
    RunHistoryItem,
)
from app.services.ingest import ingest_document

app = FastAPI(
    title="Hybrid SQL + RAG Financial Research Assistant",
    version="0.1.0",
    description="Stateful LangGraph financial research assistant routing qualitative queries to pgvector+FTS RRF and quantitative queries to deterministic SQL+Python.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _persist_run(db: Session, response: ResearchResponse) -> int:
    run = ResearchRun(
        query=response.query,
        ticker_filter=response.ticker_filter,
        intent=response.intent,
        route_reasoning=response.route_reasoning,
        sql_query=response.sql_query,
        sql_rows_count=len(response.sql_results),
        rag_chunks_count=len(response.rag_results),
        grounding_status=response.grounding_status,
        grounding_issues=response.grounding_issues,
        answer_json=response.answer.model_dump(),
        trace_json=[t.model_dump() for t in response.trace],
        model_used=response.model_used,
        latency_ms=response.latency_ms,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run.id


def _state_to_response(req: ResearchRequest, state: dict, elapsed_ms: int) -> ResearchResponse:
    models_used = state.get("models_used") or [settings.gemini_model]
    answer_dict = state.get("draft_answer") or {
        "summary": "Unable to generate answer.",
        "claims": [],
        "limitations": ["No output produced."],
    }
    unverified = state.get("unverified_draft")
    return ResearchResponse(
        query=req.query,
        ticker_filter=req.ticker_filter,
        intent=state.get("intent", "hybrid"),
        route_reasoning=state.get("route_reasoning", ""),
        sql_query=state.get("sql_query"),
        sql_explanation=state.get("sql_explanation"),
        sql_results=state.get("sql_results") or [],
        computed_metrics=state.get("computed_metrics") or [],
        rag_results=state.get("rag_results") or [],
        answer=ResearchAnswer(**answer_dict),
        grounding_status=state.get("grounding_status", "unverified"),
        grounding_issues=state.get("grounding_issues") or [],
        unverified_draft=ResearchAnswer(**unverified) if unverified else None,
        trace=state.get("trace") or [],
        model_used=" -> ".join(models_used),
        latency_ms=elapsed_ms,
    )


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    metrics_count = db.execute(select(func.count(FinancialMetric.id))).scalar_one()
    chunks_count = db.execute(select(func.count(DocumentChunk.id))).scalar_one()
    return {
        "status": "ok",
        "database": "neon_postgres_pgvector",
        "primary_model": settings.gemini_model,
        "fast_model": settings.gemini_fast_model,
        "embedding_model": settings.gemini_embedding_model,
        "metrics_count": metrics_count,
        "chunks_count": chunks_count,
    }


@app.get("/api/companies", response_model=list[CompanyOut])
def list_companies(db: Session = Depends(get_db)):
    rows = db.execute(select(Company).order_by(Company.ticker.asc())).scalars().all()
    return [
        CompanyOut(
            ticker=c.ticker,
            name=c.name,
            sector=c.sector,
            cik=c.cik,
            description=c.description,
        )
        for c in rows
    ]


@app.get("/api/metrics", response_model=list[MetricOut])
def list_metrics(
    ticker: Optional[str] = Query(default=None),
    metric_name: Optional[str] = Query(default=None),
    fiscal_year: Optional[int] = Query(default=None),
    limit: int = Query(default=200, le=500),
    db: Session = Depends(get_db),
):
    stmt = select(FinancialMetric)
    if ticker:
        stmt = stmt.where(FinancialMetric.ticker == ticker.upper())
    if metric_name:
        stmt = stmt.where(FinancialMetric.metric_name == metric_name)
    if fiscal_year:
        stmt = stmt.where(FinancialMetric.fiscal_year == fiscal_year)
    stmt = stmt.order_by(
        FinancialMetric.ticker.asc(),
        FinancialMetric.fiscal_year.asc(),
        FinancialMetric.period_end.asc(),
        FinancialMetric.metric_name.asc(),
    ).limit(limit)

    rows = db.execute(stmt).scalars().all()
    return [
        MetricOut(
            ticker=m.ticker,
            fiscal_year=m.fiscal_year,
            fiscal_quarter=m.fiscal_quarter,
            period_end=m.period_end,
            metric_name=m.metric_name,
            value=float(m.value),
            unit=m.unit,
            source_filing=m.source_filing,
            accession_number=m.accession_number,
        )
        for m in rows
    ]


@app.get("/api/filings", response_model=list[FilingOut])
def list_filings(
    ticker: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = (
        select(
            Filing,
            func.count(DocumentChunk.id).label("chunk_count"),
        )
        .outerjoin(DocumentChunk, DocumentChunk.filing_id == Filing.id)
        .group_by(Filing.id)
        .order_by(Filing.ticker.asc(), Filing.filing_date.desc())
    )
    if ticker:
        stmt = stmt.where(Filing.ticker == ticker.upper())

    rows = db.execute(stmt).all()
    return [
        FilingOut(
            id=f.id,
            ticker=f.ticker,
            doc_type=f.doc_type,
            fiscal_year=f.fiscal_year,
            fiscal_quarter=f.fiscal_quarter,
            filing_date=f.filing_date,
            accession_number=f.accession_number,
            title=f.title,
            chunk_count=chunk_count,
        )
        for f, chunk_count in rows
    ]


@app.get("/api/filings/{filing_id}/chunks")
def get_filing_chunks(filing_id: int, db: Session = Depends(get_db)):
    chunks = (
        db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.filing_id == filing_id)
            .order_by(DocumentChunk.chunk_index.asc())
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": c.id,
            "chunk_index": c.chunk_index,
            "section": c.section,
            "content": c.content,
            "metadata": c.metadata_json,
        }
        for c in chunks
    ]


@app.post("/api/documents/ingest", response_model=DocumentIngestResponse)
def ingest_filing_endpoint(req: DocumentIngestRequest, db: Session = Depends(get_db)):
    try:
        return ingest_document(db, req)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Document ingestion failed: {exc}") from exc


@app.post("/api/research", response_model=ResearchResponse)
def run_research(req: ResearchRequest, db: Session = Depends(get_db)):
    t0 = time.perf_counter()
    initial_state = {
        "query": req.query.strip(),
        "ticker_filter": req.ticker_filter.upper().strip() if req.ticker_filter else None,
        "db": db,
        "trace": [],
        "models_used": [],
        "revision_count": 0,
    }
    final_state = research_graph.invoke(initial_state)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    response = _state_to_response(req, final_state, elapsed_ms)
    response.run_id = _persist_run(db, response)
    return response


@app.post("/api/research/stream")
def stream_research(req: ResearchRequest):
    """Stream LangGraph node progress events and the final verified response over SSE."""

    def event_stream():
        t0 = time.perf_counter()
        db = SessionLocal()
        try:
            state: dict = {
                "query": req.query.strip(),
                "ticker_filter": req.ticker_filter.upper().strip() if req.ticker_filter else None,
                "db": db,
                "trace": [],
                "models_used": [],
                "revision_count": 0,
            }
            yield f"data: {json.dumps({'type': 'started', 'query': req.query})}\n\n"

            for update in research_graph.stream(state, stream_mode="updates"):
                for node_name, node_output in update.items():
                    state.update(node_output)
                    latest_trace = (node_output.get("trace") or [None])[-1]
                    payload = {
                        "type": "node_update",
                        "node": node_name,
                        "trace_step": latest_trace,
                        "intent": state.get("intent"),
                    }
                    yield f"data: {json.dumps(payload)}\n\n"

            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            response = _state_to_response(req, state, elapsed_ms)
            response.run_id = _persist_run(db, response)
            yield f"data: {json.dumps({'type': 'completed', 'result': response.model_dump(mode='json')})}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
        finally:
            db.close()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/history", response_model=list[RunHistoryItem])
def get_history(limit: int = Query(default=20, le=100), db: Session = Depends(get_db)):
    rows = (
        db.execute(select(ResearchRun).order_by(ResearchRun.created_at.desc()).limit(limit))
        .scalars()
        .all()
    )
    return [
        RunHistoryItem(
            id=r.id,
            query=r.query,
            ticker_filter=r.ticker_filter,
            intent=r.intent,
            grounding_status=r.grounding_status,
            sql_rows_count=r.sql_rows_count,
            rag_chunks_count=r.rag_chunks_count,
            model_used=r.model_used,
            latency_ms=r.latency_ms,
            created_at=r.created_at,
        )
        for r in rows
    ]
