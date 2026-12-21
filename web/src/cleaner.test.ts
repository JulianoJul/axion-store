import { describe, expect, it } from "vitest";
import { cleanCsvText, parseCsvMatrix } from "./cleaner";
import { serializeCsv } from "./csv";

const VALID_SKUS = new Set(["GPU-RTX4090-24G", "SSD-990PRO-2TB", "MON-XIAOMI-G34"]);

describe("parseCsvMatrix", () => {
  it("handles quoted commas and escaped double quotes", () => {
    const raw = 'Order,Price,Note\nAX-1,"$1,799.99","34"" Monitor"\n';
    const matrix = parseCsvMatrix(raw);
    expect(matrix).toEqual([
      ["Order", "Price", "Note"],
      ["AX-1", "$1,799.99", '34" Monitor']
    ]);
  });
});

describe("cleanCsvText", () => {
  it("normalizes valid rows, removes duplicates, and quarantines invalid data", () => {
    const messy = [
      '"  Order ID ",order date,Customer Email,Customer Name,Country,PRODUCT SKU,Qty,Unit Price,Discount,Status',
      'AX-1,2026-12-18,"  ELENA@EXAMPLE.TEST ",elena morales,us,gpu-rtx4090-24g,1,"$1,799.99",$50.00,PAID',
      "AX-1,2026-12-18,elena@example.test,Elena Morales,US,GPU-RTX4090-24G,1,1799.99,50,paid",
      "AX-2,12/17/2026,new@example.test,New Buyer,es,ssd-990pro-2tb,2,$179.99,,completed",
      "AX-3,2026-12-15,not-an-email,Bad,US,SSD-990PRO-2TB,1,179.99,0,paid",
      "AX-4,2026-12-15,ok@example.test,Bad Sku,US,UNKNOWN-1,1,99.99,0,paid",
      "AX-5,2026-12-15,ok@example.test,Bad Qty,US,SSD-990PRO-2TB,-1,179.99,0,paid",
      "AX-6,not-a-date,ok@example.test,Bad Date,US,MON-XIAOMI-G34,1,349.99,0,paid"
    ].join("\n");

    const report = cleanCsvText(messy, VALID_SKUS, "sample.csv");
    expect(report.rows_read).toBe(7);
    expect(report.rows_accepted).toBe(2);
    expect(report.rows_deduplicated).toBe(1);
    expect(report.rows_rejected).toBe(4);
    expect(report.valid_rows[0]?.line_total).toBe(1749.99);
    expect(report.valid_rows[1]?.order_date).toBe("2026-12-17");
    expect(report.valid_rows[1]?.status).toBe("paid");
    expect(report.rejected_rows.map((r) => r.field)).toEqual(["customer_email", "sku", "quantity", "order_date"]);
  });
  it("returns empty failed report for header-only or blank CSV input", () => {
    const headerOnly = cleanCsvText("Order ID,order date,Customer Email\n", VALID_SKUS, "empty.csv");
    expect(headerOnly.rows_read).toBe(0);
    expect(headerOnly.status).toBe("failed");
    expect(headerOnly.valid_rows).toEqual([]);

    const blank = cleanCsvText("   \n\n", VALID_SKUS, "blank.csv");
    expect(blank.rows_read).toBe(0);
    expect(blank.status).toBe("failed");
  });
});

describe("serializeCsv", () => {
  it("escapes commas and quotes per RFC-4180", () => {
    const out = serializeCsv(["name", "note"], [{ name: "GPU", note: '24GB, "Flagship"' }]);
    expect(out).toBe('name,note\nGPU,"24GB, ""Flagship"""\n');
  });
});
