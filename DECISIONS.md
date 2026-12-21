# Architectural Decision Log

Chronological record of architectural, tooling, and design decisions for Axion Store (timestamps in UTC-4).

---

## ADR-001: Modular FastAPI + SQLite WAL + Vite/TypeScript Architecture
- **Context:** The original monolithic Flask/Jinja2 storefront bundled UI, queries, and templates into a single 150 KB file with limited testability and no structured ETL or AI-tool integration.
- **Decision:** Rebuild as a modular Python >=3.12 package (`src/axion/`), FastAPI REST API, SQLite WAL schema v2, OpenPyXL Excel tooling, read-only JSON-RPC 2.0 MCP server, deterministic eval suite, and zero-framework Vite + strict TypeScript frontend (`web/`).
- **Consequences:** Clear separation of concerns, sub-second Vite builds, strict Pydantic/TypeScript contracts, and direct alignment with data analytics and automation workflows. External portfolio entries should reference the updated stack manually when ready.
- **Date/Time:** 2026-12-19 23:44 UTC-4

## ADR-002: Lossless Dual Comment-Mode Switcher (`agent` vs `human`)
- **Context:** AI coding agents can rely on stale prose comments instead of reading executable code, while human reviewers benefit from concise *why* explanations. Maintaining two branches drifts quickly, and naive regex stripping corrupts URLs, regexes, templates, and hex colors.
- **Decision:** Maintain `scripts/code_mode.py` + `scripts/mode.sh` backed by `.code-mode/state.json` and `.code-mode/human-comments.json`, using Python `tokenize`/`ast` and dedicated TS/CSS state-machine lexers inside a single branch.
- **Consequences:** Agents edit in `agent` mode with zero prose comments/docstrings; GitHub and reviewers receive `human` mode with verified anchored explanations. Signature changes require matching updates in `.code-mode/human-comments.json`.
- **Date/Time:** 2026-12-19 23:45 UTC-4

## ADR-003: Zero-Extra-Dependency Read-Only MCP Server over Stdio
- **Context:** External AI assistants benefit from inspecting KPIs, product risk, RFM cohorts, and ingestion audits without gaining write access or pulling in heavy SDK dependencies.
- **Decision:** Implement `src/axion/mcp_server.py` using only Python stdlib JSON-RPC 2.0 over stdio with 4 read-only tools (`get_kpi_summary`, `query_products`, `get_customer_segments`, `get_ingestion_audit`).
- **Consequences:** Minimal attack surface, zero SDK churn, and least-privilege access to store analytics.
- **Date/Time:** 2026-12-19 23:46 UTC-4

## ADR-004: Dual-Runtime Frontend (Live FastAPI + Static Cloudflare Snapshot)
- **Context:** Static hosting on Cloudflare Workers is fast and free, while local and containerized deployments offer live SQLite mutations and server-side OpenPyXL `.xlsx` parsing.
- **Decision:** Probe `/api/v1/snapshot` on startup with a 2.2s timeout and `Content-Type`/schema checks; use `Live FastAPI` when reachable, otherwise load `/data/analytics_snapshot.json` with a client-side RFC-4180 CSV cleaner (`web/src/cleaner.ts`).
- **Consequences:** Both hosting models work cleanly from one frontend bundle; CSV dry-run validation works everywhere, while `.xlsx` parsing and SQLite commits remain gated to `Live FastAPI`.
- **Date/Time:** 2026-12-19 23:47 UTC-4

## ADR-005: Editorial-Technical Visual System with Verified Existing Assets
- **Context:** The workbench needs high readability, WCAG AA contrast in Light and Dark modes, and zero unverified imagery or heavy charting bundles.
- **Decision:** Adopt editorial-technical tokens (`#f8fafc` canvas, `#151a27` ink, `#174af0` cobalt accent, system sans stack, `tabular-nums`, numbered sections `01 /` to `05 /`) and reuse the 11 verified `.webp` images under `web/public/img/`.
- **Consequences:** Lightweight bundle (~45 KB JS), crisp inline SVG charts with keyboard navigation, and consistent visual alignment with the portfolio brand.
- **Date/Time:** 2026-12-19 23:47 UTC-4

## ADR-006: Tiered Model Routing Policy in `AGENTS.md`
- **Context:** Different task complexities require different reasoning capacity; running every formatting or triage step on the heaviest model wastes quota.
- **Decision:** Record explicit model routing guidelines in `AGENTS.md` (`Gemini Helium (High/XHigh)` for simple/triage, `Gemini Neon (Medium)` for standard features/tests/docs, `Gemini Neon (High)` for complex architecture/debugging/evals).
- **Consequences:** Consistent execution efficiency and predictable task routing.
- **Date/Time:** 2026-12-19 23:48 UTC-4

