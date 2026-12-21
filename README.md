# Axion Store

[![CI](https://github.com/JulianoJul/axion-store/actions/workflows/ci.yml/badge.svg)](https://github.com/JulianoJul/axion-store/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-174af0.svg)](./LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-151a27.svg)](./pyproject.toml)

**PC hardware e-commerce analytics, CSV/XLSX data-cleaning workbench, FastAPI backend, deterministic evals, and read-only MCP server.**

![Axion Store overview in light mode](./docs/media/overview-light.png)

- **Live Static Demo:** [axion-store.julianocardona.workers.dev](https://axion-store.julianocardona.workers.dev)
- **Portfolio:** [portfolio.julianocardona.workers.dev](https://portfolio.julianocardona.workers.dev)
- **Technical Docs:** [`DOCUMENTATION.md`](./DOCUMENTATION.md)
- **Operational Gotchas:** [`GOTCHAS.md`](./GOTCHAS.md)
- **Decision Log:** [`DECISIONS.md`](./DECISIONS.md)
- **Design System:** [`DESIGN.md`](./DESIGN.md)

> **Synthetic Data Notice:** All seeded customers (`@example.test`), orders, browsing telemetry, and sample dirty CSV/XLSX imports are 100% synthetic data generated deterministically by `uv run axion seed`.

---

## Visual Walkthrough

![Axion Store interactive workflow](./docs/media/workbench-flow.gif)

| Data Cleaning Pipeline Workbench | Dark Theme |
| --- | --- |
| ![Pipeline workbench](./docs/media/pipeline-workbench.png) | ![Dark mode overview](./docs/media/dark-mode.png) |

---

## Highlights

- **SQLite WAL Analytical Engine:** Normalized 9-table schema with strict foreign keys, CTE aggregations, and `NTILE(3)` window-function RFM customer cohorts.
- **CSV & Excel Cleaning Pipeline:** English header aliasing, date and currency normalization, composite-key deduplication, strict validation, and quarantined error exports in both Python (`openpyxl`) and browser TypeScript.
- **Formatted Exports:** One command produces 6 normalized CSV reports, a styled 6-sheet Excel workbook (`axion_executive_report.xlsx`), and a Pydantic-validated JSON snapshot.
- **Read-Only MCP Server:** Stdlib JSON-RPC 2.0 server over stdio (`axion mcp`) exposing `get_kpi_summary`, `query_products`, `get_customer_segments`, and `get_ingestion_audit` with structured error context.
- **Deterministic Eval Suite:** `axion eval` checks 8 reconciliation, schema, foreign-key, idempotency, and dirty-sample quarantine invariants.
- **Dual-Runtime Web Workbench:** Vite + strict TypeScript (`noUncheckedIndexedAccess`, `verbatimModuleSyntax`, discriminated `ViewState` union) + semantic CSS with Light/Dark themes and an English/Spanish UI toggle. Connects live to FastAPI or falls back cleanly to Cloudflare Workers Static Assets.
- **Dual Comment Mode:** `./scripts/mode.sh agent` strips prose comments/docstrings via Python `tokenize`/`ast` and TS/CSS lexers while preserving shebangs, license headers, linter/type directives, and `SAFETY:`/`INVARIANT:`/`shortcut:` markers; `./scripts/mode.sh human` restores anchored explanations losslessly.

---

## Quickstart

Requires Python 3.12+, [`uv`](https://docs.astral.sh/uv/), and Node.js 22+.

```bash
uv sync
uv run axion seed --reset
uv run axion export
uv run axion eval

cd web && npm install && npm run build && cd ..

uv run axion serve --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser.

---

## Dual Comment Mode

```bash
./scripts/mode.sh status
./scripts/mode.sh agent              # zero prose comments/docstrings for AI editing
./scripts/mode.sh check --mode agent
./scripts/mode.sh human              # restores anchored human-review explanations
./scripts/mode.sh check --mode human
./scripts/mode.sh verify-roundtrip   # non-mutating AST + anchor round-trip check
```

---

## Verification

```bash
./scripts/mode.sh check --mode human
./scripts/mode.sh verify-roundtrip
uv run mypy src scripts
uv run ruff check .
uv run pytest -v
uv run axion eval
cd web && npm run check && npm test && npm run build && npm run test:e2e
```

See [`DOCUMENTATION.md`](./DOCUMENTATION.md) for the full architecture, API table, MCP client snippet, deployment guide, and optional portfolio sync notes.

---

## License

Released under the [MIT License](./LICENSE). Copyright (c) 2026 Juliano Cardona.
