"""Deterministic synthetic PC hardware dataset seeder and messy sample file generator."""

from __future__ import annotations

import csv
import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook

from axion.db import init_schema, session, utc_now_iso

CATEGORIES: list[tuple[str, str]] = [
    ("gpus", "Graphics Cards"),
    ("cpus", "Processors"),
    ("memory", "Memory"),
    ("storage", "Storage"),
    ("motherboards", "Motherboards"),
    ("peripherals", "Monitors & Peripherals"),
]

PRODUCTS: list[dict] = [
    {
        "sku": "GPU-RTX4090-24G",
        "name": "NVIDIA GeForce RTX 4090 24GB",
        "category_slug": "gpus",
        "subcategory": "Flagship GPU",
        "unit_price": 1799.99,
        "unit_cost": 1340.00,
        "stock_qty": 4,
        "reorder_point": 6,
        "image_path": "img/rtx4090.webp",
        "weight": 12,
    },
    {
        "sku": "GPU-GTX1650-4G",
        "name": "GeForce GTX 1650 OC 4GB",
        "category_slug": "gpus",
        "subcategory": "Entry GPU",
        "unit_price": 169.99,
        "unit_cost": 112.00,
        "stock_qty": 22,
        "reorder_point": 8,
        "image_path": "img/gtx1650.webp",
        "weight": 10,
    },
    {
        "sku": "GPU-RTX4080S-16G",
        "name": "GeForce RTX 4080 Super 16GB",
        "category_slug": "gpus",
        "subcategory": "High-End GPU",
        "unit_price": 1049.99,
        "unit_cost": 775.00,
        "stock_qty": 7,
        "reorder_point": 6,
        "image_path": "img/rtx4090.webp",
        "weight": 9,
    },
    {
        "sku": "CPU-I9-14900K",
        "name": "Intel Core i9-14900K 24-Core",
        "category_slug": "cpus",
        "subcategory": "Desktop CPU",
        "unit_price": 569.99,
        "unit_cost": 410.00,
        "stock_qty": 11,
        "reorder_point": 6,
        "image_path": "img/cpu-i9.webp",
        "weight": 13,
    },
    {
        "sku": "CPU-R7-5700X",
        "name": "AMD Ryzen 7 5700X 8-Core",
        "category_slug": "cpus",
        "subcategory": "Desktop CPU",
        "unit_price": 189.99,
        "unit_cost": 126.00,
        "stock_qty": 18,
        "reorder_point": 8,
        "image_path": "img/cpu-ryzen7.webp",
        "weight": 14,
    },
    {
        "sku": "CPU-R7-7800X3D",
        "name": "AMD Ryzen 7 7800X3D AM5",
        "category_slug": "cpus",
        "subcategory": "Gaming CPU",
        "unit_price": 399.99,
        "unit_cost": 278.00,
        "stock_qty": 3,
        "reorder_point": 7,
        "image_path": "img/cpu-ryzen7.webp",
        "weight": 15,
    },
    {
        "sku": "RAM-DDR5-32G-6000",
        "name": "DDR5 32GB (2x16GB) 6000MT/s",
        "category_slug": "memory",
        "subcategory": "DDR5 Kit",
        "unit_price": 114.99,
        "unit_cost": 68.00,
        "stock_qty": 32,
        "reorder_point": 10,
        "image_path": "img/ram-ddr5.webp",
        "weight": 16,
    },
    {
        "sku": "RAM-CORSAIR-64G",
        "name": "Corsair Vengeance 64GB DDR5 Kit",
        "category_slug": "memory",
        "subcategory": "DDR5 Kit",
        "unit_price": 219.99,
        "unit_cost": 142.00,
        "stock_qty": 9,
        "reorder_point": 8,
        "image_path": "img/ram-corsair-kit.webp",
        "weight": 9,
    },
    {
        "sku": "SSD-990PRO-2TB",
        "name": "Samsung 990 Pro 2TB NVMe Gen4",
        "category_slug": "storage",
        "subcategory": "NVMe SSD",
        "unit_price": 179.99,
        "unit_cost": 110.00,
        "stock_qty": 6,
        "reorder_point": 10,
        "image_path": "img/ssd-990pro.webp",
        "weight": 17,
    },
    {
        "sku": "SSD-990PRO-4TB",
        "name": "Samsung 990 Pro 4TB NVMe Gen4",
        "category_slug": "storage",
        "subcategory": "NVMe SSD",
        "unit_price": 319.99,
        "unit_cost": 205.00,
        "stock_qty": 14,
        "reorder_point": 6,
        "image_path": "img/ssd-990pro.webp",
        "weight": 8,
    },
    {
        "sku": "MB-ASUS-Z790",
        "name": "ASUS ROG Strix Z790-E WiFi",
        "category_slug": "motherboards",
        "subcategory": "ATX Motherboard",
        "unit_price": 429.99,
        "unit_cost": 295.00,
        "stock_qty": 8,
        "reorder_point": 6,
        "image_path": "img/mobo-asus.webp",
        "weight": 10,
    },
    {
        "sku": "MB-ASUS-B650",
        "name": "ASUS TUF Gaming B650-Plus WiFi",
        "category_slug": "motherboards",
        "subcategory": "ATX Motherboard",
        "unit_price": 199.99,
        "unit_cost": 134.00,
        "stock_qty": 15,
        "reorder_point": 6,
        "image_path": "img/mobo-asus.webp",
        "weight": 11,
    },
    {
        "sku": "MON-XIAOMI-G34",
        "name": "Xiaomi Curved Gaming Monitor 34\"",
        "category_slug": "peripherals",
        "subcategory": "Ultrawide Monitor",
        "unit_price": 349.99,
        "unit_cost": 235.00,
        "stock_qty": 5,
        "reorder_point": 6,
        "image_path": "img/monitor-g34.webp",
        "weight": 11,
    },
    {
        "sku": "MOU-HP-WIRELESS",
        "name": "HP Dual-Mode Ergonomic Mouse",
        "category_slug": "peripherals",
        "subcategory": "Mouse",
        "unit_price": 29.99,
        "unit_cost": 13.50,
        "stock_qty": 48,
        "reorder_point": 15,
        "image_path": "img/mouse-hp.webp",
        "weight": 15,
    },
]

