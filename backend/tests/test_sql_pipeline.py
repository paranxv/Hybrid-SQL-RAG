from app.services.sql_pipeline import (
    UnsafeSqlError,
    compute_deterministic_metrics,
    validate_readonly_sql,
)
import pytest


def test_validate_readonly_sql_accepts_select():
    sql = "SELECT ticker, fiscal_year, value FROM financial_metrics WHERE ticker = 'NVDA'"
    validated = validate_readonly_sql(sql)
    assert validated.startswith("SELECT")
    assert "LIMIT 100" in validated


def test_validate_readonly_sql_rejects_mutations():
    for bad in [
        "DELETE FROM financial_metrics",
        "DROP TABLE companies",
        "SELECT * FROM document_chunks",
        "SELECT 1; DROP TABLE companies",
        "INSERT INTO companies (ticker) VALUES ('TEST')",
    ]:
        with pytest.raises(UnsafeSqlError):
            validate_readonly_sql(bad)


def test_compute_deterministic_metrics_yoy_qoq_bps():
    rows = [
        {"ticker": "NVDA", "fiscal_year": 2024, "fiscal_quarter": "Q1", "metric_name": "revenue", "value": 7192, "unit": "USD_MILLIONS"},
        {"ticker": "NVDA", "fiscal_year": 2024, "fiscal_quarter": "Q2", "metric_name": "revenue", "value": 13507, "unit": "USD_MILLIONS"},
        {"ticker": "NVDA", "fiscal_year": 2024, "fiscal_quarter": "Q3", "metric_name": "revenue", "value": 18120, "unit": "USD_MILLIONS"},
        {"ticker": "NVDA", "fiscal_year": 2024, "fiscal_quarter": "Q4", "metric_name": "revenue", "value": 22103, "unit": "USD_MILLIONS"},
        {"ticker": "NVDA", "fiscal_year": 2025, "fiscal_quarter": "Q1", "metric_name": "revenue", "value": 26044, "unit": "USD_MILLIONS"},
        {"ticker": "NVDA", "fiscal_year": 2025, "fiscal_quarter": "Q2", "metric_name": "revenue", "value": 30040, "unit": "USD_MILLIONS"},
        {"ticker": "NVDA", "fiscal_year": 2025, "fiscal_quarter": "Q3", "metric_name": "revenue", "value": 35082, "unit": "USD_MILLIONS"},
        {"ticker": "NVDA", "fiscal_year": 2025, "fiscal_quarter": "Q4", "metric_name": "revenue", "value": 39331, "unit": "USD_MILLIONS"},
        {"ticker": "NVDA", "fiscal_year": 2024, "fiscal_quarter": "Q4", "metric_name": "gross_margin_pct", "value": 75.97, "unit": "PERCENT"},
        {"ticker": "NVDA", "fiscal_year": 2025, "fiscal_quarter": "Q4", "metric_name": "gross_margin_pct", "value": 73.03, "unit": "PERCENT"},
    ]
    computed = compute_deterministic_metrics(rows)
    labels = {c.label: c for c in computed}

    assert labels["NVDA FY2024 revenue Full-Year Total"].value == 60922.0
    assert labels["NVDA FY2025 revenue Full-Year Total"].value == 130497.0
    assert labels["NVDA revenue FY2025 vs FY2024 YoY Growth"].value == 114.2
    assert labels["NVDA gross_margin_pct YoY Change (2025 Q4 vs 2024 Q4)"].value == -294.0
