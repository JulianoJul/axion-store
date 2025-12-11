#!/usr/bin/env python3
"""Idempotent synthetic data seeder for Axion Store.

Populates realistic, 100% synthetic PC hardware catalog data, demo accounts
(including a clearly documented local demo admin), orders, wallet transactions,
cart history, wishlists, and product-view analytics events.
"""

from __future__ import annotations

import argparse
import random
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from werkzeug.security import generate_password_hash  # noqa: E402

from app import (  # noqa: E402
    AccionUsuario,
    Carrito,
    Categoria,
    DetallePedido,
    HistorialCarrito,
    MetricaCategoria,
    MetricaSubcategoria,
    Pedido,
    Producto,
    SecurityQuestions,
    Subcategoria,
    TransaccionWallet,
    Usuario,
    VistaProducto,
    Wallet,
    Wishlist,
    actualizar_metricas_usuario,
    actualizar_todas_metricas_categorias,
    create_app,
    db,
    utc_now,
)

CATALOG: list[dict[str, Any]] = [
    {
        "nombre": "Graphics Cards (GPUs)",
        "descripcion": "High-performance discrete GPUs for 4K gaming, 3D rendering, and AI workloads.",
        "icono": "fas fa-microchip",
        "orden": 1,
        "subcategorias": [
            {
                "nombre": "Flagship RTX Series",
                "descripcion": "Enthusiast-grade graphics cards with ray tracing and high VRAM.",
                "productos": [
                    {
                        "nombre": "ASUS ROG Strix GeForce RTX 4090 24GB OC",
                        "precio": 1899.99,
                        "stock": 4,
                        "imagen": "img/RTX4090.png",
                        "descripcion": "24GB GDDR6X flagship graphics card with triple axial-tech fans and factory OC.",
                        "popularity": 10,
                    },
                    {
                        "nombre": "MSI Gaming X Trio GeForce RTX 4080 Super 16GB",
                        "precio": 1149.99,
                        "stock": 9,
                        "imagen": "img/RTX4090.png",
                        "descripcion": "16GB GDDR6X GPU tuned for silent 4K gaming and creator workflows.",
                        "popularity": 8,
                    },
                    {
                        "nombre": "ASUS ProArt GeForce RTX 4070 Ti Super 16GB",
                        "precio": 829.99,
                        "stock": 14,
                        "imagen": "img/RTX4090.png",
                        "descripcion": "Compact 2.5-slot workstation GPU engineered for low acoustics.",
                        "popularity": 7,
                    },
                ],
            },
            {
                "nombre": "Mainstream & Compact GPUs",
                "descripcion": "Efficient 1080p and compact SFF graphics cards.",
                "productos": [
                    {
                        "nombre": "Gigabyte GeForce GTX 1650 D6 OC 4GB",
                        "precio": 179.99,
                        "stock": 28,
                        "imagen": "img/Gtx.png",
                        "descripcion": "Compact dual-fan GDDR6 graphics card ideal for budget builds and esports.",
                        "popularity": 9,
                    },
                    {
                        "nombre": "Gigabyte Windforce GeForce RTX 4060 8GB OC",
                        "precio": 319.99,
                        "stock": 19,
                        "imagen": "img/Gtx.png",
                        "descripcion": "DLSS 3 frame generation and ultra-low power draw for 1080p gaming.",
                        "popularity": 8,
                    },
                ],
            },
        ],
    },
    {
        "nombre": "Processors (CPUs)",
        "descripcion": "Multi-core desktop processors for gaming rigs and developer workstations.",
        "icono": "fas fa-cpu",
        "orden": 2,
        "subcategorias": [
            {
                "nombre": "AMD Ryzen Series",
                "descripcion": "High-efficiency Ryzen desktop processors.",
                "productos": [
                    {
                        "nombre": "AMD Ryzen 7 5700X 8-Core AM4 Processor",
                        "precio": 219.99,
                        "stock": 22,
                        "imagen": "img/1763915066_Procesador-Amd-Ryzen-7-5700X-Ghz-AM4_42712_1.jpeg",
                        "descripcion": "8-core, 16-thread 65W Zen 3 processor with boost clocks up to 4.6 GHz.",
                        "popularity": 10,
                    },
                    {
                        "nombre": "AMD Ryzen 7 7800X3D 8-Core AM5 Processor",
                        "precio": 429.99,
                        "stock": 3,
                        "imagen": "img/1763915066_Procesador-Amd-Ryzen-7-5700X-Ghz-AM4_42712_1.jpeg",
                        "descripcion": "3D V-Cache gaming leader with 96MB L3 cache and exceptional efficiency.",
                        "popularity": 9,
                    },
                ],
            },
            {
                "nombre": "Intel Core Series",
                "descripcion": "Hybrid-architecture unlocked Intel desktop CPUs.",
                "productos": [
                    {
                        "nombre": "Intel Core i9-14900K 14th Gen Unlocked",
                        "precio": 589.99,
                        "stock": 5,
                        "imagen": "img/1763952504_1697445940_1781470.png",
                        "descripcion": "24-core (8P + 16E) flagship processor reaching up to 6.0 GHz turbo.",
                        "popularity": 9,
                    },
                    {
                        "nombre": "Intel Core i7-14700K 14th Gen Unlocked",
                        "precio": 399.99,
                        "stock": 16,
                        "imagen": "img/1763952504_1697445940_1781470.png",
                        "descripcion": "20-core unlocked CPU balancing high single-core speed and productivity.",
                        "popularity": 7,
                    },
                ],
            },
        ],
    },
    {
        "nombre": "Memory (RAM)",
        "descripcion": "High-frequency DDR5 and DDR4 desktop memory kits.",
        "icono": "fas fa-memory",
        "orden": 3,
        "subcategorias": [
            {
                "nombre": "DDR5 Performance Kits",
                "descripcion": "Next-generation RGB and low-latency DDR5 memory.",
                "productos": [
                    {
                        "nombre": "Corsair Vengeance RGB 32GB (2x16GB) DDR5 6000MHz",
                        "precio": 139.99,
                        "stock": 34,
                        "imagen": "img/1763660400_memoria_ram_corsair.png",
                        "descripcion": "Dynamic ten-zone RGB lighting with onboard voltage regulation and XMP 3.0.",
                        "popularity": 9,
                    },
                    {
                        "nombre": "Corsair Vengeance RGB 64GB (2x32GB) DDR5 6400MHz",
                        "precio": 249.99,
                        "stock": 11,
                        "imagen": "img/1763952681_cc4d1f7a-ac7e-44d6-b493-ff98c6a20de6.6d83e4629c14da08ed0e9222cb7e841f.jpg",
                        "descripcion": "High-capacity 64GB DDR5 kit for Docker stacks, video editing, and ML workloads.",
                        "popularity": 6,
                    },
                    {
                        "nombre": "Corsair Vengeance 16GB DDR5 5600MHz Single Module",
                        "precio": 64.99,
                        "stock": 42,
                        "imagen": "img/1763952681_cc4d1f7a-ac7e-44d6-b493-ff98c6a20de6.6d83e4629c14da08ed0e9222cb7e841f.jpg",
                        "descripcion": "Reliable DDR5 upgrade module with aluminum heatspreader.",
                        "popularity": 6,
                    },
                ],
            },
        ],
    },
    {
        "nombre": "Storage (NVMe & SSD)",
        "descripcion": "Ultra-fast PCIe Gen4 NVMe M.2 drives for instant boot and load times.",
        "icono": "fas fa-hdd",
        "orden": 4,
        "subcategorias": [
            {
                "nombre": "PCIe 4.0 NVMe M.2",
                "descripcion": "High-endurance M.2 solid state drives.",
                "productos": [
                    {
                        "nombre": "Samsung 990 PRO 2TB PCIe 4.0 NVMe M.2 SSD",
                        "precio": 189.99,
                        "stock": 26,
                        "imagen": "img/1763952852_71OWtcxKgvL.jpg",
                        "descripcion": "Sequential read speeds up to 7,450 MB/s with nickel-coated thermal controller.",
                        "popularity": 10,
                    },
                    {
                        "nombre": "Samsung 990 PRO 1TB PCIe 4.0 NVMe M.2 SSD",
                        "precio": 114.99,
                        "stock": 38,
                        "imagen": "img/1763952852_71OWtcxKgvL.jpg",
                        "descripcion": "High-IOPS 1TB NVMe drive engineered for OS, games, and databases.",
                        "popularity": 8,
                    },
                ],
            },
        ],
    },
    {
        "nombre": "Motherboards",
        "descripcion": "Reliable ATX and Micro-ATX motherboards with PCIe Gen4 and M.2 slots.",
        "icono": "fas fa-server",
        "orden": 5,
        "subcategorias": [
            {
                "nombre": "ATX & Micro-ATX Boards",
                "descripcion": "Durable mainstream and workstation motherboards.",
                "productos": [
                    {
                        "nombre": "ASUS Prime B460M-A R2.0 Micro-ATX Motherboard",
                        "precio": 119.99,
                        "stock": 18,
                        "imagen": "img/1763951711_w800.png",
                        "descripcion": "Micro-ATX platform with dual M.2 slots, Gigabit LAN, and 5X Protection III.",
                        "popularity": 7,
                    },
                    {
                        "nombre": "ASUS Prime Z790-P WiFi DDR5 ATX Motherboard",
                        "precio": 229.99,
                        "stock": 5,
                        "imagen": "img/1763951711_w800.png",
                        "descripcion": "Full-size ATX board with 14+1 DrMOS power stages, WiFi 6, and 3x M.2.",
                        "popularity": 7,
                    },
                ],
            },
        ],
    },
    {
        "nombre": "Monitors & Peripherals",
        "descripcion": "Ultrawide high-refresh monitors and ergonomic desktop peripherals.",
        "icono": "fas fa-desktop",
        "orden": 6,
        "subcategorias": [
            {
                "nombre": "Ultrawide Monitors",
                "descripcion": "Curved WQHD displays for multitasking and gaming.",
                "productos": [
                    {
                        "nombre": 'Xiaomi Curved Gaming Monitor G34WQi 34" 180Hz',
                        "precio": 349.99,
                        "stock": 4,
                        "imagen": "img/MonitorXiaomiG34.png",
                        "descripcion": "34-inch 1500R curved WQHD (3440x1440) display with 180Hz refresh and FreeSync.",
                        "popularity": 9,
                    },
                ],
            },
            {
                "nombre": "Precision Peripherals",
                "descripcion": "Wired and ergonomic input devices for daily productivity.",
                "productos": [
                    {
                        "nombre": "HP 150 Precision Wired Optical Mouse",
                        "precio": 24.99,
                        "stock": 55,
                        "imagen": "img/1763951370_c06444203.png",
                        "descripcion": "Ambidextrous 1600 DPI optical mouse with plug-and-play USB connectivity.",
                        "popularity": 8,
                    },
                ],
            },
        ],
    },
]

