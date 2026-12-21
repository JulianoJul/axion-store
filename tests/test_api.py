from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from axion.api.app import create_app
from axion.config import Settings


def test_health_and_snapshot(seeded_env: Settings) -> None:
    client = TestClient(create_app(seeded_env))
    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["counts"]["products"] == 14

    snap = client.get("/api/v1/snapshot")
    assert snap.status_code == 200
    assert snap.json()["kpis"]["total_revenue"] > 0


def test_products_and_customers_filters(seeded_env: Settings) -> None:
    client = TestClient(create_app(seeded_env))
    gpus = client.get("/api/v1/products", params={"category": "gpus"})
    assert gpus.status_code == 200
    assert gpus.json()["count"] == 3

    critical = client.get("/api/v1/products", params={"stock_status": "critical"})
    assert critical.status_code == 200
    assert all(item["stock_status"] == "critical" for item in critical.json()["items"])

    vips = client.get("/api/v1/customers", params={"segment": "vip"})
    assert vips.status_code == 200
    assert vips.json()["count"] > 0
    assert all(item["segment"] == "vip" for item in vips.json()["items"])


def test_csv_export_and_audit(seeded_env: Settings) -> None:
    client = TestClient(create_app(seeded_env))
    csv_resp = client.get("/api/v1/export/top_products.csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "GPU-RTX4090-24G" in csv_resp.text

    missing = client.get("/api/v1/export/unknown.csv")
    assert missing.status_code == 404

    audit = client.get("/api/v1/audit")
    assert audit.status_code == 200
    assert len(audit.json()["ingestion_runs"]) >= 1


def test_ingest_upload_csv_and_xlsx_and_reject_bad_ext(seeded_env: Settings) -> None:
    client = TestClient(create_app(seeded_env))
    csv_bytes = (seeded_env.sample_dir / "messy_orders_sample.csv").read_bytes()
    resp_csv = client.post(
        "/api/v1/ingest?dry_run=true",
        files={"file": ("messy_orders_sample.csv", csv_bytes, "text/csv")},
    )
    assert resp_csv.status_code == 200
    assert resp_csv.json()["rows_accepted"] == 6
    assert resp_csv.json()["rows_deduplicated"] == 2
    assert resp_csv.json()["rows_rejected"] == 4

    xlsx_bytes = (seeded_env.sample_dir / "messy_orders_sample.xlsx").read_bytes()
    resp_xlsx = client.post(
        "/api/v1/ingest?dry_run=true",
        files={
            "file": (
                "messy_orders_sample.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert resp_xlsx.status_code == 200
    assert resp_xlsx.json()["rows_accepted"] == 6

    bad_resp = client.post(
        "/api/v1/ingest",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_resp.status_code == 400


def test_ingest_commit_updates_snapshot_and_audit(seeded_env: Settings) -> None:
    client = TestClient(create_app(seeded_env))
    before_orders = client.get("/api/v1/snapshot").json()["kpis"]["total_orders"]
    before_runs = len(client.get("/api/v1/audit").json()["ingestion_runs"])

    csv_bytes = (seeded_env.sample_dir / "messy_orders_sample.csv").read_bytes()
    commit_resp = client.post(
        "/api/v1/ingest?dry_run=false",
        files={"file": ("messy_orders_sample.csv", csv_bytes, "text/csv")},
    )
    assert commit_resp.status_code == 200
    body = commit_resp.json()
    assert body["orders_inserted"] == 6
    assert body["status"] == "partial"

    after_orders = client.get("/api/v1/snapshot").json()["kpis"]["total_orders"]
    after_runs = len(client.get("/api/v1/audit").json()["ingestion_runs"])
    assert after_orders == before_orders + 6
    assert after_runs == before_runs + 1


def test_auto_seed_demo_false_initializes_empty_schema(tmp_path: Path) -> None:
    cfg = Settings(
        db_path=tmp_path / "empty.db",
        export_dir=tmp_path / "reports",
        sample_dir=tmp_path / "samples",
        web_dist=tmp_path / "dist",
        auto_seed_demo=False,
        cors_origins=("http://localhost:5173",),
    )
    client = TestClient(create_app(cfg))
    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["schema_version"] == 2
    assert body["counts"]["products"] == 0
    assert body["counts"]["orders"] == 0
