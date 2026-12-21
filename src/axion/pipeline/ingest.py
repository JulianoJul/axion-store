"""CSV and XLSX ingestion engine with header normalization, deduplication, and quarantine logs."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Literal

from openpyxl import load_workbook

from axion.db import session, utc_now_iso
from axion.schemas import CleanedOrderRow, CleaningReport, RejectedRow

EMAIL_RE = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$")

HEADER_ALIASES: dict[str, str] = {
    "order_id": "order_code",
    "order_code": "order_code",
    "order_date": "order_date",
    "date": "order_date",
    "customer_email": "customer_email",
    "email": "customer_email",
    "customer_name": "customer_name",
    "name": "customer_name",
    "customer": "customer_name",
    "country": "country_code",
    "country_code": "country_code",
    "product_sku": "sku",
    "sku": "sku",
    "qty": "quantity",
    "quantity": "quantity",
    "unit_price": "unit_price",
    "price": "unit_price",
    "discount": "discount",
    "status": "status",
}

OrderStatus = Literal["paid", "pending", "cancelled"]
RunStatus = Literal["completed", "partial", "dry_run", "failed"]

STATUS_MAP: dict[str, OrderStatus] = {
    "paid": "paid",
    "completed": "paid",
    "complete": "paid",
    "pending": "pending",
    "open": "pending",
    "cancelled": "cancelled",
    "canceled": "cancelled",
    "refunded": "cancelled",
}

REQUIRED_FIELDS = ("order_code", "order_date", "customer_email", "sku", "quantity", "unit_price")

def _normalize_header(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", raw.strip().lower()).strip("_")
    return HEADER_ALIASES.get(cleaned, cleaned)

# Strip currency symbols and thousands separators while rejecting negative monetary amounts.
def _parse_money(raw: str, allow_empty: bool = False) -> float:
    text = raw.strip()
    if not text:
        if allow_empty:
            return 0.0
        raise ValueError("Missing numeric value.")
    cleaned = re.sub(r"[^0-9.\-]", "", text.replace(",", ""))
    if not cleaned:
        raise ValueError(f"Invalid currency value '{raw}'.")
    value = float(cleaned)
    if value < 0:
        raise ValueError(f"Negative monetary value '{raw}' is not allowed.")
    return round(value, 2)

def _parse_date(raw: str) -> str:
    text = raw.strip()
    if not text:
        raise ValueError("Missing order date.")
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d", "%d-%m-%Y", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).strftime("%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"Unrecognized date format '{raw}'.") from exc

def _normalize_name(raw: str, email: str) -> str:
    cleaned = " ".join(raw.strip().split())
    if cleaned:
        return " ".join(part.capitalize() for part in cleaned.split(" "))
    local = email.split("@", 1)[0].replace(".", " ").replace("_", " ")
    return " ".join(part.capitalize() for part in local.split()) or "Customer"

def clean_tabular_records(
    raw_rows: list[dict[str, str]],
    valid_skus: set[str],
    filename: str = "upload.csv",
    file_sha256: str = "",
    dry_run: bool = True,
) -> CleaningReport:
    column_mapping: dict[str, str] = {}
    if raw_rows:
        for original in raw_rows[0]:
            column_mapping[original] = _normalize_header(original)

    valid_rows: list[CleanedOrderRow] = []
    rejected_rows: list[RejectedRow] = []
    seen_keys: set[tuple[str, str, str]] = set()
    duplicates = 0

    for idx, original_row in enumerate(raw_rows, start=2):
        normalized_row = {
            _normalize_header(k): ("" if v is None else str(v).strip())
            for k, v in original_row.items()
        }
        raw_str = {k: ("" if v is None else str(v).strip()) for k, v in original_row.items()}

        if not any(normalized_row.values()):
            continue

        order_code = normalized_row.get("order_code", "").upper()
        if not order_code:
            rejected_rows.append(
                RejectedRow(row_number=idx, field="order_code", reason="Order code is required.", raw_values=raw_str)
            )
            continue

        try:
            order_date = _parse_date(normalized_row.get("order_date", ""))
        except ValueError as exc:
            rejected_rows.append(
                RejectedRow(row_number=idx, field="order_date", reason=str(exc), raw_values=raw_str)
            )
            continue

        email = normalized_row.get("customer_email", "").strip().lower()
        if not EMAIL_RE.match(email):
            rejected_rows.append(
                RejectedRow(
                    row_number=idx,
                    field="customer_email",
                    reason=f"Invalid email address '{email}'.",
                    raw_values=raw_str,
                )
            )
            continue

        sku = normalized_row.get("sku", "").strip().upper()
        if not sku or sku not in valid_skus:
            rejected_rows.append(
                RejectedRow(
                    row_number=idx,
                    field="sku",
                    reason=f"Unknown product SKU '{sku}'.",
                    raw_values=raw_str,
                )
            )
            continue

        qty_raw = normalized_row.get("quantity", "")
        try:
            quantity = int(float(qty_raw))
        except ValueError:
            rejected_rows.append(
                RejectedRow(
                    row_number=idx,
                    field="quantity",
                    reason=f"Invalid integer quantity '{qty_raw}'.",
                    raw_values=raw_str,
                )
            )
            continue
        if quantity <= 0:
            rejected_rows.append(
                RejectedRow(
                    row_number=idx,
                    field="quantity",
                    reason=f"Quantity must be greater than zero (got {quantity}).",
                    raw_values=raw_str,
                )
            )
            continue

        try:
            unit_price = _parse_money(normalized_row.get("unit_price", ""), allow_empty=False)
            discount = _parse_money(normalized_row.get("discount", ""), allow_empty=True)
        except ValueError as exc:
            rejected_rows.append(
                RejectedRow(row_number=idx, field="unit_price", reason=str(exc), raw_values=raw_str)
            )
            continue

        raw_status = normalized_row.get("status", "paid").strip().lower()
        status = STATUS_MAP.get(raw_status)
        if status is None:
            rejected_rows.append(
                RejectedRow(
                    row_number=idx,
                    field="status",
                    reason=f"Unsupported order status '{raw_status}'.",
                    raw_values=raw_str,
                )
            )
            continue

        country = normalized_row.get("country_code", "US").strip().upper()[:2] or "US"
        customer_name = _normalize_name(normalized_row.get("customer_name", ""), email)
        # Composite key deduplicates repeated line exports even when formatting or date style differs.
        dedupe_key = (order_code, sku, email)
        if dedupe_key in seen_keys:
            duplicates += 1
            continue
        seen_keys.add(dedupe_key)

        gross = round(quantity * unit_price, 2)
        # Clamp discount at line gross so erroneous exports never produce negative order totals.
        clamped_discount = min(discount, gross)
        line_total = round(gross - clamped_discount, 2)

        valid_rows.append(
            CleanedOrderRow(
                row_number=idx,
                order_code=order_code,
                order_date=order_date,
                customer_email=email,
                customer_name=customer_name,
                country_code=country,
                sku=sku,
                quantity=quantity,
                unit_price=unit_price,
                discount=clamped_discount,
                line_total=line_total,
                status=status,
            )
        )

    rows_read = len(valid_rows) + duplicates + len(rejected_rows)
    run_status: RunStatus
    if dry_run:
        run_status = "dry_run"
    elif rejected_rows and valid_rows:
        run_status = "partial"
    elif rejected_rows and not valid_rows:
        run_status = "failed"
    else:
        run_status = "completed"

    return CleaningReport(
        filename=filename,
        file_sha256=file_sha256,
        dry_run=dry_run,
        status=run_status,
        rows_read=rows_read,
        rows_accepted=len(valid_rows),
        rows_deduplicated=duplicates,
        rows_rejected=len(rejected_rows),
        column_mapping=column_mapping,
        valid_rows=valid_rows,
        rejected_rows=rejected_rows,
    )

def parse_csv_bytes(data: bytes) -> list[dict[str, str]]:
    text = data.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return [dict(row) for row in reader]

def parse_xlsx_bytes(data: bytes) -> list[dict[str, str]]:
    wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    try:
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()
    if not rows:
        return []
    headers = ["" if cell is None else str(cell) for cell in rows[0]]
    result: list[dict[str, str]] = []
    for values in rows[1:]:
        row_dict: dict[str, str] = {}
        for idx, header in enumerate(headers):
            val = values[idx] if idx < len(values) else None
            if isinstance(val, datetime):
                row_dict[header] = val.strftime("%Y-%m-%d")
            else:
                row_dict[header] = "" if val is None else str(val)
        result.append(row_dict)
    return result

def parse_upload_bytes(filename: str, data: bytes) -> list[dict[str, str]]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        return parse_csv_bytes(data)
    if suffix == ".xlsx":
        return parse_xlsx_bytes(data)
    raise ValueError(f"Unsupported file type '{suffix}'. Upload a .csv or .xlsx file.")

def _write_quarantine_csv(quarantine_dir: Path, filename: str, rejected: list[RejectedRow]) -> Path:
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    stem = Path(filename).stem
    out_path = quarantine_dir / f"quarantine_{stem}.csv"
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["row_number", "field", "reason", "raw_json"])
        for item in rejected:
            writer.writerow([item.row_number, item.field, item.reason, json.dumps(item.raw_values, ensure_ascii=False)])
    return out_path

def ingest_bytes(
    db_path: Path,
    filename: str,
    data: bytes,
    dry_run: bool = False,
    quarantine_dir: Path | None = None,
) -> CleaningReport:
    sha256 = hashlib.sha256(data).hexdigest()
    raw_rows = parse_upload_bytes(filename, data)

    with session(db_path) as conn:
        sku_rows = conn.execute("SELECT id, sku FROM products").fetchall()
        sku_to_id = {str(r["sku"]).upper(): int(r["id"]) for r in sku_rows}

    report = clean_tabular_records(
        raw_rows=raw_rows,
        valid_skus=set(sku_to_id.keys()),
        filename=filename,
        file_sha256=sha256,
        dry_run=dry_run,
    )

    quarantine_path: Path | None = None
    if not dry_run and report.rejected_rows and quarantine_dir is not None:
        quarantine_path = _write_quarantine_csv(quarantine_dir, filename, report.rejected_rows)
        report.quarantine_path = str(quarantine_path)

    if dry_run:
        return report

    now_iso = utc_now_iso()
    orders_inserted = 0

    with session(db_path) as conn:
        for row in report.valid_rows:
            existing_order = conn.execute(
                "SELECT id FROM orders WHERE order_code = ?",
                (row.order_code,),
            ).fetchone()
            if existing_order is not None:
                continue

            customer_row = conn.execute(
                "SELECT id FROM customers WHERE email = ?",
                (row.customer_email,),
            ).fetchone()
            if customer_row is None:
                cur = conn.execute(
                    """
                    INSERT INTO customers (email, full_name, country_code, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (row.customer_email, row.customer_name, row.country_code, f"{row.order_date}T12:00:00Z"),
                )
                if cur.lastrowid is None:
                    raise RuntimeError(f"Insert into customers failed for email '{row.customer_email}'.")
                customer_id = int(cur.lastrowid)
            else:
                customer_id = int(customer_row["id"])

            subtotal = round(row.quantity * row.unit_price, 2)
            cur = conn.execute(
                """
                INSERT INTO orders (order_code, customer_id, status, subtotal, discount, total, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row.order_code,
                    customer_id,
                    row.status,
                    subtotal,
                    row.discount,
                    row.line_total,
                    f"{row.order_date}T12:00:00Z",
                ),
            )
            if cur.lastrowid is None:
                raise RuntimeError(f"Insert into orders failed for order_code '{row.order_code}'.")
            order_id = int(cur.lastrowid)
            conn.execute(
                """
                INSERT INTO order_items (order_id, product_id, quantity, unit_price, line_total)
                VALUES (?, ?, ?, ?, ?)
                """,
                (order_id, sku_to_id[row.sku], row.quantity, row.unit_price, row.line_total),
            )
            orders_inserted += 1

        conn.execute(
            """
            INSERT INTO ingestion_runs
                (filename, file_sha256, rows_read, rows_accepted, rows_deduplicated, rows_rejected, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report.filename,
                report.file_sha256,
                report.rows_read,
                report.rows_accepted,
                report.rows_deduplicated,
                report.rows_rejected,
                report.status,
                now_iso,
            ),
        )
        conn.execute(
            """
            INSERT INTO audit_log (entity_type, entity_id, action, detail_json, created_at)
            VALUES ('ingestion', ?, 'processed', ?, ?)
            """,
            (
                report.filename,
                json.dumps(
                    {
                        "rows_read": report.rows_read,
                        "rows_accepted": report.rows_accepted,
                        "rows_deduplicated": report.rows_deduplicated,
                        "rows_rejected": report.rows_rejected,
                        "orders_inserted": orders_inserted,
                    }
                ),
                now_iso,
            ),
        )

    report.orders_inserted = orders_inserted
    return report

def ingest_file(
    db_path: Path,
    file_path: Path,
    dry_run: bool = False,
    quarantine_dir: Path | None = None,
) -> CleaningReport:
    return ingest_bytes(
        db_path=db_path,
        filename=file_path.name,
        data=file_path.read_bytes(),
        dry_run=dry_run,
        quarantine_dir=quarantine_dir,
    )
