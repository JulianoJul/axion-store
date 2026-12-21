---
name: axion-workflow
description: Safe edit, dual comment-mode switching, evaluation, and verification workflow for Axion Store v2.1.
---

# Axion Store v2.1 Agent Workflow

Read `DOCUMENTATION.md`, `GOTCHAS.md`, `DESIGN.md`, and `DECISIONS.md` before changing architecture, schemas, or UI.

1. **Enter agent mode before reading/editing code:**
   ```bash
   ./scripts/mode.sh agent
   ./scripts/mode.sh check --mode agent
   ```
2. **Make minimal, targeted edits** without adding prose comments or docstrings directly in source files.
   - Python engine lives under `src/axion/`.
   - Frontend lives under `web/src/` (keep zero em dashes in UI copy).
   - If a subtle invariant needs explanation for human reviewers, record it in `.code-mode/human-comments.json` with a unique line anchor (and update anchors if a function signature changes).
3. **Verify in `agent` mode:**
   ```bash
   uv run mypy src scripts
   uv run ruff check .
   uv run pytest -v
   uv run axion seed --reset && uv run axion export && uv run axion eval
   cd web && npm run check && npm test && npm run build && npm run test:e2e
   ```
4. **Restore human mode before finishing:**
   ```bash
   ./scripts/mode.sh human
   ./scripts/mode.sh check --mode human
   ./scripts/mode.sh verify-roundtrip
   ```
5. **Update `DECISIONS.md`** (with timestamp in UTC-4), `GOTCHAS.md`, and `DOCUMENTATION.md` if architecture, APIs, schemas, or evals changed.
6. **Commit discipline:** Use clear English Conventional Commits. Never push or create a remote release unless the user explicitly asks.
