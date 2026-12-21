# Changelog

All notable changes to Axion Store are documented in this file.

## [2.1.0] - 2026-12-20

### Added
- `scripts/code_mode.py`: preserve shebangs, license headers, linter/type/compiler directives, and `SAFETY:`/`INVARIANT:`/`shortcut:` markers in `agent` mode; add non-mutating `verify-roundtrip` subcommand.
- Strict `mypy` configuration in `pyproject.toml` (`disallow_untyped_defs = true`, `check_untyped_defs = true`, `warn_unused_ignores = true`).
- Playwright E2E suite (`web/tests/e2e/workbench.spec.ts`) covering static boot, theme/language persistence, SVG chart keyboard readout, catalog filtering/sorting/dialog focus restoration, RFM cohort tabs, CSV cleaning `12/6/2/4` downloads, and responsive overflow checks.
- Automated visual media capture script (`web/scripts/capture-media.mjs`) producing `docs/media/overview-light.png`, `pipeline-workbench.png`, `dark-mode.png`, and `workbench-flow.gif`.
- `GOTCHAS.md` documenting repository-specific operational constraints.

### Changed
- Fixed `AUTO_SEED_DEMO=0` in `src/axion/api/app.py` to initialize an empty SQLite schema rather than seeding synthetic rows.
- Added structured error context (`operation`, `tool`, `error`) to `src/axion/mcp_server.py`.
- Enabled `noUncheckedIndexedAccess` and `verbatimModuleSyntax` in `web/tsconfig.json`.
- Refactored `web/src/main.ts` to an explicit discriminated `ViewState` union (`loading` | `error` | `ready`) and replaced silent returns in `refreshLiveSnapshot()` with explicit errors.
- Fixed theme persistence initialization order in `web/src/main.ts` (`initTheme()` before `initLocale()`) caught by Playwright E2E so saved dark theme is not overwritten on reload.
- Streamlined `AGENTS.md` and updated `DECISIONS.md` to `Context -> Decision -> Consequences -> Date/Time` format.
- Updated `.github/workflows/ci.yml` to run `mypy`, `verify-roundtrip`, and Playwright Chromium E2E tests.

## [2.0.0] - 2026-12-19

### Added
- Modular Python >=3.12 package under `src/axion/` with FastAPI REST API, unified CLI (`axion`), and Pydantic v2 contracts.
- SQLite WAL schema v2 with 9 normalized tables, strict foreign keys, CTE aggregations, and `NTILE(3)` RFM segmentation.
- CSV and XLSX ingestion, English header aliasing, date/currency normalization, deduplication, and quarantine exports (`openpyxl`).
- Styled 6-sheet executive Excel export (`axion_executive_report.xlsx`), 6 normalized CSV exports, and validated `analytics_snapshot.json`.
- Zero-extra-dependency read-only JSON-RPC 2.0 MCP server (`axion mcp`) with 4 analytical tools.
- Deterministic 8-check evaluation suite (`axion eval`).
- Editorial-technical Vite + TypeScript frontend (`web/`) with Light and Dark themes, English/Spanish UI language toggle, interactive 30-day SVG chart, searchable catalog, product `<dialog>` modal, RFM cohort filter, and dual-runtime CSV Cleaning Workbench with live SQLite commit.
- Lossless dual comment-mode switcher (`scripts/code_mode.py`, `scripts/mode.sh`, `.code-mode/`).
- Unified `DOCUMENTATION.md`, timestamped `DECISIONS.md`, `DESIGN.md`, `AGENTS.md`, and `.agents/skills/axion-workflow/SKILL.md`.
- MIT `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, issue/PR templates, `wrangler.jsonc`, multi-stage `Dockerfile`, `render.yaml`, and GitHub Actions workflows for CI, Cloudflare Workers deploy, and tagged Releases.

### Removed
- Legacy monolithic Flask `app.py`, Jinja2 `templates/`, and old `static/`/`demo/` bundles (preserved verified `.webp` images under `web/public/img/`).

## [1.2.0] - 2026-12-04
- Previous Flask/SQLAlchemy platform with synthetic demo seeder, static analytics showcase, and Docker deployment.
