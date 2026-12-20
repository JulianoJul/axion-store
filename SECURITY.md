# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| 2.0.x | Yes |
| < 2.0 | No (legacy Flask monolith retired) |

## Reporting a Vulnerability

Do not open a public GitHub issue for suspected security vulnerabilities.

Instead, report issues privately by emailing `julianocardona06@gmail.com` with:
- A clear description of the issue and affected endpoint or module.
- Minimal reproduction steps.
- Any suggested remediation if known.

## Security Notes

- Axion Store uses 100% synthetic data (`@example.test`) and ships no real credentials or customer records.
- File uploads on `POST /api/v1/ingest` are restricted to `.csv` and `.xlsx` extensions and bounded to 5 MB.
- The MCP server (`axion mcp`) is strictly read-only.
- Static SPA serving in FastAPI enforces resolved-path confinement inside `web/dist/`.
