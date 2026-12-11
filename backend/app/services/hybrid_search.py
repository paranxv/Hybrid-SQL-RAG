"""Hybrid search combining pgvector dense cosine similarity and PostgreSQL FTS via RRF."""
from __future__ import annotations

from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas import RagChunkResult
from app.services.llm import gemini_service


def hybrid_search(
    db: Session,
    query: str,
    ticker_filter: Optional[str] = None,
    tickers: Optional[list[str]] = None,
    limit: int = 6,
) -> list[RagChunkResult]:
    query_vec = gemini_service.embed_one(query, mode="query")
    vec_literal = "[" + ",".join(f"{x:.8f}" for x in query_vec) + "]"

    active_tickers: list[str] = []
    if ticker_filter:
        active_tickers = [ticker_filter.upper()]
    elif tickers:
        active_tickers = [t.upper() for t in tickers if t]

    ticker_clause = ""
    params: dict = {
        "query_vec": vec_literal,
        "query_text": query,
        "limit": limit,
        "pool_k": max(20, limit * 4),
    }
    if active_tickers:
        ticker_clause = "AND dc.ticker = ANY(:tickers)"
        params["tickers"] = active_tickers

    # Reciprocal Rank Fusion (k=60) directly in PostgreSQL across dense pgvector & GIN tsvector
    sql = text(
        f"""
        WITH dense_pool AS (
            SELECT
                dc.id,
                ROW_NUMBER() OVER (ORDER BY dc.embedding <=> CAST(:query_vec AS vector) ASC) AS dense_rank,
                1.0 - (dc.embedding <=> CAST(:query_vec AS vector)) AS cosine_similarity
            FROM document_chunks dc
            WHERE 1=1 {ticker_clause}
            ORDER BY dc.embedding <=> CAST(:query_vec AS vector) ASC
            LIMIT :pool_k
        ),
        fts_query AS (
            SELECT NULLIF(
                websearch_to_tsquery('english', :query_text)::text,
                ''
            ) AS q_and,
            plainto_tsquery('english', :query_text) AS q_plain
        ),
        fts_pool AS (
            SELECT
                dc.id,
                ROW_NUMBER() OVER (
                    ORDER BY ts_rank_cd(dc.tsv, COALESCE(to_tsquery('english', replace(fq.q_plain::text, '&', '|')), fq.q_plain)) DESC
                ) AS fts_rank,
                ts_rank_cd(dc.tsv, COALESCE(to_tsquery('english', replace(fq.q_plain::text, '&', '|')), fq.q_plain)) AS fts_score
            FROM document_chunks dc
            CROSS JOIN fts_query fq
            WHERE 1=1 {ticker_clause}
              AND fq.q_plain::text <> ''
              AND dc.tsv @@ to_tsquery('english', replace(fq.q_plain::text, '&', '|'))
            ORDER BY fts_score DESC
            LIMIT :pool_k
        ),
        fused AS (
            SELECT
                COALESCE(d.id, f.id) AS chunk_id,
                d.dense_rank,
                f.fts_rank,
                COALESCE(d.cosine_similarity, 0.0) AS cosine_similarity,
                COALESCE(f.fts_score, 0.0) AS fts_score,
                (
                    COALESCE(1.0 / (60.0 + d.dense_rank), 0.0) +
                    COALESCE(1.0 / (60.0 + f.fts_rank), 0.0)
                ) AS rrf_score
            FROM dense_pool d
            FULL OUTER JOIN fts_pool f ON d.id = f.id
        )
        SELECT
            dc.id,
            dc.ticker,
            dc.doc_type,
            dc.fiscal_year,
            dc.fiscal_quarter,
            dc.section,
            dc.content,
            COALESCE(dc.metadata_json->>'accession_number', fl.accession_number) AS accession_number,
            COALESCE(dc.metadata_json->>'title', fl.title) AS title,
            fused.dense_rank,
            fused.fts_rank,
            ROUND(fused.cosine_similarity::numeric, 4)::float AS cosine_similarity,
            ROUND(fused.fts_score::numeric, 4)::float AS fts_score,
            ROUND(fused.rrf_score::numeric, 6)::float AS rrf_score
        FROM fused
        JOIN document_chunks dc ON dc.id = fused.chunk_id
        JOIN filings fl ON fl.id = dc.filing_id
        ORDER BY fused.rrf_score DESC, fused.cosine_similarity DESC
        LIMIT :limit
        """
    )

    rows = db.execute(sql, params).mappings().all()
    return [RagChunkResult(**dict(r)) for r in rows]
