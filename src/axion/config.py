"""Environment-backed runtime configuration for Axion Store v2.0."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent

# Restrict defaults to local Vite and FastAPI origins until explicitly configured via env.
def _parse_cors(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return ("http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:8000", "http://127.0.0.1:8000")
    return tuple(item.strip() for item in raw.split(",") if item.strip())

@dataclass(frozen=True)
class Settings:
    db_path: Path = Path("instance/axion.db")
    export_dir: Path = Path("reports")
    snapshot_path: Path = Path("web/public/data/analytics_snapshot.json")
    sample_dir: Path = Path("data/samples")
    web_dist: Path = Path("web/dist")
    cors_origins: tuple[str, ...] = field(default_factory=lambda: _parse_cors(None))
    auto_seed_demo: bool = True

    @classmethod
    def from_env(cls, root: Path | None = None) -> Settings:
        base = root or ROOT_DIR

        def _resolve(env_name: str, default_rel: str) -> Path:
            raw = os.getenv(env_name)
            path = Path(raw) if raw else Path(default_rel)
            return path if path.is_absolute() else base / path

        auto_seed_raw = os.getenv("AUTO_SEED_DEMO", "1").strip().lower()
        return cls(
            db_path=_resolve("AXION_DB_PATH", "instance/axion.db"),
            export_dir=_resolve("AXION_EXPORT_DIR", "reports"),
            snapshot_path=_resolve("AXION_SNAPSHOT_PATH", "web/public/data/analytics_snapshot.json"),
            sample_dir=_resolve("AXION_SAMPLE_DIR", "data/samples"),
            web_dist=_resolve("AXION_WEB_DIST", "web/dist"),
            cors_origins=_parse_cors(os.getenv("AXION_CORS_ORIGINS")),
            auto_seed_demo=auto_seed_raw not in ("0", "false", "no"),
        )
