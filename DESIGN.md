# Axion Store v2.0 Design System

## Design Read

Reading this as: operational e-commerce analytics and data-cleaning workbench for data hiring managers, freelance clients, and store operators, in an editorial-technical visual language aligned with `portfolio/DESIGN.md`, dial `ENERGY 2 / RHYTHM 2 / MOTION 1`.

## Visual Thesis and Identity Motif

Editorial confidence with technical clarity: a cool white canvas (`#f8fafc`), dark ink typography (`#151a27`), cobalt accent reserved for primary actions and active data series (`#174af0`), sharp borders (`#dce2ec`), and generous spacing. The repeating identity motif pairs numbered section rules (`01 / Overview` through `05 / Data Pipeline`) with aligned `tabular-nums` financial ledgers so every number reads like an auditable report rather than a marketing card.

## References

Visual direction aligns directly with Juliano Cardona's portfolio design system (`/home/user/Documentos/projects/cv/portfolio/DESIGN.md`), informed by Backpack (composition and hierarchy) and Helios (structured technical documentation). No external component library is installed or cloned.

## Color Tokens (WCAG AA Verified)

Both Light (default) and Dark modes are first-class and switchable through the header toggle with `localStorage` persistence.

| Token | Light Mode | Dark Mode | Purpose |
| --- | --- | --- | --- |
| `--bg-canvas` | `#f8fafc` | `#0d111a` | Page canvas |
| `--bg-surface` | `#ffffff` | `#141a26` | Primary ledgers, tables, dialog |
| `--bg-subtle` | `#f1f5f9` | `#1a2232` | Table headers, secondary panels |
| `--text-primary` | `#151a27` | `#f1f5f9` | Primary headings and body copy |
| `--text-muted` | `#566173` | `#9aa5b8` | Labels, captions, secondary metadata |
| `--border` | `#dce2ec` | `#273145` | Structural rules and frame borders |
| `--accent` | `#174af0` | `#6b92ff` | Primary action, active tab, main chart series |
| `--accent-hover` | `#1037b9` | `#8aa9ff` | Hover state for primary actions |
| `--accent-soft` | `#e8eefe` | `#192542` | Selected filter and focus fill |
| `--status-ok` | `#0d6847` | `#4ade80` | Healthy stock, completed runs |
| `--status-warn` | `#92400e` | `#fbbf24` | Low stock, partial runs |
| `--status-danger` | `#991b1b` | `#f87171` | Critical stock, quarantined rows |

Core palette stays strictly within 1 primary accent (cobalt) plus neutral ink/canvas surfaces and 3 semantic data-status hues accompanied by text labels (never color alone).

## Typography

- **Primary UI / Headings:** `Arial, Helvetica, sans-serif` (zero remote font requests, dependable rendering across Linux, macOS, and Windows, aligned with `portfolio/DESIGN.md`).
- **Tabular / Technical Metadata:** `Courier New, ui-monospace, SFMono-Regular, monospace` restricted to SKUs, order codes, SHA-256 prefixes, and compact data flags.
- **Scale:** H1 `clamp(1.75rem, 3.2vw, 2.65rem)`, section H2 `1.35rem`, KPI hero figure `clamp(2rem, 3.5vw, 2.75rem)` with `font-variant-numeric: tabular-nums`, body `1rem`, compact table text `0.9rem`, metadata `0.8125rem`.

## Spacing, Grid, and Border Radius

- Base spacing unit: `4px` (`--space-1` through `--space-16`).
- Max container width: `80rem` (`1280px`), horizontal gutters `1.25rem` mobile to `2.5rem` desktop.
- Border radius hierarchy (R-11): `4px` buttons, inputs, selects, inline tags; `8px` analytical panels, tables, chart surfaces; `12px` product detail `<dialog>`. Elements are never uniformly pill-shaped.

## One-Line Decision Rationale (R-31)

- **Cool white default canvas (`#f8fafc`):** Supports sustained scanning of tables and CSV audit logs with lower visual fatigue than forced dark dashboards; dark mode toggle serves evening operators.
- **Cobalt accent (`#174af0`):** Preserves direct brand continuity with the portfolio site while isolating interactive actions and the selected chart series.
- **No gradients, glow, blur, or background grids:** Eliminates visual noise around financial numbers and keeps tabular contrast crisp in both themes.
- **Asymmetric section rhythm (`RHYTHM 2`):** Uses lead-plus-ledger KPI layout, chart/funnel split, full-width searchable catalog, cohort summary strip, and two-column cleaning workbench so each section matches its data shape.
- **System font stack:** Prevents layout shift (CLS) and removes third-party render-blocking `<head>` requests.
- **Numbered section rules (`01 / ...`):** Establishes an editorial index motif and anchors keyboard/header navigation.
- **Minimal shadows:** Flat `1px` borders separate analytical regions; subtle elevation is reserved only for the modal `<dialog>`.
- **Motion dial `1`:** State transitions are limited to border, background, and color changes on hover/focus, and honor `prefers-reduced-motion: reduce`.
- **Reused verified `.webp` assets:** Product thumbnails and `logo.webp` come directly from the existing repository with explicit `width` and `height` attributes to avoid fabricated imagery or layout shift.
- **Native HTML controls:** Actions use `<button>`, navigation uses `<a href="#...">`, product detail uses `<dialog>`, and filters use `<label>` + `<input>`/`<select>` for full keyboard and screen-reader support.

## Honest Data and Copy Rules

- Every figure originates from `analytics_snapshot.json` or live SQLite queries seeded by `axion seed`.
- Synthetic dataset notice is prominently displayed on load.
- Runtime mode indicator honestly distinguishes `Live FastAPI` from `Static Snapshot`.
- Zero em dash characters (`—`) appear in UI text or copy.
- Buttons describe exact actions (`Export Products CSV`, `Load messy sample CSV`, `Run cleaning pipeline`, `Reset filters`).