SYNTHETIC_USERS: list[tuple[str, str, str]] = [
    ("Camila Vega", "camila.vega@example.test", "vip"),
    ("Mateo Silva", "mateo.silva@example.test", "vip"),
    ("Sofia Navarro", "sofia.navarro@example.test", "vip"),
    ("Lucas Herrera", "lucas.herrera@example.test", "vip"),
    ("Valentina Reyes", "valentina.reyes@example.test", "vip"),
    ("Diego Mendoza", "diego.mendoza@example.test", "activo"),
    ("Isabella Morales", "isabella.morales@example.test", "activo"),
    ("Sebastian Paredes", "sebastian.paredes@example.test", "activo"),
    ("Elena Cordero", "elena.cordero@example.test", "activo"),
    ("Tomas Delgado", "tomas.delgado@example.test", "activo"),
    ("Lucia Fuentes", "lucia.fuentes@example.test", "activo"),
    ("Gabriel Ortiz", "gabriel.ortiz@example.test", "activo"),
    ("Martina Campos", "martina.campos@example.test", "activo"),
    ("Andres Salazar", "andres.salazar@example.test", "activo"),
    ("Paula Serrano", "paula.serrano@example.test", "activo"),
    ("Nicolas Castro", "nicolas.castro@example.test", "activo"),
    ("Renata Molina", "renata.molina@example.test", "nuevo"),
    ("Emilio Rojas", "emilio.rojas@example.test", "nuevo"),
    ("Daniela Ibarra", "daniela.ibarra@example.test", "nuevo"),
    ("Javier Romero", "javier.romero@example.test", "nuevo"),
    ("Victoria Leon", "victoria.leon@example.test", "nuevo"),
    ("Hector Vargas", "hector.vargas@example.test", "inactivo"),
    ("Clara Medina", "clara.medina@example.test", "inactivo"),
    ("Bruno Aguilar", "bruno.aguilar@example.test", "inactivo"),
]