SYNTHETIC_CUSTOMERS: list[tuple[str, str, str, str]] = [
    ("elena.morales@example.test", "Elena Morales", "US", "vip"),
    ("marcus.reed@example.test", "Marcus Reed", "US", "vip"),
    ("sofia.alvarez@example.test", "Sofia Alvarez", "CO", "vip"),
    ("daniel.kim@example.test", "Daniel Kim", "CA", "vip"),
    ("camila.torres@example.test", "Camila Torres", "MX", "vip"),
    ("liam.oconnor@example.test", "Liam O'Connor", "GB", "vip"),
    ("valeria.diaz@example.test", "Valeria Diaz", "ES", "active"),
    ("noah.patel@example.test", "Noah Patel", "US", "active"),
    ("lucas.mendez@example.test", "Lucas Mendez", "AR", "active"),
    ("hannah.weber@example.test", "Hannah Weber", "DE", "active"),
    ("mateo.silva@example.test", "Mateo Silva", "CL", "active"),
    ("chloe.martin@example.test", "Chloe Martin", "FR", "active"),
    ("diego.castro@example.test", "Diego Castro", "PE", "active"),
    ("olivia.brooks@example.test", "Olivia Brooks", "US", "active"),
    ("andres.vega@example.test", "Andres Vega", "VE", "active"),
    ("maya.singh@example.test", "Maya Singh", "CA", "active"),
    ("javier.rojas@example.test", "Javier Rojas", "MX", "active"),
    ("emma.wright@example.test", "Emma Wright", "GB", "active"),
    ("tomas.herrera@example.test", "Tomas Herrera", "CO", "inactive"),
    ("claire.dubois@example.test", "Claire Dubois", "FR", "inactive"),
    ("sergio.navarro@example.test", "Sergio Navarro", "ES", "inactive"),
    ("grace.chen@example.test", "Grace Chen", "US", "inactive"),
    ("pablo.ortiz@example.test", "Pablo Ortiz", "VE", "new"),
    ("rachel.green@example.test", "Rachel Green", "US", "new"),
    ("ivan.molina@example.test", "Ivan Molina", "AR", "new"),
    ("nora.lindqvist@example.test", "Nora Lindqvist", "SE", "new"),
    ("carlos.ruiz@example.test", "Carlos Ruiz", "MX", "new"),
    ("amelia.scott@example.test", "Amelia Scott", "AU", "new"),
]

