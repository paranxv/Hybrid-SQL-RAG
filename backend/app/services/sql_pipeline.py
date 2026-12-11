"""Deterministic SQL validation, read-only execution, and exact Python financial math."""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import sqlparse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas import ComputedMetric

FORBIDDEN_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "TRUNCATE",
    "GRANT",
    "REVOKE",
    "EXEC",
    "EXECUTE",
    "COPY",
    "CALL",
    "DO",
    "INTO",
    "VACUUM",
    "ANALYZE",
    "PG_SLEEP",
    "DBLINK",
}

ALLOWED_TABLES = {"companies", "financial_metrics", "filings"}

QUARTER_ORDER = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4, "FY": 5}


class UnsafeSqlError(ValueError):
    pass


def validate_readonly_sql(raw_sql: str) -> str:
    sql = raw_sql.strip().rstrip(";").strip()
    if not sql:
        raise UnsafeSqlError("Empty SQL query.")

    statements = [s for s in sqlparse.parse(sql) if str(s).strip()]
    if len(statements) != 1:
        raise UnsafeSqlError("Exactly one SQL statement is allowed.")

    stmt = statements[0]
    first_token = stmt.token_first(skip_ws=True, skip_cm=True)
    if first_token is None or first_token.normalized not in ("SELECT", "WITH"):
        raise UnsafeSqlError("Only SELECT or WITH ... SELECT queries are allowed.")

    upper_sql = re.sub(r"'[^']*'", "''", sql).upper()
    for kw in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{kw}\b", upper_sql):
            raise UnsafeSqlError(f"Forbidden SQL keyword detected: {kw}")

    # Disallow access to document_chunks embeddings or research_runs inside analytical SQL
    if re.search(r"\b(DOCUMENT_CHUNKS|RESEARCH_RUNS|ALEMBIC_VERSION|PG_CATALOG|INFORMATION_SCHEMA)\b", upper_sql):
        raise UnsafeSqlError("Query references a restricted table.")

    if not re.search(r"\bLIMIT\s+\d+\b", upper_sql):
        sql = f"{sql}\nLIMIT 100"

    return sql


def _json_safe(val: Any) -> Any:
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (date, datetime)):
        return val.isoformat()
    return val


def execute_readonly_sql(db: Session, sql: str) -> list[dict[str, Any]]:
    safe_sql = validate_readonly_sql(sql)
    # Run in a nested savepoint / read-only statement timeout for safety
    db.execute(text("SET LOCAL statement_timeout = '5000'"))
    result = db.execute(text(safe_sql))
    cols = list(result.keys())
    rows: list[dict[str, Any]] = []
    for row in result.fetchall():
        rows.append({col: _json_safe(val) for col, val in zip(cols, row)})
    return rows


