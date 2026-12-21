# Axion Store v2.1 Complete Technical Documentation

Single unified technical reference for **Axion Store v2.1**, designed so both human reviewers and AI coding agents can read and update the entire system from one place.

- **Repository:** `https://github.com/JulianoJul/axion-store`
- **Live Demo:** `https://axion-store.julianocardona.workers.dev`
- **Architecture History:** See [`DECISIONS.md`](./DECISIONS.md)
- **Operational Gotchas:** See [`GOTCHAS.md`](./GOTCHAS.md)
- **Visual System:** See [`DESIGN.md`](./DESIGN.md)
- **Agent Contract:** See [`AGENTS.md`](./AGENTS.md)

---

## 1. System Architecture

Axion Store v2.1 is a modular Python data-operations engine with a FastAPI backend, zero-dependency read-only MCP server, deterministic data-quality evals, Playwright E2E suite, and an editorial-technical TypeScript web workbench.

```text
axion-store/
├── src/axion/
│   ├── __init__.py            # Package version (2.1.0)
│   ├── config.py              # Environment-backed Settings dataclass
│   ├── db.py                  # SQLite WAL connection factory, schema DDL, transactions
│   ├── schemas.py             # Strict Pydantic v2 data & API contracts
│   ├── cli.py                 # Unified CLI (`axion seed|ingest|export|eval|serve|mcp`)
│   ├── mcp_server.py          # Stdlib JSON-RPC 2.0 read-only MCP server over stdio
│   ├── api/app.py             # FastAPI factory, REST endpoints, SPA static fallback
│   └── pipeline/
│       ├── seed.py            # Deterministic synthetic seeder + messy CSV/XLSX samples
│       ├── ingest.py          # CSV/XLSX normalizer, deduplicator & quarantine engine
│       ├── analytics.py       # SQLite CTE & window-function analytical builder
│       ├── export.py          # 6 CSVs + styled multi-sheet XLSX + JSON snapshot
│       └── evals.py           # 8 deterministic reconciliation & quality evaluations
├── web/                       # Vite + strict TypeScript + semantic CSS workbench
│   ├── index.html             # Accessible landmarks, skip link, native <dialog>
│   ├── playwright.config.ts   # Chromium E2E configuration (static preview server)
│   ├── scripts/capture-media.mjs # Automated screenshot/GIF generator -> docs/media/
│   ├── tests/e2e/             # Playwright end-to-end tests
│   ├── public/img/            # Preserved verified .webp product photos & logo.webp
│   ├── public/data/           # Generated analytics_snapshot.json for static hosting
│   └── src/
│       ├── styles/            # tokens.css (Light & Dark WCAG AA) + app.css
│       ├── types.ts           # Strict TypeScript interfaces matching Pydantic models
│       ├── i18n.ts            # Bilingual EN/ES UI dictionaries and lookup helper
│       ├── cleaner.ts         # Browser-side RFC-4180 CSV cleaner (mirrors Python engine)
│       ├── csv.ts             # RFC-4180 serializer and download helper
│       ├── charts.ts          # Keyboard-accessible inline SVG bar chart & category ledger
│       ├── main.ts            # Dual-runtime controller with discriminated ViewState union
│       ├── cleaner.test.ts    # Vitest cleaner/CSV unit tests
│       └── i18n.test.ts       # Vitest EN/ES key parity and zero-em-dash tests
├── docs/media/                # Automated Playwright screenshots and workflow GIF
├── scripts/
│   ├── code_mode.py           # Lossless AST/lexer dual comment-mode switcher
│   └── mode.sh                # Wrapper (`agent|human|status|check|verify-roundtrip`)
├── .code-mode/
│   ├── state.json             # Active mode ("agent" or "human")
│   └── human-comments.json    # Anchored human-review comments & docstrings
├── tests/                     # pytest suite (pipeline, API, MCP, code_mode round-trip)
├── data/samples/              # Generated messy_orders_sample.{csv,xlsx}
├── .agents/skills/            # Project-local agent workflow skill
└── .github/workflows/         # CI, Cloudflare Workers deploy, and Release workflows
```