MESSY_SAMPLE_HEADERS = [
    "  Order ID ",
    "order date",
    "Customer Email",
    "Customer Name",
    "Country",
    "PRODUCT SKU",
    "Qty",
    "Unit Price",
    "Discount",
    "Status",
]

MESSY_SAMPLE_ROWS: list[list[str]] = [
    ["AX-IMP-9001", "2026-12-18", "  ELENA.MORALES@EXAMPLE.TEST ", "  elena morales ", "us", "gpu-rtx4090-24g", "1", "$1,799.99", "$50.00", "PAID"],
    ["AX-IMP-9001", "2026-12-18", "elena.morales@example.test", "Elena Morales", "US", "GPU-RTX4090-24G", "1", "1799.99", "50", "paid"],
    ["AX-IMP-9002", "12/17/2026", "lucas.new@example.test", "Lucas Fernandez", "es", "ssd-990pro-2tb", "2", "$179.99", "", "Paid"],
    ["AX-IMP-9003", "2026/12/16", "priya.nair@example.test", "Priya Nair", "ca", "CPU-R7-7800X3D", "1", "399.99", "$0.00", "pending"],
    ["AX-IMP-9004", "2026-12-15", "bad-email-format", "Broken Row", "US", "RAM-DDR5-32G-6000", "1", "114.99", "0", "paid"],
    ["AX-IMP-9005", "2026-12-15", "marcus.reed@example.test", "Marcus Reed", "US", "UNKNOWN-SKU-999", "1", "99.99", "0", "paid"],
    ["AX-IMP-9006", "2026-12-14", "camila.torres@example.test", "Camila Torres", "MX", "MB-ASUS-Z790", "-2", "429.99", "0", "paid"],
    ["AX-IMP-9007", "2026-12-14", "daniel.kim@example.test", "Daniel Kim", "CA", "MON-XIAOMI-G34", "1", "$349.99", "20", "completed"],
    ["AX-IMP-9007", "12/14/2026", "daniel.kim@example.test", "Daniel Kim", "CA", "MON-XIAOMI-G34", "1", "349.99", "20.00", "paid"],
    ["AX-IMP-9008", "2026-12-13", "noah.patel@example.test", "Noah Patel", "US", "RAM-CORSAIR-64G", "1", "$219.99", "10", "Paid"],
    ["AX-IMP-9009", "not-a-date", "hannah.weber@example.test", "Hannah Weber", "DE", "MOU-HP-WIRELESS", "3", "29.99", "0", "paid"],
    ["AX-IMP-9010", "2026-12-12", "mateo.silva@example.test", "Mateo Silva", "CL", "CPU-I9-14900K", "1", "$569.99", "0", "paid"],
]

def build_messy_sample_csv() -> str:
    lines = [",".join(f'"{col}"' if " " in col or "," in col else col for col in MESSY_SAMPLE_HEADERS)]
    for row in MESSY_SAMPLE_ROWS:
        escaped = [f'"{cell}"' if any(ch in cell for ch in (",", '"')) else cell for cell in row]
        lines.append(",".join(escaped))
    return "\n".join(lines) + "\n"

def write_sample_files(sample_dir: Path) -> tuple[Path, Path]:
    sample_dir.mkdir(parents=True, exist_ok=True)
    csv_path = sample_dir / "messy_orders_sample.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(MESSY_SAMPLE_HEADERS)
        writer.writerows(MESSY_SAMPLE_ROWS)

    xlsx_path = sample_dir / "messy_orders_sample.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "raw_orders"
    ws.append(MESSY_SAMPLE_HEADERS)
    for row in MESSY_SAMPLE_ROWS:
        ws.append(row)
    wb.save(xlsx_path)
    return csv_path, xlsx_path

def _iso_dt(dt: datetime) -> str:
    return dt.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")

