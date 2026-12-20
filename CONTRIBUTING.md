# Contributing to Axion Store

Thanks for your interest in contributing to Axion Store v2.0.

## Workflow

1. Fork the repository and create a feature branch from `main`.
2. Switch to `agent` mode only when using AI coding tools:
   ```bash
   ./scripts/mode.sh agent
   ```
3. Make clean, minimal changes with accompanying tests in `tests/` or `web/src/*.test.ts`.
4. Before committing, switch back to `human` mode and update `.code-mode/human-comments.json` if new subtle invariants need concise explanations:
   ```bash
   ./scripts/mode.sh human
   ./scripts/mode.sh check --mode human
   ```
5. Run all quality checks:
   ```bash
   uv run ruff check .
   uv run pytest -v
   uv run axion eval
   cd web && npm run check && npm run test && npm run build
   ```
6. Open a pull request using English Conventional Commit titles (for example, `feat(pipeline): add currency rounding check`).

## Guidelines

- Keep all datasets strictly synthetic (`@example.test`). Never commit real customer data, credentials, or `.env` files.
- Keep zero em dashes in `web/index.html` and `web/src/` UI copy.
- Update `DOCUMENTATION.md` and `DECISIONS.md` when altering architecture, schemas, or APIs.