def compute_deterministic_metrics(rows: list[dict[str, Any]]) -> list[ComputedMetric]:
    """Perform deterministic Python financial math (totals, averages, YoY/QoQ %, margin bps) on SQL rows."""
    if not rows:
        return []

    computed: list[ComputedMetric] = []

    # Check if rows follow standard financial_metrics shape (ticker, fiscal_year, fiscal_quarter, metric_name, value)
    has_metric_shape = all(
        k in rows[0] for k in ("ticker", "fiscal_year", "fiscal_quarter", "metric_name", "value")
    )

    if has_metric_shape:
        grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for r in rows:
            grouped[(str(r["ticker"]), str(r["metric_name"]))].append(r)

        for (ticker, metric_name), items in grouped.items():
            items_sorted = sorted(
                items,
                key=lambda x: (int(x["fiscal_year"]), QUARTER_ORDER.get(str(x["fiscal_quarter"]), 99)),
            )
            unit = str(items_sorted[0].get("unit", "UNKNOWN"))
            values = [Decimal(str(x["value"])) for x in items_sorted if x.get("value") is not None]
            if not values:
                continue

            if unit != "PERCENT" and len(values) > 1:
                total = sum(values)
                computed.append(
                    ComputedMetric(
                        label=f"{ticker} {metric_name} Cumulative ({len(values)} periods)",
                        ticker=ticker,
                        metric_name=metric_name,
                        value=round(float(total), 2),
                        unit=unit,
                        formula=" + ".join(str(round(float(v), 2)) for v in values),
                    )
                )

            avg_val = sum(values) / Decimal(len(values))
            if len(values) > 1:
                computed.append(
                    ComputedMetric(
                        label=f"{ticker} {metric_name} Average ({len(values)} periods)",
                        ticker=ticker,
                        metric_name=metric_name,
                        value=round(float(avg_val), 2),
                        unit=unit,
                        formula=f"sum({len(values)} periods) / {len(values)}",
                    )
                )

            # Annual totals and YoY comparison across fiscal years if multiple years exist
            by_year: dict[int, list[Decimal]] = defaultdict(list)
            by_yq: dict[tuple[int, str], Decimal] = {}
            for x in items_sorted:
                fy = int(x["fiscal_year"])
                fq = str(x["fiscal_quarter"])
                val = Decimal(str(x["value"]))
                by_year[fy].append(val)
                by_yq[(fy, fq)] = val

            years = sorted(by_year.keys())
            if unit != "PERCENT" and len(years) >= 2:
                for fy in years:
                    if len(by_year[fy]) == 4:
                        fy_sum = sum(by_year[fy])
                        computed.append(
                            ComputedMetric(
                                label=f"{ticker} FY{fy} {metric_name} Full-Year Total",
                                ticker=ticker,
                                metric_name=metric_name,
                                value=round(float(fy_sum), 2),
                                unit=unit,
                                formula=f"SUM({ticker} FY{fy} Q1..Q4 {metric_name})",
                            )
                        )
                y_prev, y_curr = years[-2], years[-1]
                if len(by_year[y_prev]) == 4 and len(by_year[y_curr]) == 4:
                    prev_sum = sum(by_year[y_prev])
                    curr_sum = sum(by_year[y_curr])
                    if prev_sum != 0:
                        yoy = ((curr_sum - prev_sum) / abs(prev_sum)) * Decimal("100")
                        computed.append(
                            ComputedMetric(
                                label=f"{ticker} {metric_name} FY{y_curr} vs FY{y_prev} YoY Growth",
                                ticker=ticker,
                                metric_name=metric_name,
                                value=round(float(yoy), 2),
                                unit="PERCENT",
                                formula=f"({round(float(curr_sum), 2)} - {round(float(prev_sum), 2)}) / {round(float(prev_sum), 2)} * 100",
                            )
                        )

            # Latest quarter YoY (e.g. FY2025 Q4 vs FY2024 Q4)
            latest = items_sorted[-1]
            l_fy, l_fq = int(latest["fiscal_year"]), str(latest["fiscal_quarter"])
            if (l_fy - 1, l_fq) in by_yq:
                prev_q = by_yq[(l_fy - 1, l_fq)]
                curr_q = by_yq[(l_fy, l_fq)]
                if unit == "PERCENT":
                    bps = (curr_q - prev_q) * Decimal("100")
                    computed.append(
                        ComputedMetric(
                            label=f"{ticker} {metric_name} YoY Change ({l_fy} {l_fq} vs {l_fy-1} {l_fq})",
                            ticker=ticker,
                            metric_name=metric_name,
                            value=round(float(bps), 1),
                            unit="BPS",
                            formula=f"({curr_q}% - {prev_q}%) * 100",
                        )
                    )
                elif prev_q != 0:
                    yoy_q = ((curr_q - prev_q) / abs(prev_q)) * Decimal("100")
                    computed.append(
                        ComputedMetric(
                            label=f"{ticker} {metric_name} YoY Growth ({l_fy} {l_fq} vs {l_fy-1} {l_fq})",
                            ticker=ticker,
                            metric_name=metric_name,
                            value=round(float(yoy_q), 2),
                            unit="PERCENT",
                            formula=f"({curr_q} - {prev_q}) / {prev_q} * 100",
                        )
                    )

            # Sequential QoQ change for latest 2 quarters
            if len(items_sorted) >= 2:
                prev_item, curr_item = items_sorted[-2], items_sorted[-1]
                prev_v = Decimal(str(prev_item["value"]))
                curr_v = Decimal(str(curr_item["value"]))
                p_lbl = f"FY{prev_item['fiscal_year']} {prev_item['fiscal_quarter']}"
                c_lbl = f"FY{curr_item['fiscal_year']} {curr_item['fiscal_quarter']}"
                if unit == "PERCENT":
                    bps = (curr_v - prev_v) * Decimal("100")
                    computed.append(
                        ComputedMetric(
                            label=f"{ticker} {metric_name} QoQ Change ({c_lbl} vs {p_lbl})",
                            ticker=ticker,
                            metric_name=metric_name,
                            value=round(float(bps), 1),
                            unit="BPS",
                            formula=f"({curr_v}% - {prev_v}%) * 100",
                        )
                    )
                elif prev_v != 0:
                    qoq = ((curr_v - prev_v) / abs(prev_v)) * Decimal("100")
                    computed.append(
                        ComputedMetric(
                            label=f"{ticker} {metric_name} QoQ Growth ({c_lbl} vs {p_lbl})",
                            ticker=ticker,
                            metric_name=metric_name,
                            value=round(float(qoq), 2),
                            unit="PERCENT",
                            formula=f"({curr_v} - {prev_v}) / {prev_v} * 100",
                        )
                    )

    return computed[:24]
