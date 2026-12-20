import type { CleanedOrderRow, CleaningReport, RejectedRow } from "./types";

// Client-side cleaner mirrors src/axion/pipeline/ingest.py for zero-backend static hosting.
const EMAIL_RE = /^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$/;

const HEADER_ALIASES: Record<string, string> = {
  order_id: "order_code",
  order_code: "order_code",
  id_pedido: "order_code",
  order_date: "order_date",
  date: "order_date",
  fecha: "order_date",
  customer_email: "customer_email",
  email: "customer_email",
  correo: "customer_email",
  customer_name: "customer_name",
  name: "customer_name",
  customer: "customer_name",
  nombre: "customer_name",
  country: "country_code",
  country_code: "country_code",
  pais: "country_code",
  product_sku: "sku",
  sku: "sku",
  qty: "quantity",
  quantity: "quantity",
  cantidad: "quantity",
  unit_price: "unit_price",
  price: "unit_price",
  precio: "unit_price",
  discount: "discount",
  descuento: "discount",
  status: "status",
  estado: "status"
};

const STATUS_MAP: Record<string, "paid" | "pending" | "cancelled"> = {
  paid: "paid",
  completed: "paid",
  complete: "paid",
  pagado: "paid",
  pending: "pending",
  open: "pending",
  pendiente: "pending",
  cancelled: "cancelled",
  canceled: "cancelled",
  refunded: "cancelled",
  cancelado: "cancelled"
};

function normalizeHeader(raw: string): string {
  const cleaned = raw.trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
  return HEADER_ALIASES[cleaned] ?? cleaned;
}

function parseMoney(raw: string, allowEmpty: boolean): number {
  const text = raw.trim();
  if (!text) {
    if (allowEmpty) return 0;
    throw new Error("Missing numeric value.");
  }
  const cleaned = text.replace(/,/g, "").replace(/[^0-9.-]/g, "");
  if (!cleaned || Number.isNaN(Number(cleaned))) {
    throw new Error(`Invalid currency value '${raw}'.`);
  }
  const value = Number(cleaned);
  if (value < 0) {
    throw new Error(`Negative monetary value '${raw}' is not allowed.`);
  }
  return Math.round(value * 100) / 100;
}

function isValidCalendarDate(year: number, month: number, day: number): boolean {
  const dt = new Date(Date.UTC(year, month - 1, day));
  return dt.getUTCFullYear() === year && dt.getUTCMonth() === month - 1 && dt.getUTCDate() === day;
}

