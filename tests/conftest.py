from __future__ import annotations

from pathlib import Path

import pytest

from axion.config import Settings
from axion.pipeline.seed import seed_database


@pytest.fixture()
def seeded_env(tmp_path: Path) -> Settings:
    settings = Settings(
        db_path=tmp_path / "instance" / "test.db",
        export_dir=tmp_path / "reports",
        snapshot_path=tmp_path / "web" / "analytics_snapshot.json",
        sample_dir=tmp_path / "samples",
        web_dist=tmp_path / "web_dist_missing",
        auto_seed_demo=True,
    )
    seed_database(settings.db_path, reset=True, seed=42, sample_dir=settings.sample_dir)
    return settings
