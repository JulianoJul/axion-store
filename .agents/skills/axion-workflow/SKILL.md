---
name: axion-workflow
description: Safe edit, dual comment-mode switching, evaluation, and verification workflow for Axion Store v2.0.
---

# Axion Store v2.0 Agent Workflow

1. **Enter agent mode before reading/editing code:**
   ```bash
   ./scripts/mode.sh agent
   ./scripts/mode.sh check --mode agent
   ```
2. **Make minimal, targeted edits** without adding inline comments or docstrings directly in source files.
   - Python engine lives under `src/axion/`.
   - Frontend lives under `web/src/` (keep zero em dashes in UI copy).
   - If a subtle invariant needs explanation for human reviewers, record it in `.code-mode/human-comments.json` with a unique line anchor.
3. **Verify in `agent` mode:**
   ```bash
   uv run ruff check .
   uv run pytest -v
   uv run axion seed --reset && uv run axion export && uv run axion eval
   cd web && npm run check && npm run test && npm run build
   ```
4. **Restore human mode before finishing:**
   ```bash
   ./scripts/mode.sh human
   ./scripts/mode.sh check --mode human
   uv run ruff check .
   uv run pytest -q
   ```
5. **Update `DECISIONS.md`** (with timestamp in UTC-4) and `DOCUMENTATION.md` if architecture, APIs, schemas, or evals changed.
6. **Commit discipline:** Use clear English Conventional Commits. Never push or create a remote release unless the user explicitly asks.