function parseDate(raw: string): string {
  const text = raw.trim();
  if (!text) throw new Error("Missing order date.");

  const iso = text.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})/);
  if (iso) {
    const y = Number(iso[1]);
    const m = Number(iso[2]);
    const d = Number(iso[3]);
    if (isValidCalendarDate(y, m, d)) {
      return `${String(y).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
    }
  }

  const us = text.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
  if (us) {
    const m = Number(us[1]);
    const d = Number(us[2]);
    const y = Number(us[3]);
    if (isValidCalendarDate(y, m, d)) {
      return `${String(y).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
    }
  }

  const dmy = text.match(/^(\d{1,2})-(\d{1,2})-(\d{4})$/);
  if (dmy) {
    const d = Number(dmy[1]);
    const m = Number(dmy[2]);
    const y = Number(dmy[3]);
    if (isValidCalendarDate(y, m, d)) {
      return `${String(y).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
    }
  }

  throw new Error(`Unrecognized date format '${raw}'.`);
}

function normalizeName(raw: string, email: string): string {
  const trimmed = raw.trim().replace(/\s+/g, " ");
  const source = trimmed || email.split("@")[0].replace(/[._]/g, " ");
  return source
    .split(" ")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1).toLowerCase())
    .join(" ") || "Customer";
}

// RFC-4180 parser preserves commas and escaped double quotes inside quoted cells.
export function parseCsvMatrix(csvText: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let inQuotes = false;
  const cleaned = csvText.replace(/^\uFEFF/, "");

  for (let i = 0; i < cleaned.length; i += 1) {
    const ch = cleaned[i];
    const nxt = cleaned[i + 1];

    if (inQuotes) {
      if (ch === '"' && nxt === '"') {
        cell += '"';
        i += 1;
      } else if (ch === '"') {
        inQuotes = false;
      } else {
        cell += ch;
      }
      continue;
    }

    if (ch === '"') {
      inQuotes = true;
    } else if (ch === ",") {
      row.push(cell);
      cell = "";
    } else if (ch === "\r" && nxt === "\n") {
      row.push(cell);
      rows.push(row);
      row = [];
      cell = "";
      i += 1;
    } else if (ch === "\n" || ch === "\r") {
      row.push(cell);
      rows.push(row);
      row = [];
      cell = "";
    } else {
      cell += ch;
    }
  }

  if (cell.length > 0 || row.length > 0) {
    row.push(cell);
    rows.push(row);
  }

  return rows;
}

export function cleanCsvText(csvText: string, validSkus: Set<string>, filename = "browser_upload.csv"): CleaningReport {
  const matrix = parseCsvMatrix(csvText).filter((r) => r.some((c) => c.trim().length > 0));
  if (matrix.length < 2) {
    return {
      filename,
      file_sha256: "client-dry-run",
      dry_run: true,
      status: "failed",
      rows_read: 0,
      rows_accepted: 0,
      rows_deduplicated: 0,
      rows_rejected: 0,
      column_mapping: {},
      valid_rows: [],
      rejected_rows: []
    };
  }

  const headers = matrix[0];
  const columnMapping: Record<string, string> = {};
  for (const header of headers) {
    columnMapping[header] = normalizeHeader(header);
  }

  const validRows: CleanedOrderRow[] = [];
  const rejectedRows: RejectedRow[] = [];
  const seenKeys = new Set<string>();
  let deduplicated = 0;

  for (let i = 1; i < matrix.length; i += 1) {
    const rawValues: Record<string, string> = {};
    const normalized: Record<string, string> = {};
    const cells = matrix[i];

    for (let c = 0; c < headers.length; c += 1) {
      const val = (cells[c] ?? "").trim();
      rawValues[headers[c]] = val;
      normalized[normalizeHeader(headers[c])] = val;
    }

    const rowNumber = i + 1;
    const orderCode = (normalized.order_code ?? "").toUpperCase();
    if (!orderCode) {
      rejectedRows.push({ row_number: rowNumber, field: "order_code", reason: "Order code is required.", raw_values: rawValues });
      continue;
    }

    let orderDate = "";
    try {
      orderDate = parseDate(normalized.order_date ?? "");
    } catch (err) {
      rejectedRows.push({
        row_number: rowNumber,
        field: "order_date",
        reason: err instanceof Error ? err.message : "Invalid date.",
        raw_values: rawValues
      });
      continue;
    }

    const email = (normalized.customer_email ?? "").toLowerCase();
    if (!EMAIL_RE.test(email)) {
      rejectedRows.push({ row_number: rowNumber, field: "customer_email", reason: `Invalid email address '${email}'.`, raw_values: rawValues });
      continue;
    }

    const sku = (normalized.sku ?? "").toUpperCase();
    if (!sku || !validSkus.has(sku)) {
      rejectedRows.push({ row_number: rowNumber, field: "sku", reason: `Unknown product SKU '${sku}'.`, raw_values: rawValues });
      continue;
    }

    const qtyRaw = normalized.quantity ?? "";
    const qtyNum = Number(qtyRaw);
    if (!qtyRaw || Number.isNaN(qtyNum)) {
      rejectedRows.push({ row_number: rowNumber, field: "quantity", reason: `Invalid integer quantity '${qtyRaw}'.`, raw_values: rawValues });
      continue;
    }
    const quantity = Math.trunc(qtyNum);
    if (quantity <= 0) {
      rejectedRows.push({ row_number: rowNumber, field: "quantity", reason: `Quantity must be greater than zero (got ${quantity}).`, raw_values: rawValues });
      continue;
    }

    let unitPrice = 0;
    let discount = 0;
    try {
      unitPrice = parseMoney(normalized.unit_price ?? "", false);
      discount = parseMoney(normalized.discount ?? "", true);
    } catch (err) {
      rejectedRows.push({
        row_number: rowNumber,
        field: "unit_price",
        reason: err instanceof Error ? err.message : "Invalid currency value.",
        raw_values: rawValues
      });
      continue;
    }

    const statusRaw = (normalized.status || "paid").toLowerCase();
    const mappedStatus = STATUS_MAP[statusRaw];
    if (!mappedStatus) {
      rejectedRows.push({ row_number: rowNumber, field: "status", reason: `Unsupported order status '${statusRaw}'.`, raw_values: rawValues });
      continue;
    }

    // Composite key matches backend deduplication semantics across mixed input formats.
    const dedupeKey = `${orderCode}|${sku}|${email}`;
    if (seenKeys.has(dedupeKey)) {
      deduplicated += 1;
      continue;
    }
    seenKeys.add(dedupeKey);

    const gross = Math.round(quantity * unitPrice * 100) / 100;
    const clampedDiscount = Math.min(discount, gross);
    const lineTotal = Math.round((gross - clampedDiscount) * 100) / 100;

    validRows.push({
      row_number: rowNumber,
      order_code: orderCode,
      order_date: orderDate,
      customer_email: email,
      customer_name: normalizeName(normalized.customer_name ?? "", email),
      country_code: (normalized.country_code || "US").toUpperCase().slice(0, 2),
      sku,
      quantity,
      unit_price: unitPrice,
      discount: clampedDiscount,
      line_total: lineTotal,
      status: mappedStatus
    });
  }

  return {
    filename,
    file_sha256: "client-dry-run",
    dry_run: true,
    status: "dry_run",
    rows_read: validRows.length + deduplicated + rejectedRows.length,
    rows_accepted: validRows.length,
    rows_deduplicated: deduplicated,
    rows_rejected: rejectedRows.length,
    column_mapping: columnMapping,
    valid_rows: validRows,
    rejected_rows: rejectedRows
  };
}