---

## 2. Database Schema (SQLite v2)

Connections enable `PRAGMA journal_mode=WAL;`, `PRAGMA foreign_keys=ON;`, and `PRAGMA synchronous=NORMAL;`. Schema version is tracked via `PRAGMA user_version=2`.

| Table | Purpose | Key Constraints |
| --- | --- | --- |
| `categories` | Hardware categories (6 seeded) | `slug UNIQUE` |
| `products` | SKU catalog, pricing, cost, reorder thresholds | `sku UNIQUE`, FK `category_id`, non-negative `CHECK` |
| `customers` | Synthetic shoppers (`@example.test`) | `email UNIQUE` |
| `orders` | Order headers (`paid`, `pending`, `cancelled`) | `order_code UNIQUE`, FK `customer_id` |
| `order_items` | Order line items linked to products | FK `order_id CASCADE`, FK `product_id RESTRICT`, `quantity > 0` |
| `product_views` | Browse telemetry (authenticated or anonymous) | FK `product_id CASCADE`, nullable `customer_id SET NULL` |
| `cart_events` | Cart funnel (`add`, `remove`, `checkout`, `abandon`) | FK `customer_id`, FK `product_id` |
| `ingestion_runs` | Audit ledger of every CSV/XLSX import | SHA-256 hash, accepted/dedup/rejected counts |
| `audit_log` | Structured JSON event trail | `entity_type`, `entity_id`, `action`, `detail_json` |

---

## 3. ETL Cleaning, Deduplication, and Quarantine Rules

Implemented identically in `src/axion/pipeline/ingest.py` (supports `.csv` and `.xlsx` via `openpyxl`) and `web/src/cleaner.ts` (supports `.csv` directly in static browser hosting):

1. **Header Aliasing:** Normalizes casing, spacing, punctuation, and common English aliases (`Order ID` -> `order_code`, `order date` -> `order_date`, `PRODUCT SKU` -> `sku`, `Qty` -> `quantity`, `Unit Price` -> `unit_price`, etc.).
2. **Date Normalization:** Accepts `YYYY-MM-DD`, `MM/DD/YYYY`, `YYYY/MM/DD`, `DD-MM-YYYY`, and ISO timestamps; rejects invalid calendar dates (e.g., `not-a-date`).
3. **Monetary Parsing:** Strips `$`, commas, and surrounding whitespace; rejects negative values; clamps line discount at line gross total.
4. **Validation & Quarantine:** Rejects missing order codes, invalid emails, unknown SKUs, non-integer or `<= 0` quantities, and unsupported statuses. Rejected rows are preserved with exact `row_number`, `field`, `reason`, and `raw_values`, and persisted to `reports/quarantine/quarantine_<name>.csv` on live writes.
5. **Deduplication:** Composite key `(order_code, sku, customer_email)` collapses repeated exports even when formatting or date representation differs. Live database ingestion is also idempotent on `order_code`.

The deterministic sample dataset (`data/samples/messy_orders_sample.{csv,xlsx}`) contains **12 rows**: **6 accepted**, **2 deduplicated**, and **4 quarantined** (invalid email, unknown SKU, negative quantity, unrecognized date).

---

## 4. Analytical Engine & SQL Metrics

`src/axion/pipeline/analytics.py` executes SQLite CTE and window-function queries (`NTILE(3) OVER (ORDER BY total_spend)`, `JULIANDAY` recency calculations) anchored to the latest event date in the database so historical snapshots remain readable:

- **Store KPIs:** Net revenue (`orders.total` excluding cancelled), gross profit, gross margin %, AOV, orders, units sold, active shoppers, total views, view-to-cart %, cart-to-order %, abandoned carts/value, low-stock and critical-stock SKUs.
- **Inventory Risk:** `critical` when `stock_qty <= max(3, reorder_point // 2)`, `low` when `stock_qty <= reorder_point`, otherwise `healthy`. Computes `days_of_cover` from 30-day unit velocity.
- **Customer RFM Cohorts:** `new` (0 orders), `vip` (`>= 4` orders or top monetary tertile with spend `>= $1,800` and recency `<= 20` days), `inactive` (recency `> 21` days), and `active` (remaining buyers).

