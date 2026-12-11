"""Chunking and embedding ingestion pipeline for new filings or analyst notes."""
from __future__ import annotations

import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Company, DocumentChunk, Filing
from app.schemas import DocumentIngestRequest, DocumentIngestResponse
from app.services.llm import gemini_service


def chunk_text(text: str, max_chars: int = 750, overlap: int = 100) -> list[str]:
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            start = 0
            while start < len(para):
                end = min(start + max_chars, len(para))
                chunks.append(para[start:end].strip())
                if end == len(para):
                    break
                start = max(0, end - overlap)
            continue

        if current and len(current) + len(para) + 2 > max_chars:
            chunks.append(current.strip())
            current = para
        else:
            current = f"{current}\n\n{para}".strip() if current else para

    if current:
        chunks.append(current.strip())

    return chunks or [text.strip()]


def ingest_document(db: Session, payload: DocumentIngestRequest) -> DocumentIngestResponse:
    ticker = payload.ticker.upper().strip()
    company = db.execute(select(Company).where(Company.ticker == ticker)).scalar_one_or_none()
    if company is None:
        company = Company(
            ticker=ticker,
            name=f"{ticker} Corp.",
            sector="Custom Uploaded",
            cik="0000000000",
            description="User-ingested research coverage.",
        )
        db.add(company)
        db.flush()

    accession = f"CUSTOM-{ticker}-{uuid.uuid4().hex[:10].upper()}"
    filing = Filing(
        company_id=company.id,
        ticker=ticker,
        doc_type=payload.doc_type,
        fiscal_year=payload.fiscal_year,
        fiscal_quarter=payload.fiscal_quarter,
        filing_date=payload.filing_date,
        accession_number=accession,
        title=payload.title,
    )
    db.add(filing)
    db.flush()

    parts = chunk_text(payload.content)
    embed_inputs = [
        f"{ticker} {payload.doc_type} FY{payload.fiscal_year} {payload.fiscal_quarter} | {payload.section}\n{part}"
        for part in parts
    ]
    embeddings = gemini_service.embed_batch(embed_inputs, mode="document")

    for idx, (part, emb) in enumerate(zip(parts, embeddings)):
        db.add(
            DocumentChunk(
                filing_id=filing.id,
                ticker=ticker,
                doc_type=payload.doc_type,
                fiscal_year=payload.fiscal_year,
                fiscal_quarter=payload.fiscal_quarter,
                section=payload.section,
                chunk_index=idx,
                content=part,
                embedding=emb,
                metadata_json={
                    "accession_number": accession,
                    "title": payload.title,
                    "filing_date": payload.filing_date.isoformat(),
                },
            )
        )
    db.commit()

    return DocumentIngestResponse(
        filing_id=filing.id,
        accession_number=accession,
        chunks_created=len(parts),
        ticker=ticker,
        title=payload.title,
    )
