"""Deterministic data quality, reconciliation, idempotency, and cleaner evaluation suite."""

from __future__ import annotations

import tempfile
from pathlib import Path

from axion.db import session
from axion.pipeline.analytics import build_analytics_snapshot
from axion.pipeline.ingest import clean_tabular_records, parse_csv_bytes
from axion.pipeline.seed import build_messy_sample_csv, seed_database
from axion.schemas import AnalyticsSnapshot, EvalCheck, EvalReport


def run_evals(db_path: Path) -> EvalReport:
    checks: list[EvalCheck] = []
    snapshot = build_analytics_snapshot(db_path)

    AnalyticsSnapshot.model_validate(snapshot.model_dump())
    checks.append(EvalCheck(name="snapshot_schema_valid", passed=True, detail="Snapshot validates against Pydantic AnalyticsSnapshot."))

    with session(db_path) as conn:
        order_sum = round(
            float(conn.execute("SELECT COALESCE(SUM(total), 0.0) FROM orders WHERE status != 'cancelled'").fetchone()[0]),
            2,
        )
        fk_issues = conn.execute("PRAGMA foreign_key_check;").fetchall()
        neg_stock = int(conn.execute("SELECT COUNT(*) FROM products WHERE stock_qty < 0").fetchone()[0])
        sku_rows = {str(r["sku"]).upper() for r in conn.execute("SELECT sku FROM products").fetchall()}

    prod_sum = round(sum(p.revenue for p in snapshot.products), 2)
    cat_sum = round(sum(c.revenue for c in snapshot.categories), 2)
    kpi_rev = round(snapshot.kpis.total_revenue, 2)
    # Tolerance accounts only for two-decimal rounding across summed line items.
    rev_match = abs(kpi_rev - order_sum) <= 0.05
    checks.append(
        EvalCheck(
            name="kpi_revenue_matches_orders",
            passed=rev_match,
            detail=f"kpi={kpi_rev:.2f}, sql_orders={order_sum:.2f}",
        )
    )
    checks.append(
        EvalCheck(
            name="product_revenue_reconciles",
            passed=abs(prod_sum - cat_sum) <= 0.05,
            detail=f"products={prod_sum:.2f}, categories={cat_sum:.2f}",
        )
    )
    checks.append(
        EvalCheck(
            name="zero_foreign_key_violations",
            passed=len(fk_issues) == 0,
            detail=f"violations={len(fk_issues)}",
        )
    )
    checks.append(
        EvalCheck(
            name="non_negative_inventory",
            passed=neg_stock == 0,
            detail=f"negative_skus={neg_stock}",
        )
    )

    sample_rows = parse_csv_bytes(build_messy_sample_csv().encode("utf-8"))
    report = clean_tabular_records(sample_rows, valid_skus=sku_rows, filename="eval_sample.csv", dry_run=True)
    checks.append(
        EvalCheck(
            name="cleaner_catches_planted_duplicates",
            passed=report.rows_deduplicated == 2,
            detail=f"expected=2, got={report.rows_deduplicated}",
        )
    )
    checks.append(
        EvalCheck(
            name="cleaner_quarantines_invalid_rows",
            passed=report.rows_rejected == 4,
            detail=f"expected=4, got={report.rows_rejected}",
        )
    )

    with tempfile.TemporaryDirectory() as tmp:
        tmp_db = Path(tmp) / "idempotent.db"
        first = seed_database(tmp_db, reset=True, seed=42)
        second = seed_database(tmp_db, reset=False, seed=42)
        idempotent_ok = (
            first["status"] == "seeded"
            and second["status"] == "skipped"
            and first["orders"] == second["orders"]
            and first["products"] == second["products"]
        )
    checks.append(
        EvalCheck(
            name="seed_is_idempotent",
            passed=idempotent_ok,
            detail=f"first={first['status']}({first['orders']}), second={second['status']}({second['orders']})",
        )
    )

    passed_checks = sum(1 for c in checks if c.passed)
    return EvalReport(
        passed=passed_checks == len(checks),
        total_checks=len(checks),
        passed_checks=passed_checks,
        checks=checks,
    )
