# Axion Store

**Full-stack PC hardware e-commerce platform and Python analytics suite** built with Flask, SQLAlchemy, portable SQLite/MySQL persistence, automated ETL reporting scripts, and production Docker deployment.

- **Live Analytics Demo:** [axion-store.julianocardona.workers.dev](https://axion-store.julianocardona.workers.dev)
- **Portfolio:** [portfolio.julianocardona.workers.dev](https://portfolio.julianocardona.workers.dev)
- **CI Status:** Automated Ruff linting, pytest suite, and seed/export pipeline smoke tests via GitHub Actions

> **Synthetic Data Notice:** All seeded users (`@example.test`), orders, wallet transactions, product view telemetry, and demo analytics snapshots are **100% synthetic** data generated programmatically by `scripts/seed_demo.py`. No real user data or credentials are stored in this repository.

---

## Key Features

- **Hardware Storefront & Catalog:** Multi-category PC hardware catalog (GPUs, CPUs, RAM, NVMe SSDs, Motherboards, Monitors & Peripherals) with live autocomplete search, category/subcategory filters, product zoom view, and automatic product-view event tracking.
- **Integrated Wallet & Checkout Engine:** User registration with security-question recovery, virtual wallet top-ups, transactional checkout with atomic stock deduction, wishlist management, floating cart preview, and per-user action history.
- **Admin Operations & Analytics Console:** Role-protected `/admin` dashboard and `/admin/analytics` views covering customer segmentation (`vip`, `activo`, `nuevo`, `inactivo`), category revenue breakdown, conversion funnel, abandoned cart value, low-stock alerts, and one-click CSV exports.
- **SQLite & MySQL Portability:** Runs out-of-the-box on zero-config local SQLite (`instance/axion_store.db`) while seamlessly supporting MySQL (`DATABASE_URL=mysql+pymysql://...`) via dialect-aware SQLAlchemy engine configuration.
- **Automated Python Data Scripts:**
  - `scripts/seed_demo.py` — Idempotent CLI seeder creating clean hardware catalog, synthetic shoppers, orders, wallet history, and browsing/cart events.
  - `scripts/export_analytics.py` — Standalone ETL reporting tool exporting normalized CSV reports and `analytics_snapshot.json` (which powers the live static demo).

---

## Architecture Overview

```text
axion-store/
├── app.py                        # Flask application factory (create_app), SQLAlchemy models & routes
├── scripts/
│   ├── seed_demo.py              # Idempotent synthetic catalog, user, order & view event seeder
│   └── export_analytics.py       # ETL exporter -> summary_kpis/top_products/category_metrics/user_activity CSV + JSON
├── templates/                    # Storefront, wallet, wishlist & admin analytics Jinja2 templates
├── static/                       # Responsive light/dark CSS, interactive JS & verified hardware imagery
├── demo/                         # Self-contained static analytics showcase (deployed on Cloudflare Workers)
├── tests/                        # Pytest suite (app factory, storefront, admin analytics & ETL scripts)
├── Dockerfile                    # Production Python 3.12-slim non-root Gunicorn image
├── render.yaml                   # One-click Render web service deployment manifest
└── .github/workflows/ci.yml      # Ruff + pytest + seed/export CI pipeline
```

---

## Quickstart (`uv`)

Requires Python 3.11+ and [`uv`](https://docs.astral.sh/uv/).

```bash
# 1. Install dependencies from uv.lock
uv sync

# 2. Seed local SQLite database with synthetic hardware & analytics data
uv run python scripts/seed_demo.py

# 3. Start the Flask web application
uv run python app.py
```

Open `http://localhost:5000` in your browser.

### Local Demo Admin Account

When seeded with `scripts/seed_demo.py`, a local demo administrator account is created from environment defaults (override in `.env`):

| Field | Default Value |
| --- | --- |
| Email (`DEMO_ADMIN_EMAIL`) | `admin@axionstore.demo` |
| Password (`DEMO_ADMIN_PASSWORD`) | `AxionDemo2026!` |
| Admin Dashboard | `http://localhost:5000/admin` |
| Admin Analytics | `http://localhost:5000/admin/analytics` |

---

## Data Automation Scripts

### 1. Synthetic Seeding (`scripts/seed_demo.py`)

Idempotent by default—safe to re-run without duplicating records. Pass `--reset` to rebuild tables from scratch.

```bash
uv run python scripts/seed_demo.py
uv run python scripts/seed_demo.py --reset
uv run python scripts/seed_demo.py --database-url sqlite:///instance/custom.db
```

### 2. Analytics ETL & Report Exporter (`scripts/export_analytics.py`)

Queries the active SQLite or MySQL database and generates normalized CSV datasets plus the structured JSON snapshot used by the interactive demo:

```bash
uv run python scripts/export_analytics.py --output-dir reports --demo-snapshot demo/data/analytics_snapshot.json
```

Generated artifacts:
- `reports/summary_kpis.csv` — Store-wide KPIs (revenue, AOV, active shoppers, views, conversion, cart abandonment, wallet liquidity)
- `reports/top_products.csv` — Product-level views, cart adds, units sold, revenue, stock, and conversion metrics
- `reports/category_metrics.csv` — Category revenue share, orders, conversion rate, and abandoned cart value
- `reports/user_activity.csv` — Synthetic shopper cohort activity, spend, views, and wallet balances
- `reports/analytics_snapshot.json` — Complete JSON bundle for the static analytics console (`demo/`)

---

## Configuration & Database Portability

Copy `.env.example` to `.env` to customize settings:

```bash
cp .env.example .env
```

- **Default (SQLite):** Leave `DATABASE_URL` unset to automatically use `sqlite:///instance/axion_store.db`.
- **Optional MySQL:** Set `DATABASE_URL=mysql+pymysql://<user>:<password>@<host>:3306/<database>?charset=utf8mb4`.
- **Healthcheck Endpoint:** `GET /health` returns active engine type (`sqlite` or `mysql`) along with catalog/user counts.

---

## Quality Checks & Tests

```bash
# Lint with Ruff
uv run ruff check .

# Run full pytest suite (uses isolated temporary SQLite databases)
uv run pytest -v
```

---

## Docker & Render Deployment

### Run Locally with Docker

The production container runs as a non-root user on `python:3.12-slim`, automatically seeds a local demo SQLite database when `AUTO_SEED_DEMO=1`, and serves via Gunicorn:

```bash
docker build -t axion-store .
docker run --rm -p 8000:8000 -e SECRET_KEY=replace-me axion-store
```

Then visit `http://localhost:8000` or verify `http://localhost:8000/health`.

### One-Click Render Deployment

The included `render.yaml` Blueprint deploys the Docker service directly on Render with generated secrets, `AUTO_SEED_DEMO=1`, and `/health` readiness checks.

---

## License

Built by [Juliano Cardona](https://github.com/JulianoJul) for portfolio demonstration and software engineering showcase purposes.
