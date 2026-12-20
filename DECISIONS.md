# Architectural Decision Log

Chronological record of architectural, tooling, and design decisions for Axion Store v2.0 (timestamps in UTC-4).

---

## 2026-12-19 23:44 UTC-4 | ADR-001: Radical Stack Rebuild from Flask Monolith to FastAPI + Vite/TS Data Platform
- **Decision:** Replace the legacy 150 KB single-file `app.py` Flask/Jinja2 storefront with a modular Python >=3.12 engine (`src/axion/`), FastAPI REST API, SQLite WAL database, OpenPyXL Excel tooling, read-only JSON-RPC 2.0 MCP server, deterministic eval suite, and Vite + strict TypeScript frontend (`web/`).
- **Alternatives Considered:** Incremental refactor of Flask `app.py`; Next.js or React SPA frontend.
- **Rationale:** Aligns directly with Juliano Cardona's data analysis, Python/Excel automation, and Applied AI engineering positioning (deterministic evals, MCP tools, quarantine ETL, auditable SQL CTE/window queries). Zero-framework Vite + TypeScript keeps bundle size minimal and builds instantaneously.
- **Tradeoff:** External portfolio/CV case studies still reference Flask/SQLAlchemy until manually updated after local review (documented in `DOCUMENTATION.md` Section 12).

## 2026-12-19 23:45 UTC-4 | ADR-002: Lossless Dual Comment-Mode Switcher (`agent` vs `human`)
- **Decision:** Build `scripts/code_mode.py` + `scripts/mode.sh` backed by `.code-mode/state.json` and `.code-mode/human-comments.json`. Agents always edit in `agent` mode (zero prose comments/docstrings). Human reviewers and GitHub receive `human` mode (concise *why* comments anchored deterministically).
- **Alternatives Considered:** Regex comment stripping; maintaining two separate git branches.
- **Rationale:** Naive regexes corrupt URLs (`https://...`), template literals, regex literals, and CSS hex colors (`#174af0`). Two git branches drift quickly. Using Python `tokenize` + `ast` for `.py` and dedicated state-machine lexers for `.ts`/`.css` guarantees lossless round-trips inside a single branch.
- **Follow-up Fix (23:49 UTC-4):** Moved a SQL cohort comment out of a triple-quoted SQL string literal and adjusted Python blank-line collapsing to preserve PEP-8 two-blank-line spacing before top-level definitions.

## 2026-12-19 23:46 UTC-4 | ADR-003: Zero-Extra-Dependency Read-Only MCP Server over Stdio
- **Decision:** Implement `src/axion/mcp_server.py` using only Python stdlib JSON-RPC 2.0 over stdio exposing 4 read-only tools (`get_kpi_summary`, `query_products`, `get_customer_segments`, `get_ingestion_audit`).
- **Alternatives Considered:** Adding a third-party MCP SDK dependency; exposing mutating ingestion tools over MCP.
- **Rationale:** Avoids SDK churn and extra attack surface while demonstrating practical MCP tool-schema design. Read-only scope enforces safe least privilege for AI assistants inspecting store metrics.

## 2026-12-19 23:47 UTC-4 | ADR-004: Dual-Runtime Frontend (Live FastAPI + Static Cloudflare Snapshot)
- **Decision:** Probe `/api/v1/snapshot` on startup with a 2.2s timeout; if available run in `Live FastAPI` mode, otherwise load `/data/analytics_snapshot.json` in `Static snapshot` mode with a client-side RFC-4180 CSV cleaner (`web/src/cleaner.ts`) mirroring Python validation rules.
- **Alternatives Considered:** Server-only demo requiring a paid backend host; static-only charts with no interactive cleaning.
- **Rationale:** Preserves free, reliable Cloudflare Workers Static Assets hosting at `axion-store.julianocardona.workers.dev` while still showcasing full FastAPI + OpenPyXL `.xlsx` ingestion locally or in Docker/Render.

## 2026-12-19 23:47 UTC-4 | ADR-005: Editorial-Technical Visual Direction with Verified Existing Assets
- **Decision:** Adopt Light default + working Dark theme tokens aligned with `portfolio/DESIGN.md` (`#f8fafc` canvas, `#151a27` ink, `#174af0` cobalt accent, system Arial/Helvetica stack, `tabular-nums`, numbered section rules `01 /` to `05 /`). Reuse the 11 verified `.webp` images copied from `demo/img/`.
- **Alternatives Considered:** Forced dark-mode dashboard; third-party UI kits (Tailwind/Bootstrap/Chart.js).
- **Rationale:** Keeps the UI lightweight, consistent with Juliano's portfolio brand, WCAG AA compliant in both themes, and free of AI-slop gradients, glows, or unverified imagery.

## 2026-12-19 23:48 UTC-4 | ADR-006: Model Routing Policy in `AGENTS.md`
- **Decision:** Document tiered Antigravity model routing in `AGENTS.md`: `Gemini Helium (High/XHigh)` for simple/triage tasks, `Gemini Neon (Medium)` for standard features/docs, and `Gemini Neon (High)` for complex architecture/debugging.
- **Rationale:** Matches user-defined quota and efficiency goals without over-spending reasoning capacity on routine edits.

## 2026-12-19 23:50 UTC-4 | ADR-007: Local-Only Commits Pending User Review
- **Decision:** Build, test, verify in a live browser, and create clean English Conventional Commits on local `main` without running `git push`, `gh release create`, or `wrangler deploy`.
- **Rationale:** Explicitly requested by the repository owner so v2.0 can be reviewed locally before replacing the live v1.x repository on GitHub.