All outputs validate strictly against Pydantic `AnalyticsSnapshot`.

---

## 5. CLI Commands

```bash
uv sync
uv run axion seed --reset
uv run axion ingest data/samples/messy_orders_sample.csv --dry-run
uv run axion export
uv run axion eval
uv run axion serve --host 127.0.0.1 --port 8000
uv run axion mcp
```

Environment variables (see `.env.example`): `AXION_DB_PATH`, `AXION_EXPORT_DIR`, `AXION_SNAPSHOT_PATH`, `AXION_SAMPLE_DIR`, `AXION_WEB_DIST`, `AXION_CORS_ORIGINS`, `AUTO_SEED_DEMO`.

---

## 6. REST API Endpoints (`FastAPI`)

| Method & Path | Description |
| --- | --- |
| `GET /health` | Readiness probe returning engine, schema version, and table counts |
| `GET /api/v1/snapshot` | Full `AnalyticsSnapshot` JSON payload |
| `GET /api/v1/products` | Filter/sort products (`q`, `category`, `stock_status`, `sort`) |
| `GET /api/v1/customers` | Segment breakdown and accounts (`segment`) |
| `GET /api/v1/audit` | Recent `ingestion_runs` and `audit_log` entries |
| `GET /api/v1/export/{report}.csv` | Stream live CSV (`summary_kpis`, `top_products`, `category_metrics`, `customer_rfm`, `daily_trend`, `ingestion_audit`) |
| `GET /api/v1/sample-messy.csv` | Download the built-in messy sample CSV |
| `POST /api/v1/ingest?dry_run=true` | Validate or ingest uploaded `.csv`/`.xlsx` file (5 MB cap) |

When `web/dist/` exists, FastAPI serves the built SPA at `/` with path-traversal protection.

---

## 7. Read-Only MCP Server (`axion mcp`)

Zero-extra-dependency JSON-RPC 2.0 server over stdio supporting `initialize`, `ping`, `tools/list`, and `tools/call`.

| Tool | Description |
| --- | --- |
| `get_kpi_summary` | Store KPIs and snapshot metadata |
| `query_products` | Filter products by `category`, `stock_status`, and `limit` |
| `get_customer_segments` | RFM segment summary and filtered customer rows |
| `get_ingestion_audit` | Recent ingestion runs with read/accepted/dedup/rejected counts |

Example client configuration snippet:

```json
{
  "mcpServers": {
    "axion-store": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/axionstore", "axion", "mcp"]
    }
  }
}
```

---

## 8. Dual Comment-Mode System (`scripts/code_mode.py`)

Prevents AI agents from trusting stale or misleading prose comments instead of reading source code, while keeping GitHub commits readable for human reviewers.

- **`agent` mode (for AI editing):** Strips prose comments and docstrings across `src/`, `web/src/`, `tests/`, and `scripts/` (`.py` via `tokenize` + `ast`; `.ts` via state-machine lexer preserving strings, template literals, and regexes; `.css` via `/* ... */`-only lexer preserving `#` hex colors and ID selectors). Preserves line-1 shebangs, license headers (`SPDX-License-Identifier:`, `Copyright`), linter/type/compiler directives (`# type: ignore`, `# noqa`, `# pyright:`, `# pragma:`, `// @ts-expect-error`, `// @ts-ignore`, `/// <reference`, `/* eslint-disable`, `/* c8 ignore`), and critical invariant markers (`SAFETY:`, `INVARIANT:`, `shortcut:`).
- **`human` mode (for review & GitHub):** Restores concise *why* comments from `.code-mode/human-comments.json` using deterministic anchor matching (idempotent; repeated runs do not duplicate comments).

