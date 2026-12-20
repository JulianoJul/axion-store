# Repository Instructions

Read `DOCUMENTATION.md`, `DESIGN.md`, and `DECISIONS.md` before changing architecture, schemas, or UI.

## Dual Comment Mode (Mandatory)
- **Before editing code:** run `./scripts/mode.sh agent` (zero prose comments/docstrings in source).
- **Before committing or handing off:** run `./scripts/mode.sh human` and `./scripts/mode.sh check --mode human`.
- Never write comments directly into source files while in `agent` mode; add concise *why* notes to `.code-mode/human-comments.json`.

## Model Routing
- **Simple / triage / formatting:** `Gemini Helium (High)` or `Gemini Helium (XHigh)`.
- **Standard features / tests / docs:** `Gemini Neon (Medium)`.
- **Complex architecture / debugging / evals:** `Gemini Neon (High)`.

## Conventions & Verification
- Python >=3.12 (`uv`), FastAPI, Pydantic v2, SQLite WAL, OpenPyXL. Web: Vite + strict TypeScript + semantic CSS.
- Preserve `uv.lock`, `web/package-lock.json`, and zero em dashes (`—`) in `web/index.html` and `web/src/`.
- Never fabricate metrics, customer data, or screenshots; all seeded data is synthetic (`@example.test`).
- Prefer `rtk` when available for verbose `git`, `pytest`, and `ruff` output.
- Verify changes with:
  - `./scripts/mode.sh check --mode agent` (while editing) and `--mode human` (before commit)
  - `uv run ruff check . && uv run pytest -v && uv run axion eval`
  - `cd web && npm run check && npm run test && npm run build`
