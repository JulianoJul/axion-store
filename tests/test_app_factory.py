"""Tests for application factory, database portability, and health endpoint."""

from __future__ import annotations

from pathlib import Path

from app import build_engine_options, create_app, resolve_database_uri


def test_resolve_database_uri_defaults_to_sqlite(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DB_ENGINE", raising=False)

    uri = resolve_database_uri()
    assert uri.startswith("sqlite:///")
    assert uri.endswith("instance/axion_store.db")


def test_resolve_database_uri_supports_relative_sqlite_paths():
    uri = resolve_database_uri("sqlite:///instance/relative_check.db")
    assert uri.startswith("sqlite:///")
    assert uri.endswith("/instance/relative_check.db")
    assert "/instance/instance/" not in uri


def test_resolve_database_uri_supports_mysql_normalization(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "mysql://demo:pass@db.local:3306/axion_store")

    uri = resolve_database_uri()
    assert uri == "mysql+pymysql://demo:pass@db.local:3306/axion_store"


def test_engine_options_differ_between_sqlite_and_mysql():
    sqlite_opts = build_engine_options("sqlite:///tmp/test.db")
    assert "connect_args" not in sqlite_opts
    assert "pool_size" not in sqlite_opts

    mysql_opts = build_engine_options("mysql+pymysql://user:pass@localhost:3306/axion")
    assert mysql_opts["pool_pre_ping"] is True
    assert mysql_opts["pool_size"] == 5
    assert mysql_opts["connect_args"]["charset"] == "utf8mb4"


def test_app_factory_with_temp_sqlite_and_health_endpoint(tmp_path: Path):
    db_file = tmp_path / "factory.db"
    flask_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
            "AUTO_SEED_DEMO": "0",
        }
    )
    with flask_app.app_context():
        from app import db

        db.create_all()

    test_client = flask_app.test_client()
    resp = test_client.get("/health")
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["status"] == "ok"
    assert payload["engine"] == "sqlite"
    assert payload["products"] == 0
    assert payload["users"] == 0
