# Repository Instructions

Read `DOCUMENTATION.md`, `GOTCHAS.md`, `DESIGN.md`, and `DECISIONS.md` before changing architecture, schemas, or UI.

## Workflow & Quality Gates
- **Dual comment mode (mandatory):**
  - Before editing code: `./scripts/mode.sh agent` (strips prose comments/docstrings while preserving shebangs, license headers, linter/type directives, and `SAFETY:`/`INVARIANT:`/`shortcut:` markers).
  - Never write prose comments directly in source files while in `agent` mode; add concise *why* notes to `.code-mode/human-comments.json`.
  - Before committing or handing off: `./scripts/mode.sh human && ./scripts/mode.sh check --mode human && ./scripts/mode.sh verify-roundtrip`.
- **Fail-fast engineering:** No `any`, no `@ts-ignore`/`# type: ignore`/`# noqa`/`eslint-disable` shortcuts, no empty `catch` blocks, and no silent fallbacks that hide broken contracts.
- **Anti-slop UI:** Zero em dashes (`—` / U+2014) in `web/index.html`, `web/src/`, and docs; reuse verified `.webp` assets in `web/public/img/`; all seeded data is synthetic (`@example.test`).
- **Model routing:** Simple/triage -> `Gemini Helium (High/XHigh)`; standard features/tests/docs -> `Gemini Neon (Medium)`; complex architecture/debugging/evals -> `Gemini Neon (High)`.
- **Lockfiles & tooling:** Preserve `uv.lock` and `web/package-lock.json`. Prefer `rtk` when available for verbose `git`, `pytest`, and `ruff` output.

## Key Commands
- Python: `uv run mypy src scripts && uv run ruff check . && uv run pytest -v && uv run axion eval`
- Web: `cd web && npm run check && npm run test && npm run build && npm run test:e2e`
- Media proof: `cd web && npm run capture:media`
- Mode engine: `./scripts/mode.sh status|agent|human|check|verify-roundtrip`
- Demo: `uv run axion seed --reset && uv run axion export && uv run axion serve --host 127.0.0.1 --port 8000`
