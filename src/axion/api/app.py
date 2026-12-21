"""FastAPI application factory serving analytics endpoints, CSV/XLSX dry-run ingest, and built web assets."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from axion import __version__
from axion.config import Settings
from axion.db import get_schema_version, get_table_counts, init_schema, session
from axion.pipeline.analytics import build_analytics_snapshot
from axion.pipeline.export import REPORT_NAMES, render_csv_string, snapshot_tables
from axion.pipeline.ingest import ingest_bytes
from axion.pipeline.seed import build_messy_sample_csv, seed_database


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if not cfg.db_path.exists():
            if cfg.auto_seed_demo:
                seed_database(cfg.db_path, reset=False, sample_dir=cfg.sample_dir)
            else:
                init_schema(cfg.db_path, reset=False)
        yield

    app = FastAPI(
        title="Axion Store API",
        version=__version__,
        description="E-commerce analytics, CSV/XLSX data-cleaning pipeline, and audit API.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    app.state.settings = cfg

    @app.get("/health")
    def health() -> dict[str, Any]:
        if not cfg.db_path.exists():
            if cfg.auto_seed_demo:
                seed_database(cfg.db_path, reset=False, sample_dir=cfg.sample_dir)
            else:
                init_schema(cfg.db_path, reset=False)
        return {
            "status": "ok",
            "version": __version__,
            "database_engine": "sqlite",
            "schema_version": get_schema_version(cfg.db_path),
            "counts": get_table_counts(cfg.db_path),
        }

    @app.get("/api/v1/snapshot")
    def get_snapshot() -> dict[str, Any]:
        return build_analytics_snapshot(cfg.db_path).model_dump()

    @app.get("/api/v1/products")
    def list_products(
        q: str = Query(default=""),
        category: str = Query(default=""),
        stock_status: str = Query(default=""),
        sort: str = Query(default="revenue_desc"),
    ) -> dict[str, Any]:
        items = build_analytics_snapshot(cfg.db_path).products
        query = q.strip().lower()
        if query:
            items = [
                p
                for p in items
                if query in p.name.lower() or query in p.sku.lower() or query in p.subcategory.lower()
            ]
        if category and category != "all":
            items = [p for p in items if p.category_slug == category]
        if stock_status and stock_status != "all":
            items = [p for p in items if p.stock_status == stock_status]

        sort_map = {
            "revenue_desc": (lambda p: p.revenue, True),
            "views_desc": (lambda p: p.views, True),
            "conversion_desc": (lambda p: p.conversion_pct, True),
            "stock_asc": (lambda p: p.stock_qty, False),
            "price_desc": (lambda p: p.unit_price, True),
            "price_asc": (lambda p: p.unit_price, False),
            "name_asc": (lambda p: p.name.lower(), False),
        }
        key_fn, reverse = sort_map.get(sort, (lambda p: p.revenue, True))
        items = sorted(items, key=key_fn, reverse=reverse)
        return {"count": len(items), "items": [p.model_dump() for p in items]}

    @app.get("/api/v1/customers")
    def list_customers(segment: str = Query(default="all")) -> dict[str, Any]:
        snap = build_analytics_snapshot(cfg.db_path)
        items = snap.customers
        if segment and segment != "all":
            items = [c for c in items if c.segment == segment]
        return {
            "count": len(items),
            "segments": [s.model_dump() for s in snap.segments],
            "items": [c.model_dump() for c in items],
        }

    @app.get("/api/v1/audit")
    def get_audit() -> dict[str, Any]:
        snap = build_analytics_snapshot(cfg.db_path)
        with session(cfg.db_path) as conn:
            logs = [
                dict(row)
                for row in conn.execute(
                    "SELECT id, entity_type, entity_id, action, detail_json, created_at FROM audit_log ORDER BY id DESC LIMIT 50"
                ).fetchall()
            ]
        return {
            "ingestion_runs": [r.model_dump() for r in snap.ingestion_runs],
            "audit_log": logs,
        }

    @app.get("/api/v1/export/{report_name}.csv")
    def export_report_csv(report_name: str) -> Response:
        if report_name not in REPORT_NAMES:
            raise HTTPException(status_code=404, detail=f"Unknown report '{report_name}'.")
        snap = build_analytics_snapshot(cfg.db_path)
        headers, rows = snapshot_tables(snap)[report_name]
        csv_body = render_csv_string(headers, rows)
        return Response(
            content=csv_body,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{report_name}.csv"'},
        )

    @app.get("/api/v1/sample-messy.csv")
    def sample_messy_csv() -> PlainTextResponse:
        return PlainTextResponse(
            content=build_messy_sample_csv(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="messy_orders_sample.csv"'},
        )

    @app.post("/api/v1/ingest")
    async def ingest_upload(
        file: Annotated[UploadFile, File()],
        dry_run: bool = Query(default=True),
    ) -> dict[str, Any]:
        filename = Path(file.filename or "upload.csv").name
        suffix = Path(filename).suffix.lower()
        if suffix not in (".csv", ".xlsx"):
            raise HTTPException(status_code=400, detail="Only .csv and .xlsx files are supported.")
        data = await file.read()
        if not data:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        # Bound upload memory footprint to 5 MB for predictable container operation.
        if len(data) > 5 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds the 5 MB limit.")
        try:
            report = ingest_bytes(
                db_path=cfg.db_path,
                filename=filename,
                data=data,
                dry_run=dry_run,
                quarantine_dir=cfg.export_dir / "quarantine",
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return report.model_dump()

    web_dist = cfg.web_dist
    if web_dist.exists():
        assets_dir = web_dist / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")
        img_dir = web_dist / "img"
        if img_dir.exists():
            app.mount("/img", StaticFiles(directory=str(img_dir)), name="img")
        data_dir = web_dist / "data"
        if data_dir.exists():
            app.mount("/data", StaticFiles(directory=str(data_dir)), name="data")

        @app.get("/")
        def serve_index() -> FileResponse:
            return FileResponse(web_dist / "index.html")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API endpoint not found.")
            candidate = (web_dist / full_path).resolve()
            # Guard static SPA file resolution against path traversal outside web/dist.
            if candidate.is_file() and str(candidate).startswith(str(web_dist.resolve())):
                return FileResponse(candidate)
            return FileResponse(web_dist / "index.html")

    return app
