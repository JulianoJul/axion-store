from __future__ import annotations

import json
from pathlib import Path

from openpyxl import load_workbook

from axion.config import Settings
from axion.db import get_table_counts
from axion.pipeline.analytics import build_analytics_snapshot
from axion.pipeline.evals import run_evals
from axion.pipeline.export import export_all
from axion.pipeline.ingest import ingest_file
from axion.pipeline.seed import seed_database


def test_seed_is_idempotent(seeded_env: Settings) -> None:
    before = get_table_counts(seeded_env.db_path)
    result = seed_database(seeded_env.db_path, reset=False, seed=42)
    after = get_table_counts(seeded_env.db_path)
    assert result["status"] == "skipped"
    assert before == after
    assert before["categories"] == 6
    assert before["products"] == 14


def test_ingest_messy_csv_and_quarantine(seeded_env: Settings) -> None:
    csv_path = seeded_env.sample_dir / "messy_orders_sample.csv"
    report = ingest_file(
        seeded_env.db_path,
        csv_path,
        dry_run=False,
        quarantine_dir=seeded_env.export_dir / "quarantine",
    )
    assert report.rows_read == 12
    assert report.rows_accepted == 6
    assert report.rows_deduplicated == 2
    assert report.rows_rejected == 4
    assert report.orders_inserted == 6
    assert report.status == "partial"
    assert report.quarantine_path is not None
    assert Path(report.quarantine_path).exists()

    second_run = ingest_file(seeded_env.db_path, csv_path, dry_run=False)
    assert second_run.orders_inserted == 0


def test_ingest_messy_xlsx(seeded_env: Settings) -> None:
    xlsx_path = seeded_env.sample_dir / "messy_orders_sample.xlsx"
    report = ingest_file(seeded_env.db_path, xlsx_path, dry_run=True)
    assert report.rows_read == 12
    assert report.rows_accepted == 6
    assert report.rows_deduplicated == 2
    assert report.rows_rejected == 4


def test_export_creates_csv_xlsx_and_snapshot(seeded_env: Settings) -> None:
    written = export_all(
        seeded_env.db_path,
        seeded_env.export_dir,
        snapshot_path=seeded_env.snapshot_path,
    )
    for key, raw_path in written.items():
        path = Path(raw_path)
        assert path.exists(), key
        assert path.stat().st_size > 0, key

    wb = load_workbook(written["executive_xlsx"])
    assert "Summary KPIs" in wb.sheetnames
    assert "Products" in wb.sheetnames
    assert "Customer RFM" in wb.sheetnames
    wb.close()

    snap = json.loads(Path(written["web_snapshot"]).read_text(encoding="utf-8"))
    assert snap["kpis"]["total_orders"] > 0


def test_analytics_and_evals_pass(seeded_env: Settings) -> None:
    snap = build_analytics_snapshot(seeded_env.db_path)
    assert len(snap.daily_trend) == 30
    assert len(snap.products) == 14
    assert sum(s.customers for s in snap.segments) == snap.kpis.total_customers

    eval_report = run_evals(seeded_env.db_path)
    assert eval_report.passed is True
    assert eval_report.passed_checks == eval_report.total_checks
