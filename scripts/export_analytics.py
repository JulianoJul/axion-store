#!/usr/bin/env python3
"""Python ETL & analytics reporting script for Axion Store.

Queries the configured SQLite or MySQL SQLAlchemy database and exports:
  - summary_kpis.csv
  - top_products.csv
  - category_metrics.csv
  - user_activity.csv
  - analytics_snapshot.json (used to power the interactive static demo)
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import (  # noqa: E402
    Categoria,
    DetallePedido,
    HistorialCarrito,
    MetricaCategoria,
    Pedido,
    Producto,
    TransaccionWallet,
    Usuario,
    VistaProducto,
    Wallet,
    create_app,
    db,
    utc_now,
)

# Maps Flask static image paths to lightweight demo thumbnails in demo/img/
DEMO_THUMBNAIL_MAP: dict[str, str] = {
    "img/RTX4090.png": "img/rtx4090.webp",
    "img/Gtx.png": "img/gtx1650.webp",
    "img/MonitorXiaomiG34.png": "img/monitor-g34.webp",
    "img/1763660400_memoria_ram_corsair.png": "img/ram-corsair-kit.webp",
    "img/1763915066_Procesador-Amd-Ryzen-7-5700X-Ghz-AM4_42712_1.jpeg": "img/cpu-ryzen7.webp",
    "img/1763951370_c06444203.png": "img/mouse-hp.webp",
    "img/1763951711_w800.png": "img/mobo-asus.webp",
    "img/1763952504_1697445940_1781470.png": "img/cpu-i9.webp",
    "img/1763952681_cc4d1f7a-ac7e-44d6-b493-ff98c6a20de6.6d83e4629c14da08ed0e9222cb7e841f.jpg": "img/ram-ddr5.webp",
    "img/1763952852_71OWtcxKgvL.jpg": "img/ssd-990pro.webp",
}


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_analytics_snapshot(flask_app=None) -> dict[str, Any]:
    """Query the SQLAlchemy database and return normalized analytics tables and KPIs."""
    target_app = flask_app or create_app()
    now = utc_now()

    with target_app.app_context():
        uri = str(target_app.config.get("SQLALCHEMY_DATABASE_URI", ""))
        engine_name = "mysql" if uri.startswith("mysql") else "sqlite"

        # Aggregate product metrics
        views_by_prod = dict(
            db.session.query(
                VistaProducto.ID_Producto, db.func.count(VistaProducto.ID_Vista)
            )
            .group_by(VistaProducto.ID_Producto)
            .all()
        )
        cart_adds_by_prod = dict(
            db.session.query(
                HistorialCarrito.ID_Producto,
                db.func.coalesce(db.func.sum(HistorialCarrito.cantidad), 0),
            )
            .filter(HistorialCarrito.accion == "agregar")
            .group_by(HistorialCarrito.ID_Producto)
            .all()
        )
        sales_by_prod = {
            pid: (int(units or 0), float(rev or 0.0))
            for pid, units, rev in db.session.query(
                DetallePedido.ID_Producto,
                db.func.coalesce(db.func.sum(DetallePedido.cantidad), 0),
                db.func.coalesce(
                    db.func.sum(DetallePedido.cantidad * DetallePedido.precio_unitario),
                    0.0,
                ),
            )
            .group_by(DetallePedido.ID_Producto)
            .all()
        }

        products_rows: list[dict[str, Any]] = []
        views_by_cat: dict[int, int] = defaultdict(int)
        for prod in Producto.query.order_by(Producto.ID_Producto.asc()).all():
            views = int(views_by_prod.get(prod.ID_Producto, 0))
            cart_adds = int(cart_adds_by_prod.get(prod.ID_Producto, 0))
            units_sold, revenue = sales_by_prod.get(prod.ID_Producto, (0, 0.0))
            if prod.ID_Categoria:
                views_by_cat[prod.ID_Categoria] += views

            view_to_cart = round((cart_adds / views) * 100, 1) if views > 0 else 0.0
            conversion = round((units_sold / cart_adds) * 100, 1) if cart_adds > 0 else 0.0
            thumb = DEMO_THUMBNAIL_MAP.get(prod.imagen or "", "img/rtx4090.webp")

            products_rows.append(
                {
                    "product_id": prod.ID_Producto,
                    "name": prod.nombre,
                    "category_id": prod.ID_Categoria,
                    "category": prod.categoria.nombre if prod.categoria else "Uncategorized",
                    "subcategory": prod.subcategoria.nombre
                    if prod.subcategoria
                    else "General",
                    "price": round(float(prod.precio), 2),
                    "stock": int(prod.stock),
                    "low_stock": prod.stock <= 5,
                    "views": views,
                    "cart_adds": cart_adds,
                    "units_sold": units_sold,
                    "revenue": round(revenue, 2),
                    "view_to_cart_pct": view_to_cart,
                    "conversion_pct": conversion,
                    "image": prod.imagen or "",
                    "thumbnail": thumb,
                }
            )

        products_rows.sort(
            key=lambda item: (item["views"], item["revenue"], item["units_sold"]),
            reverse=True,
        )

        # Aggregate category metrics
        total_revenue = round(
            float(db.session.query(db.func.sum(Pedido.total)).scalar() or 0.0), 2
        )
        categories_rows: list[dict[str, Any]] = []
        for cat in Categoria.query.filter_by(activa=True).order_by(Categoria.orden).all():
            metric = MetricaCategoria.query.filter_by(
                ID_Categoria=cat.ID_Categoria
            ).first()
            cat_rev = round(float(metric.ingresos_totales if metric else 0.0), 2)
            cat_share = round((cat_rev / total_revenue) * 100, 1) if total_revenue > 0 else 0.0
            categories_rows.append(
                {
                    "category_id": cat.ID_Categoria,
                    "category": cat.nombre,
                    "active_products": int(
                        metric.productos_activos
                        if metric
                        else Producto.query.filter_by(
                            ID_Categoria=cat.ID_Categoria, disponible=True
                        ).count()
                    ),
                    "out_of_stock": int(metric.productos_sin_stock if metric else 0),
                    "views": int(views_by_cat.get(cat.ID_Categoria, 0)),
                    "cart_adds": int(metric.total_agregados_carrito if metric else 0),
                    "orders": int(metric.total_pedidos if metric else 0),
                    "units_sold": int(metric.total_productos_vendidos if metric else 0),
                    "revenue": cat_rev,
                    "revenue_share_pct": cat_share,
                    "conversion_pct": round(
                        float(metric.tasa_conversion if metric else 0.0), 1
                    ),
                    "abandoned_units": int(metric.total_abandonos if metric else 0),
                    "abandoned_value": round(
                        float(metric.valor_abandonos if metric else 0.0), 2
                    ),
                }
            )
        categories_rows.sort(key=lambda item: item["revenue"], reverse=True)

        # User activity table (exclude admin operational account from customer cohort)
        views_by_user = dict(
            db.session.query(
                VistaProducto.ID_Users, db.func.count(VistaProducto.ID_Vista)
            )
            .filter(VistaProducto.ID_Users.is_not(None))
            .group_by(VistaProducto.ID_Users)
            .all()
        )
        customer_users = (
            Usuario.query.filter(Usuario.es_admin.is_(False))
            .order_by(Usuario.total_gastado.desc())
            .all()
        )
        user_rows: list[dict[str, Any]] = []
        segment_totals: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"users": 0, "revenue": 0.0}
        )
        for u in customer_users:
            seg = u.segmento_cliente or "nuevo"
            segment_totals[seg]["users"] += 1
            segment_totals[seg]["revenue"] += float(u.total_gastado or 0.0)
            user_rows.append(
                {
                    "user_id": u.ID_Users,
                    "name": u.nombre,
                    "email": u.email,
                    "segment": seg,
                    "registered_at": u.fecha_registro.strftime("%Y-%m-%d")
                    if u.fecha_registro
                    else "",
                    "orders": int(u.total_compras or 0),
                    "total_spent": round(float(u.total_gastado or 0.0), 2),
                    "avg_ticket": round(float(u.ticket_promedio or 0.0), 2),
                    "wallet_topups": int(u.total_recargas or 0),
                    "topup_total": round(float(u.dinero_recargado_total or 0.0), 2),
                    "wallet_balance": round(
                        float(u.wallet.saldo if u.wallet else 0.0), 2
                    ),
                    "product_views": int(views_by_user.get(u.ID_Users, 0)),
                    "cart_adds": int(u.productos_agregados_carrito_total or 0),
                    "abandoned_carts": int(u.carritos_abandonados or 0),
                    "conversion_pct": round(float(u.tasa_conversion or 0.0), 1),
                    "last_activity": u.ultima_actividad.strftime("%Y-%m-%d")
                    if u.ultima_actividad
                    else "",
                }
            )

        total_customers = len(customer_users)
        segments_rows = [
            {
                "segment": seg,
                "users": data["users"],
                "revenue": round(data["revenue"], 2),
                "share_pct": round((data["users"] / total_customers) * 100, 1)
                if total_customers > 0
                else 0.0,
            }
            for seg, data in sorted(
                segment_totals.items(), key=lambda kv: kv[1]["revenue"], reverse=True
            )
        ]

        # Daily trend (last 30 days)
        start_day = (now - timedelta(days=29)).date()
        day_buckets: dict[str, dict[str, Any]] = {}
        for offset in range(30):
            day_str = (start_day + timedelta(days=offset)).isoformat()
            day_buckets[day_str] = {
                "date": day_str,
                "orders": 0,
                "revenue": 0.0,
                "units_sold": 0,
                "views": 0,
            }

        cutoff_dt = now - timedelta(days=30)
        for pedido in Pedido.query.filter(Pedido.fecha >= cutoff_dt).all():
            day_key = pedido.fecha.strftime("%Y-%m-%d")
            if day_key in day_buckets:
                day_buckets[day_key]["orders"] += 1
                day_buckets[day_key]["revenue"] = round(
                    day_buckets[day_key]["revenue"] + float(pedido.total), 2
                )
                day_buckets[day_key]["units_sold"] += sum(
                    d.cantidad for d in pedido.detalles
                )

        for vista in VistaProducto.query.filter(VistaProducto.fecha >= cutoff_dt).all():
            day_key = vista.fecha.strftime("%Y-%m-%d")
            if day_key in day_buckets:
                day_buckets[day_key]["views"] += 1

        daily_trend = list(day_buckets.values())

        # Executive KPI summary
        total_orders = Pedido.query.count()
        total_views = VistaProducto.query.count()
        total_cart_adds = int(
            db.session.query(db.func.sum(HistorialCarrito.cantidad))
            .filter(HistorialCarrito.accion == "agregar")
            .scalar()
            or 0
        )
        units_sold = int(
            db.session.query(db.func.sum(DetallePedido.cantidad)).scalar() or 0
        )
        abandoned_carts = int(
            db.session.query(db.func.count(HistorialCarrito.ID_Historial))
            .filter(HistorialCarrito.accion == "abandonar")
            .scalar()
            or 0
        )
        abandoned_value = round(
            float(
                db.session.query(db.func.sum(HistorialCarrito.valor_total))
                .filter(HistorialCarrito.accion == "abandonar")
                .scalar()
                or 0.0
            ),
            2,
        )
        wallet_balance_total = round(
            float(db.session.query(db.func.sum(Wallet.saldo)).scalar() or 0.0), 2
        )
        wallet_topups_total = round(
            float(
                db.session.query(db.func.sum(TransaccionWallet.monto))
                .filter(TransaccionWallet.tipo == "recarga")
                .scalar()
                or 0.0
            ),
            2,
        )
        active_shoppers = sum(1 for u in customer_users if u.total_compras > 0)
        low_stock_products = Producto.query.filter(
            Producto.stock > 0, Producto.stock <= 5, Producto.disponible.is_(True)
        ).count()

        kpis = {
            "total_users": Usuario.query.count(),
            "customer_accounts": total_customers,
            "active_shoppers": active_shoppers,
            "total_products": Producto.query.count(),
            "low_stock_products": low_stock_products,
            "total_orders": total_orders,
            "total_revenue": total_revenue,
            "avg_order_value": round(total_revenue / total_orders, 2)
            if total_orders > 0
            else 0.0,
            "total_views": total_views,
            "total_cart_adds": total_cart_adds,
            "units_sold": units_sold,
            "view_to_cart_rate": round((total_cart_adds / total_views) * 100, 1)
            if total_views > 0
            else 0.0,
            "cart_conversion_rate": round((units_sold / total_cart_adds) * 100, 1)
            if total_cart_adds > 0
            else 0.0,
            "abandoned_carts": abandoned_carts,
            "abandoned_value": abandoned_value,
            "wallet_balance_total": wallet_balance_total,
            "wallet_topups_total": wallet_topups_total,
        }

        return {
            "metadata": {
                "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "database_engine": engine_name,
                "period_days": 30,
                "dataset_notice": (
                    "100% synthetic demonstration dataset generated by scripts/seed_demo.py "
                    "and exported via scripts/export_analytics.py."
                ),
            },
            "kpis": kpis,
            "segments": segments_rows,
            "daily_trend": daily_trend,
            "categories": categories_rows,
            "products": products_rows,
            "users": user_rows,
        }


def export_reports(
    output_dir: Path,
    flask_app=None,
    *,
    snapshot_copy: Path | None = None,
) -> dict[str, Path]:
    """Generate all normalized CSV reports and analytics_snapshot.json."""
    snapshot = build_analytics_snapshot(flask_app)
    output_dir.mkdir(parents=True, exist_ok=True)

    kpis = snapshot["kpis"]
    kpi_rows = [
        {"metric": "total_users", "value": kpis["total_users"], "unit": "count", "notes": "All registered accounts"},
        {"metric": "customer_accounts", "value": kpis["customer_accounts"], "unit": "count", "notes": "Synthetic shopper accounts"},
        {"metric": "active_shoppers", "value": kpis["active_shoppers"], "unit": "count", "notes": "Shoppers with >= 1 completed order"},
        {"metric": "total_products", "value": kpis["total_products"], "unit": "count", "notes": "Active hardware SKUs"},
        {"metric": "low_stock_products", "value": kpis["low_stock_products"], "unit": "count", "notes": "SKUs with stock <= 5"},
        {"metric": "total_orders", "value": kpis["total_orders"], "unit": "count", "notes": "Completed orders"},
        {"metric": "total_revenue", "value": f"{kpis['total_revenue']:.2f}", "unit": "USD", "notes": "Gross merchandise value"},
        {"metric": "avg_order_value", "value": f"{kpis['avg_order_value']:.2f}", "unit": "USD", "notes": "Mean order total"},
        {"metric": "total_views", "value": kpis["total_views"], "unit": "count", "notes": "Recorded product page views"},
        {"metric": "total_cart_adds", "value": kpis["total_cart_adds"], "unit": "units", "notes": "Units added to cart"},
        {"metric": "units_sold", "value": kpis["units_sold"], "unit": "units", "notes": "Total units purchased"},
        {"metric": "view_to_cart_rate", "value": f"{kpis['view_to_cart_rate']:.1f}", "unit": "percent", "notes": "Cart adds / product views"},
        {"metric": "cart_conversion_rate", "value": f"{kpis['cart_conversion_rate']:.1f}", "unit": "percent", "notes": "Units sold / cart adds"},
        {"metric": "abandoned_carts", "value": kpis["abandoned_carts"], "unit": "events", "notes": "Cart abandonment events"},
        {"metric": "abandoned_value", "value": f"{kpis['abandoned_value']:.2f}", "unit": "USD", "notes": "Unconverted cart value"},
        {"metric": "wallet_balance_total", "value": f"{kpis['wallet_balance_total']:.2f}", "unit": "USD", "notes": "Aggregate user wallet balance"},
        {"metric": "wallet_topups_total", "value": f"{kpis['wallet_topups_total']:.2f}", "unit": "USD", "notes": "Total wallet recharge volume"},
    ]

    summary_path = output_dir / "summary_kpis.csv"
    _write_csv(summary_path, ["metric", "value", "unit", "notes"], kpi_rows)

    top_products_path = output_dir / "top_products.csv"
    _write_csv(
        top_products_path,
        [
            "product_id",
            "name",
            "category",
            "subcategory",
            "price",
            "stock",
            "views",
            "cart_adds",
            "units_sold",
            "revenue",
            "view_to_cart_pct",
            "conversion_pct",
            "image",
        ],
        [
            {
                k: p[k]
                for k in [
                    "product_id",
                    "name",
                    "category",
                    "subcategory",
                    "price",
                    "stock",
                    "views",
                    "cart_adds",
                    "units_sold",
                    "revenue",
                    "view_to_cart_pct",
                    "conversion_pct",
                    "image",
                ]
            }
            for p in snapshot["products"]
        ],
    )

    category_metrics_path = output_dir / "category_metrics.csv"
    _write_csv(
        category_metrics_path,
        [
            "category_id",
            "category",
            "active_products",
            "out_of_stock",
            "views",
            "cart_adds",
            "orders",
            "units_sold",
            "revenue",
            "revenue_share_pct",
            "conversion_pct",
            "abandoned_units",
            "abandoned_value",
        ],
        snapshot["categories"],
    )

    user_activity_path = output_dir / "user_activity.csv"
    _write_csv(
        user_activity_path,
        [
            "user_id",
            "name",
            "email",
            "segment",
            "registered_at",
            "orders",
            "total_spent",
            "avg_ticket",
            "wallet_topups",
            "topup_total",
            "wallet_balance",
            "product_views",
            "cart_adds",
            "abandoned_carts",
            "conversion_pct",
            "last_activity",
        ],
        snapshot["users"],
    )

    snapshot_path = output_dir / "analytics_snapshot.json"
    serialized = json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n"
    snapshot_path.write_text(serialized, encoding="utf-8")

    outputs = {
        "summary_kpis": summary_path,
        "top_products": top_products_path,
        "category_metrics": category_metrics_path,
        "user_activity": user_activity_path,
        "analytics_snapshot": snapshot_path,
    }

    if snapshot_copy:
        snapshot_copy.parent.mkdir(parents=True, exist_ok=True)
        snapshot_copy.write_text(serialized, encoding="utf-8")
        outputs["demo_snapshot"] = snapshot_copy

    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export normalized Axion Store CSV reports and analytics_snapshot.json."
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="Optional SQLAlchemy database URL override.",
    )
    parser.add_argument(
        "--output-dir",
        default=str(ROOT_DIR / "reports"),
        help="Directory where CSV reports and analytics_snapshot.json will be written.",
    )
    parser.add_argument(
        "--demo-snapshot",
        default=None,
        help="Optional path to also copy analytics_snapshot.json (e.g. demo/data/analytics_snapshot.json).",
    )
    args = parser.parse_args()

    config_override = (
        {"SQLALCHEMY_DATABASE_URI": args.database_url} if args.database_url else None
    )
    flask_app = create_app(config_override)
    outputs = export_reports(
        Path(args.output_dir),
        flask_app,
        snapshot_copy=Path(args.demo_snapshot) if args.demo_snapshot else None,
    )
    print("Exported Axion Store analytics reports:")
    for label, file_path in outputs.items():
        print(f"  - {label}: {file_path}")


if __name__ == "__main__":
    main()
