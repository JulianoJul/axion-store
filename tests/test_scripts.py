"""Tests for scripts/seed_demo.py and scripts/export_analytics.py."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from app import BASE_DIR, Producto
from scripts.export_analytics import export_reports
from scripts.seed_demo import seed_database


def test_seed_demo_is_idempotent_and_uses_only_clean_images(app):
    first = seed_database(app)
    assert first["status"] == "seeded"
    assert first["categories"] >= 6
    assert first["products"] >= 15
    assert first["orders"] >= 30
    assert first["views"] >= 150

    second = seed_database(app)
    assert second["status"] == "skipped"
    assert second["products"] == first["products"]
    assert second["orders"] == first["orders"]

    forbidden_tokens = ("el_pepe", "ete_sech", "mango", "gato", "nft")
    with app.app_context():
        for prod in Producto.query.all():
            assert prod.imagen
            lower_img = prod.imagen.lower()
            assert not any(tok in lower_img for tok in forbidden_tokens)
            assert (BASE_DIR / "static" / prod.imagen).is_file()


def test_export_analytics_writes_normalized_csvs_and_snapshot(seeded_app, tmp_path: Path):
    out_dir = tmp_path / "reports"
    demo_copy = tmp_path / "demo_snapshot.json"

    outputs = export_reports(out_dir, seeded_app, snapshot_copy=demo_copy)

    expected_files = [
        out_dir / "summary_kpis.csv",
        out_dir / "top_products.csv",
        out_dir / "category_metrics.csv",
        out_dir / "user_activity.csv",
        out_dir / "analytics_snapshot.json",
        demo_copy,
    ]
    for path in expected_files:
        assert path.is_file(), f"Missing expected report file: {path}"
        assert path.stat().st_size > 0

    assert set(outputs.keys()) >= {
        "summary_kpis",
        "top_products",
        "category_metrics",
        "user_activity",
        "analytics_snapshot",
        "demo_snapshot",
    }

    with (out_dir / "top_products.csv").open(encoding="utf-8") as handle:
        product_rows = list(csv.DictReader(handle))
    assert len(product_rows) >= 15
    assert int(product_rows[0]["views"]) > 0

    with (out_dir / "user_activity.csv").open(encoding="utf-8") as handle:
        user_rows = list(csv.DictReader(handle))
    assert len(user_rows) >= 20
    assert all(row["email"].endswith("@example.test") for row in user_rows)

    snapshot = json.loads((out_dir / "analytics_snapshot.json").read_text(encoding="utf-8"))
    assert snapshot["kpis"]["total_revenue"] > 0
    assert snapshot["kpis"]["total_orders"] > 0
    assert snapshot["kpis"]["total_views"] > 0
    assert len(snapshot["daily_trend"]) == 30
    assert len(snapshot["categories"]) >= 6
    assert len(snapshot["products"]) >= 15
    assert len(snapshot["users"]) >= 20