## ADR-007: Live Commit Ingest, Container Smoke CI, and Automated Releases
- **Context:** Pre-release audits caught a job-level `secrets` expression issue in `deploy-cloudflare.yml`, missing container CI checks, missing keyboard focus rings on SVG bars, and unguarded SPA HTML responses.
- **Decision:** Replace job-level secret guards with a `check-secrets` output step, add a `container-smoke` CI job, invoke `/app/.venv/bin/axion` directly in `Dockerfile`, add `:focus-visible` + `Enter`/`Space` chart controls, add `#commitIngestBtn` for live SQLite commits, and enforce release automation on `v*` tags.
- **Consequences:** Deterministic behavior across both static hosting and containerized FastAPI deployments, verified automatically on every push and release tag.
- **Date/Time:** 2026-12-20 00:12 UTC-4

## ADR-008: Bilingual EN/ES Web Interface with Key-Parity Tests
- **Context:** Visitors to the interactive web workbench may prefer either English or Spanish when inspecting KPIs, filters, and cleaning reports.
- **Decision:** Isolate UI copy in `web/src/i18n.ts` (`EN` default, optional `ES` toggle persisted in `localStorage`) and enforce dictionary key parity and zero em dashes via `web/src/i18n.test.ts`.
- **Consequences:** Full UI localization without duplicating layout templates or mixing copy into business logic.
- **Date/Time:** 2026-12-20 00:22 UTC-4

## ADR-009: Directive Preservation, Strict Static Typing, `ViewState` Union, and Playwright E2E
- **Context:** v2.1.0 engineering hardening requires preserving executable directives/invariants in `agent` mode, verifying round-trip safety without touching disk, catching Python and TypeScript indexing bugs statically, eliminating silent frontend failures, and shipping automated browser proof.
- **Decision:**
  - Extend `scripts/code_mode.py` to preserve shebangs, license headers, linter/type/compiler directives, and `SAFETY:`/`INVARIANT:`/`shortcut:` markers, and add in-memory `verify-roundtrip`.
  - Add `mypy` to Python dev checks (`disallow_untyped_defs = true`), fix `AUTO_SEED_DEMO=0` to initialize an empty schema instead of seeding synthetic rows, and add structured error context (`operation`, `tool`, `error`) to `src/axion/mcp_server.py`.
  - Enable `noUncheckedIndexedAccess` and `verbatimModuleSyntax` in `web/tsconfig.json`, refactor `web/src/main.ts` to a discriminated `ViewState` union (`loading` | `error` | `ready`), and fail explicitly in `refreshLiveSnapshot()`.
  - Add Playwright E2E tests (`web/tests/e2e/workbench.spec.ts`), automated visual proof capture (`web/scripts/capture-media.mjs` -> `docs/media/`), concise `AGENTS.md`, and `GOTCHAS.md`.
- **Consequences:** Zero static typing blind spots across Python and TypeScript, non-destructive CI round-trip verification, explicit error handling in UI and MCP layers, and reproducible browser screenshots/GIF embedded in `README.md`.
- **Date/Time:** 2026-12-20 15:18 UTC-4

## ADR-010: Migrate Static Assets Deployment from Wrangler to Cloudflare CLI (`cf`)
- **Context:** Cloudflare's official `cf` CLI supersedes Wrangler for new workflows, and `wrangler-action@v3` previously failed on asset-only `wrangler.jsonc` deploys. Using `@cloudflare/vite-plugin@2` would require upgrading Vite 6 to Vite 7/8 and Vitest 2, risking unnecessary churn across the Playwright preview and container builds.
- **Decision:** Pin `cf` as a `devDependency` in `web/`, replace root `wrangler.jsonc` with typed `web/cloudflare.config.ts`, deploy the built Vite output in directory mode via `npx cf deploy ./dist`, add a non-credentialed `--dry-run` check to `CI`, and switch `.github/workflows/deploy-cloudflare.yml` to `cf` with `CF_SEND_TELEMETRY=false`.
- **Consequences:** Zero Wrangler dependency, typed Cloudflare configuration colocated with `web/`, dry-run validation on every pull request, and full compatibility with Vite 6, Vitest 2, Playwright E2E, and the FastAPI `web/dist` runtime.
- **Date/Time:** 2026-12-20 20:28 UTC-4