def seed_database(
    db_path: Path,
    reset: bool = False,
    seed: int = 42,
    sample_dir: Path | None = None,
    reference_now: datetime | None = None,
) -> dict[str, int | str]:
    init_schema(db_path, reset=reset)

    if sample_dir is not None:
        write_sample_files(sample_dir)

    with session(db_path) as conn:
        existing = int(conn.execute("SELECT COUNT(*) FROM products").fetchone()[0])
        # Idempotent guard: re-running without --reset preserves existing database state.
        if existing > 0 and not reset:
            return {
                "status": "skipped",
                "categories": int(conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]),
                "products": existing,
                "customers": int(conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]),
                "orders": int(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]),
                "views": int(conn.execute("SELECT COUNT(*) FROM product_views").fetchone()[0]),
            }

        # Seeded PRNG keeps demo metrics and automated evals reproducible across machines.
        rng = random.Random(seed)
        now = (reference_now or datetime.now(UTC)).replace(minute=0, second=0, microsecond=0)

        cat_ids: dict[str, int] = {}
        for slug, name in CATEGORIES:
            cur = conn.execute(
                "INSERT INTO categories (slug, name) VALUES (?, ?)",
                (slug, name),
            )
            if cur.lastrowid is None:
                raise RuntimeError(f"Insert into categories failed for slug '{slug}'.")
            cat_ids[slug] = int(cur.lastrowid)

        product_rows: list[tuple[int, dict]] = []
        for item in PRODUCTS:
            cur = conn.execute(
                """
                INSERT INTO products
                    (sku, name, category_id, subcategory, unit_price, unit_cost, stock_qty, reorder_point, image_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["sku"],
                    item["name"],
                    cat_ids[item["category_slug"]],
                    item["subcategory"],
                    item["unit_price"],
                    item["unit_cost"],
                    item["stock_qty"],
                    item["reorder_point"],
                    item["image_path"],
                ),
            )
            if cur.lastrowid is None:
                raise RuntimeError(f"Insert into products failed for SKU '{item['sku']}'.")
            product_rows.append((int(cur.lastrowid), item))

        weights = [item["weight"] for _, item in product_rows]
        customer_records: list[tuple[int, str]] = []
        for email, full_name, country_code, cohort in SYNTHETIC_CUSTOMERS:
            joined_days = rng.randint(15, 110) if cohort != "new" else rng.randint(2, 12)
            cur = conn.execute(
                """
                INSERT INTO customers (email, full_name, country_code, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (email, full_name, country_code, _iso_dt(now - timedelta(days=joined_days))),
            )
            if cur.lastrowid is None:
                raise RuntimeError(f"Insert into customers failed for email '{email}'.")
            customer_records.append((int(cur.lastrowid), cohort))

        order_counter = 1001
        total_views = 0

        for customer_id, cohort in customer_records:
            if cohort == "vip":
                order_count = rng.randint(4, 6)
                day_window = (0, 14)
                view_count = rng.randint(18, 28)
            elif cohort == "active":
                order_count = rng.randint(2, 3)
                day_window = (1, 21)
                view_count = rng.randint(10, 18)
            elif cohort == "inactive":
                order_count = 1
                day_window = (22, 29)
                view_count = rng.randint(5, 10)
            else:
                order_count = 0
                day_window = (0, 10)
                view_count = rng.randint(4, 9)

            for _ in range(view_count):
                pid, _ = rng.choices(product_rows, weights=weights, k=1)[0]
                viewed_at = now - timedelta(
                    days=rng.randint(day_window[0], min(29, day_window[1] + 2)),
                    hours=rng.randint(0, 23),
                )
                conn.execute(
                    "INSERT INTO product_views (product_id, customer_id, viewed_at) VALUES (?, ?, ?)",
                    (pid, customer_id, _iso_dt(viewed_at)),
                )
                total_views += 1

            for _ in range(order_count):
                order_dt = now - timedelta(
                    days=rng.randint(day_window[0], day_window[1]),
                    hours=rng.randint(1, 20),
                )
                order_code = f"AX-SEED-{order_counter}"
                order_counter += 1

                line_count = rng.randint(1, 3)
                chosen = rng.choices(product_rows, weights=weights, k=line_count)
                item_map: dict[int, tuple[int, float]] = {}
                for pid, item in chosen:
                    prev_qty, _ = item_map.get(pid, (0, item["unit_price"]))
                    item_map[pid] = (prev_qty + rng.randint(1, 2 if item["unit_price"] < 300 else 1), item["unit_price"])

                subtotal = round(sum(qty * price for qty, price in item_map.values()), 2)
                discount = round(subtotal * (0.05 if cohort == "vip" and subtotal > 400 else 0.0), 2)
                total = round(max(0.0, subtotal - discount), 2)

                cur = conn.execute(
                    """
                    INSERT INTO orders (order_code, customer_id, status, subtotal, discount, total, created_at)
                    VALUES (?, ?, 'paid', ?, ?, ?, ?)
                    """,
                    (order_code, customer_id, subtotal, discount, total, _iso_dt(order_dt)),
                )
                if cur.lastrowid is None:
                    raise RuntimeError(f"Insert into orders failed for order_code '{order_code}'.")
                order_id = int(cur.lastrowid)

                for pid, (qty, unit_price) in item_map.items():
                    line_total = round(qty * unit_price, 2)
                    conn.execute(
                        """
                        INSERT INTO order_items (order_id, product_id, quantity, unit_price, line_total)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (order_id, pid, qty, unit_price, line_total),
                    )
                    conn.execute(
                        """
                        INSERT INTO cart_events (customer_id, product_id, action, quantity, unit_price, created_at)
                        VALUES (?, ?, 'add', ?, ?, ?)
                        """,
                        (customer_id, pid, qty, unit_price, _iso_dt(order_dt - timedelta(minutes=25))),
                    )
                    conn.execute(
                        """
                        INSERT INTO cart_events (customer_id, product_id, action, quantity, unit_price, created_at)
                        VALUES (?, ?, 'checkout', ?, ?, ?)
                        """,
                        (customer_id, pid, qty, unit_price, _iso_dt(order_dt)),
                    )

            if cohort in ("active", "new") and rng.random() < 0.65:
                pid, item = rng.choices(product_rows, weights=weights, k=1)[0]
                abandon_dt = now - timedelta(days=rng.randint(0, 7), hours=rng.randint(1, 18))
                conn.execute(
                    """
                    INSERT INTO cart_events (customer_id, product_id, action, quantity, unit_price, created_at)
                    VALUES (?, ?, 'add', 1, ?, ?)
                    """,
                    (customer_id, pid, item["unit_price"], _iso_dt(abandon_dt - timedelta(minutes=15))),
                )
                conn.execute(
                    """
                    INSERT INTO cart_events (customer_id, product_id, action, quantity, unit_price, created_at)
                    VALUES (?, ?, 'abandon', 1, ?, ?)
                    """,
                    (customer_id, pid, item["unit_price"], _iso_dt(abandon_dt)),
                )

        for _ in range(220):
            pid, _ = rng.choices(product_rows, weights=weights, k=1)[0]
            viewed_at = now - timedelta(days=rng.randint(0, 29), hours=rng.randint(0, 23))
            conn.execute(
                "INSERT INTO product_views (product_id, customer_id, viewed_at) VALUES (?, NULL, ?)",
                (pid, _iso_dt(viewed_at)),
            )
            total_views += 1

        orders_total = int(conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0])
        seed_time = utc_now_iso()
        conn.execute(
            """
            INSERT INTO ingestion_runs
                (filename, file_sha256, rows_read, rows_accepted, rows_deduplicated, rows_rejected, status, created_at)
            VALUES (?, ?, ?, ?, 0, 0, 'completed', ?)
            """,
            ("seed_baseline_v2.synthetic", "deterministic-seed-42", orders_total, orders_total, seed_time),
        )
        conn.execute(
            """
            INSERT INTO audit_log (entity_type, entity_id, action, detail_json, created_at)
            VALUES ('database', 'seed', 'initialized', ?, ?)
            """,
            (json.dumps({"seed": seed, "products": len(product_rows), "orders": orders_total}), seed_time),
        )

        return {
            "status": "seeded",
            "categories": len(cat_ids),
            "products": len(product_rows),
            "customers": len(customer_records),
            "orders": orders_total,
            "views": total_views,
        }