def seed_database(flask_app=None, *, reset: bool = False) -> dict[str, Any]:
    """Seed the configured database idempotently with synthetic demo data."""
    target_app = flask_app or create_app()
    rng = random.Random(20251204)
    now = utc_now()

    with target_app.app_context():
        if reset:
            db.drop_all()
        db.create_all()

        # Idempotency check: if demo users & catalog already exist and not resetting, skip cleanly
        admin_email = target_app.config["DEMO_ADMIN_EMAIL"]
        admin_password = target_app.config["DEMO_ADMIN_PASSWORD"]
        existing_admin = Usuario.query.filter_by(email=admin_email).first()
        if existing_admin and Producto.query.count() >= 10 and not reset:
            return {
                "status": "skipped",
                "reason": "Database already contains demo records (pass --reset to rebuild)",
                "categories": Categoria.query.count(),
                "products": Producto.query.count(),
                "users": Usuario.query.count(),
                "orders": Pedido.query.count(),
                "views": VistaProducto.query.count(),
            }

        # 1. Admin account
        if not existing_admin:
            admin = Usuario(
                nombre="Demo Administrator",
                email=admin_email,
                password=generate_password_hash(admin_password, method="pbkdf2:sha256"),
                es_admin=True,
                fecha_registro=now - timedelta(days=95),
                ultima_actividad=now,
            )
            db.session.add(admin)
            db.session.flush()
            db.session.add(Wallet(ID_Users=admin.ID_Users, saldo=10000.0))
            db.session.add(
                SecurityQuestions(
                    ID_Users=admin.ID_Users,
                    animal_favorito="falcon",
                    comida_favorita="ramen",
                )
            )

        # 2. Categories, subcategories, products & empty metric rows
        products_weighted: list[tuple[Producto, int]] = []
        for cat_spec in CATALOG:
            cat = Categoria.query.filter_by(nombre=cat_spec["nombre"]).first()
            if not cat:
                cat = Categoria(
                    nombre=cat_spec["nombre"],
                    descripcion=cat_spec["descripcion"],
                    icono=cat_spec["icono"],
                    activa=True,
                    orden=cat_spec["orden"],
                    fecha_creacion=now - timedelta(days=90),
                )
                db.session.add(cat)
                db.session.flush()
                db.session.add(MetricaCategoria(ID_Categoria=cat.ID_Categoria))

            for sub_idx, sub_spec in enumerate(cat_spec["subcategorias"], start=1):
                sub = Subcategoria.query.filter_by(
                    ID_Categoria=cat.ID_Categoria, nombre=sub_spec["nombre"]
                ).first()
                if not sub:
                    sub = Subcategoria(
                        ID_Categoria=cat.ID_Categoria,
                        nombre=sub_spec["nombre"],
                        descripcion=sub_spec["descripcion"],
                        activa=True,
                        orden=sub_idx,
                        fecha_creacion=now - timedelta(days=90),
                    )
                    db.session.add(sub)
                    db.session.flush()
                    db.session.add(
                        MetricaSubcategoria(
                            ID_Subcategoria=sub.ID_Subcategoria,
                            ID_Categoria=cat.ID_Categoria,
                        )
                    )

                for prod_spec in sub_spec["productos"]:
                    prod = Producto.query.filter_by(nombre=prod_spec["nombre"]).first()
                    if not prod:
                        prod = Producto(
                            nombre=prod_spec["nombre"],
                            precio=prod_spec["precio"],
                            stock=prod_spec["stock"],
                            imagen=prod_spec["imagen"],
                            descripcion=prod_spec["descripcion"],
                            disponible=True,
                            ID_Categoria=cat.ID_Categoria,
                            ID_Subcategoria=sub.ID_Subcategoria,
                        )
                        db.session.add(prod)
                        db.session.flush()
                    products_weighted.append((prod, prod_spec["popularity"]))

        db.session.commit()

        all_products = [p for p, _ in products_weighted]
        weights = [w for _, w in products_weighted]
        demo_pw_hash = generate_password_hash("SyntheticDemo2026!", method="pbkdf2:sha256")

        # 3. Synthetic shoppers + wallets + realistic transactions & analytics events
        shoppers: list[tuple[Usuario, Wallet, str]] = []
        for idx, (full_name, email, target_segment) in enumerate(SYNTHETIC_USERS):
            user = Usuario.query.filter_by(email=email).first()
            if not user:
                reg_days_ago = {
                    "vip": rng.randint(55, 88),
                    "activo": rng.randint(25, 75),
                    "nuevo": rng.randint(2, 18),
                    "inactivo": rng.randint(70, 89),
                }[target_segment]
                user = Usuario(
                    nombre=full_name,
                    email=email,
                    password=demo_pw_hash,
                    es_admin=False,
                    fecha_registro=now - timedelta(days=reg_days_ago),
                    segmento_cliente=target_segment,
                    ultima_actividad=now - timedelta(days=rng.randint(0, 3)),
                )
                db.session.add(user)
                db.session.flush()
                db.session.add(
                    SecurityQuestions(
                        ID_Users=user.ID_Users,
                        animal_favorito="wolf",
                        comida_favorita="pasta",
                    )
                )

            wallet = Wallet.query.filter_by(ID_Users=user.ID_Users).first()
            if not wallet:
                initial_balance = round(rng.uniform(120.0, 950.0), 2)
                wallet = Wallet(ID_Users=user.ID_Users, saldo=initial_balance)
                db.session.add(wallet)
                db.session.flush()

            shoppers.append((user, wallet, target_segment))

            # Skip transactional history if already seeded for this user
            if Pedido.query.filter_by(ID_Users=user.ID_Users).count() > 0:
                continue

            # Wallet top-ups
            topup_count = {
                "vip": rng.randint(3, 6),
                "activo": rng.randint(1, 3),
                "nuevo": rng.randint(0, 1),
                "inactivo": 1,
            }[target_segment]
            running_balance = wallet.saldo
            for t_idx in range(topup_count):
                amount = round(rng.choice([250.0, 500.0, 750.0, 1200.0, 2000.0]), 2)
                days_ago = rng.randint(1, 28) if target_segment != "inactivo" else rng.randint(65, 80)
                tx_date = now - timedelta(days=days_ago, hours=rng.randint(1, 20))
                db.session.add(
                    TransaccionWallet(
                        ID_Wallet=wallet.ID_Wallet,
                        ID_Users=user.ID_Users,
                        tipo="recarga",
                        monto=amount,
                        saldo_anterior=round(running_balance, 2),
                        saldo_nuevo=round(running_balance + amount, 2),
                        descripcion=f"Synthetic wallet top-up #{t_idx + 1}",
                        fecha=tx_date,
                    )
                )
                running_balance += amount

            # Orders & purchased items
            order_count = {
                "vip": rng.randint(5, 8),
                "activo": rng.randint(2, 4),
                "nuevo": 0,
                "inactivo": 1,
            }[target_segment]

            for _ in range(order_count):
                if target_segment == "inactivo":
                    order_days_ago = rng.randint(63, 82)
                else:
                    order_days_ago = rng.randint(0, 29)
                order_date = now - timedelta(
                    days=order_days_ago,
                    hours=rng.randint(0, 22),
                    minutes=rng.randint(0, 59),
                )

                num_lines = rng.choices([1, 2, 3], weights=[55, 32, 13])[0]
                chosen_products: list[Producto] = []
                while len(chosen_products) < num_lines:
                    candidate = rng.choices(all_products, weights=weights, k=1)[0]
                    if candidate not in chosen_products:
                        chosen_products.append(candidate)

                order_total = 0.0
                line_specs: list[tuple[Producto, int]] = []
                for prod in chosen_products:
                    qty = 1 if prod.precio > 400 else rng.choices([1, 2], weights=[75, 25])[0]
                    order_total += prod.precio * qty
                    line_specs.append((prod, qty))

                pedido = Pedido(
                    ID_Users=user.ID_Users,
                    total=round(order_total, 2),
                    fecha=order_date,
                    estado="pagado",
                )
                db.session.add(pedido)
                db.session.flush()

                prev_bal = running_balance
                running_balance = max(25.0, round(running_balance - order_total, 2))
                db.session.add(
                    TransaccionWallet(
                        ID_Wallet=wallet.ID_Wallet,
                        ID_Users=user.ID_Users,
                        tipo="compra",
                        monto=-round(order_total, 2),
                        saldo_anterior=round(prev_bal, 2),
                        saldo_nuevo=running_balance,
                        descripcion=f"Order #{pedido.ID_Pedido}",
                        ID_Pedido=pedido.ID_Pedido,
                        fecha=order_date,
                    )
                )

                for prod, qty in line_specs:
                    db.session.add(
                        DetallePedido(
                            ID_Pedido=pedido.ID_Pedido,
                            ID_Producto=prod.ID_Producto,
                            cantidad=qty,
                            precio_unitario=prod.precio,
                        )
                    )
                    # View -> Add to cart -> Purchase funnel events
                    db.session.add(
                        VistaProducto(
                            ID_Producto=prod.ID_Producto,
                            ID_Users=user.ID_Users,
                            fecha=order_date - timedelta(minutes=rng.randint(15, 90)),
                        )
                    )
                    db.session.add(
                        HistorialCarrito(
                            ID_Users=user.ID_Users,
                            ID_Producto=prod.ID_Producto,
                            accion="agregar",
                            cantidad=qty,
                            precio_momento=prod.precio,
                            valor_total=round(prod.precio * qty, 2),
                            fecha=order_date - timedelta(minutes=rng.randint(5, 40)),
                        )
                    )
                    db.session.add(
                        HistorialCarrito(
                            ID_Users=user.ID_Users,
                            ID_Producto=prod.ID_Producto,
                            accion="comprar",
                            cantidad=qty,
                            precio_momento=prod.precio,
                            valor_total=round(prod.precio * qty, 2),
                            fecha=order_date,
                            ID_Pedido=pedido.ID_Pedido,
                        )
                    )

                db.session.add(
                    AccionUsuario(
                        ID_Users=user.ID_Users,
                        tipo_accion="compra",
                        descripcion=f"Completed order #{pedido.ID_Pedido} (${order_total:.2f})",
                        fecha=order_date,
                    )
                )

            wallet.saldo = round(running_balance, 2)

            # Browsing & product views (organic exploration)
            view_count = {
                "vip": rng.randint(14, 24),
                "activo": rng.randint(8, 16),
                "nuevo": rng.randint(4, 10),
                "inactivo": rng.randint(2, 5),
            }[target_segment]
            for _ in range(view_count):
                prod = rng.choices(all_products, weights=weights, k=1)[0]
                v_days = rng.randint(0, 29) if target_segment != "inactivo" else rng.randint(40, 80)
                db.session.add(
                    VistaProducto(
                        ID_Producto=prod.ID_Producto,
                        ID_Users=user.ID_Users,
                        fecha=now - timedelta(days=v_days, hours=rng.randint(0, 23)),
                    )
                )

            # Abandoned cart events (realistic ~45% of shoppers)
            if idx % 2 == 0:
                abandoned_prod = rng.choices(all_products, weights=weights, k=1)[0]
                ab_date = now - timedelta(days=rng.randint(1, 24), hours=rng.randint(1, 18))
                db.session.add(
                    HistorialCarrito(
                        ID_Users=user.ID_Users,
                        ID_Producto=abandoned_prod.ID_Producto,
                        accion="agregar",
                        cantidad=1,
                        precio_momento=abandoned_prod.precio,
                        valor_total=abandoned_prod.precio,
                        fecha=ab_date - timedelta(hours=3),
                    )
                )
                db.session.add(
                    HistorialCarrito(
                        ID_Users=user.ID_Users,
                        ID_Producto=abandoned_prod.ID_Producto,
                        accion="abandonar",
                        cantidad=1,
                        precio_momento=abandoned_prod.precio,
                        valor_total=abandoned_prod.precio,
                        fecha=ab_date,
                    )
                )

            # Active cart items & wishlists for some active/vip shoppers
            if target_segment in {"vip", "activo"} and idx % 3 == 0:
                cart_prod = rng.choices(all_products, weights=weights, k=1)[0]
                db.session.add(
                    Carrito(
                        ID_Users=user.ID_Users,
                        ID_Producto=cart_prod.ID_Producto,
                        cantidad=1,
                    )
                )
                db.session.add(
                    HistorialCarrito(
                        ID_Users=user.ID_Users,
                        ID_Producto=cart_prod.ID_Producto,
                        accion="agregar",
                        cantidad=1,
                        precio_momento=cart_prod.precio,
                        valor_total=cart_prod.precio,
                        fecha=now - timedelta(hours=rng.randint(2, 20)),
                    )
                )

            if idx % 2 == 1:
                wl_prod = rng.choices(all_products, weights=weights, k=1)[0]
                if not Wishlist.query.filter_by(
                    ID_Users=user.ID_Users, ID_Producto=wl_prod.ID_Producto
                ).first():
                    db.session.add(
                        Wishlist(
                            ID_Users=user.ID_Users,
                            ID_Producto=wl_prod.ID_Producto,
                            fecha_agregado=now - timedelta(days=rng.randint(1, 20)),
                        )
                    )

        # Guest anonymous product views across the last 30 days
        for _ in range(160):
            prod = rng.choices(all_products, weights=weights, k=1)[0]
            db.session.add(
                VistaProducto(
                    ID_Producto=prod.ID_Producto,
                    ID_Users=None,
                    fecha=now - timedelta(days=rng.randint(0, 29), hours=rng.randint(0, 23)),
                )
            )

        db.session.commit()

        # 4. Recompute all user, category, and subcategory metrics cleanly
        for user, _, target_segment in shoppers:
            actualizar_metricas_usuario(user.ID_Users)
            # Keep inactive users' last activity realistic for analytics segmentation
            if target_segment == "inactivo" and user.ultimo_pedido_fecha:
                user.ultima_actividad = user.ultimo_pedido_fecha
        db.session.commit()

        actualizar_todas_metricas_categorias()

        return {
            "status": "seeded",
            "categories": Categoria.query.count(),
            "subcategories": Subcategoria.query.count(),
            "products": Producto.query.count(),
            "users": Usuario.query.count(),
            "orders": Pedido.query.count(),
            "views": VistaProducto.query.count(),
            "admin_email": admin_email,
        }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed Axion Store with clean synthetic hardware & analytics data."
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="Optional SQLAlchemy database URL override (defaults to DATABASE_URL or local SQLite).",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate all tables before seeding.",
    )
    args = parser.parse_args()

    config_override = (
        {"SQLALCHEMY_DATABASE_URI": args.database_url} if args.database_url else None
    )
    flask_app = create_app(config_override)
    result = seed_database(flask_app, reset=args.reset)

    print(f"Axion Store seed [{result['status']}]:")
    for key, value in result.items():
        if key != "status":
            print(f"  - {key}: {value}")


if __name__ == "__main__":
    main()
