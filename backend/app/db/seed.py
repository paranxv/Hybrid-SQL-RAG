"""Idempotent database seeder for companies, financial metrics, filings, and pgvector chunks."""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db.models import Company, DocumentChunk, Filing, FinancialMetric
from app.db.seed_data import COMPANIES, FILINGS_WITH_CHUNKS, build_metric_rows
from app.db.session import SessionLocal
from app.services.llm import gemini_service

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def seed_database() -> dict[str, int]:
    db = SessionLocal()
    try:
        # 1. Upsert Companies
        company_map: dict[str, int] = {}
        for comp in COMPANIES:
            stmt = (
                pg_insert(Company)
                .values(**comp)
                .on_conflict_do_update(
                    index_elements=["ticker"],
                    set_={
                        "name": comp["name"],
                        "sector": comp["sector"],
                        "cik": comp["cik"],
                        "description": comp["description"],
                    },
                )
                .returning(Company.id, Company.ticker)
            )
            row = db.execute(stmt).one()
            company_map[row.ticker] = row.id
        db.commit()

        # 2. Upsert Financial Metrics
        metric_rows = build_metric_rows()
        for row in metric_rows:
            row["company_id"] = company_map[row["ticker"]]

        stmt = pg_insert(FinancialMetric).values(metric_rows)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_metric_period",
            set_={
                "value": stmt.excluded.value,
                "unit": stmt.excluded.unit,
                "period_end": stmt.excluded.period_end,
                "source_filing": stmt.excluded.source_filing,
                "accession_number": stmt.excluded.accession_number,
            },
        )
        db.execute(stmt)
        db.commit()

        # 3. Seed Filings & Document Chunks with real Gemini embeddings
        chunks_created = 0
        filings_created = 0

        for filing_spec in FILINGS_WITH_CHUNKS:
            existing_filing = db.execute(
                select(Filing).where(Filing.accession_number == filing_spec["accession_number"])
            ).scalar_one_or_none()

            if existing_filing is None:
                filing = Filing(
                    company_id=company_map[filing_spec["ticker"]],
                    ticker=filing_spec["ticker"],
                    doc_type=filing_spec["doc_type"],
                    fiscal_year=filing_spec["fiscal_year"],
                    fiscal_quarter=filing_spec["fiscal_quarter"],
                    filing_date=filing_spec["filing_date"],
                    accession_number=filing_spec["accession_number"],
                    title=filing_spec["title"],
                )
                db.add(filing)
                db.flush()
                filings_created += 1
            else:
                filing = existing_filing

            existing_chunks = db.execute(
                select(DocumentChunk.id).where(DocumentChunk.filing_id == filing.id)
            ).all()
            if existing_chunks:
                continue

            chunk_texts = [
                f"{filing_spec['ticker']} {filing_spec['doc_type']} FY{filing_spec['fiscal_year']} {filing_spec['fiscal_quarter']} | "
                f"{c['section']}\n{c['content']}"
                for c in filing_spec["chunks"]
            ]
            logger.info(
                "Embedding %d chunks for %s (%s)...",
                len(chunk_texts),
                filing_spec["ticker"],
                filing_spec["accession_number"],
            )
            embeddings = gemini_service.embed_batch(chunk_texts, mode="document")

            for idx, (chunk_spec, emb) in enumerate(zip(filing_spec["chunks"], embeddings)):
                db.add(
                    DocumentChunk(
                        filing_id=filing.id,
                        ticker=filing_spec["ticker"],
                        doc_type=filing_spec["doc_type"],
                        fiscal_year=filing_spec["fiscal_year"],
                        fiscal_quarter=filing_spec["fiscal_quarter"],
                        section=chunk_spec["section"],
                        chunk_index=idx,
                        content=chunk_spec["content"],
                        embedding=emb,
                        metadata_json={
                            "accession_number": filing_spec["accession_number"],
                            "title": filing_spec["title"],
                            "filing_date": filing_spec["filing_date"].isoformat(),
                        },
                    )
                )
                chunks_created += 1
            db.commit()

        summary = {
            "companies": len(company_map),
            "metrics_upserted": len(metric_rows),
            "filings_created": filings_created,
            "chunks_embedded": chunks_created,
        }
        logger.info("Seed complete: %s", summary)
        return summary
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
