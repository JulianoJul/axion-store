## Summary
What changed and why.

## Verification Checklist
- [ ] `./scripts/mode.sh check --mode human` passes
- [ ] `uv run ruff check .` passes
- [ ] `uv run pytest -v` passes
- [ ] `uv run axion eval` passes
- [ ] `cd web && npm run check && npm run test && npm run build` passes
- [ ] Zero em dashes in `web/index.html` and `web/src/`
- [ ] `DOCUMENTATION.md` / `DECISIONS.md` updated if applicable
