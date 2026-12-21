"""SQLite CTE and window-function analytics builder for KPIs, trends, inventory, and RFM cohorts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

from axion.db import get_schema_version, session, utc_now_iso
from axion.pipeline.seed import build_messy_sample_csv
from axion.schemas import (
    AnalyticsSnapshot,
    CategoryMetric,
    CustomerRfm,
    DailyTrendPoint,
    IngestionRunRecord,
    KpiSummary,
    ProductMetric,
    SegmentSummary,
    SnapshotMetadata,
)

StockStatus = Literal["critical", "low", "healthy"]
SegmentName = Literal["vip", "active", "new", "inactive"]


# Flag critical replenishment risk at <=50% of reorder point (minimum floor of 3 units).
def _compute_stock_status(stock_qty: int, reorder_point: int) -> StockStatus:
    if stock_qty <= max(3, reorder_point // 2):
        return "critical"
    if stock_qty <= reorder_point:
        return "low"
    return "healthy"

def build_analytics_snapshot(db_path: Path, period_days: int = 30) -> AnalyticsSnapshot:
    now_iso = utc_now_iso()
    schema_version = get_schema_version(db_path)

    with session(db_path) as conn:
        max_date_row = conn.execute(
            """
            SELECT MAX(dt) AS max_dt FROM (
                SELECT MAX(SUBSTR(created_at, 1, 10)) AS dt FROM orders
                UNION ALL
                SELECT MAX(SUBSTR(viewed_at, 1, 10)) AS dt FROM product_views
            )
            """
        ).fetchone()
        # Anchor rolling window to latest dataset event so historical snapshots never show blank trailing days.
        if max_date_row and max_date_row["max_dt"]:
            anchor_date = datetime.strptime(str(max_date_row["max_dt"]), "%Y-%m-%d").replace(tzinfo=UTC)
        else:
            anchor_date = datetime.now(UTC)

        order_totals = conn.execute(
            """
            SELECT
                COUNT(*) AS total_orders,
                COALESCE(SUM(total), 0.0) AS total_revenue
            FROM orders
            WHERE status != 'cancelled'
            """
        ).fetchone()
        total_orders = int(order_totals["total_orders"])
        total_revenue = round(float(order_totals["total_revenue"]), 2)

        item_agg = conn.execute(
            """
            SELECT
                COALESCE(SUM(oi.quantity), 0) AS units_sold,
                COALESCE(SUM(oi.line_total - (oi.quantity * p.unit_cost)), 0.0) AS gross_profit
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            JOIN products p ON p.id = oi.product_id
            WHERE o.status != 'cancelled'
            """
        ).fetchone()
        units_sold = int(item_agg["units_sold"])
        gross_profit = round(float(item_agg["gross_profit"]), 2)
        gross_margin_pct = round((gross_profit / total_revenue) * 100, 1) if total_revenue > 0 else 0.0
        avg_order_value = round(total_revenue / total_orders, 2) if total_orders > 0 else 0.0

        total_views = int(conn.execute("SELECT COUNT(*) FROM product_views").fetchone()[0])
        total_cart_adds = int(
            conn.execute("SELECT COALESCE(SUM(quantity), 0) FROM cart_events WHERE action = 'add'").fetchone()[0]
        )
        abandoned_row = conn.execute(
            """
            SELECT
                COUNT(*) AS cnt,
                COALESCE(SUM(quantity * unit_price), 0.0) AS val
            FROM cart_events
            WHERE action = 'abandon'
            """
        ).fetchone()
        abandoned_carts = int(abandoned_row["cnt"])
        abandoned_value = round(float(abandoned_row["val"]), 2)

        total_customers = int(conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0])
        active_shoppers = int(
            conn.execute("SELECT COUNT(DISTINCT customer_id) FROM orders WHERE status != 'cancelled'").fetchone()[0]
        )

        product_sql_rows = conn.execute(
            """
            WITH prod_sales AS (
                SELECT
                    oi.product_id,
                    SUM(oi.quantity) AS units_sold,
                    SUM(oi.line_total) AS revenue,
                    SUM(oi.line_total - (oi.quantity * p2.unit_cost)) AS gross_profit
                FROM order_items oi
                JOIN orders o ON o.id = oi.order_id
                JOIN products p2 ON p2.id = oi.product_id
                WHERE o.status != 'cancelled'
                GROUP BY oi.product_id
            ),
            prod_views AS (
                SELECT product_id, COUNT(*) AS views
                FROM product_views
                GROUP BY product_id
            ),
            prod_carts AS (
                SELECT product_id, SUM(quantity) AS cart_adds
                FROM cart_events
                WHERE action = 'add'
                GROUP BY product_id
            )
            SELECT
                p.id AS product_id,
                p.sku,
                p.name,
                c.name AS category,
                c.slug AS category_slug,
                p.subcategory,
                p.unit_price,
                p.unit_cost,
                p.stock_qty,
                p.reorder_point,
                p.image_path,
                COALESCE(v.views, 0) AS views,
                COALESCE(ca.cart_adds, 0) AS cart_adds,
                COALESCE(s.units_sold, 0) AS units_sold,
                COALESCE(s.revenue, 0.0) AS revenue,
                COALESCE(s.gross_profit, 0.0) AS gross_profit
            FROM products p
            JOIN categories c ON c.id = p.category_id
            LEFT JOIN prod_views v ON v.product_id = p.id
            LEFT JOIN prod_carts ca ON ca.product_id = p.id
            LEFT JOIN prod_sales s ON s.product_id = p.id
            ORDER BY revenue DESC, views DESC, p.id ASC
            """
        ).fetchall()

        products: list[ProductMetric] = []
        low_stock = 0
        critical_stock = 0
        for row in product_sql_rows:
            views = int(row["views"])
            cart_adds = int(row["cart_adds"])
            sold = int(row["units_sold"])
            rev = round(float(row["revenue"]), 2)
            profit = round(float(row["gross_profit"]), 2)
            stock_qty = int(row["stock_qty"])
            reorder_point = int(row["reorder_point"])
            status = _compute_stock_status(stock_qty, reorder_point)
            if status == "critical":
                critical_stock += 1
                low_stock += 1
            elif status == "low":
                low_stock += 1
            daily_velocity = sold / max(1, period_days)
            days_of_cover = round(stock_qty / daily_velocity, 1) if daily_velocity > 0 else 999.0
            products.append(
                ProductMetric(
                    product_id=int(row["product_id"]),
                    sku=str(row["sku"]),
                    name=str(row["name"]),
                    category=str(row["category"]),
                    category_slug=str(row["category_slug"]),
                    subcategory=str(row["subcategory"]),
                    unit_price=round(float(row["unit_price"]), 2),
                    unit_cost=round(float(row["unit_cost"]), 2),
                    stock_qty=stock_qty,
                    reorder_point=reorder_point,
                    image_path=str(row["image_path"]),
                    views=views,
                    cart_adds=cart_adds,
                    units_sold=sold,
                    revenue=rev,
                    gross_profit=profit,
                    view_to_cart_pct=min(100.0, round((cart_adds / views) * 100, 1)) if views > 0 else 0.0,
                    conversion_pct=min(100.0, round((sold / cart_adds) * 100, 1)) if cart_adds > 0 else 0.0,
                    days_of_cover=days_of_cover,
                    stock_status=status,
                )
            )

        category_sql_rows = conn.execute(
            """
            WITH cat_sales AS (
                SELECT
                    p.category_id,
                    COUNT(DISTINCT o.id) AS orders,
                    SUM(oi.quantity) AS units_sold,
                    SUM(oi.line_total) AS revenue,
                    SUM(oi.line_total - (oi.quantity * p.unit_cost)) AS gross_profit
                FROM order_items oi
                JOIN orders o ON o.id = oi.order_id
                JOIN products p ON p.id = oi.product_id
                WHERE o.status != 'cancelled'
                GROUP BY p.category_id
            ),
            cat_views AS (
                SELECT p.category_id, COUNT(*) AS views
                FROM product_views pv
                JOIN products p ON p.id = pv.product_id
                GROUP BY p.category_id
            ),
            cat_carts AS (
                SELECT p.category_id, SUM(ce.quantity) AS cart_adds
                FROM cart_events ce
                JOIN products p ON p.id = ce.product_id
                WHERE ce.action = 'add'
                GROUP BY p.category_id
            )
            SELECT
                c.slug,
                c.name,
                COALESCE(s.revenue, 0.0) AS revenue,
                COALESCE(s.gross_profit, 0.0) AS gross_profit,
                COALESCE(s.orders, 0) AS orders,
                COALESCE(s.units_sold, 0) AS units_sold,
                COALESCE(v.views, 0) AS views,
                COALESCE(ca.cart_adds, 0) AS cart_adds
            FROM categories c
            LEFT JOIN cat_sales s ON s.category_id = c.id
            LEFT JOIN cat_views v ON v.category_id = c.id
            LEFT JOIN cat_carts ca ON ca.category_id = c.id
            ORDER BY revenue DESC, c.name ASC
            """
        ).fetchall()

        categories: list[CategoryMetric] = []
        for row in category_sql_rows:
            rev = round(float(row["revenue"]), 2)
            profit = round(float(row["gross_profit"]), 2)
            cart_adds = int(row["cart_adds"])
            sold = int(row["units_sold"])
            categories.append(
                CategoryMetric(
                    slug=str(row["slug"]),
                    name=str(row["name"]),
                    revenue=rev,
                    gross_profit=profit,
                    gross_margin_pct=round((profit / rev) * 100, 1) if rev > 0 else 0.0,
                    revenue_share_pct=round((rev / total_revenue) * 100, 1) if total_revenue > 0 else 0.0,
                    orders=int(row["orders"]),
                    units_sold=sold,
                    views=int(row["views"]),
                    cart_adds=cart_adds,
                    conversion_pct=min(100.0, round((sold / cart_adds) * 100, 1)) if cart_adds > 0 else 0.0,
                )
            )

        trend_order_rows = conn.execute(
            """
            SELECT
                SUBSTR(o.created_at, 1, 10) AS day,
                COUNT(DISTINCT o.id) AS orders,
                ROUND(SUM(o.total), 2) AS revenue,
                COALESCE((
                    SELECT SUM(oi.quantity)
                    FROM order_items oi
                    JOIN orders o2 ON o2.id = oi.order_id
                    WHERE SUBSTR(o2.created_at, 1, 10) = SUBSTR(o.created_at, 1, 10)
                      AND o2.status != 'cancelled'
                ), 0) AS units_sold
            FROM orders o
            WHERE o.status != 'cancelled'
            GROUP BY SUBSTR(o.created_at, 1, 10)
            """
        ).fetchall()
        order_by_day = {str(r["day"]): r for r in trend_order_rows}

        view_day_rows = conn.execute(
            """
            SELECT SUBSTR(viewed_at, 1, 10) AS day, COUNT(*) AS views
            FROM product_views
            GROUP BY SUBSTR(viewed_at, 1, 10)
            """
        ).fetchall()
        views_by_day = {str(r["day"]): int(r["views"]) for r in view_day_rows}

        daily_trend: list[DailyTrendPoint] = []
        for offset in range(period_days - 1, -1, -1):
            day_str = (anchor_date - timedelta(days=offset)).strftime("%Y-%m-%d")
            ord_row = order_by_day.get(day_str)
            daily_trend.append(
                DailyTrendPoint(
                    date=day_str,
                    orders=int(ord_row["orders"]) if ord_row else 0,
                    revenue=round(float(ord_row["revenue"]), 2) if ord_row else 0.0,
                    units_sold=int(ord_row["units_sold"]) if ord_row else 0,
                    views=views_by_day.get(day_str, 0),
                )
            )

        # Rank buying customers into monetary tertiles directly inside SQLite before assigning cohorts.
        customer_rows = conn.execute(
            """
            WITH cust_orders AS (
                SELECT
                    o.customer_id,
                    COUNT(DISTINCT o.id) AS orders_count,
                    SUM(o.total) AS total_spend,
                    MAX(SUBSTR(o.created_at, 1, 10)) AS last_order_date
                FROM orders o
                WHERE o.status != 'cancelled'
                GROUP BY o.customer_id
            ),
            cust_units AS (
                SELECT
                    o.customer_id,
                    SUM(oi.quantity) AS units_purchased
                FROM order_items oi
                JOIN orders o ON o.id = oi.order_id
                WHERE o.status != 'cancelled'
                GROUP BY o.customer_id
            ),
            cust_views AS (
                SELECT customer_id, COUNT(*) AS views_count
                FROM product_views
                WHERE customer_id IS NOT NULL
                GROUP BY customer_id
            ),
            scored AS (
                SELECT
                    c.id AS customer_id,
                    c.full_name,
                    c.email,
                    c.country_code,
                    COALESCE(co.orders_count, 0) AS orders_count,
                    COALESCE(cu.units_purchased, 0) AS units_purchased,
                    COALESCE(co.total_spend, 0.0) AS total_spend,
                    COALESCE(cv.views_count, 0) AS views_count,
                    co.last_order_date,
                    CAST(COALESCE(JULIANDAY(?) - JULIANDAY(co.last_order_date), 999) AS INTEGER) AS recency_days,
                    CASE
                        WHEN COALESCE(co.orders_count, 0) = 0 THEN 0
                        ELSE NTILE(3) OVER (ORDER BY COALESCE(co.total_spend, 0.0))
                    END AS monetary_rank
                FROM customers c
                LEFT JOIN cust_orders co ON co.customer_id = c.id
                LEFT JOIN cust_units cu ON cu.customer_id = c.id
                LEFT JOIN cust_views cv ON cv.customer_id = c.id
            )
            SELECT * FROM scored
            ORDER BY total_spend DESC, views_count DESC, full_name ASC
            """,
            (anchor_date.strftime("%Y-%m-%d"),),
        ).fetchall()

        customers: list[CustomerRfm] = []
        seg_counts: dict[str, int] = {"vip": 0, "active": 0, "new": 0, "inactive": 0}
        seg_revenue: dict[str, float] = {"vip": 0.0, "active": 0.0, "new": 0.0, "inactive": 0.0}

        for row in customer_rows:
            orders_count = int(row["orders_count"])
            total_spend = round(float(row["total_spend"]), 2)
            recency = max(0, int(row["recency_days"]))
            segment: SegmentName
            if orders_count == 0:
                segment = "new"
                rfm_score = 1
            elif orders_count >= 4 or (int(row["monetary_rank"]) == 3 and total_spend >= 1800 and recency <= 20):
                segment = "vip"
                rfm_score = 5
            elif recency > 21:
                segment = "inactive"
                rfm_score = 2
            else:
                segment = "active"
                rfm_score = 4 if total_spend >= 800 else 3

            seg_counts[segment] += 1
            seg_revenue[segment] = round(seg_revenue[segment] + total_spend, 2)
            customers.append(
                CustomerRfm(
                    customer_id=int(row["customer_id"]),
                    full_name=str(row["full_name"]),
                    email=str(row["email"]),
                    country_code=str(row["country_code"]),
                    segment=segment,
                    orders_count=orders_count,
                    units_purchased=int(row["units_purchased"]),
                    total_spend=total_spend,
                    avg_order_value=round(total_spend / orders_count, 2) if orders_count > 0 else 0.0,
                    views_count=int(row["views_count"]),
                    recency_days=recency if orders_count > 0 else 0,
                    rfm_score=rfm_score,
                    last_order_date=str(row["last_order_date"]) if row["last_order_date"] else None,
                )
            )

        segments = [
            SegmentSummary(
                segment=seg,
                customers=seg_counts[seg],
                revenue=seg_revenue[seg],
                share_pct=round((seg_counts[seg] / total_customers) * 100, 1) if total_customers > 0 else 0.0,
            )
            for seg in ("vip", "active", "new", "inactive")
        ]

        run_rows = conn.execute(
            """
            SELECT id, filename, file_sha256, rows_read, rows_accepted, rows_deduplicated, rows_rejected, status, created_at
            FROM ingestion_runs
            ORDER BY id DESC
            LIMIT 25
            """
        ).fetchall()
        ingestion_runs = [
            IngestionRunRecord(
                id=int(r["id"]),
                filename=str(r["filename"]),
                file_sha256=str(r["file_sha256"])[:12],
                rows_read=int(r["rows_read"]),
                rows_accepted=int(r["rows_accepted"]),
                rows_deduplicated=int(r["rows_deduplicated"]),
                rows_rejected=int(r["rows_rejected"]),
                status=str(r["status"]),
                created_at=str(r["created_at"]),
            )
            for r in run_rows
        ]

    kpis = KpiSummary(
        total_revenue=total_revenue,
        gross_profit=gross_profit,
        gross_margin_pct=gross_margin_pct,
        total_orders=total_orders,
        avg_order_value=avg_order_value,
        units_sold=units_sold,
        total_customers=total_customers,
        active_shoppers=active_shoppers,
        total_products=len(products),
        low_stock_products=low_stock,
        critical_stock_products=critical_stock,
        total_views=total_views,
        total_cart_adds=total_cart_adds,
        view_to_cart_rate=min(100.0, round((total_cart_adds / total_views) * 100, 1)) if total_views > 0 else 0.0,
        cart_to_order_rate=min(100.0, round((units_sold / total_cart_adds) * 100, 1)) if total_cart_adds > 0 else 0.0,
        abandoned_carts=abandoned_carts,
        abandoned_value=abandoned_value,
    )

    return AnalyticsSnapshot(
        metadata=SnapshotMetadata(
            generated_at=now_iso,
            database_engine="sqlite",
            schema_version=schema_version,
            period_days=period_days,
            dataset_notice="100% synthetic PC hardware dataset generated deterministically by axion seed. No real customer data is stored.",
        ),
        kpis=kpis,
        daily_trend=daily_trend,
        categories=categories,
        products=products,
        segments=segments,
        customers=customers,
        ingestion_runs=ingestion_runs,
        sample_messy_csv=build_messy_sample_csv(),
    )
