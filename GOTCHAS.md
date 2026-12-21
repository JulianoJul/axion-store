# Gotchas

Short, operational notes for bugs and subtle constraints in this repository.

## Dual Comment Mode
- **Anchor drift after signature changes:** If you change a Python or TypeScript function signature that `.code-mode/human-comments.json` anchors to (for example, changing `-> str:` to `-> StockStatus:`), update the anchor in `.code-mode/human-comments.json` before switching back to `human` mode, or `verify-roundtrip` will fail.
- **Never place `#` comments inside triple-quoted SQL strings:** Python tokenizers ignore them, but SQLite raises `OperationalError: unrecognized token: "#"` at runtime. Always anchor SQL explanation comments above `conn.execute(...)`.
- **PEP-8 blank lines:** `strip_comments` collapses `\n\n\n\n` -> `\n\n\n` for `.py` files to preserve Ruff `I001` spacing after stripping module docstrings.

## Backend & SQLite
- **`AUTO_SEED_DEMO=0` initializes an empty database:** Startup calls `init_schema(..., reset=False)` instead of seeding synthetic rows when `AUTO_SEED_DEMO=0`. Run `uv run axion seed` explicitly if you want demo rows in that environment.
- **Starlette `httpx` deprecation warning:** `pytest` emits a single `StarletteDeprecationWarning` about `httpx` vs `httpx2` from `fastapi.testclient`; it is upstream and non-blocking.
- **Conversion clamped at `100%`:** Committing extra CSV/XLSX orders increases `units_sold` without adding corresponding `cart_events`, so `analytics.py` clamps conversion rates with `min(100.0, ...)`.

## Web Frontend & CSS
- **`[hidden]` vs `.btn { display: inline-flex }`:** Keep `[hidden] { display: none !important; }` at the top of `web/src/styles/app.css`, otherwise hidden buttons like `#commitIngestBtn` still paint in static mode.
- **Zero em dashes in UI source:** CI runs `grep -rn "—" index.html src/` inside `web/`. Use `\u2014` in unit test assertions that check for forbidden em dashes.
- **Static fallback vs API errors:** `loadData()` intentionally falls back to `/data/analytics_snapshot.json` when `/api/v1/snapshot` fails or returns non-JSON SPA HTML. `refreshLiveSnapshot()` and `executeIngest()` fail loudly with explicit HTTP/error context.
- **Light-mode logo visibility:** `web/public/img/logo.webp` is white artwork on transparency, so light theme applies `filter: brightness(0); opacity: 0.9;` and dark theme resets it.

## Testing & Deployment
- **Playwright static server:** `web/playwright.config.ts` launches an isolated `vite preview --host 127.0.0.1 --port 4179 --strictPort` (`reuseExistingServer: false`), so `npm run build` must succeed before `npm run test:e2e` and parallel dev servers on `4173` never interfere.
- **Cloudflare asset manifest hashing:** Direct Cloudflare Workers asset uploads require the first 16 bytes (32 hex chars) of each file's SHA-256 digest, uploaded as base64 with the returned session `jwt`.
- **Rootless container tooling:** Local environments without Docker can verify `Dockerfile` with `podman build -t axion-store:local .`.
