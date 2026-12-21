"""Unified CLI entry point for seeding, cleaning, exporting, evaluating, serving, and MCP stdio."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import uvicorn

from axion.api.app import create_app
from axion.config import Settings
from axion.mcp_server import serve_stdio
from axion.pipeline.evals import run_evals
from axion.pipeline.export import export_all
from axion.pipeline.ingest import ingest_file
from axion.pipeline.seed import seed_database


def main(argv: list[str] | None = None) -> int:
    settings = Settings.from_env()
    parser = argparse.ArgumentParser(prog="axion", description="Axion Store CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    seed_p = sub.add_parser("seed", help="Seed synthetic PC hardware e-commerce data")
    seed_p.add_argument("--db", type=Path, default=settings.db_path)
    seed_p.add_argument("--sample-dir", type=Path, default=settings.sample_dir)
    seed_p.add_argument("--seed", type=int, default=42)
    seed_p.add_argument("--reset", action="store_true")

    ingest_p = sub.add_parser("ingest", help="Clean, validate, and ingest a CSV or XLSX order file")
    ingest_p.add_argument("file", type=Path)
    ingest_p.add_argument("--db", type=Path, default=settings.db_path)
    ingest_p.add_argument("--dry-run", action="store_true")
    ingest_p.add_argument("--quarantine-dir", type=Path, default=settings.export_dir / "quarantine")

    export_p = sub.add_parser("export", help="Export normalized CSVs, executive XLSX, and JSON snapshot")
    export_p.add_argument("--db", type=Path, default=settings.db_path)
    export_p.add_argument("--output-dir", type=Path, default=settings.export_dir)
    export_p.add_argument("--snapshot-path", type=Path, default=settings.snapshot_path)

    eval_p = sub.add_parser("eval", help="Run deterministic data quality and reconciliation evals")
    eval_p.add_argument("--db", type=Path, default=settings.db_path)
    eval_p.add_argument("--json", action="store_true")

    serve_p = sub.add_parser("serve", help="Run the FastAPI backend and bundled web workbench")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=8000)

    mcp_p = sub.add_parser("mcp", help="Run read-only JSON-RPC 2.0 MCP server over stdio")
    mcp_p.add_argument("--db", type=Path, default=settings.db_path)

    args = parser.parse_args(argv)

    if args.command == "seed":
        result = seed_database(args.db, reset=args.reset, seed=args.seed, sample_dir=args.sample_dir)
        print(json.dumps(result, indent=2))
        return 0

    if args.command == "ingest":
        report = ingest_file(args.db, args.file, dry_run=args.dry_run, quarantine_dir=args.quarantine_dir)
        print(json.dumps(report.model_dump(), indent=2))
        return 0

    if args.command == "export":
        written = export_all(args.db, args.output_dir, snapshot_path=args.snapshot_path)
        print(json.dumps(written, indent=2))
        return 0

    if args.command == "eval":
        eval_report = run_evals(args.db)
        if args.json:
            print(json.dumps(eval_report.model_dump(), indent=2))
        else:
            for check in eval_report.checks:
                marker = "PASS" if check.passed else "FAIL"
                print(f"[{marker}] {check.name}: {check.detail}")
            print(f"Summary: {eval_report.passed_checks}/{eval_report.total_checks} checks passed.")
        return 0 if eval_report.passed else 1

    if args.command == "serve":
        app = create_app(settings)
        uvicorn.run(app, host=args.host, port=args.port)
        return 0

    if args.command == "mcp":
        if not args.db.exists():
            seed_database(args.db, reset=False, sample_dir=settings.sample_dir)
        serve_stdio(args.db)
        return 0

    return 1

if __name__ == "__main__":
    sys.exit(main())
