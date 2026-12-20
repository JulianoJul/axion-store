"""Export normalized CSV tables, styled multi-sheet Excel workbooks, and validated JSON snapshots."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from axion.pipeline.analytics import build_analytics_snapshot
from axion.schemas import AnalyticsSnapshot

REPORT_NAMES = (
    "summary_kpis",
    "top_products",
    "category_metrics",
    "customer_rfm",
    "daily_trend",
    "ingestion_audit",
)

def snapshot_tables(snapshot: AnalyticsSnapshot) -> dict[str, tuple[list[str], list[dict[str, Any]]]]:
    kpi_rows = [{"metric": k, "value": v} for k, v in snapshot.kpis.model_dump().items()]
    product_rows = [p.model_dump() for p in snapshot.products]
    category_rows = [c.model_dump() for c in snapshot.categories]
    customer_rows = [c.model_dump() for c in snapshot.customers]
    trend_rows = [d.model_dump() for d in snapshot.daily_trend]
    audit_rows = [r.model_dump() for r in snapshot.ingestion_runs]

    return {
        "summary_kpis": (["metric", "value"], kpi_rows),
        "top_products": (list(product_rows[0].keys()) if product_rows else [], product_rows),
        "category_metrics": (list(category_rows[0].keys()) if category_rows else [], category_rows),
        "customer_rfm": (list(customer_rows[0].keys()) if customer_rows else [], customer_rows),
        "daily_trend": (list(trend_rows[0].keys()) if trend_rows else [], trend_rows),
        "ingestion_audit": (
            list(audit_rows[0].keys())
            if audit_rows
            else ["id", "filename", "file_sha256", "rows_read", "rows_accepted", "rows_deduplicated", "rows_rejected", "status", "created_at"],
            audit_rows,
        ),
    }

def render_csv_string(fieldnames: list[str], rows: list[dict[str, Any]]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()

def write_executive_workbook(snapshot: AnalyticsSnapshot, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    header_fill = PatternFill(start_color="151A27", end_color="151A27", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    tables = snapshot_tables(snapshot)
    sheet_order = (
        ("summary_kpis", "Summary KPIs"),
        ("category_metrics", "Categories"),
        ("top_products", "Products"),
        ("customer_rfm", "Customer RFM"),
        ("daily_trend", "Daily Trend"),
        ("ingestion_audit", "Ingestion Audit"),
    )

    for idx, (key, title) in enumerate(sheet_order):
        ws = wb.active if idx == 0 else wb.create_sheet(title=title)
        ws.title = title
        headers, rows = tables[key]
        if not headers:
            continue
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="left", vertical="center")
        for row_dict in rows:
            ws.append([row_dict.get(h, "") for h in headers])

        ws.freeze_panes = "A2"
        for col_idx, header in enumerate(headers, start=1):
            col_letter = get_column_letter(col_idx)
            max_len = max(
                [len(str(header))] + [len(str(r.get(header, ""))) for r in rows[:200]]
            )
            ws.column_dimensions[col_letter].width = min(max_len + 4, 42)
            lower = header.lower()
            if any(token in lower for token in ("revenue", "profit", "price", "cost", "spend", "value")) and "share" not in lower:
                for row_idx in range(2, len(rows) + 2):
                    ws.cell(row=row_idx, column=col_idx).number_format = "$#,##0.00"
            elif lower.endswith("_pct") or lower.endswith("_rate"):
                for row_idx in range(2, len(rows) + 2):
                    ws.cell(row=row_idx, column=col_idx).number_format = "0.0"

    wb.save(out_path)
    return out_path

def export_all(
    db_path: Path,
    output_dir: Path,
    snapshot_path: Path | None = None,
) -> dict[str, str]:
    snapshot = build_analytics_snapshot(db_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, str] = {}

    for name, (headers, rows) in snapshot_tables(snapshot).items():
        path = output_dir / f"{name}.csv"
        path.write_text(render_csv_string(headers, rows), encoding="utf-8")
        written[name] = str(path)

    xlsx_path = write_executive_workbook(snapshot, output_dir / "axion_executive_report.xlsx")
    written["executive_xlsx"] = str(xlsx_path)

    json_payload = json.dumps(snapshot.model_dump(), indent=2) + "\n"
    report_json = output_dir / "analytics_snapshot.json"
    report_json.write_text(json_payload, encoding="utf-8")
    written["analytics_snapshot"] = str(report_json)

    if snapshot_path is not None:
        snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        snapshot_path.write_text(json_payload, encoding="utf-8")
        written["web_snapshot"] = str(snapshot_path)

    return written
