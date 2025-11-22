"""Axion Store — E-commerce web platform & analytics engine (Flask + SQLAlchemy)."""

from __future__ import annotations

import csv
import os
import time
from datetime import datetime, timedelta, timezone
from functools import wraps
from io import StringIO
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from flask import (
    Flask,
    current_app,
    flash,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import selectinload
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

try:
    import pymysql

    pymysql.install_as_MySQLdb()
except ImportError:  # pragma: no cover - PyMySQL is optional when using SQLite
    pymysql = None

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_SQLITE_PATH = BASE_DIR / "instance" / "axion_store.db"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

db = SQLAlchemy()


def utc_now() -> datetime:
    """Return a naive UTC timestamp compatible with both SQLite and MySQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def resolve_database_uri(override_uri: str | None = None) -> str:
    """Resolve SQLAlchemy database URI with local SQLite default and MySQL support."""
    uri = (override_uri or os.getenv("DATABASE_URL", "")).strip()
    if uri:
        if uri.startswith("mysql://"):
            return uri.replace("mysql://", "mysql+pymysql://", 1)
        if uri.startswith("sqlite:///") and uri != "sqlite:///:memory:":
            raw_path = uri.removeprefix("sqlite:///")
            db_path = Path(raw_path)
            if not db_path.is_absolute():
                db_path = (BASE_DIR / db_path).resolve()
            db_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{db_path}"
        return uri

    db_engine = os.getenv("DB_ENGINE", "sqlite").strip().lower()
    if db_engine == "mysql":
        db_user = os.getenv("DB_USER", "root")
        db_pass = os.getenv("DB_PASS", "")
        db_host = os.getenv("DB_HOST", "localhost")
        db_port = os.getenv("DB_PORT", "3306")
        db_name = os.getenv("DB_NAME", "axion_store")
        auth = f"{db_user}:{db_pass}" if db_pass else db_user
        return f"mysql+pymysql://{auth}@{db_host}:{db_port}/{db_name}?charset=utf8mb4"

    DEFAULT_SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{DEFAULT_SQLITE_PATH}"


def build_engine_options(database_uri: str) -> dict[str, Any]:
    """Return engine pool/connect options tailored to the active SQL dialect."""
    if database_uri.startswith("mysql"):
        return {
            "pool_pre_ping": True,
            "pool_recycle": 3600,
            "pool_size": 5,
            "max_overflow": 10,
            "connect_args": {
                "connect_timeout": 60,
                "charset": "utf8mb4",
            },
        }
    return {"pool_pre_ping": True}


class ValidationLimits:
    MIN_NOMBRE_LENGTH = 3
    MIN_PASSWORD_LENGTH = 6
    MAX_RECARGA = 10000
    MIN_RECARGA = 1
    MIN_SECURITY_ANSWER = 3


# ==================== MODELS ====================


class Usuario(db.Model):
    __tablename__ = "users"

    ID_Users = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    fecha_registro = db.Column(db.DateTime, default=utc_now)
    es_admin = db.Column(db.Boolean, default=False)

    total_compras = db.Column(db.Integer, default=0)
    total_gastado = db.Column(db.Float, default=0.0)
    ticket_promedio = db.Column(db.Float, default=0.0)
    ultimo_pedido_fecha = db.Column(db.DateTime)
    dias_desde_ultima_compra = db.Column(db.Integer)

    total_recargas = db.Column(db.Integer, default=0)
    dinero_recargado_total = db.Column(db.Float, default=0.0)
    recarga_promedio = db.Column(db.Float, default=0.0)
    ultima_recarga_fecha = db.Column(db.DateTime)

    productos_carrito_actual = db.Column(db.Integer, default=0)
    valor_carrito_actual = db.Column(db.Float, default=0.0)
    productos_agregados_carrito_total = db.Column(db.Integer, default=0)
    carritos_abandonados = db.Column(db.Integer, default=0)

    tasa_conversion = db.Column(db.Float, default=0.0)
    segmento_cliente = db.Column(db.String(50), default="nuevo")
    ultima_actividad = db.Column(db.DateTime, default=utc_now)

    wallet = db.relationship("Wallet", backref="usuario", uselist=False)
    pedidos = db.relationship("Pedido", backref="usuario", lazy=True)
    carritos = db.relationship("Carrito", backref="usuario", lazy=True)
    acciones = db.relationship(
        "AccionUsuario",
        backref="usuario",
        lazy=True,
        order_by="AccionUsuario.fecha.desc()",
    )
    security_questions = db.relationship(
        "SecurityQuestions", backref="usuario", uselist=False
    )


class AccionUsuario(db.Model):
    __tablename__ = "acciones_usuario"

    ID_Accion = db.Column(db.Integer, primary_key=True)
    ID_Users = db.Column(
        db.Integer, db.ForeignKey("users.ID_Users"), nullable=False, index=True
    )
    tipo_accion = db.Column(db.String(50), nullable=False)
    descripcion = db.Column(db.String(200), nullable=False)
    ID_Producto = db.Column(
        db.Integer, db.ForeignKey("producto.ID_Producto"), nullable=True
    )
    fecha = db.Column(db.DateTime, default=utc_now, index=True)

    producto = db.relationship("Producto", backref="acciones_relacionadas")


class VistaProducto(db.Model):
    __tablename__ = "vistas_producto"

    ID_Vista = db.Column(db.Integer, primary_key=True)
    ID_Producto = db.Column(
        db.Integer, db.ForeignKey("producto.ID_Producto"), nullable=False, index=True
    )
    ID_Users = db.Column(
        db.Integer, db.ForeignKey("users.ID_Users"), nullable=True, index=True
    )
    fecha = db.Column(db.DateTime, default=utc_now, index=True)

    producto = db.relationship("Producto", backref="vistas")
    usuario = db.relationship("Usuario", backref="vistas_producto")


class SecurityQuestions(db.Model):
    __tablename__ = "security_questions"

    ID_Security = db.Column(db.Integer, primary_key=True)
    ID_Users = db.Column(
        db.Integer,
        db.ForeignKey("users.ID_Users"),
        nullable=False,
        unique=True,
        index=True,
    )
    animal_favorito = db.Column(db.String(100), nullable=False)
    comida_favorita = db.Column(db.String(100), nullable=False)
    fecha_creacion = db.Column(db.DateTime, default=utc_now)


class Producto(db.Model):
    __tablename__ = "producto"

    ID_Producto = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(200), nullable=False, index=True)
    precio = db.Column(db.Float, nullable=False)
    imagen = db.Column(db.String(300))
    disponible = db.Column(db.Boolean, default=True)
    stock = db.Column(db.Integer, default=0)
    descripcion = db.Column(db.Text)
    ID_Subcategoria = db.Column(
        db.Integer, db.ForeignKey("subcategoria.ID_Subcategoria"), index=True
    )
    ID_Categoria = db.Column(
        db.Integer, db.ForeignKey("categoria.ID_Categoria"), index=True
    )


class Categoria(db.Model):
    __tablename__ = "categoria"

    ID_Categoria = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), unique=True, nullable=False, index=True)
    descripcion = db.Column(db.Text)
    icono = db.Column(db.String(50))
    activa = db.Column(db.Boolean, default=True, index=True)
    orden = db.Column(db.Integer, default=0, index=True)
    fecha_creacion = db.Column(db.DateTime, default=utc_now)

    subcategorias = db.relationship(
        "Subcategoria", backref="categoria", lazy=True, cascade="all, delete-orphan"
    )
    productos = db.relationship("Producto", backref="categoria", lazy=True)


class Subcategoria(db.Model):
    __tablename__ = "subcategoria"

    ID_Subcategoria = db.Column(db.Integer, primary_key=True)
    ID_Categoria = db.Column(
        db.Integer, db.ForeignKey("categoria.ID_Categoria"), nullable=False, index=True
    )
    nombre = db.Column(db.String(100), nullable=False, index=True)
    descripcion = db.Column(db.Text)
    activa = db.Column(db.Boolean, default=True, index=True)
    orden = db.Column(db.Integer, default=0)
    fecha_creacion = db.Column(db.DateTime, default=utc_now)

    productos = db.relationship("Producto", backref="subcategoria", lazy=True)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ID_Subcategoria": self.ID_Subcategoria,
            "nombre": self.nombre,
            "descripcion": self.descripcion or "",
            "activa": self.activa,
            "orden": self.orden,
        }


class MetricaCategoria(db.Model):
    __tablename__ = "metricas_categoria"

    ID_Metrica = db.Column(db.Integer, primary_key=True)
    ID_Categoria = db.Column(
        db.Integer,
        db.ForeignKey("categoria.ID_Categoria"),
        nullable=False,
        unique=True,
        index=True,
    )

    total_productos_vendidos = db.Column(db.Integer, default=0)
    total_pedidos = db.Column(db.Integer, default=0)
    ingresos_totales = db.Column(db.Float, default=0.0)
    ticket_promedio = db.Column(db.Float, default=0.0)

    total_agregados_carrito = db.Column(db.Integer, default=0)
    total_abandonos = db.Column(db.Integer, default=0)
    valor_abandonos = db.Column(db.Float, default=0.0)

    tasa_conversion = db.Column(db.Float, default=0.0)
    productos_activos = db.Column(db.Integer, default=0)
    productos_sin_stock = db.Column(db.Integer, default=0)

    ultima_actualizacion = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)

    categoria = db.relationship("Categoria", backref=db.backref("metricas", uselist=False))


class MetricaSubcategoria(db.Model):
    __tablename__ = "metricas_subcategoria"

    ID_Metrica = db.Column(db.Integer, primary_key=True)
    ID_Subcategoria = db.Column(
        db.Integer,
        db.ForeignKey("subcategoria.ID_Subcategoria"),
        nullable=False,
        unique=True,
        index=True,
    )
    ID_Categoria = db.Column(
        db.Integer, db.ForeignKey("categoria.ID_Categoria"), nullable=False, index=True
    )

    total_productos_vendidos = db.Column(db.Integer, default=0)
    total_pedidos = db.Column(db.Integer, default=0)
    ingresos_totales = db.Column(db.Float, default=0.0)
    ticket_promedio = db.Column(db.Float, default=0.0)

    total_agregados_carrito = db.Column(db.Integer, default=0)
    total_abandonos = db.Column(db.Integer, default=0)
    valor_abandonos = db.Column(db.Float, default=0.0)

    tasa_conversion = db.Column(db.Float, default=0.0)
    productos_activos = db.Column(db.Integer, default=0)
    productos_sin_stock = db.Column(db.Integer, default=0)

    ultima_actualizacion = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)

    subcategoria = db.relationship(
        "Subcategoria", backref=db.backref("metricas", uselist=False)
    )
    categoria = db.relationship("Categoria")


class Wallet(db.Model):
    __tablename__ = "wallet"

    ID_Wallet = db.Column(db.Integer, primary_key=True)
    ID_Users = db.Column(
        db.Integer, db.ForeignKey("users.ID_Users"), nullable=False, index=True
    )
    saldo = db.Column(db.Float, default=50.0)


class Carrito(db.Model):
    __tablename__ = "carrito"

    ID_Carrito = db.Column(db.Integer, primary_key=True)
    ID_Users = db.Column(
        db.Integer, db.ForeignKey("users.ID_Users"), nullable=False, index=True
    )
    ID_Producto = db.Column(
        db.Integer, db.ForeignKey("producto.ID_Producto"), nullable=False, index=True
    )
    cantidad = db.Column(db.Integer, default=1)
    producto = db.relationship("Producto", backref="carritos")


class Pedido(db.Model):
    __tablename__ = "pedido"

    ID_Pedido = db.Column(db.Integer, primary_key=True)
    ID_Users = db.Column(
        db.Integer, db.ForeignKey("users.ID_Users"), nullable=False, index=True
    )
    total = db.Column(db.Float, nullable=False)
    fecha = db.Column(db.DateTime, default=utc_now)
    estado = db.Column(db.String(20), default="pagado")
    detalles = db.relationship("DetallePedido", backref="pedido", lazy=True)


class DetallePedido(db.Model):
    __tablename__ = "detalle_pedido"

    ID_Detalle_Pedido = db.Column(db.Integer, primary_key=True)
    ID_Pedido = db.Column(
        db.Integer, db.ForeignKey("pedido.ID_Pedido"), nullable=False, index=True
    )
    ID_Producto = db.Column(
        db.Integer, db.ForeignKey("producto.ID_Producto"), nullable=False, index=True
    )
    cantidad = db.Column(db.Integer, nullable=False)
    precio_unitario = db.Column(db.Float, nullable=False)
    producto = db.relationship("Producto", backref="detalles_pedido")


class HistorialCarrito(db.Model):
    __tablename__ = "historial_carrito"

    ID_Historial = db.Column(db.Integer, primary_key=True)
    ID_Users = db.Column(
        db.Integer, db.ForeignKey("users.ID_Users"), nullable=False, index=True
    )
    ID_Producto = db.Column(
        db.Integer, db.ForeignKey("producto.ID_Producto"), nullable=False, index=True
    )
    accion = db.Column(db.String(20), nullable=False, index=True)
    cantidad = db.Column(db.Integer, nullable=False)
    precio_momento = db.Column(db.Float, nullable=False)
    valor_total = db.Column(db.Float, nullable=False)
    fecha = db.Column(db.DateTime, default=utc_now, index=True)
    ID_Pedido = db.Column(db.Integer, db.ForeignKey("pedido.ID_Pedido"))

    usuario = db.relationship("Usuario")
    producto = db.relationship("Producto", backref="historial_carrito")
    pedido = db.relationship("Pedido", backref="items_originales")


class TransaccionWallet(db.Model):
    __tablename__ = "transacciones_wallet"

    ID_Transaccion = db.Column(db.Integer, primary_key=True)
    ID_Wallet = db.Column(
        db.Integer, db.ForeignKey("wallet.ID_Wallet"), nullable=False, index=True
    )
    ID_Users = db.Column(
        db.Integer, db.ForeignKey("users.ID_Users"), nullable=False, index=True
    )
    tipo = db.Column(db.String(20), nullable=False, index=True)
    monto = db.Column(db.Float, nullable=False)
    saldo_anterior = db.Column(db.Float, nullable=False)
    saldo_nuevo = db.Column(db.Float, nullable=False)
    descripcion = db.Column(db.String(200))
    ID_Pedido = db.Column(db.Integer, db.ForeignKey("pedido.ID_Pedido"))
    fecha = db.Column(db.DateTime, default=utc_now, index=True)

    wallet = db.relationship("Wallet", backref="transacciones")
    usuario = db.relationship("Usuario")
    pedido = db.relationship("Pedido")


class Wishlist(db.Model):
    __tablename__ = "wishlist"

    ID_Wishlist = db.Column(db.Integer, primary_key=True)
    ID_Users = db.Column(
        db.Integer, db.ForeignKey("users.ID_Users"), nullable=False, index=True
    )
    ID_Producto = db.Column(
        db.Integer, db.ForeignKey("producto.ID_Producto"), nullable=False, index=True
    )
    fecha_agregado = db.Column(db.DateTime, default=utc_now)

    usuario = db.relationship("Usuario", backref=db.backref("wishlists", lazy=True))
    producto = db.relationship("Producto", backref=db.backref("en_wishlists", lazy=True))

    __table_args__ = (
        db.UniqueConstraint(
            "ID_Users", "ID_Producto", name="unique_user_product_wishlist"
        ),
    )


# ==================== ACTION & METRIC HELPERS ====================


def registrar_accion(
    usuario_id: int,
    tipo_accion: str,
    descripcion: str,
    producto_id: int | None = None,
) -> None:
    try:
        nueva_accion = AccionUsuario(
            ID_Users=usuario_id,
            tipo_accion=tipo_accion,
            descripcion=descripcion,
            ID_Producto=producto_id,
        )
        db.session.add(nueva_accion)
        db.session.flush()

        acciones_antiguas = (
            AccionUsuario.query.filter_by(ID_Users=usuario_id)
            .order_by(AccionUsuario.fecha.desc())
            .offset(10)
            .all()
        )
        for accion in acciones_antiguas:
            db.session.delete(accion)

        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error("Error registrando acción: %s", exc)


def actualizar_metricas_usuario(usuario_id: int) -> None:
    try:
        usuario = db.session.get(Usuario, usuario_id)
        if not usuario:
            return

        stats_pedidos = (
            db.session.query(
                db.func.count(Pedido.ID_Pedido).label("total"),
                db.func.sum(Pedido.total).label("gastado"),
                db.func.max(Pedido.fecha).label("ultimo"),
            )
            .filter(Pedido.ID_Users == usuario_id)
            .first()
        )

        usuario.total_compras = int(stats_pedidos.total or 0)
        usuario.total_gastado = float(stats_pedidos.gastado or 0.0)
        usuario.ticket_promedio = (
            usuario.total_gastado / usuario.total_compras
            if usuario.total_compras > 0
            else 0.0
        )
        usuario.ultimo_pedido_fecha = stats_pedidos.ultimo

        if usuario.ultimo_pedido_fecha:
            usuario.dias_desde_ultima_compra = max(
                0, (utc_now() - usuario.ultimo_pedido_fecha).days
            )

        stats_recargas = (
            db.session.query(
                db.func.count(TransaccionWallet.ID_Transaccion).label("total"),
                db.func.sum(TransaccionWallet.monto).label("dinero"),
                db.func.max(TransaccionWallet.fecha).label("ultima"),
            )
            .filter(
                TransaccionWallet.ID_Users == usuario_id,
                TransaccionWallet.tipo == "recarga",
            )
            .first()
        )

        usuario.total_recargas = int(stats_recargas.total or 0)
        usuario.dinero_recargado_total = float(stats_recargas.dinero or 0.0)
        usuario.recarga_promedio = (
            usuario.dinero_recargado_total / usuario.total_recargas
            if usuario.total_recargas > 0
            else 0.0
        )
        usuario.ultima_recarga_fecha = stats_recargas.ultima

        stats_carrito = (
            db.session.query(
                db.func.sum(Carrito.cantidad).label("items"),
                db.func.sum(Carrito.cantidad * Producto.precio).label("valor"),
            )
            .join(Producto)
            .filter(Carrito.ID_Users == usuario_id)
            .first()
        )

        usuario.productos_carrito_actual = int(stats_carrito.items or 0)
        usuario.valor_carrito_actual = float(stats_carrito.valor or 0.0)

        total_agregados = (
            db.session.query(db.func.sum(HistorialCarrito.cantidad))
            .filter(
                HistorialCarrito.ID_Users == usuario_id,
                HistorialCarrito.accion == "agregar",
            )
            .scalar()
            or 0
        )
        usuario.productos_agregados_carrito_total = int(total_agregados)

        total_abandonos = (
            db.session.query(
                db.func.count(db.distinct(db.func.date(HistorialCarrito.fecha)))
            )
            .filter(
                HistorialCarrito.ID_Users == usuario_id,
                HistorialCarrito.accion == "abandonar",
            )
            .scalar()
            or 0
        )
        usuario.carritos_abandonados = int(total_abandonos)

        if usuario.productos_agregados_carrito_total > 0:
            total_comprados = (
                db.session.query(db.func.sum(DetallePedido.cantidad))
                .join(Pedido)
                .filter(Pedido.ID_Users == usuario_id)
                .scalar()
                or 0
            )
            usuario.tasa_conversion = (
                total_comprados / usuario.productos_agregados_carrito_total
            ) * 100
        else:
            usuario.tasa_conversion = 0.0

        if usuario.total_compras == 0:
            usuario.segmento_cliente = "nuevo"
        elif (
            usuario.dias_desde_ultima_compra is not None
            and usuario.dias_desde_ultima_compra > 60
        ):
            usuario.segmento_cliente = "inactivo"
        elif usuario.total_gastado >= 2500 or usuario.total_compras >= 5:
            usuario.segmento_cliente = "vip"
        else:
            usuario.segmento_cliente = "activo"

        usuario.ultima_actividad = utc_now()
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(
            "Error actualizando métricas usuario %s: %s", usuario_id, exc
        )


def actualizar_metricas_categoria(categoria_id: int) -> None:
    try:
        categoria = db.session.get(Categoria, categoria_id)
        if not categoria:
            return

        metricas = MetricaCategoria.query.filter_by(ID_Categoria=categoria_id).first()
        if not metricas:
            metricas = MetricaCategoria(ID_Categoria=categoria_id)
            db.session.add(metricas)

        ventas_stats = (
            db.session.query(
                db.func.coalesce(db.func.sum(DetallePedido.cantidad), 0).label(
                    "total_vendido"
                ),
                db.func.count(db.distinct(Pedido.ID_Pedido)).label("total_pedidos"),
                db.func.coalesce(
                    db.func.sum(DetallePedido.cantidad * DetallePedido.precio_unitario),
                    0,
                ).label("ingresos"),
            )
            .join(Producto)
            .join(Pedido)
            .filter(Producto.ID_Categoria == categoria_id)
            .first()
        )

        metricas.total_productos_vendidos = int(ventas_stats.total_vendido or 0)
        metricas.total_pedidos = int(ventas_stats.total_pedidos or 0)
        metricas.ingresos_totales = float(ventas_stats.ingresos or 0.0)
        metricas.ticket_promedio = (
            metricas.ingresos_totales / metricas.total_pedidos
            if metricas.total_pedidos > 0
            else 0.0
        )

        agregados = (
            db.session.query(db.func.coalesce(db.func.sum(HistorialCarrito.cantidad), 0))
            .join(Producto)
            .filter(
                Producto.ID_Categoria == categoria_id,
                HistorialCarrito.accion == "agregar",
            )
            .scalar()
            or 0
        )
        metricas.total_agregados_carrito = int(agregados)

        abandonos_stats = (
            db.session.query(
                db.func.coalesce(db.func.sum(HistorialCarrito.cantidad), 0).label(
                    "total"
                ),
                db.func.coalesce(db.func.sum(HistorialCarrito.valor_total), 0).label(
                    "valor"
                ),
            )
            .join(Producto)
            .filter(
                Producto.ID_Categoria == categoria_id,
                HistorialCarrito.accion == "abandonar",
            )
            .first()
        )

        metricas.total_abandonos = int(abandonos_stats.total or 0)
        metricas.valor_abandonos = float(abandonos_stats.valor or 0.0)

        if metricas.total_agregados_carrito > 0:
            metricas.tasa_conversion = (
                metricas.total_productos_vendidos / metricas.total_agregados_carrito
            ) * 100
        else:
            metricas.tasa_conversion = 0.0

        metricas.productos_activos = Producto.query.filter_by(
            ID_Categoria=categoria_id, disponible=True
        ).count()
        metricas.productos_sin_stock = Producto.query.filter_by(
            ID_Categoria=categoria_id, stock=0
        ).count()

        metricas.ultima_actualizacion = utc_now()
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(
            "Error actualizando métricas categoría %s: %s", categoria_id, exc
        )


def actualizar_metricas_subcategoria(subcategoria_id: int) -> None:
    try:
        subcategoria = db.session.get(Subcategoria, subcategoria_id)
        if not subcategoria:
            return

        metricas = MetricaSubcategoria.query.filter_by(
            ID_Subcategoria=subcategoria_id
        ).first()
        if not metricas:
            metricas = MetricaSubcategoria(
                ID_Subcategoria=subcategoria_id,
                ID_Categoria=subcategoria.ID_Categoria,
            )
            db.session.add(metricas)

        ventas_stats = (
            db.session.query(
                db.func.coalesce(db.func.sum(DetallePedido.cantidad), 0).label(
                    "total_vendido"
                ),
                db.func.count(db.distinct(Pedido.ID_Pedido)).label("total_pedidos"),
                db.func.coalesce(
                    db.func.sum(DetallePedido.cantidad * DetallePedido.precio_unitario),
                    0,
                ).label("ingresos"),
            )
            .join(Producto)
            .join(Pedido)
            .filter(Producto.ID_Subcategoria == subcategoria_id)
            .first()
        )

        metricas.total_productos_vendidos = int(ventas_stats.total_vendido or 0)
        metricas.total_pedidos = int(ventas_stats.total_pedidos or 0)
        metricas.ingresos_totales = float(ventas_stats.ingresos or 0.0)
        metricas.ticket_promedio = (
            metricas.ingresos_totales / metricas.total_pedidos
            if metricas.total_pedidos > 0
            else 0.0
        )

        agregados = (
            db.session.query(db.func.coalesce(db.func.sum(HistorialCarrito.cantidad), 0))
            .join(Producto)
            .filter(
                Producto.ID_Subcategoria == subcategoria_id,
                HistorialCarrito.accion == "agregar",
            )
            .scalar()
            or 0
        )
        metricas.total_agregados_carrito = int(agregados)

        abandonos_stats = (
            db.session.query(
                db.func.coalesce(db.func.sum(HistorialCarrito.cantidad), 0).label(
                    "total"
                ),
                db.func.coalesce(db.func.sum(HistorialCarrito.valor_total), 0).label(
                    "valor"
                ),
            )
            .join(Producto)
            .filter(
                Producto.ID_Subcategoria == subcategoria_id,
                HistorialCarrito.accion == "abandonar",
            )
            .first()
        )

        metricas.total_abandonos = int(abandonos_stats.total or 0)
        metricas.valor_abandonos = float(abandonos_stats.valor or 0.0)

        if metricas.total_agregados_carrito > 0:
            metricas.tasa_conversion = (
                metricas.total_productos_vendidos / metricas.total_agregados_carrito
            ) * 100
        else:
            metricas.tasa_conversion = 0.0

        metricas.productos_activos = Producto.query.filter_by(
            ID_Subcategoria=subcategoria_id, disponible=True
        ).count()
        metricas.productos_sin_stock = Producto.query.filter_by(
            ID_Subcategoria=subcategoria_id, stock=0
        ).count()

        metricas.ultima_actualizacion = utc_now()
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        current_app.logger.error(
            "Error actualizando métricas subcategoría %s: %s", subcategoria_id, exc
        )


def actualizar_todas_metricas_categorias() -> None:
    try:
        for cat in Categoria.query.all():
            actualizar_metricas_categoria(cat.ID_Categoria)
        for sub in Subcategoria.query.all():
            actualizar_metricas_subcategoria(sub.ID_Subcategoria)
    except Exception as exc:
        current_app.logger.error("Error actualizando todas las métricas: %s", exc)


# ==================== DECORATORS ====================


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Debes iniciar sesión para acceder a esta página", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Debes iniciar sesión", "warning")
            return redirect(url_for("login"))
        usuario = db.session.get(Usuario, session["user_id"])
        if not usuario or not usuario.es_admin:
            flash("No tienes permisos para acceder a esta página", "danger")
            return redirect(url_for("home"))
        return f(*args, **kwargs)

    return decorated_function


# ==================== APPLICATION FACTORY ====================


def create_app(config_override: dict[str, Any] | None = None) -> Flask:
    flask_app = Flask(__name__)

    override_uri = (
        config_override.get("SQLALCHEMY_DATABASE_URI") if config_override else None
    )
    database_uri = resolve_database_uri(override_uri)

    flask_app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-axion-store-change-in-production"),
        SQLALCHEMY_DATABASE_URI=database_uri,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS=build_engine_options(database_uri),
        UPLOAD_FOLDER=os.path.join(flask_app.static_folder or "static", "img"),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
        DEMO_ADMIN_EMAIL=os.getenv("DEMO_ADMIN_EMAIL", "admin@axionstore.demo"),
        DEMO_ADMIN_PASSWORD=os.getenv("DEMO_ADMIN_PASSWORD", "AxionDemo2026!"),
        AUTO_SEED_DEMO=os.getenv("AUTO_SEED_DEMO", "0"),
    )

    if config_override:
        normalized_override = dict(config_override)
        if "SQLALCHEMY_DATABASE_URI" in normalized_override:
            normalized_override["SQLALCHEMY_DATABASE_URI"] = resolve_database_uri(
                normalized_override["SQLALCHEMY_DATABASE_URI"]
            )
        flask_app.config.update(normalized_override)
        # Recompute engine options if override changed database URI without setting options
        if (
            "SQLALCHEMY_DATABASE_URI" in normalized_override
            and "SQLALCHEMY_ENGINE_OPTIONS" not in normalized_override
        ):
            flask_app.config["SQLALCHEMY_ENGINE_OPTIONS"] = build_engine_options(
                flask_app.config["SQLALCHEMY_DATABASE_URI"]
            )

    os.makedirs(flask_app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_app(flask_app)

    _register_template_helpers(flask_app)
    _register_routes(flask_app)
    _register_error_handlers(flask_app)

    auto_seed_flag = str(flask_app.config.get("AUTO_SEED_DEMO", "0")).lower() in {
        "1",
        "true",
        "yes",
    }
    if auto_seed_flag and not flask_app.config.get("TESTING", False):
        _auto_seed_if_empty(flask_app)

    return flask_app


def _auto_seed_if_empty(flask_app: Flask) -> None:
    """Create tables and populate synthetic demo data if DB is empty."""
    with flask_app.app_context():
        db.create_all()
        if Usuario.query.count() == 0:
            from scripts.seed_demo import seed_database

            seed_database(flask_app)


def _register_template_helpers(flask_app: Flask) -> None:
    @flask_app.template_filter("static_or_placeholder")
    def static_or_placeholder(filename: str | None, size: int = 300) -> str:
        _ = size
        try:
            if filename:
                return url_for("static", filename=filename)
        except Exception:
            pass
        return url_for("static", filename="img/placeholder.svg")

    @flask_app.context_processor
    def inject_global_data():
        try:
            user_id = session.get("user_id")
            if not user_id:
                return dict(
                    cart_count=0,
                    wishlist_count=0,
                    user_wishlist_ids=set(),
                    show_floating_cart=False,
                    top_categorias=[],
                    categorias_todas=[],
                    top_categorias_bar=[],
                )

            cart_total = (
                db.session.query(db.func.sum(Carrito.cantidad))
                .filter(Carrito.ID_Users == user_id)
                .scalar()
                or 0
            )
            wishlist_total = Wishlist.query.filter_by(ID_Users=user_id).count()
            rows = (
                Wishlist.query.with_entities(Wishlist.ID_Producto)
                .filter_by(ID_Users=user_id)
                .all()
            )
            wishlist_ids = {r[0] for r in rows}

            no_cart_routes = {
                "index",
                "login",
                "register",
                "forgot_password",
                "security_questions",
                "reset_password",
                "wallet",
                "recargar_saldo",
                "admin_dashboard",
                "admin_productos",
                "admin_usuarios",
                "admin_categorias",
                "admin_pedidos",
                "admin_analytics",
            }
            show_cart = request.endpoint not in no_cart_routes and not (
                request.endpoint and request.endpoint.startswith("admin_")
            )

            top_categorias = (
                db.session.query(Categoria)
                .join(
                    MetricaCategoria,
                    MetricaCategoria.ID_Categoria == Categoria.ID_Categoria,
                )
                .filter(Categoria.activa.is_(True))
                .order_by(MetricaCategoria.ingresos_totales.desc())
                .limit(5)
                .all()
            )
            if not top_categorias:
                top_categorias = (
                    Categoria.query.filter_by(activa=True)
                    .order_by(Categoria.orden)
                    .limit(5)
                    .all()
                )

            categorias_todas = (
                Categoria.query.filter_by(activa=True)
                .order_by(Categoria.orden, Categoria.nombre)
                .all()
            )

            return dict(
                cart_count=cart_total,
                wishlist_count=wishlist_total,
                user_wishlist_ids=wishlist_ids,
                show_floating_cart=show_cart,
                top_categorias=top_categorias,
                categorias_todas=categorias_todas,
                top_categorias_bar=top_categorias,
            )
        except Exception:
            return dict(
                cart_count=0,
                wishlist_count=0,
                user_wishlist_ids=set(),
                show_floating_cart=False,
                top_categorias=[],
                categorias_todas=[],
                top_categorias_bar=[],
            )


def _register_error_handlers(flask_app: Flask) -> None:
    @flask_app.errorhandler(404)
    def page_not_found(_e):
        return render_template("errors/404.html"), 404

    @flask_app.errorhandler(500)
    def internal_server_error(_e):
        return render_template("errors/500.html"), 500

    @flask_app.errorhandler(403)
    def forbidden(_e):
        return render_template("errors/403.html"), 403

    @flask_app.errorhandler(400)
    def bad_request(_e):
        return render_template("errors/400.html"), 400


def _register_routes(flask_app: Flask) -> None:  # noqa: C901
    # ==================== HEALTH & ENTRY ====================

    @flask_app.route("/health")
    def health():
        uri = str(current_app.config.get("SQLALCHEMY_DATABASE_URI", ""))
        engine = "mysql" if uri.startswith("mysql") else "sqlite"
        return jsonify(
            {
                "status": "ok",
                "engine": engine,
                "products": Producto.query.count(),
                "users": Usuario.query.count(),
            }
        )

    @flask_app.route("/")
    def index():
        if "user_id" in session:
            return redirect(url_for("home"))
        return render_template("index.html")

    # ==================== AUTHENTICATION ====================

    @flask_app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            try:
                nombre = request.form.get("nombre")
                email = request.form.get("email")
                password = request.form.get("password")
                confirm_password = request.form.get("confirm_password")

                if not all([nombre, email, password, confirm_password]):
                    flash("Todos los campos son obligatorios", "danger")
                    return redirect(url_for("register"))

                if len(nombre) < ValidationLimits.MIN_NOMBRE_LENGTH:
                    flash(
                        f"El nombre debe tener al menos {ValidationLimits.MIN_NOMBRE_LENGTH} caracteres",
                        "danger",
                    )
                    return redirect(url_for("register"))

                if len(password) < ValidationLimits.MIN_PASSWORD_LENGTH:
                    flash(
                        f"La contraseña debe tener al menos {ValidationLimits.MIN_PASSWORD_LENGTH} caracteres",
                        "danger",
                    )
                    return redirect(url_for("register"))

                if password != confirm_password:
                    flash("Las contraseñas no coinciden", "danger")
                    return redirect(url_for("register"))

                if Usuario.query.filter_by(email=email).first():
                    flash("El correo electrónico ya está registrado", "danger")
                    return redirect(url_for("register"))

                hashed_password = generate_password_hash(password, method="pbkdf2:sha256")
                nuevo_usuario = Usuario(
                    nombre=nombre, email=email, password=hashed_password
                )
                db.session.add(nuevo_usuario)
                db.session.commit()

                wallet = Wallet(ID_Users=nuevo_usuario.ID_Users, saldo=50.0)
                db.session.add(wallet)
                db.session.commit()

                session["user_id"] = nuevo_usuario.ID_Users
                session["user_name"] = nuevo_usuario.nombre
                session["user_email"] = nuevo_usuario.email
                session["is_admin"] = nuevo_usuario.es_admin

                flash(
                    "¡Registro exitoso! Ahora configura tus preguntas de seguridad",
                    "success",
                )
                return redirect(url_for("setup_security_questions"))
            except Exception as exc:
                db.session.rollback()
                flash("Error al registrar usuario. Por favor intenta de nuevo.", "danger")
                current_app.logger.error("Error en registro: %s", exc)
                return redirect(url_for("register"))

        return render_template("register.html")

    @flask_app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            try:
                email = request.form.get("email")
                password = request.form.get("password")

                if not email or not password:
                    flash("Por favor completa todos los campos", "warning")
                    return redirect(url_for("login"))

                usuario = Usuario.query.filter_by(email=email).first()

                if usuario and check_password_hash(usuario.password, password):
                    session["user_id"] = usuario.ID_Users
                    session["user_name"] = usuario.nombre
                    session["user_email"] = usuario.email
                    session["is_admin"] = usuario.es_admin

                    security = SecurityQuestions.query.filter_by(
                        ID_Users=usuario.ID_Users
                    ).first()
                    if not security:
                        flash(
                            "Por seguridad, configura tus preguntas de seguridad antes de continuar",
                            "warning",
                        )
                        return redirect(url_for("setup_security_questions"))

                    flash(f"¡Bienvenido de nuevo, {usuario.nombre}!", "success")
                    if usuario.es_admin:
                        return redirect(url_for("admin_dashboard"))
                    return redirect(url_for("home"))

                flash("Correo electrónico o contraseña incorrectos", "danger")
                return redirect(url_for("login"))
            except Exception as exc:
                flash("Error al iniciar sesión. Por favor intenta de nuevo.", "danger")
                current_app.logger.error("Error en login: %s", exc)
                return redirect(url_for("login"))

        return render_template("login.html")

    @flask_app.route("/logout")
    def logout():
        session.clear()
        flash("Has cerrado sesión exitosamente", "info")
        return redirect(url_for("index"))

    # ==================== PASSWORD RECOVERY ====================

    @flask_app.route("/forgot_password", methods=["GET", "POST"])
    def forgot_password():
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            if not email:
                flash("Por favor ingresa tu correo electrónico", "warning")
                return redirect(url_for("forgot_password"))

            usuario = Usuario.query.filter_by(email=email).first()
            if not usuario:
                flash("No existe una cuenta con ese correo electrónico", "danger")
                return redirect(url_for("forgot_password"))

            return redirect(url_for("security_questions", email=email))

        return render_template("forgot_password.html")

    @flask_app.route("/security_questions", methods=["GET", "POST"])
    def security_questions():
        email = request.args.get("email") or request.form.get("email")
        if not email:
            flash("Sesión expirada. Por favor intenta de nuevo.", "warning")
            return redirect(url_for("forgot_password"))

        usuario = Usuario.query.filter_by(email=email).first()
        if not usuario:
            flash("Usuario no encontrado", "danger")
            return redirect(url_for("forgot_password"))

        security = SecurityQuestions.query.filter_by(ID_Users=usuario.ID_Users).first()
        is_first_time = security is None

        if request.method == "POST":
            animal = request.form.get("animal", "").strip().lower()
            comida = request.form.get("comida", "").strip().lower()
            form_is_first_time = request.form.get("is_first_time") == "true"

            if (
                len(animal) < ValidationLimits.MIN_SECURITY_ANSWER
                or len(comida) < ValidationLimits.MIN_SECURITY_ANSWER
            ):
                flash(
                    f"Las respuestas deben tener al menos {ValidationLimits.MIN_SECURITY_ANSWER} caracteres",
                    "warning",
                )
                return redirect(url_for("security_questions", email=email))

            if form_is_first_time:
                try:
                    nueva_security = SecurityQuestions(
                        ID_Users=usuario.ID_Users,
                        animal_favorito=animal,
                        comida_favorita=comida,
                    )
                    db.session.add(nueva_security)
                    db.session.commit()
                    flash(
                        "Preguntas de seguridad configuradas. Ahora puedes cambiar tu contraseña.",
                        "success",
                    )
                    return redirect(url_for("reset_password", email=email))
                except Exception as exc:
                    db.session.rollback()
                    flash("Error al guardar las preguntas de seguridad", "danger")
                    current_app.logger.error("Error guardando security questions: %s", exc)
                    return redirect(url_for("security_questions", email=email))

            if (
                security
                and security.animal_favorito == animal
                and security.comida_favorita == comida
            ):
                flash("¡Verificación exitosa!", "success")
                return redirect(url_for("reset_password", email=email))

            flash("Las respuestas no coinciden. Por favor intenta de nuevo.", "danger")
            return redirect(url_for("security_questions", email=email))

        return render_template(
            "security_questions.html", email=email, is_first_time=is_first_time
        )

    @flask_app.route("/reset_password", methods=["GET", "POST"])
    def reset_password():
        email = request.args.get("email") or request.form.get("email")
        if not email:
            flash("Sesión expirada. Por favor intenta de nuevo.", "warning")
            return redirect(url_for("forgot_password"))

        usuario = Usuario.query.filter_by(email=email).first()
        if not usuario:
            flash("Usuario no encontrado", "danger")
            return redirect(url_for("forgot_password"))

        if request.method == "POST":
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            if len(password) < ValidationLimits.MIN_PASSWORD_LENGTH:
                flash(
                    f"La contraseña debe tener al menos {ValidationLimits.MIN_PASSWORD_LENGTH} caracteres",
                    "warning",
                )
                return redirect(url_for("reset_password", email=email))

            if password != confirm_password:
                flash("Las contraseñas no coinciden", "danger")
                return redirect(url_for("reset_password", email=email))

            try:
                usuario.password = generate_password_hash(password, method="pbkdf2:sha256")
                db.session.commit()
                flash(
                    "¡Contraseña actualizada exitosamente! Ya puedes iniciar sesión.",
                    "success",
                )
                return redirect(url_for("login"))
            except Exception as exc:
                db.session.rollback()
                flash("Error al actualizar la contraseña", "danger")
                current_app.logger.error("Error en reset_password: %s", exc)
                return redirect(url_for("reset_password", email=email))

        return render_template("reset_password.html", email=email)

    @flask_app.route("/setup_security_questions", methods=["GET", "POST"])
    @login_required
    def setup_security_questions():
        usuario_id = session["user_id"]
        if SecurityQuestions.query.filter_by(ID_Users=usuario_id).first():
            flash("Ya tienes preguntas de seguridad configuradas", "info")
            return redirect(url_for("home"))

        if request.method == "POST":
            animal = request.form.get("animal", "").strip().lower()
            comida = request.form.get("comida", "").strip().lower()

            if (
                len(animal) < ValidationLimits.MIN_SECURITY_ANSWER
                or len(comida) < ValidationLimits.MIN_SECURITY_ANSWER
            ):
                flash(
                    f"Las respuestas deben tener al menos {ValidationLimits.MIN_SECURITY_ANSWER} caracteres",
                    "warning",
                )
                return redirect(url_for("setup_security_questions"))

            try:
                db.session.add(
                    SecurityQuestions(
                        ID_Users=usuario_id,
                        animal_favorito=animal,
                        comida_favorita=comida,
                    )
                )
                db.session.commit()
                flash("¡Preguntas de seguridad configuradas correctamente!", "success")
                usuario = db.session.get(Usuario, usuario_id)
                if usuario and usuario.es_admin:
                    return redirect(url_for("admin_dashboard"))
                return redirect(url_for("home"))
            except Exception as exc:
                db.session.rollback()
                flash("Error al configurar las preguntas de seguridad", "danger")
                current_app.logger.error("Error en setup_security_questions: %s", exc)
                return redirect(url_for("setup_security_questions"))

        return render_template("setup_security_questions.html")

    # ==================== STOREFRONT HOME & SEARCH ====================

    @flask_app.route("/home")
    def home():
        search_query = request.args.get("search", "")
        sort_by = request.args.get("sort", "nombre")
        categoria_id = request.args.get("categoria", type=int)
        subcategoria_id = request.args.get("subcategoria", type=int)

        if search_query or categoria_id or subcategoria_id:
            query = Producto.query.filter_by(disponible=True)

            if search_query:
                query = query.filter(Producto.nombre.ilike(f"%{search_query}%"))

            if categoria_id == -1:
                query = query.filter(Producto.ID_Categoria.is_(None))
            elif categoria_id:
                query = query.filter(Producto.ID_Categoria == categoria_id)

            if subcategoria_id == -1:
                query = query.filter(Producto.ID_Subcategoria.is_(None))
            elif subcategoria_id:
                query = query.filter(Producto.ID_Subcategoria == subcategoria_id)

            if sort_by == "precio_asc":
                query = query.order_by(Producto.precio.asc())
            elif sort_by == "precio_desc":
                query = query.order_by(Producto.precio.desc())
            elif sort_by == "stock":
                query = query.order_by(Producto.stock.desc())
            else:
                query = query.order_by(Producto.nombre.asc())

            page = request.args.get("page", 1, type=int)
            productos = query.paginate(page=page, per_page=12, error_out=False)
            categorias = (
                Categoria.query.filter_by(activa=True).order_by(Categoria.orden).all()
            )
            productos_sin_categoria = Producto.query.filter(
                Producto.ID_Categoria.is_(None)
            ).count()

            return render_template(
                "home.html",
                productos=productos,
                search_query=search_query,
                sort_by=sort_by,
                categorias=categorias,
                categoria_actual=categoria_id,
                subcategoria_actual=subcategoria_id,
                productos_sin_categoria=productos_sin_categoria,
                view_mode="search",
            )

        try:
            sold_expr = db.func.coalesce(db.func.sum(DetallePedido.cantidad), 0).label(
                "total_vendido"
            )
            top_vendidos_query = (
                db.session.query(Producto, sold_expr)
                .outerjoin(DetallePedido, DetallePedido.ID_Producto == Producto.ID_Producto)
                .filter(Producto.disponible.is_(True))
                .group_by(Producto.ID_Producto)
                .order_by(db.desc(sold_expr))
                .limit(10)
                .all()
            )
            top_vendidos = [p for p, _ in top_vendidos_query]

            agotandose = (
                Producto.query.filter(
                    Producto.disponible.is_(True),
                    Producto.stock > 0,
                    Producto.stock <= 5,
                )
                .order_by(Producto.stock.asc())
                .limit(10)
                .all()
            )

            cart_users_expr = db.func.count(Carrito.ID_Users).label("usuarios_carrito")
            top_populares_query = (
                db.session.query(Producto, cart_users_expr)
                .join(Carrito, Carrito.ID_Producto == Producto.ID_Producto)
                .filter(Producto.disponible.is_(True))
                .group_by(Producto.ID_Producto)
                .order_by(db.desc(cart_users_expr))
                .limit(10)
                .all()
            )
            top_populares = [p for p, _ in top_populares_query]

            if not top_populares:
                top_populares = (
                    Producto.query.filter_by(disponible=True)
                    .order_by(Producto.ID_Producto.desc())
                    .limit(10)
                    .all()
                )

            categorias = (
                Categoria.query.filter_by(activa=True).order_by(Categoria.orden).all()
            )
        except Exception as exc:
            current_app.logger.error("Error en home: %s", exc)
            top_vendidos = []
            agotandose = []
            top_populares = []
            categorias = []

        return render_template(
            "home.html",
            top_vendidos=top_vendidos,
            agotandose=agotandose,
            top_populares=top_populares,
            categorias=categorias,
            view_mode="sections",
        )

    @flask_app.route("/search")
    def search_results():
        query = request.args.get("q", "")
        categoria_id = request.args.get("categoria", type=int)
        sort_by = request.args.get("sort", "nombre")

        q = Producto.query.filter(Producto.disponible.is_(True))

        if query:
            qtext = query.strip()
            if len(qtext) >= 2:
                q = q.filter(Producto.nombre.ilike(f"%{qtext}%"))
            else:
                q = q.filter(db.false())

        if categoria_id:
            q = q.filter(Producto.ID_Categoria == categoria_id)

        if sort_by == "precio_asc":
            q = q.order_by(Producto.precio.asc())
        elif sort_by == "precio_desc":
            q = q.order_by(Producto.precio.desc())
        elif sort_by == "disponibilidad":
            q = q.order_by(Producto.stock.desc())
        else:
            q = q.order_by(Producto.nombre.asc())

        page = request.args.get("page", 1, type=int)
        productos = q.paginate(page=page, per_page=20, error_out=False)
        categorias = Categoria.query.filter_by(activa=True).order_by(Categoria.orden).all()

        return render_template(
            "search_results.html",
            productos=productos,
            query=query,
            categoria_id=categoria_id,
            sort_by=sort_by,
            categorias=categorias,
        )

    @flask_app.route("/api/cart_preview")
    @login_required
    def api_cart_preview():
        try:
            usuario_id = session["user_id"]
            items = (
                Carrito.query.options(selectinload(Carrito.producto))
                .filter_by(ID_Users=usuario_id)
                .limit(5)
                .all()
            )
            preview_items = []
            for item in items:
                producto = item.producto
                if producto:
                    preview_items.append(
                        {
                            "nombre": (
                                producto.nombre[:30] + "..."
                                if len(producto.nombre) > 30
                                else producto.nombre
                            ),
                            "cantidad": item.cantidad,
                            "precio": float(producto.precio),
                            "imagen": producto.imagen or "img/placeholder.svg",
                        }
                    )

            total_items = (
                db.session.query(db.func.sum(Carrito.cantidad))
                .filter(Carrito.ID_Users == usuario_id)
                .scalar()
                or 0
            )
            total_valor = (
                db.session.query(db.func.sum(Carrito.cantidad * Producto.precio))
                .join(Producto)
                .filter(Carrito.ID_Users == usuario_id)
                .scalar()
                or 0
            )
            return jsonify(
                {
                    "items": preview_items,
                    "total_items": int(total_items),
                    "total_valor": float(total_valor),
                    "has_more": len(items) < int(total_items),
                }
            )
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500

    # ==================== ACCOUNT & ACTIONS ====================

    @flask_app.route("/mi-cuenta")
    @login_required
    def mi_cuenta():
        usuario_id = session["user_id"]
        usuario = db.get_or_404(Usuario, usuario_id)
        wallet = Wallet.query.filter_by(ID_Users=usuario_id).first()
        acciones = (
            AccionUsuario.query.filter_by(ID_Users=usuario_id)
            .order_by(AccionUsuario.fecha.desc())
            .limit(10)
            .all()
        )
        total_pedidos = Pedido.query.filter_by(ID_Users=usuario_id).count()
        wishlist_count = Wishlist.query.filter_by(ID_Users=usuario_id).count()
        carrito_count = (
            db.session.query(db.func.sum(Carrito.cantidad))
            .filter(Carrito.ID_Users == usuario_id)
            .scalar()
            or 0
        )
        return render_template(
            "mi_cuenta.html",
            usuario=usuario,
            wallet=wallet,
            acciones=acciones,
            total_pedidos=total_pedidos,
            wishlist_count=wishlist_count,
            carrito_count=carrito_count,
        )

    @flask_app.route("/mi-cuenta/acciones")
    @login_required
    def historial_acciones():
        usuario_id = session["user_id"]
        acciones = (
            AccionUsuario.query.filter_by(ID_Users=usuario_id)
            .order_by(AccionUsuario.fecha.desc())
            .limit(10)
            .all()
        )
        return render_template("historial_acciones.html", acciones=acciones)

    @flask_app.route("/api/acciones")
    @login_required
    def api_acciones():
        usuario_id = session["user_id"]
        acciones = (
            AccionUsuario.query.filter_by(ID_Users=usuario_id)
            .order_by(AccionUsuario.fecha.desc())
            .limit(10)
            .all()
        )
        return jsonify(
            [
                {
                    "tipo": a.tipo_accion,
                    "descripcion": a.descripcion,
                    "fecha": a.fecha.strftime("%d/%m/%Y %H:%M"),
                    "producto_id": a.ID_Producto,
                }
                for a in acciones
            ]
        )

    @flask_app.route("/api/search_autocomplete")
    def api_search_autocomplete():
        q = request.args.get("q", "")
        try:
            if not q:
                return jsonify([])

            results = (
                Producto.query.filter(
                    Producto.disponible.is_(True), Producto.nombre.ilike(f"%{q}%")
                )
                .order_by(Producto.nombre.asc())
                .limit(10)
                .all()
            )
            return jsonify(
                [
                    {
                        "id": p.ID_Producto,
                        "nombre": p.nombre,
                        "precio": p.precio,
                        "imagen": p.imagen,
                        "categoria": p.categoria.nombre if p.categoria else None,
                    }
                    for p in results
                ]
            )
        except Exception as exc:
            current_app.logger.error("Error en autocomplete API: %s", exc)
            return jsonify([]), 500

    # ==================== CART & CHECKOUT ====================

    @flask_app.route("/add_to_cart/<int:producto_id>")
    @login_required
    def add_to_cart(producto_id: int):
        try:
            usuario_id = session["user_id"]
            producto = db.get_or_404(Producto, producto_id)

            if not producto.disponible or producto.stock <= 0:
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return jsonify(
                        {"status": "error", "message": "Producto no disponible"}
                    )
                flash(f"{producto.nombre} no está disponible actualmente", "warning")
                return redirect(url_for("home"))

            item = Carrito.query.filter_by(
                ID_Users=usuario_id, ID_Producto=producto_id
            ).first()
            if item:
                if producto.stock >= item.cantidad + 1:
                    item.cantidad += 1
                else:
                    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                        return jsonify(
                            {"status": "error", "message": "Sin stock disponible"}
                        )
                    flash("No hay más stock disponible para este producto", "warning")
                    return redirect(url_for("home"))
            else:
                db.session.add(
                    Carrito(ID_Users=usuario_id, ID_Producto=producto_id, cantidad=1)
                )

            db.session.add(
                HistorialCarrito(
                    ID_Users=usuario_id,
                    ID_Producto=producto_id,
                    accion="agregar",
                    cantidad=1,
                    precio_momento=producto.precio,
                    valor_total=producto.precio,
                )
            )
            registrar_accion(
                usuario_id,
                "carrito_agregar",
                f'Agregó "{producto.nombre[:50]}" al carrito',
                producto_id,
            )
            db.session.commit()
            actualizar_metricas_usuario(usuario_id)

            if producto.ID_Categoria:
                actualizar_metricas_categoria(producto.ID_Categoria)
            if producto.ID_Subcategoria:
                actualizar_metricas_subcategoria(producto.ID_Subcategoria)

            cart_count = (
                db.session.query(db.func.sum(Carrito.cantidad))
                .filter(Carrito.ID_Users == usuario_id)
                .scalar()
                or 0
            )
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify(
                    {
                        "status": "ok",
                        "cart_count": int(cart_count),
                        "producto_id": producto.ID_Producto,
                        "nuevo_stock": producto.stock,
                        "message": "Producto agregado",
                    }
                )

            flash(f"✓ {producto.nombre} agregado al carrito", "success")
            return redirect(url_for("home"))
        except Exception as exc:
            db.session.rollback()
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify({"status": "error", "message": str(exc)})
            flash("Error al agregar el producto al carrito", "danger")
            current_app.logger.error("Error al agregar al carrito: %s", exc)
            return redirect(url_for("home"))

    @flask_app.route("/cart")
    @login_required
    def cart():
        usuario_id = session["user_id"]
        items = (
            Carrito.query.options(selectinload(Carrito.producto))
            .filter_by(ID_Users=usuario_id)
            .all()
        )
        productos = []
        total = 0.0
        for item in items:
            producto = item.producto
            if producto:
                subtotal = producto.precio * item.cantidad
                productos.append(
                    {
                        "ID_Carrito": item.ID_Carrito,
                        "ID_Producto": producto.ID_Producto,
                        "imagen": producto.imagen,
                        "nombre": producto.nombre,
                        "precio": producto.precio,
                        "cantidad": item.cantidad,
                        "subtotal": subtotal,
                        "stock_disponible": producto.stock,
                    }
                )
                total += subtotal

        wallet = Wallet.query.filter_by(ID_Users=usuario_id).first()
        saldo = wallet.saldo if wallet else 0.0
        return render_template("cart.html", productos=productos, total=total, saldo=saldo)

    @flask_app.route("/update_cart_quantity/<int:cart_id>", methods=["POST"])
    @login_required
    def update_cart_quantity(cart_id: int):
        try:
            usuario_id = session["user_id"]
            nueva_cantidad = int(request.form.get("cantidad", 1))
            item = Carrito.query.filter_by(
                ID_Carrito=cart_id, ID_Users=usuario_id
            ).first_or_404()
            producto = db.session.get(Producto, item.ID_Producto)

            if not producto or not producto.disponible:
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return jsonify(
                        {"status": "error", "message": "Producto no disponible"}
                    )
                flash("Producto no disponible", "warning")
                return redirect(url_for("cart"))

            if nueva_cantidad <= 0:
                db.session.add(
                    HistorialCarrito(
                        ID_Users=usuario_id,
                        ID_Producto=item.ID_Producto,
                        accion="quitar",
                        cantidad=item.cantidad,
                        precio_momento=producto.precio,
                        valor_total=producto.precio * item.cantidad,
                    )
                )
                registrar_accion(
                    usuario_id,
                    "carrito_quitar",
                    f'Eliminó "{producto.nombre[:50]}" del carrito',
                    producto.ID_Producto,
                )
                db.session.delete(item)
                db.session.commit()

                cart_count = (
                    db.session.query(db.func.sum(Carrito.cantidad))
                    .filter(Carrito.ID_Users == usuario_id)
                    .scalar()
                    or 0
                )
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return jsonify(
                        {
                            "status": "removed",
                            "cart_id": cart_id,
                            "cart_count": int(cart_count),
                        }
                    )
                flash("Producto eliminado del carrito", "info")
            elif nueva_cantidad > producto.stock:
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return jsonify(
                        {
                            "status": "error",
                            "message": f"Solo hay {producto.stock} unidades",
                        }
                    )
                flash(f"Solo hay {producto.stock} unidades disponibles", "warning")
            else:
                diferencia = nueva_cantidad - item.cantidad
                accion = "agregar" if diferencia > 0 else "quitar"
                db.session.add(
                    HistorialCarrito(
                        ID_Users=usuario_id,
                        ID_Producto=item.ID_Producto,
                        accion=accion,
                        cantidad=abs(diferencia),
                        precio_momento=producto.precio,
                        valor_total=producto.precio * abs(diferencia),
                    )
                )
                item.cantidad = nueva_cantidad
                db.session.commit()

                cart_count = (
                    db.session.query(db.func.sum(Carrito.cantidad))
                    .filter(Carrito.ID_Users == usuario_id)
                    .scalar()
                    or 0
                )
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    return jsonify(
                        {
                            "status": "ok",
                            "cart_id": cart_id,
                            "new_quantity": nueva_cantidad,
                            "cart_count": int(cart_count),
                        }
                    )
                flash("Cantidad actualizada", "success")

            actualizar_metricas_usuario(usuario_id)
        except Exception as exc:
            db.session.rollback()
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify({"status": "error", "message": str(exc)})
            flash("Error al actualizar cantidad", "danger")
            current_app.logger.error("Error al actualizar cantidad: %s", exc)

        return redirect(url_for("cart"))

    @flask_app.route("/remove_from_cart/<int:cart_id>")
    @login_required
    def remove_from_cart(cart_id: int):
        try:
            usuario_id = session["user_id"]
            item = Carrito.query.filter_by(
                ID_Carrito=cart_id, ID_Users=usuario_id
            ).first_or_404()
            producto = db.session.get(Producto, item.ID_Producto)

            db.session.add(
                HistorialCarrito(
                    ID_Users=usuario_id,
                    ID_Producto=item.ID_Producto,
                    accion="quitar",
                    cantidad=item.cantidad,
                    precio_momento=producto.precio if producto else 0,
                    valor_total=(producto.precio * item.cantidad) if producto else 0,
                )
            )
            registrar_accion(
                usuario_id,
                "carrito_quitar",
                f'Eliminó "{producto.nombre[:50] if producto else "Producto"}" del carrito',
                producto.ID_Producto if producto else None,
            )
            db.session.delete(item)
            db.session.commit()
            actualizar_metricas_usuario(usuario_id)

            cart_count = (
                db.session.query(db.func.sum(Carrito.cantidad))
                .filter(Carrito.ID_Users == usuario_id)
                .scalar()
                or 0
            )
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify(
                    {
                        "status": "removed",
                        "cart_id": cart_id,
                        "cart_count": int(cart_count),
                    }
                )
            flash("Item eliminado del carrito", "info")
        except Exception as exc:
            db.session.rollback()
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify({"status": "error", "message": str(exc)})
            flash("Error al eliminar item", "danger")
            current_app.logger.error("Error al eliminar item: %s", exc)

        return redirect(url_for("cart"))

    @flask_app.route("/clear_cart")
    @login_required
    def clear_cart():
        try:
            usuario_id = session["user_id"]
            items = (
                Carrito.query.options(selectinload(Carrito.producto))
                .filter_by(ID_Users=usuario_id)
                .all()
            )
            for item in items:
                producto = item.producto
                db.session.add(
                    HistorialCarrito(
                        ID_Users=usuario_id,
                        ID_Producto=item.ID_Producto,
                        accion="abandonar",
                        cantidad=item.cantidad,
                        precio_momento=producto.precio if producto else 0,
                        valor_total=(producto.precio * item.cantidad) if producto else 0,
                    )
                )

            registrar_accion(usuario_id, "carrito_vaciar", "Vació el carrito completo")
            Carrito.query.filter_by(ID_Users=usuario_id).delete()
            db.session.commit()
            actualizar_metricas_usuario(usuario_id)
            flash("Carrito vaciado", "info")
        except Exception as exc:
            db.session.rollback()
            flash("Error al vaciar carrito", "danger")
            current_app.logger.error("Error al vaciar carrito: %s", exc)

        return redirect(url_for("cart"))

    @flask_app.route("/comprar", methods=["POST"])
    @login_required
    def comprar():
        usuario_id = session["user_id"]
        try:
            items = (
                Carrito.query.options(selectinload(Carrito.producto))
                .filter_by(ID_Users=usuario_id)
                .all()
            )
            if not items:
                flash("Tu carrito está vacío", "warning")
                return redirect(url_for("cart"))

            total = 0.0
            for item in items:
                producto = item.producto
                if not producto:
                    flash("Un producto en tu carrito ya no existe", "danger")
                    return redirect(url_for("cart"))
                if producto.stock < item.cantidad:
                    flash(f"Stock insuficiente para {producto.nombre}", "danger")
                    return redirect(url_for("cart"))
                total += producto.precio * item.cantidad

            wallet = Wallet.query.filter_by(ID_Users=usuario_id).first()
            if not wallet or wallet.saldo < total:
                saldo_faltante = total - (wallet.saldo if wallet else 0)
                flash(
                    f"Saldo insuficiente. Te faltan ${saldo_faltante:.2f}. Por favor recarga tu wallet.",
                    "danger",
                )
                return redirect(url_for("wallet"))

            saldo_anterior = wallet.saldo
            wallet.saldo -= total

            pedido = Pedido(ID_Users=usuario_id, total=total)
            db.session.add(pedido)
            db.session.flush()

            db.session.add(
                TransaccionWallet(
                    ID_Wallet=wallet.ID_Wallet,
                    ID_Users=usuario_id,
                    tipo="compra",
                    monto=-total,
                    saldo_anterior=saldo_anterior,
                    saldo_nuevo=wallet.saldo,
                    descripcion=f"Compra - Pedido #{pedido.ID_Pedido}",
                    ID_Pedido=pedido.ID_Pedido,
                )
            )

            categorias_afectadas: set[int] = set()
            subcategorias_afectadas: set[int] = set()

            for item in items:
                producto = item.producto
                db.session.add(
                    DetallePedido(
                        ID_Pedido=pedido.ID_Pedido,
                        ID_Producto=producto.ID_Producto,
                        cantidad=item.cantidad,
                        precio_unitario=producto.precio,
                    )
                )
                producto.stock -= item.cantidad
                db.session.add(
                    HistorialCarrito(
                        ID_Users=usuario_id,
                        ID_Producto=producto.ID_Producto,
                        accion="comprar",
                        cantidad=item.cantidad,
                        precio_momento=producto.precio,
                        valor_total=producto.precio * item.cantidad,
                        ID_Pedido=pedido.ID_Pedido,
                    )
                )
                if producto.ID_Categoria:
                    categorias_afectadas.add(producto.ID_Categoria)
                if producto.ID_Subcategoria:
                    subcategorias_afectadas.add(producto.ID_Subcategoria)

            Carrito.query.filter_by(ID_Users=usuario_id).delete()
            registrar_accion(
                usuario_id,
                "compra",
                f"Realizó compra #{pedido.ID_Pedido} - ${total:.2f}",
            )
            db.session.commit()

            actualizar_metricas_usuario(usuario_id)
            for cat_id in categorias_afectadas:
                actualizar_metricas_categoria(cat_id)
            for sub_id in subcategorias_afectadas:
                actualizar_metricas_subcategoria(sub_id)

            flash(
                f"✓ Compra realizada con éxito. Pedido #{pedido.ID_Pedido}", "success"
            )
            return redirect(url_for("historial"))
        except Exception as exc:
            db.session.rollback()
            flash("Error al procesar la compra", "danger")
            current_app.logger.error("Error en comprar: %s", exc)
            return redirect(url_for("cart"))

    @flask_app.route("/historial")
    @login_required
    def historial():
        usuario_id = session["user_id"]
        pedidos = (
            Pedido.query.filter_by(ID_Users=usuario_id)
            .order_by(Pedido.fecha.desc())
            .all()
        )
        return render_template("historial.html", pedidos=pedidos)

    # ==================== PRODUCT DETAIL & VIEW TRACKING ====================

    @flask_app.route("/product/<int:producto_id>")
    def product_detail(producto_id: int):
        producto = db.get_or_404(Producto, producto_id)
        categoria = (
            db.session.get(Categoria, producto.ID_Categoria)
            if producto.ID_Categoria
            else None
        )
        subcategoria = (
            db.session.get(Subcategoria, producto.ID_Subcategoria)
            if producto.ID_Subcategoria
            else None
        )

        # Record product view analytics event (works for guests and logged-in shoppers)
        try:
            db.session.add(
                VistaProducto(
                    ID_Producto=producto.ID_Producto,
                    ID_Users=session.get("user_id"),
                )
            )
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            current_app.logger.warning("No se pudo registrar vista de producto: %s", exc)

        related_products = []
        if producto.ID_Categoria:
            related_products = (
                Producto.query.filter(
                    Producto.ID_Categoria == producto.ID_Categoria,
                    Producto.ID_Producto != producto.ID_Producto,
                    Producto.disponible.is_(True),
                )
                .order_by(Producto.nombre.asc())
                .limit(6)
                .all()
            )

        return render_template(
            "product.html",
            producto=producto,
            categoria=categoria,
            subcategoria=subcategoria,
            related_products=related_products,
        )

    # ==================== WALLET & PROFILE ====================

    @flask_app.route("/wallet")
    @login_required
    def wallet():
        usuario_id = session["user_id"]
        user_wallet = Wallet.query.filter_by(ID_Users=usuario_id).first()
        transacciones = (
            TransaccionWallet.query.filter_by(ID_Users=usuario_id)
            .order_by(TransaccionWallet.fecha.desc())
            .limit(10)
            .all()
        )
        return render_template(
            "wallet.html", wallet=user_wallet, transacciones=transacciones
        )

    @flask_app.route("/recargar_saldo", methods=["POST"])
    @login_required
    def recargar_saldo():
        try:
            usuario_id = session["user_id"]
            monto = float(request.form.get("monto", 0))

            if monto <= 0:
                flash("El monto debe ser mayor a 0", "warning")
                return redirect(url_for("wallet"))
            if monto < ValidationLimits.MIN_RECARGA:
                flash(
                    f"El monto mínimo de recarga es ${ValidationLimits.MIN_RECARGA}",
                    "warning",
                )
                return redirect(url_for("wallet"))
            if monto > ValidationLimits.MAX_RECARGA:
                flash(
                    f"El monto máximo es ${ValidationLimits.MAX_RECARGA:,}", "warning"
                )
                return redirect(url_for("wallet"))

            user_wallet = Wallet.query.filter_by(ID_Users=usuario_id).first()
            if not user_wallet:
                user_wallet = Wallet(ID_Users=usuario_id, saldo=0.0)
                db.session.add(user_wallet)
                db.session.flush()

            saldo_anterior = user_wallet.saldo
            user_wallet.saldo += monto

            db.session.add(
                TransaccionWallet(
                    ID_Wallet=user_wallet.ID_Wallet,
                    ID_Users=usuario_id,
                    tipo="recarga",
                    monto=monto,
                    saldo_anterior=saldo_anterior,
                    saldo_nuevo=user_wallet.saldo,
                    descripcion="Recarga de saldo",
                )
            )
            registrar_accion(
                usuario_id, "recarga", f"Recargó ${monto:.2f} a su wallet"
            )
            db.session.commit()
            actualizar_metricas_usuario(usuario_id)
            flash(
                f"¡Saldo recargado! Se agregaron ${monto:.2f} a tu wallet", "success"
            )
            return redirect(url_for("wallet"))
        except Exception as exc:
            db.session.rollback()
            flash("Error al recargar saldo", "danger")
            current_app.logger.error("Error al recargar saldo: %s", exc)
            return redirect(url_for("wallet"))

    @flask_app.route("/perfil")
    @login_required
    def perfil():
        usuario_id = session["user_id"]
        usuario = db.get_or_404(Usuario, usuario_id)
        user_wallet = Wallet.query.filter_by(ID_Users=usuario_id).first()
        total_pedidos = Pedido.query.filter_by(ID_Users=usuario_id).count()
        ultimos_pedidos = (
            Pedido.query.filter_by(ID_Users=usuario_id)
            .order_by(Pedido.fecha.desc())
            .limit(5)
            .all()
        )
        ultimas_transacciones = (
            TransaccionWallet.query.filter_by(ID_Users=usuario_id)
            .order_by(TransaccionWallet.fecha.desc())
            .limit(5)
            .all()
        )
        return render_template(
            "perfil.html",
            usuario=usuario,
            wallet=user_wallet,
            total_pedidos=total_pedidos,
            ultimos_pedidos=ultimos_pedidos,
            ultimas_transacciones=ultimas_transacciones,
        )

    @flask_app.route("/perfil/editar", methods=["GET", "POST"])
    @login_required
    def editar_perfil():
        usuario_id = session["user_id"]
        usuario = db.get_or_404(Usuario, usuario_id)

        if request.method == "POST":
            try:
                nombre = request.form.get("nombre")
                email = request.form.get("email")
                password_actual = request.form.get("password_actual")
                password_nueva = request.form.get("password_nueva")

                if nombre and len(nombre) >= ValidationLimits.MIN_NOMBRE_LENGTH:
                    usuario.nombre = nombre
                    session["user_name"] = nombre

                if email and email != usuario.email:
                    if Usuario.query.filter_by(email=email).first():
                        flash("Este email ya está registrado", "danger")
                        return redirect(url_for("editar_perfil"))
                    usuario.email = email
                    session["user_email"] = email

                if password_actual and password_nueva:
                    if check_password_hash(usuario.password, password_actual):
                        if len(password_nueva) >= ValidationLimits.MIN_PASSWORD_LENGTH:
                            usuario.password = generate_password_hash(
                                password_nueva, method="pbkdf2:sha256"
                            )
                            flash("Contraseña actualizada correctamente", "success")
                        else:
                            flash(
                                f"La nueva contraseña debe tener al menos {ValidationLimits.MIN_PASSWORD_LENGTH} caracteres",
                                "warning",
                            )
                    else:
                        flash("La contraseña actual es incorrecta", "danger")
                        return redirect(url_for("editar_perfil"))

                db.session.commit()
                flash("Perfil actualizado correctamente", "success")
                return redirect(url_for("perfil"))
            except Exception as exc:
                db.session.rollback()
                flash("Error al actualizar perfil", "danger")
                current_app.logger.error("Error al actualizar perfil: %s", exc)

        return render_template("editar_perfil.html", usuario=usuario)

    # ==================== WISHLIST ====================

    @flask_app.route("/add_to_wishlist/<int:producto_id>")
    @login_required
    def add_to_wishlist(producto_id: int):
        try:
            usuario_id = session["user_id"]
            producto = db.get_or_404(Producto, producto_id)

            if Wishlist.query.filter_by(
                ID_Users=usuario_id, ID_Producto=producto_id
            ).first():
                if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                    wishlist_total = Wishlist.query.filter_by(ID_Users=usuario_id).count()
                    return jsonify({"status": "exists", "wishlist_count": wishlist_total})
                flash(f"{producto.nombre} ya está en tu lista de deseos", "info")
                return redirect(url_for("home"))

            db.session.add(Wishlist(ID_Users=usuario_id, ID_Producto=producto_id))
            registrar_accion(
                usuario_id,
                "wishlist_agregar",
                f'Agregó "{producto.nombre[:50]}" a favoritos',
                producto_id,
            )
            db.session.commit()

            wishlist_total = Wishlist.query.filter_by(ID_Users=usuario_id).count()
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify(
                    {
                        "status": "added",
                        "producto_id": producto_id,
                        "wishlist_count": wishlist_total,
                    }
                )
            flash(f"✓ {producto.nombre} agregado a tu lista de deseos", "success")
            return redirect(url_for("home"))
        except Exception as exc:
            db.session.rollback()
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify({"status": "error", "message": str(exc)})
            flash("Error al agregar a la lista de deseos", "danger")
            current_app.logger.error("Error al agregar a wishlist: %s", exc)
            return redirect(url_for("home"))

    @flask_app.route("/remove_from_wishlist/<int:producto_id>")
    @login_required
    def remove_from_wishlist(producto_id: int):
        try:
            usuario_id = session["user_id"]
            item = Wishlist.query.filter_by(
                ID_Users=usuario_id, ID_Producto=producto_id
            ).first_or_404()
            producto = db.session.get(Producto, producto_id)

            db.session.delete(item)
            registrar_accion(
                usuario_id,
                "wishlist_quitar",
                f'Quitó "{producto.nombre[:50] if producto else "Producto"}" de favoritos',
                producto_id,
            )
            db.session.commit()

            wishlist_total = Wishlist.query.filter_by(ID_Users=usuario_id).count()
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify(
                    {
                        "status": "removed",
                        "producto_id": producto_id,
                        "wishlist_count": wishlist_total,
                    }
                )
            flash("Producto eliminado de tu lista de deseos", "info")
            return redirect(url_for("wishlist"))
        except Exception as exc:
            db.session.rollback()
            if request.headers.get("X-Requested-With") == "XMLHttpRequest":
                return jsonify({"status": "error", "message": str(exc)})
            flash("Error al eliminar de la lista de deseos", "danger")
            current_app.logger.error("Error al eliminar de wishlist: %s", exc)
            return redirect(url_for("wishlist"))

    @flask_app.route("/wishlist")
    @login_required
    def wishlist():
        usuario_id = session["user_id"]
        wishlist_items = (
            Wishlist.query.options(selectinload(Wishlist.producto))
            .filter_by(ID_Users=usuario_id)
            .order_by(Wishlist.fecha_agregado.desc())
            .all()
        )
        productos = []
        for item in wishlist_items:
            producto = item.producto
            if producto:
                productos.append(
                    {
                        "ID_Producto": producto.ID_Producto,
                        "nombre": producto.nombre,
                        "precio": producto.precio,
                        "imagen": producto.imagen,
                        "disponible": producto.disponible,
                        "stock": producto.stock,
                        "fecha_agregado": item.fecha_agregado,
                    }
                )
        return render_template("wishlist.html", productos=productos)

    @flask_app.route("/wishlist_to_cart/<int:producto_id>")
    @login_required
    def wishlist_to_cart(producto_id: int):
        try:
            usuario_id = session["user_id"]
            wishlist_item = Wishlist.query.filter_by(
                ID_Users=usuario_id, ID_Producto=producto_id
            ).first_or_404()
            producto = db.get_or_404(Producto, producto_id)

            item_carrito = Carrito.query.filter_by(
                ID_Users=usuario_id, ID_Producto=producto_id
            ).first()
            if item_carrito:
                if producto.stock >= item_carrito.cantidad + 1:
                    item_carrito.cantidad += 1
                else:
                    flash("No hay suficiente stock disponible", "warning")
                    return redirect(url_for("wishlist"))
            else:
                db.session.add(
                    Carrito(ID_Users=usuario_id, ID_Producto=producto_id, cantidad=1)
                )

            db.session.add(
                HistorialCarrito(
                    ID_Users=usuario_id,
                    ID_Producto=producto_id,
                    accion="agregar",
                    cantidad=1,
                    precio_momento=producto.precio,
                    valor_total=producto.precio,
                )
            )
            db.session.delete(wishlist_item)
            registrar_accion(
                usuario_id,
                "wishlist_to_cart",
                f'Movió "{producto.nombre[:50]}" de favoritos al carrito',
                producto_id,
            )
            db.session.commit()
            actualizar_metricas_usuario(usuario_id)

            flash(f"✓ {producto.nombre} movido al carrito", "success")
            return redirect(url_for("wishlist"))
        except Exception as exc:
            db.session.rollback()
            flash("Error al mover producto al carrito", "danger")
            current_app.logger.error("Error en wishlist_to_cart: %s", exc)
            return redirect(url_for("wishlist"))

    @flask_app.route("/api/subcategorias/<int:categoria_id>")
    def api_subcategorias(categoria_id: int):
        try:
            subcategorias = (
                Subcategoria.query.filter_by(ID_Categoria=categoria_id, activa=True)
                .order_by(Subcategoria.orden, Subcategoria.nombre)
                .all()
            )
            return jsonify([sub.to_dict() for sub in subcategorias])
        except Exception as exc:
            current_app.logger.error("Error en API subcategorias: %s", exc)
            return jsonify([]), 500

    # ==================== ADMIN DASHBOARD & CRUD ====================

    @flask_app.route("/admin")
    @admin_required
    def admin_dashboard():
        total_usuarios = Usuario.query.count()
        total_productos = Producto.query.count()
        total_pedidos = Pedido.query.count()
        total_ventas = float(db.session.query(db.func.sum(Pedido.total)).scalar() or 0)
        pedidos_recientes = Pedido.query.order_by(Pedido.fecha.desc()).limit(5).all()

        total_productos_vendidos = int(
            db.session.query(db.func.sum(DetallePedido.cantidad)).scalar() or 0
        )
        total_abandonos = int(
            db.session.query(db.func.sum(HistorialCarrito.cantidad))
            .filter(HistorialCarrito.accion == "abandonar")
            .scalar()
            or 0
        )
        productos_en_carritos = int(
            db.session.query(db.func.sum(Carrito.cantidad)).scalar() or 0
        )

        hace_30_dias = utc_now() - timedelta(days=30)
        pedido_fecha_col = db.func.date(Pedido.fecha).label("fecha")
        ventas_diarias = (
            db.session.query(
                pedido_fecha_col,
                db.func.coalesce(db.func.sum(DetallePedido.cantidad), 0).label(
                    "vendidos"
                ),
            )
            .join(DetallePedido)
            .filter(Pedido.fecha >= hace_30_dias)
            .group_by(pedido_fecha_col)
            .order_by(pedido_fecha_col)
            .all()
        )

        hist_fecha_col = db.func.date(HistorialCarrito.fecha).label("fecha")
        abandonos_diarios = (
            db.session.query(
                hist_fecha_col,
                db.func.coalesce(db.func.sum(HistorialCarrito.cantidad), 0).label(
                    "abandonados"
                ),
            )
            .filter(
                HistorialCarrito.accion == "abandonar",
                HistorialCarrito.fecha >= hace_30_dias,
            )
            .group_by(hist_fecha_col)
            .order_by(hist_fecha_col)
            .all()
        )

        categorias_metricas = []
        categorias = (
            Categoria.query.filter_by(activa=True).order_by(Categoria.orden).all()
        )
        for cat in categorias:
            metricas = MetricaCategoria.query.filter_by(
                ID_Categoria=cat.ID_Categoria
            ).first()
            categorias_metricas.append(
                {
                    "nombre": cat.nombre,
                    "icono": cat.icono,
                    "productos_activos": (
                        metricas.productos_activos
                        if metricas
                        else Producto.query.filter_by(
                            ID_Categoria=cat.ID_Categoria, disponible=True
                        ).count()
                    ),
                    "total_vendidos": (
                        metricas.total_productos_vendidos if metricas else 0
                    ),
                    "ingresos": metricas.ingresos_totales if metricas else 0,
                    "tasa_conversion": metricas.tasa_conversion if metricas else 0,
                }
            )

        now = utc_now()
        stats = {
            "total_usuarios": total_usuarios,
            "total_productos": total_productos,
            "total_pedidos": total_pedidos,
            "ventas_totales": total_ventas,
            "productos_vendidos": total_productos_vendidos,
            "abandonos": total_abandonos,
            "productos_en_carritos": productos_en_carritos,
            "productos_disponibles": Producto.query.filter_by(disponible=True).count(),
        }

        productos_bajo_stock = (
            Producto.query.filter(
                Producto.stock > 0,
                Producto.stock <= 10,
                Producto.disponible.is_(True),
            )
            .order_by(Producto.stock.asc())
            .limit(10)
            .all()
        )

        return render_template(
            "admin/dashboard.html",
            stats=stats,
            pedidos_recientes=pedidos_recientes,
            ultimos_pedidos=pedidos_recientes,
            categorias_metricas=categorias_metricas,
            ventas_diarias=ventas_diarias,
            abandonos_diarios=abandonos_diarios,
            productos_bajo_stock=productos_bajo_stock,
            now=now.strftime("%Y-%m-%d"),
            last7=(now - timedelta(days=7)).strftime("%Y-%m-%d"),
            last30=(now - timedelta(days=30)).strftime("%Y-%m-%d"),
            last90=(now - timedelta(days=90)).strftime("%Y-%m-%d"),
        )

    @flask_app.route("/admin/usuarios")
    @admin_required
    def admin_usuarios():
        usuarios = Usuario.query.all()
        return render_template("admin/usuarios.html", usuarios=usuarios)

    @flask_app.route("/admin/productos")
    @admin_required
    def admin_productos():
        productos = Producto.query.all()
        return render_template("admin/productos.html", productos=productos)

    @flask_app.route("/admin/productos/eliminar/<int:producto_id>")
    @admin_required
    def admin_eliminar_producto(producto_id: int):
        try:
            producto = db.get_or_404(Producto, producto_id)
            if DetallePedido.query.filter_by(ID_Producto=producto_id).first():
                flash(
                    "No se puede eliminar este producto porque pertenece a pedidos históricos.",
                    "danger",
                )
                return redirect(url_for("admin_productos"))

            Carrito.query.filter_by(ID_Producto=producto_id).delete()
            Wishlist.query.filter_by(ID_Producto=producto_id).delete()
            VistaProducto.query.filter_by(ID_Producto=producto_id).delete()
            db.session.delete(producto)
            db.session.commit()
            flash("Producto eliminado exitosamente", "success")
        except Exception as exc:
            db.session.rollback()
            flash("Error al eliminar producto", "danger")
            current_app.logger.error("Error al eliminar producto: %s", exc)

        return redirect(url_for("admin_productos"))

    @flask_app.route("/admin/pedidos")
    @admin_required
    def admin_pedidos():
        pedidos = Pedido.query.order_by(Pedido.fecha.desc()).all()
        return render_template("admin/pedidos.html", pedidos=pedidos)

    @flask_app.route("/admin/usuarios/agregar_saldo/<int:usuario_id>", methods=["POST"])
    @admin_required
    def admin_agregar_saldo(usuario_id: int):
        try:
            monto = float(request.form.get("monto", 0))
            user_wallet = Wallet.query.filter_by(ID_Users=usuario_id).first()
            if user_wallet and monto > 0:
                saldo_anterior = user_wallet.saldo
                user_wallet.saldo += monto
                db.session.add(
                    TransaccionWallet(
                        ID_Wallet=user_wallet.ID_Wallet,
                        ID_Users=usuario_id,
                        tipo="admin",
                        monto=monto,
                        saldo_anterior=saldo_anterior,
                        saldo_nuevo=user_wallet.saldo,
                        descripcion="Recarga administrativa por admin",
                    )
                )
                db.session.commit()
                actualizar_metricas_usuario(usuario_id)
                flash("Saldo agregado exitosamente", "success")
            else:
                flash("Wallet no encontrada o monto inválido", "danger")
        except Exception as exc:
            db.session.rollback()
            flash("Error al agregar saldo", "danger")
            current_app.logger.error("Error al agregar saldo: %s", exc)

        return redirect(url_for("admin_usuarios"))

    # ==================== CATEGORY & SUBCATEGORY MANAGEMENT ====================

    @flask_app.route("/admin/categorias")
    @admin_required
    def admin_categorias():
        categorias = Categoria.query.order_by(Categoria.orden, Categoria.nombre).all()
        return render_template("admin/categorias.html", categorias=categorias)

    @flask_app.route("/admin/categorias/referencia")
    @admin_required
    def admin_categorias_referencia():
        categorias = Categoria.query.order_by(Categoria.orden, Categoria.nombre).all()
        return render_template("admin/categorias_referencia.html", categorias=categorias)

    @flask_app.route("/admin/categorias/agregar", methods=["GET", "POST"])
    @admin_required
    def admin_agregar_categoria():
        if request.method == "POST":
            try:
                nombre = request.form.get("nombre")
                descripcion = request.form.get("descripcion")
                icono = request.form.get("icono", "fas fa-box")
                orden = int(request.form.get("orden", 0))
                activa = request.form.get("activa", "on") == "on"

                if Categoria.query.filter_by(nombre=nombre).first():
                    flash(f'Ya existe una categoría con el nombre "{nombre}"', "warning")
                    return redirect(url_for("admin_agregar_categoria"))

                nueva_categoria = Categoria(
                    nombre=nombre,
                    descripcion=descripcion,
                    icono=icono,
                    orden=orden,
                    activa=activa,
                )
                db.session.add(nueva_categoria)
                db.session.commit()

                db.session.add(MetricaCategoria(ID_Categoria=nueva_categoria.ID_Categoria))
                db.session.commit()
                flash(f'✓ Categoría "{nombre}" creada exitosamente', "success")
                return redirect(url_for("admin_categorias"))
            except Exception as exc:
                db.session.rollback()
                flash(f"Error al crear categoría: {exc}", "danger")
                current_app.logger.error("Error al crear categoría: %s", exc)

        return render_template("admin/agregar_categoria.html")

    @flask_app.route(
        "/admin/categorias/editar/<int:categoria_id>", methods=["GET", "POST"]
    )
    @admin_required
    def admin_editar_categoria(categoria_id: int):
        categoria = db.get_or_404(Categoria, categoria_id)
        if request.method == "POST":
            try:
                nombre = request.form.get("nombre")
                if Categoria.query.filter(
                    Categoria.nombre == nombre, Categoria.ID_Categoria != categoria_id
                ).first():
                    flash(
                        f'Ya existe otra categoría con el nombre "{nombre}"', "warning"
                    )
                    return redirect(
                        url_for("admin_editar_categoria", categoria_id=categoria_id)
                    )

                categoria.nombre = nombre
                categoria.descripcion = request.form.get("descripcion")
                categoria.icono = request.form.get("icono", "fas fa-box")
                categoria.orden = int(request.form.get("orden", 0))
                categoria.activa = request.form.get("activa") == "on"
                db.session.commit()
                flash(f'✓ Categoría "{nombre}" actualizada exitosamente', "success")
                return redirect(url_for("admin_categorias"))
            except Exception as exc:
                db.session.rollback()
                flash(f"Error al actualizar categoría: {exc}", "danger")
                current_app.logger.error("Error al actualizar categoría: %s", exc)

        return render_template("admin/editar_categoria.html", categoria=categoria)

    @flask_app.route("/admin/categorias/eliminar/<int:categoria_id>")
    @admin_required
    def admin_eliminar_categoria(categoria_id: int):
        try:
            categoria = db.get_or_404(Categoria, categoria_id)
            productos_count = Producto.query.filter_by(ID_Categoria=categoria_id).count()
            if productos_count > 0:
                flash(
                    f"No se puede eliminar: la categoría tiene {productos_count} producto(s)",
                    "danger",
                )
                return redirect(url_for("admin_categorias"))

            nombre = categoria.nombre
            MetricaCategoria.query.filter_by(ID_Categoria=categoria_id).delete()
            db.session.delete(categoria)
            db.session.commit()
            flash(f'✓ Categoría "{nombre}" eliminada exitosamente', "success")
        except Exception as exc:
            db.session.rollback()
            flash(f"Error al eliminar categoría: {exc}", "danger")
            current_app.logger.error("Error al eliminar categoría: %s", exc)

        return redirect(url_for("admin_categorias"))

    @flask_app.route("/admin/subcategorias/agregar", methods=["GET", "POST"])
    @admin_required
    def admin_agregar_subcategoria():
        categorias = (
            Categoria.query.filter_by(activa=True).order_by(Categoria.nombre).all()
        )
        if request.method == "POST":
            try:
                id_categoria = int(request.form.get("ID_Categoria", 0))
                nombre = request.form.get("nombre")
                descripcion = request.form.get("descripcion")
                orden = int(request.form.get("orden", 0))
                activa = request.form.get("activa", "on") == "on"

                if not db.session.get(Categoria, id_categoria):
                    flash("La categoría seleccionada no existe", "danger")
                    return redirect(url_for("admin_agregar_subcategoria"))

                if Subcategoria.query.filter_by(
                    ID_Categoria=id_categoria, nombre=nombre
                ).first():
                    flash(
                        f'Ya existe una subcategoría "{nombre}" en esta categoría',
                        "warning",
                    )
                    return redirect(url_for("admin_agregar_subcategoria"))

                nueva_subcategoria = Subcategoria(
                    ID_Categoria=id_categoria,
                    nombre=nombre,
                    descripcion=descripcion,
                    orden=orden,
                    activa=activa,
                )
                db.session.add(nueva_subcategoria)
                db.session.commit()

                db.session.add(
                    MetricaSubcategoria(
                        ID_Subcategoria=nueva_subcategoria.ID_Subcategoria,
                        ID_Categoria=id_categoria,
                    )
                )
                db.session.commit()
                flash(f'✓ Subcategoría "{nombre}" creada exitosamente', "success")
                return redirect(url_for("admin_categorias"))
            except Exception as exc:
                db.session.rollback()
                flash(f"Error al crear subcategoría: {exc}", "danger")
                current_app.logger.error("Error al crear subcategoría: %s", exc)

        return render_template(
            "admin/agregar_subcategoria.html", categorias=categorias
        )

    @flask_app.route(
        "/admin/subcategorias/editar/<int:subcategoria_id>", methods=["GET", "POST"]
    )
    @admin_required
    def admin_editar_subcategoria(subcategoria_id: int):
        subcategoria = db.get_or_404(Subcategoria, subcategoria_id)
        categorias = (
            Categoria.query.filter_by(activa=True).order_by(Categoria.nombre).all()
        )

        if request.method == "POST":
            try:
                id_categoria = int(request.form.get("ID_Categoria", 0))
                nombre = request.form.get("nombre")

                if Subcategoria.query.filter(
                    Subcategoria.ID_Categoria == id_categoria,
                    Subcategoria.nombre == nombre,
                    Subcategoria.ID_Subcategoria != subcategoria_id,
                ).first():
                    flash(
                        f'Ya existe otra subcategoría con el nombre "{nombre}"',
                        "warning",
                    )
                    return redirect(
                        url_for(
                            "admin_editar_subcategoria",
                            subcategoria_id=subcategoria_id,
                        )
                    )

                subcategoria.ID_Categoria = id_categoria
                subcategoria.nombre = nombre
                subcategoria.descripcion = request.form.get("descripcion")
                subcategoria.orden = int(request.form.get("orden", 0))
                subcategoria.activa = request.form.get("activa") == "on"

                metricas = MetricaSubcategoria.query.filter_by(
                    ID_Subcategoria=subcategoria_id
                ).first()
                if metricas:
                    metricas.ID_Categoria = id_categoria

                db.session.commit()
                flash(f'✓ Subcategoría "{nombre}" actualizada exitosamente', "success")
                return redirect(url_for("admin_categorias"))
            except Exception as exc:
                db.session.rollback()
                flash(f"Error al actualizar subcategoría: {exc}", "danger")
                current_app.logger.error("Error al actualizar subcategoría: %s", exc)

        return render_template(
            "admin/editar_subcategoria.html",
            subcategoria=subcategoria,
            categorias=categorias,
        )

    @flask_app.route("/admin/subcategorias/eliminar/<int:subcategoria_id>")
    @admin_required
    def admin_eliminar_subcategoria(subcategoria_id: int):
        try:
            subcategoria = db.get_or_404(Subcategoria, subcategoria_id)
            productos_count = Producto.query.filter_by(
                ID_Subcategoria=subcategoria_id
            ).count()
            if productos_count > 0:
                flash(
                    f"No se puede eliminar: tiene {productos_count} producto(s)",
                    "danger",
                )
                return redirect(url_for("admin_categorias"))

            nombre = subcategoria.nombre
            MetricaSubcategoria.query.filter_by(ID_Subcategoria=subcategoria_id).delete()
            db.session.delete(subcategoria)
            db.session.commit()
            flash(f'✓ Subcategoría "{nombre}" eliminada exitosamente', "success")
        except Exception as exc:
            db.session.rollback()
            flash(f"Error al eliminar subcategoría: {exc}", "danger")
            current_app.logger.error("Error al eliminar subcategoría: %s", exc)

        return redirect(url_for("admin_categorias"))

    # ==================== PRODUCT MANAGEMENT ====================

    @flask_app.route("/admin/productos/agregar", methods=["GET", "POST"])
    @admin_required
    def admin_agregar_producto():
        categorias = (
            Categoria.query.filter_by(activa=True)
            .order_by(Categoria.orden, Categoria.nombre)
            .all()
        )
        if request.method == "POST":
            try:
                nombre = request.form.get("nombre")
                precio = float(request.form.get("precio", 0))
                stock = int(request.form.get("stock", 0))
                disponible = request.form.get("disponible") == "on"

                raw_cat = request.form.get("ID_Categoria")
                raw_sub = request.form.get("ID_Subcategoria")
                id_categoria = int(raw_cat) if raw_cat and raw_cat.strip() else None
                id_subcategoria = int(raw_sub) if raw_sub and raw_sub.strip() else None

                if id_subcategoria and not id_categoria:
                    subcategoria = db.session.get(Subcategoria, id_subcategoria)
                    if subcategoria:
                        id_categoria = subcategoria.ID_Categoria

                imagen_file = request.files.get("imagen_file")
                imagen_path = None
                if imagen_file and imagen_file.filename:
                    if allowed_file(imagen_file.filename):
                        filename = f"{int(time.time())}_{secure_filename(imagen_file.filename)}"
                        save_path = os.path.join(
                            current_app.config["UPLOAD_FOLDER"], filename
                        )
                        imagen_file.save(save_path)
                        imagen_path = f"img/{filename}"
                    else:
                        flash("Tipo de archivo no permitido", "warning")
                        return redirect(url_for("admin_agregar_producto"))
                else:
                    imagen_path = request.form.get("imagen") or None

                db.session.add(
                    Producto(
                        nombre=nombre,
                        precio=precio,
                        stock=stock,
                        imagen=imagen_path,
                        disponible=disponible,
                        ID_Categoria=id_categoria,
                        ID_Subcategoria=id_subcategoria,
                    )
                )
                db.session.commit()
                flash(f'✓ Producto "{nombre}" agregado exitosamente', "success")
                return redirect(url_for("admin_productos"))
            except Exception as exc:
                db.session.rollback()
                flash(f"Error al agregar producto: {exc}", "danger")
                current_app.logger.error("Error al agregar producto: %s", exc)

        return render_template("admin/agregar_producto.html", categorias=categorias)

    @flask_app.route(
        "/admin/productos/editar/<int:producto_id>", methods=["GET", "POST"]
    )
    @admin_required
    def admin_editar_producto(producto_id: int):
        producto = db.get_or_404(Producto, producto_id)
        categorias = (
            Categoria.query.filter_by(activa=True)
            .order_by(Categoria.orden, Categoria.nombre)
            .all()
        )
        if request.method == "POST":
            try:
                producto.nombre = request.form.get("nombre")
                producto.precio = float(request.form.get("precio", producto.precio))
                producto.stock = int(request.form.get("stock", producto.stock))
                producto.disponible = request.form.get("disponible") == "on"

                raw_cat = request.form.get("ID_Categoria")
                raw_sub = request.form.get("ID_Subcategoria")
                producto.ID_Categoria = (
                    int(raw_cat) if raw_cat and raw_cat.strip() else None
                )
                producto.ID_Subcategoria = (
                    int(raw_sub) if raw_sub and raw_sub.strip() else None
                )

                if producto.ID_Subcategoria and not producto.ID_Categoria:
                    subcategoria = db.session.get(Subcategoria, producto.ID_Subcategoria)
                    if subcategoria:
                        producto.ID_Categoria = subcategoria.ID_Categoria

                imagen_file = request.files.get("imagen_file")
                if imagen_file and imagen_file.filename:
                    if allowed_file(imagen_file.filename):
                        filename = f"{int(time.time())}_{secure_filename(imagen_file.filename)}"
                        save_path = os.path.join(
                            current_app.config["UPLOAD_FOLDER"], filename
                        )
                        imagen_file.save(save_path)
                        producto.imagen = f"img/{filename}"
                    else:
                        flash("Tipo de archivo no permitido", "warning")
                        return redirect(
                            url_for("admin_editar_producto", producto_id=producto_id)
                        )
                else:
                    nueva_url = request.form.get("imagen")
                    if nueva_url:
                        producto.imagen = nueva_url

                db.session.commit()
                flash(f'✓ Producto "{producto.nombre}" actualizado', "success")
                return redirect(url_for("admin_productos"))
            except Exception as exc:
                db.session.rollback()
                flash(f"Error al actualizar producto: {exc}", "danger")
                current_app.logger.error("Error al actualizar producto: %s", exc)

        return render_template(
            "admin/editar_producto.html", producto=producto, categorias=categorias
        )

    @flask_app.route("/admin/producto/editar/<int:producto_id>", methods=["GET", "POST"])
    @admin_required
    def editar_producto(producto_id: int):
        return admin_editar_producto(producto_id)

    # ==================== ADMIN ANALYTICS ====================

    @flask_app.route("/admin/analytics")
    @admin_required
    def admin_analytics():
        try:
            total_usuarios = Usuario.query.count()
            total_productos = Producto.query.count()
            total_pedidos = Pedido.query.count()
            total_ventas = float(
                db.session.query(db.func.sum(Pedido.total)).scalar() or 0
            )
            ticket_promedio_global = (
                total_ventas / total_pedidos if total_pedidos > 0 else 0.0
            )

            usuarios_por_segmento = (
                db.session.query(
                    Usuario.segmento_cliente,
                    db.func.count(Usuario.ID_Users).label("cantidad"),
                )
                .group_by(Usuario.segmento_cliente)
                .all()
            )
            segmentacion = {seg: cant for seg, cant in usuarios_por_segmento}

            top_clientes = (
                Usuario.query.filter(Usuario.total_compras > 0)
                .order_by(Usuario.total_gastado.desc())
                .limit(10)
                .all()
            )

            sold_expr = db.func.sum(DetallePedido.cantidad).label("total_vendido")
            rev_expr = db.func.sum(
                DetallePedido.cantidad * DetallePedido.precio_unitario
            ).label("ingresos")
            productos_mas_vendidos = (
                db.session.query(
                    Producto.nombre,
                    Producto.imagen,
                    Producto.precio,
                    sold_expr,
                    rev_expr,
                )
                .join(DetallePedido, DetallePedido.ID_Producto == Producto.ID_Producto)
                .group_by(
                    Producto.ID_Producto,
                    Producto.nombre,
                    Producto.imagen,
                    Producto.precio,
                )
                .order_by(db.desc(sold_expr))
                .limit(10)
                .all()
            )

            productos_bajo_stock = (
                Producto.query.filter(
                    Producto.stock > 0,
                    Producto.stock <= 10,
                    Producto.disponible.is_(True),
                )
                .order_by(Producto.stock.asc())
                .limit(10)
                .all()
            )

            lost_expr = db.func.sum(HistorialCarrito.valor_total).label("valor_perdido")
            productos_abandonados = (
                db.session.query(
                    Producto.nombre,
                    Producto.imagen,
                    Producto.precio,
                    db.func.count(HistorialCarrito.ID_Historial).label("veces_agregado"),
                    lost_expr,
                )
                .join(
                    HistorialCarrito, HistorialCarrito.ID_Producto == Producto.ID_Producto
                )
                .filter(HistorialCarrito.accion == "abandonar")
                .group_by(
                    Producto.ID_Producto,
                    Producto.nombre,
                    Producto.imagen,
                    Producto.precio,
                )
                .order_by(db.desc(lost_expr))
                .limit(10)
                .all()
            )

            total_recargado = float(
                db.session.query(db.func.sum(TransaccionWallet.monto))
                .filter(TransaccionWallet.tipo == "recarga")
                .scalar()
                or 0
            )
            total_recargas = int(
                db.session.query(db.func.count(TransaccionWallet.ID_Transaccion))
                .filter(TransaccionWallet.tipo == "recarga")
                .scalar()
                or 0
            )
            recarga_promedio_global = (
                total_recargado / total_recargas if total_recargas > 0 else 0.0
            )
            saldo_total_usuarios = float(
                db.session.query(db.func.sum(Wallet.saldo)).scalar() or 0
            )

            total_productos_agregados = int(
                db.session.query(db.func.sum(HistorialCarrito.cantidad))
                .filter(HistorialCarrito.accion == "agregar")
                .scalar()
                or 0
            )
            total_productos_comprados = int(
                db.session.query(db.func.sum(DetallePedido.cantidad)).scalar() or 0
            )
            tasa_conversion_global = (
                (total_productos_comprados / total_productos_agregados * 100)
                if total_productos_agregados > 0
                else 0.0
            )

            total_abandonos = int(
                db.session.query(db.func.count(db.distinct(HistorialCarrito.ID_Users)))
                .filter(HistorialCarrito.accion == "abandonar")
                .scalar()
                or 0
            )
            valor_abandonos = float(
                db.session.query(db.func.sum(HistorialCarrito.valor_total))
                .filter(HistorialCarrito.accion == "abandonar")
                .scalar()
                or 0
            )

            hace_30_dias = utc_now() - timedelta(days=30)
            pedido_fecha_col = db.func.date(Pedido.fecha).label("fecha")
            ventas_diarias = (
                db.session.query(
                    pedido_fecha_col,
                    db.func.sum(Pedido.total).label("total_dia"),
                    db.func.count(Pedido.ID_Pedido).label("pedidos_dia"),
                )
                .filter(Pedido.fecha >= hace_30_dias)
                .group_by(pedido_fecha_col)
                .order_by(pedido_fecha_col)
                .all()
            )

            reg_fecha_col = db.func.date(Usuario.fecha_registro).label("fecha")
            usuarios_nuevos_diarios = (
                db.session.query(
                    reg_fecha_col, db.func.count(Usuario.ID_Users).label("nuevos")
                )
                .filter(Usuario.fecha_registro >= hace_30_dias)
                .group_by(reg_fecha_col)
                .order_by(reg_fecha_col)
                .all()
            )

            pedidos_recientes = (
                Pedido.query.order_by(Pedido.fecha.desc()).limit(10).all()
            )
            usuarios_activos_hoy = Usuario.query.filter(
                Usuario.ultima_actividad >= utc_now() - timedelta(days=1)
            ).count()

            categorias_por_ingresos = (
                db.session.query(
                    Categoria.ID_Categoria,
                    Categoria.nombre,
                    Categoria.icono,
                    MetricaCategoria.ingresos_totales,
                    MetricaCategoria.total_productos_vendidos,
                    MetricaCategoria.total_pedidos,
                    MetricaCategoria.tasa_conversion,
                    MetricaCategoria.total_agregados_carrito,
                    MetricaCategoria.valor_abandonos,
                )
                .join(
                    MetricaCategoria,
                    MetricaCategoria.ID_Categoria == Categoria.ID_Categoria,
                )
                .filter(Categoria.activa.is_(True))
                .order_by(MetricaCategoria.ingresos_totales.desc())
                .all()
            )

            mejor_conversion = (
                db.session.query(
                    Categoria.nombre,
                    Categoria.icono,
                    MetricaCategoria.tasa_conversion,
                    MetricaCategoria.total_agregados_carrito,
                    MetricaCategoria.total_productos_vendidos,
                )
                .join(
                    MetricaCategoria,
                    MetricaCategoria.ID_Categoria == Categoria.ID_Categoria,
                )
                .filter(
                    Categoria.activa.is_(True),
                    MetricaCategoria.total_agregados_carrito > 0,
                )
                .order_by(MetricaCategoria.tasa_conversion.desc())
                .first()
            )

            mas_abandonos = (
                db.session.query(
                    Categoria.nombre,
                    Categoria.icono,
                    MetricaCategoria.valor_abandonos,
                    MetricaCategoria.total_abandonos,
                )
                .join(
                    MetricaCategoria,
                    MetricaCategoria.ID_Categoria == Categoria.ID_Categoria,
                )
                .filter(Categoria.activa.is_(True))
                .order_by(MetricaCategoria.valor_abandonos.desc())
                .limit(5)
                .all()
            )

            productos_top_por_categoria = {}
            categorias = Categoria.query.filter_by(activa=True).all()
            for cat in categorias:
                cat_sold_expr = db.func.coalesce(
                    db.func.sum(DetallePedido.cantidad), 0
                ).label("total_vendido")
                cat_rev_expr = db.func.coalesce(
                    db.func.sum(DetallePedido.cantidad * DetallePedido.precio_unitario),
                    0,
                ).label("ingresos")
                prods = (
                    db.session.query(
                        Producto.nombre,
                        Producto.imagen,
                        Producto.precio,
                        cat_sold_expr,
                        cat_rev_expr,
                    )
                    .outerjoin(
                        DetallePedido, DetallePedido.ID_Producto == Producto.ID_Producto
                    )
                    .filter(Producto.ID_Categoria == cat.ID_Categoria)
                    .group_by(
                        Producto.ID_Producto,
                        Producto.nombre,
                        Producto.imagen,
                        Producto.precio,
                    )
                    .order_by(db.desc(cat_sold_expr))
                    .limit(10)
                    .all()
                )
                sold_prods = [p for p in prods if p.total_vendido > 0]
                if sold_prods:
                    productos_top_por_categoria[cat.nombre] = sold_prods

            distribucion_ventas = []
            total_ventas_global = float(
                db.session.query(db.func.sum(MetricaCategoria.ingresos_totales)).scalar()
                or 1
            )
            for cat in categorias:
                metricas = MetricaCategoria.query.filter_by(
                    ID_Categoria=cat.ID_Categoria
                ).first()
                if metricas and metricas.ingresos_totales > 0:
                    distribucion_ventas.append(
                        {
                            "nombre": cat.nombre,
                            "ingresos": metricas.ingresos_totales,
                            "porcentaje": (
                                metricas.ingresos_totales / total_ventas_global
                            )
                            * 100,
                            "icono": cat.icono,
                        }
                    )

            return render_template(
                "admin/analytics.html",
                total_usuarios=total_usuarios,
                total_productos=total_productos,
                total_pedidos=total_pedidos,
                total_ventas=total_ventas,
                ticket_promedio_global=ticket_promedio_global,
                segmentacion=segmentacion,
                top_clientes=top_clientes,
                productos_mas_vendidos=productos_mas_vendidos,
                productos_bajo_stock=productos_bajo_stock,
                productos_abandonados=productos_abandonados,
                total_recargado=total_recargado,
                total_recargas=total_recargas,
                recarga_promedio_global=recarga_promedio_global,
                saldo_total_usuarios=saldo_total_usuarios,
                tasa_conversion_global=tasa_conversion_global,
                total_abandonos=total_abandonos,
                valor_abandonos=valor_abandonos,
                ventas_diarias=ventas_diarias,
                usuarios_nuevos_diarios=usuarios_nuevos_diarios,
                pedidos_recientes=pedidos_recientes,
                usuarios_activos_hoy=usuarios_activos_hoy,
                categorias_por_ingresos=categorias_por_ingresos,
                mejor_conversion=mejor_conversion,
                mas_abandonos=mas_abandonos,
                productos_top_por_categoria=productos_top_por_categoria,
                distribucion_ventas=distribucion_ventas,
            )
        except Exception as exc:
            flash(f"Error al cargar analytics: {exc}", "danger")
            current_app.logger.error("Error en analytics: %s", exc)
            return redirect(url_for("admin_dashboard"))

    @flask_app.route("/admin/analytics/categoria/<int:categoria_id>")
    @admin_required
    def admin_analytics_categoria_detalle(categoria_id: int):
        try:
            categoria = db.get_or_404(Categoria, categoria_id)
            metricas = MetricaCategoria.query.filter_by(
                ID_Categoria=categoria_id
            ).first()
            if not metricas:
                actualizar_metricas_categoria(categoria_id)
                metricas = MetricaCategoria.query.filter_by(
                    ID_Categoria=categoria_id
                ).first()

            sold_expr = db.func.coalesce(db.func.sum(DetallePedido.cantidad), 0).label(
                "total_vendido"
            )
            rev_expr = db.func.coalesce(
                db.func.sum(DetallePedido.cantidad * DetallePedido.precio_unitario), 0
            ).label("ingresos")
            productos = (
                db.session.query(
                    Producto.ID_Producto,
                    Producto.nombre,
                    Producto.imagen,
                    Producto.precio,
                    Producto.stock,
                    Producto.disponible,
                    sold_expr,
                    rev_expr,
                )
                .outerjoin(
                    DetallePedido, DetallePedido.ID_Producto == Producto.ID_Producto
                )
                .filter(Producto.ID_Categoria == categoria_id)
                .group_by(
                    Producto.ID_Producto,
                    Producto.nombre,
                    Producto.imagen,
                    Producto.precio,
                    Producto.stock,
                    Producto.disponible,
                )
                .order_by(db.desc(sold_expr))
                .all()
            )

            subcategorias = [
                {
                    "subcategoria": sub,
                    "metricas": MetricaSubcategoria.query.filter_by(
                        ID_Subcategoria=sub.ID_Subcategoria
                    ).first(),
                }
                for sub in categoria.subcategorias
            ]

            hace_30_dias = utc_now() - timedelta(days=30)
            fecha_col = db.func.date(Pedido.fecha).label("fecha")
            ventas_diarias = (
                db.session.query(
                    fecha_col,
                    db.func.coalesce(
                        db.func.sum(
                            DetallePedido.cantidad * DetallePedido.precio_unitario
                        ),
                        0,
                    ).label("ingresos"),
                    db.func.coalesce(db.func.sum(DetallePedido.cantidad), 0).label(
                        "unidades"
                    ),
                )
                .join(DetallePedido, DetallePedido.ID_Pedido == Pedido.ID_Pedido)
                .join(Producto, Producto.ID_Producto == DetallePedido.ID_Producto)
                .filter(
                    Producto.ID_Categoria == categoria_id,
                    Pedido.fecha >= hace_30_dias,
                )
                .group_by(fecha_col)
                .order_by(fecha_col)
                .all()
            )

            spend_expr = db.func.coalesce(
                db.func.sum(DetallePedido.cantidad * DetallePedido.precio_unitario), 0
            ).label("total_gastado")
            top_clientes = (
                db.session.query(
                    Usuario.ID_Users,
                    Usuario.nombre,
                    Usuario.email,
                    db.func.coalesce(db.func.sum(DetallePedido.cantidad), 0).label(
                        "productos_comprados"
                    ),
                    spend_expr,
                )
                .join(Pedido, Pedido.ID_Users == Usuario.ID_Users)
                .join(DetallePedido, DetallePedido.ID_Pedido == Pedido.ID_Pedido)
                .join(Producto, Producto.ID_Producto == DetallePedido.ID_Producto)
                .filter(Producto.ID_Categoria == categoria_id)
                .group_by(Usuario.ID_Users, Usuario.nombre, Usuario.email)
                .order_by(db.desc(spend_expr))
                .limit(10)
                .all()
            )

            return render_template(
                "admin/analytics_categoria_detalle.html",
                categoria=categoria,
                metricas=metricas,
                productos=productos,
                subcategorias=subcategorias,
                ventas_diarias=ventas_diarias,
                top_clientes=top_clientes,
            )
        except Exception as exc:
            flash(f"Error: {exc}", "danger")
            current_app.logger.error("Error en detalle categoría: %s", exc)
            return redirect(url_for("admin_analytics"))

    @flask_app.route("/admin/actualizar_metricas_categorias")
    @admin_required
    def admin_actualizar_metricas_categorias():
        try:
            actualizar_todas_metricas_categorias()
            flash("✓ Métricas actualizadas exitosamente", "success")
        except Exception as exc:
            flash(f"Error al actualizar métricas: {exc}", "danger")
            current_app.logger.error("Error actualizando métricas: %s", exc)
        return redirect(url_for("admin_dashboard"))

    @flask_app.route("/admin/usuario/<int:usuario_id>/metricas")
    @admin_required
    def admin_usuario_metricas(usuario_id: int):
        try:
            usuario = db.get_or_404(Usuario, usuario_id)
            transacciones = (
                TransaccionWallet.query.filter_by(ID_Users=usuario_id)
                .order_by(TransaccionWallet.fecha.desc())
                .limit(50)
                .all()
            )
            recargas = [t for t in transacciones if t.tipo == "recarga"]
            compras = [t for t in transacciones if t.tipo == "compra"]
            admin_recargas = [t for t in transacciones if t.tipo == "admin"]

            historial_carrito = (
                db.session.query(
                    HistorialCarrito, Producto.nombre.label("producto_nombre")
                )
                .join(Producto)
                .filter(HistorialCarrito.ID_Users == usuario_id)
                .order_by(HistorialCarrito.fecha.desc())
                .limit(100)
                .all()
            )
            agregados = [(h[0], h[1]) for h in historial_carrito if h[0].accion == "agregar"]
            quitados = [(h[0], h[1]) for h in historial_carrito if h[0].accion == "quitar"]
            comprados = [(h[0], h[1]) for h in historial_carrito if h[0].accion == "comprar"]
            abandonados = [
                (h[0], h[1]) for h in historial_carrito if h[0].accion == "abandonar"
            ]

            bought_expr = db.func.sum(DetallePedido.cantidad).label("total_comprado")
            productos_favoritos = (
                db.session.query(
                    Producto.nombre,
                    Producto.imagen,
                    bought_expr,
                    db.func.sum(
                        DetallePedido.cantidad * DetallePedido.precio_unitario
                    ).label("gasto_total"),
                )
                .join(DetallePedido)
                .join(Pedido)
                .filter(Pedido.ID_Users == usuario_id)
                .group_by(Producto.ID_Producto, Producto.nombre, Producto.imagen)
                .order_by(db.desc(bought_expr))
                .limit(10)
                .all()
            )

            abandoned_expr = db.func.sum(HistorialCarrito.cantidad).label("veces_agregado")
            productos_no_comprados = (
                db.session.query(
                    Producto.nombre,
                    Producto.imagen,
                    Producto.precio,
                    abandoned_expr,
                    db.func.sum(HistorialCarrito.valor_total).label("valor_total"),
                )
                .join(HistorialCarrito)
                .filter(
                    HistorialCarrito.ID_Users == usuario_id,
                    HistorialCarrito.accion == "abandonar",
                )
                .group_by(
                    Producto.ID_Producto,
                    Producto.nombre,
                    Producto.imagen,
                    Producto.precio,
                )
                .order_by(db.desc(abandoned_expr))
                .limit(10)
                .all()
            )

            promedio_dias_entre_compras = 0.0
            if usuario.total_compras > 1:
                pedidos_fechas = sorted(p.fecha for p in usuario.pedidos if p.fecha)
                diferencias = [
                    (pedidos_fechas[i + 1] - pedidos_fechas[i]).days
                    for i in range(len(pedidos_fechas) - 1)
                ]
                promedio_dias_entre_compras = (
                    sum(diferencias) / len(diferencias) if diferencias else 0.0
                )

            return render_template(
                "admin/usuario_metricas.html",
                usuario=usuario,
                transacciones=transacciones,
                recargas=recargas,
                compras=compras,
                admin_recargas=admin_recargas,
                historial_carrito=historial_carrito,
                agregados=agregados,
                quitados=quitados,
                comprados=comprados,
                abandonados=abandonados,
                productos_favoritos=productos_favoritos,
                productos_no_comprados=productos_no_comprados,
                promedio_dias_entre_compras=promedio_dias_entre_compras,
            )
        except Exception as exc:
            flash(f"Error al cargar métricas del usuario: {exc}", "danger")
            current_app.logger.error("Error en métricas de usuario: %s", exc)
            return redirect(url_for("admin_usuarios"))

    # ==================== ADMIN CSV EXPORTS ====================

    @flask_app.route("/admin/exportar/usuarios_csv")
    @admin_required
    def exportar_usuarios_csv():
        try:
            si = StringIO()
            writer = csv.writer(si)
            writer.writerow(
                [
                    "ID",
                    "Nombre",
                    "Email",
                    "Fecha_Registro",
                    "Segmento",
                    "Total_Compras",
                    "Total_Gastado",
                    "Ticket_Promedio",
                    "Total_Recargas",
                    "Dinero_Recargado",
                    "Tasa_Conversion",
                    "Saldo_Actual",
                ]
            )
            for u in Usuario.query.all():
                writer.writerow(
                    [
                        u.ID_Users,
                        u.nombre,
                        u.email,
                        u.fecha_registro.strftime("%Y-%m-%d")
                        if u.fecha_registro
                        else "",
                        u.segmento_cliente,
                        u.total_compras,
                        f"{u.total_gastado:.2f}",
                        f"{u.ticket_promedio:.2f}",
                        u.total_recargas,
                        f"{u.dinero_recargado_total:.2f}",
                        f"{u.tasa_conversion:.2f}",
                        f"{u.wallet.saldo:.2f}" if u.wallet else "0.00",
                    ]
                )
            output = make_response(si.getvalue())
            output.headers["Content-Disposition"] = "attachment; filename=usuarios.csv"
            output.headers["Content-type"] = "text/csv; charset=utf-8"
            return output
        except Exception as exc:
            flash(f"Error al exportar: {exc}", "danger")
            return redirect(url_for("admin_dashboard"))

    @flask_app.route("/admin/exportar/productos_csv")
    @admin_required
    def exportar_productos_csv():
        try:
            si = StringIO()
            writer = csv.writer(si)
            writer.writerow(
                [
                    "ID",
                    "Nombre",
                    "Precio",
                    "Stock",
                    "Disponible",
                    "Categoria",
                    "Subcategoria",
                    "Total_Vendido",
                    "Ingresos",
                ]
            )
            for p in Producto.query.all():
                total_vendido = int(
                    db.session.query(db.func.sum(DetallePedido.cantidad))
                    .filter(DetallePedido.ID_Producto == p.ID_Producto)
                    .scalar()
                    or 0
                )
                ingresos = float(
                    db.session.query(
                        db.func.sum(
                            DetallePedido.cantidad * DetallePedido.precio_unitario
                        )
                    )
                    .filter(DetallePedido.ID_Producto == p.ID_Producto)
                    .scalar()
                    or 0
                )
                writer.writerow(
                    [
                        p.ID_Producto,
                        p.nombre,
                        f"{p.precio:.2f}",
                        p.stock,
                        "Sí" if p.disponible else "No",
                        p.categoria.nombre if p.categoria else "Sin categoría",
                        p.subcategoria.nombre if p.subcategoria else "Sin subcategoría",
                        total_vendido,
                        f"{ingresos:.2f}",
                    ]
                )
            output = make_response(si.getvalue())
            output.headers["Content-Disposition"] = "attachment; filename=productos.csv"
            output.headers["Content-type"] = "text/csv; charset=utf-8"
            return output
        except Exception as exc:
            flash(f"Error al exportar: {exc}", "danger")
            return redirect(url_for("admin_dashboard"))

    @flask_app.route("/admin/exportar/ventas_csv")
    @admin_required
    def exportar_ventas_csv():
        try:
            desde = request.args.get("desde")
            hasta = request.args.get("hasta")
            formato = request.args.get("formato", "detallado")
            fmt = "%Y-%m-%d"

            q = Pedido.query
            if desde:
                try:
                    q = q.filter(Pedido.fecha >= datetime.strptime(desde, fmt))
                except ValueError:
                    pass
            if hasta:
                try:
                    d_to = datetime.strptime(hasta, fmt).replace(
                        hour=23, minute=59, second=59
                    )
                    q = q.filter(Pedido.fecha <= d_to)
                except ValueError:
                    pass

            pedidos = q.order_by(Pedido.fecha.desc()).all()
            si = StringIO()
            writer = csv.writer(si)

            if formato == "simple":
                writer.writerow(
                    ["ID_Pedido", "Fecha", "Usuario", "Email", "Total", "Num_Productos"]
                )
                for pedido in pedidos:
                    usuario = db.session.get(Usuario, pedido.ID_Users)
                    num_productos = int(
                        db.session.query(db.func.sum(DetallePedido.cantidad))
                        .filter(DetallePedido.ID_Pedido == pedido.ID_Pedido)
                        .scalar()
                        or 0
                    )
                    writer.writerow(
                        [
                            pedido.ID_Pedido,
                            pedido.fecha.strftime("%Y-%m-%d %H:%M"),
                            usuario.nombre if usuario else "",
                            usuario.email if usuario else "",
                            f"{pedido.total:.2f}",
                            num_productos,
                        ]
                    )
            else:
                writer.writerow(
                    [
                        "ID_Pedido",
                        "Fecha",
                        "Usuario",
                        "Email",
                        "Producto",
                        "Cantidad",
                        "Precio_Unit",
                        "Subtotal",
                        "Total_Pedido",
                    ]
                )
                for pedido in pedidos:
                    usuario = db.session.get(Usuario, pedido.ID_Users)
                    detalles = DetallePedido.query.filter_by(
                        ID_Pedido=pedido.ID_Pedido
                    ).all()
                    for detalle in detalles:
                        producto = db.session.get(Producto, detalle.ID_Producto)
                        subtotal = (detalle.cantidad or 0) * (
                            detalle.precio_unitario or 0
                        )
                        writer.writerow(
                            [
                                pedido.ID_Pedido,
                                pedido.fecha.strftime("%Y-%m-%d %H:%M"),
                                usuario.nombre if usuario else "",
                                usuario.email if usuario else "",
                                producto.nombre
                                if producto
                                else f"ID_{detalle.ID_Producto}",
                                detalle.cantidad,
                                f"{detalle.precio_unitario:.2f}",
                                f"{subtotal:.2f}",
                                f"{pedido.total:.2f}",
                            ]
                        )

            filename = f'ventas_{formato}_{desde or "all"}_{hasta or "all"}.csv'
            output = make_response(si.getvalue())
            output.headers["Content-Disposition"] = f"attachment; filename={filename}"
            output.headers["Content-type"] = "text/csv; charset=utf-8"
            return output
        except Exception as exc:
            flash(f"Error al exportar: {exc}", "danger")
            return redirect(url_for("admin_dashboard"))


# Default WSGI application instance for `gunicorn app:app` and `python app.py`
app = create_app()


def inicializar_aplicacion(flask_app: Flask | None = None) -> bool:
    """Create tables and ensure a demo admin account exists for local execution."""
    target_app = flask_app or app
    with target_app.app_context():
        try:
            db.create_all()
            admin_email = target_app.config["DEMO_ADMIN_EMAIL"]
            admin_password = target_app.config["DEMO_ADMIN_PASSWORD"]
            if not Usuario.query.filter_by(email=admin_email).first():
                admin = Usuario(
                    nombre="Demo Administrator",
                    email=admin_email,
                    password=generate_password_hash(
                        admin_password, method="pbkdf2:sha256"
                    ),
                    es_admin=True,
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
                db.session.commit()
            return True
        except Exception as exc:
            db.session.rollback()
            target_app.logger.error("Error inicializando aplicación: %s", exc)
            return False


if __name__ == "__main__":
    if inicializar_aplicacion(app):
        debug = os.getenv("FLASK_DEBUG", "0").lower() in {"1", "true", "yes"}
        port = int(os.getenv("PORT", "5000"))
        app.run(debug=debug, host="0.0.0.0", port=port)