Commands:

```bash
./scripts/mode.sh status
./scripts/mode.sh agent
./scripts/mode.sh check --mode agent
./scripts/mode.sh human
./scripts/mode.sh check --mode human
./scripts/mode.sh verify-roundtrip
```

Always switch to `agent` before editing source code, run `check --mode agent` + tests, then switch to `human` and run `check --mode human` before committing or pushing.

---

## 9. Deterministic Eval Suite (`axion eval`)

Verifies 8 invariants and exits non-zero on failure:
1. `snapshot_schema_valid`
2. `kpi_revenue_matches_orders`
3. `product_revenue_reconciles`
4. `zero_foreign_key_violations`
5. `non_negative_inventory`
6. `cleaner_catches_planted_duplicates`
7. `cleaner_quarantines_invalid_rows`
8. `seed_is_idempotent`

---

## 10. Frontend Dual-Runtime & Exports

The Vite + TypeScript frontend (`web/`) runs identically in two modes:
- **Live FastAPI mode:** Detects `/api/v1/snapshot` (verifying `application/json` and expected schema keys) within 2.2s, runs dry-run or live commit (`Commit to SQLite`) `.csv`/`.xlsx` ingestion through FastAPI, refreshes KPIs and audit logs in place, and labels the header `Live FastAPI`.
- **Static Snapshot mode:** Falls back cleanly to `/data/analytics_snapshot.json` for Cloudflare Workers Static Assets, runs the browser-side CSV cleaning engine (`web/src/cleaner.ts`), and labels the header `Static snapshot`.

Generated export artifacts from `uv run axion export` (written to `reports/`):
- `summary_kpis.csv`, `top_products.csv`, `category_metrics.csv`, `customer_rfm.csv`, `daily_trend.csv`, `ingestion_audit.csv`
- `axion_executive_report.xlsx` (6 styled sheets with frozen headers, auto-fit widths, and currency/percentage formats)
- `analytics_snapshot.json` (also synced to `web/public/data/analytics_snapshot.json`)

---

## 11. Verification & Deployment

Local verification sequence:

```bash
./scripts/mode.sh check --mode human
./scripts/mode.sh verify-roundtrip
uv run mypy src scripts
uv run ruff check .
uv run pytest -v
uv run axion eval
cd web && npm run check && npm test && npm run build && npm run test:e2e
```

Deployment targets:
- **Cloudflare Workers Static Assets:** `web/cloudflare.config.ts` serves `web/dist/` (deployed automatically via `npx cf deploy ./dist` in `.github/workflows/deploy-cloudflare.yml` when `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` secrets are configured).
- **Docker / Render:** Multi-stage `Dockerfile` builds `web/dist/`, installs Python dependencies via `uv`, seeds synthetic data on startup if absent, and runs `uvicorn` as a non-root user behind `/health`. `render.yaml` declares the Render web service blueprint.
- **GitHub Releases:** Pushing a tag `v*` triggers `.github/workflows/release.yml`, which verifies tests/evals, builds artifacts, and publishes a release bundle (`axion_executive_report.xlsx` and `analytics_snapshot.json`).

---

## 12. Optional Sync Notes for Portfolio & CV (Not Auto-Modified)

Once you review and push v2.1 to GitHub, consider updating these external files in `/home/user/Documentos/projects/cv/`:
- `portfolio/src/data/projects/axion-store.yaml`: update stack tags from `[Python, Flask, SQLAlchemy, SQLite, Docker]` to `[Python, FastAPI, SQLite, TypeScript, MCP]`.
- `portfolio/src/content/case-studies/axion-store-data.mdx` and `axion-store-automation.mdx`: highlight the CSV/XLSX quarantine workbench, formatted Excel export, deterministic evals, and dual comment-mode tooling.
- `job-search-ops/cv_personal/cv.yaml`: add FastAPI, Pydantic v2, OpenPyXL, MCP, and evals under the `axion_store` project entry if targeting Applied AI / Data Automation roles.
