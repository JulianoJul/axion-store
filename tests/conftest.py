"""Shared pytest fixtures for Axion Store tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from app import create_app, db
from scripts.seed_demo import seed_database


@pytest.fixture()
def temp_db_uri(tmp_path: Path) -> str:
    db_file = tmp_path / "test_axion.db"
    return f"sqlite:///{db_file}"


@pytest.fixture()
def app(temp_db_uri: str):
    flask_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": temp_db_uri,
            "SECRET_KEY": "test-secret-key",
            "DEMO_ADMIN_EMAIL": "admin@axionstore.demo",
            "DEMO_ADMIN_PASSWORD": "TestAdminPassword123!",
            "AUTO_SEED_DEMO": "0",
        }
    )
    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def seeded_app(app):
    seed_database(app, reset=True)
    return app


@pytest.fixture()
def client(seeded_app):
    return seeded_app.test_client()


@pytest.fixture()
def admin_client(seeded_app):
    test_client = seeded_app.test_client()
    response = test_client.post(
        "/login",
        data={
            "email": seeded_app.config["DEMO_ADMIN_EMAIL"],
            "password": seeded_app.config["DEMO_ADMIN_PASSWORD"],
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    return test_client
