"""Tests for storefront routes, product view tracking, search, and shopper flows."""

from __future__ import annotations

from app import Producto, VistaProducto


def test_landing_and_home_storefront_routes(client):
    landing = client.get("/")
    assert landing.status_code == 200
    assert b"Axion Store" in landing.data

    home = client.get("/home")
    assert home.status_code == 200
    assert b"RTX 4090" in home.data or b"Axion" in home.data


def test_product_detail_renders_and_records_view(seeded_app, client):
    with seeded_app.app_context():
        product = Producto.query.first()
        assert product is not None
        product_id = product.ID_Producto
        views_before = VistaProducto.query.filter_by(ID_Producto=product_id).count()

    resp = client.get(f"/product/{product_id}")
    assert resp.status_code == 200
    assert product.nombre.encode("utf-8") in resp.data

    with seeded_app.app_context():
        views_after = VistaProducto.query.filter_by(ID_Producto=product_id).count()
        assert views_after == views_before + 1


def test_search_and_autocomplete_routes(client):
    # Short query (< 2 chars) must use portable db.false() without SQLAlchemy error
    short_resp = client.get("/search?q=a")
    assert short_resp.status_code == 200

    valid_resp = client.get("/search?q=RTX")
    assert valid_resp.status_code == 200
    assert b"RTX" in valid_resp.data

    auto_resp = client.get("/api/search_autocomplete?q=Samsung")
    assert auto_resp.status_code == 200
    items = auto_resp.get_json()
    assert len(items) >= 1
    assert any("Samsung" in item["nombre"] for item in items)


def test_shopper_cart_and_wishlist_flow(seeded_app, client):
    login_resp = client.post(
        "/login",
        data={"email": "camila.vega@example.test", "password": "SyntheticDemo2026!"},
        follow_redirects=True,
    )
    assert login_resp.status_code == 200

    with seeded_app.app_context():
        product = Producto.query.filter(Producto.stock >= 5).first()
        product_id = product.ID_Producto

    wl_resp = client.get(
        f"/add_to_wishlist/{product_id}",
        headers={"X-Requested-With": "XMLHttpRequest"},
    )
    assert wl_resp.status_code == 200
    assert wl_resp.get_json()["status"] in {"added", "exists"}

    cart_resp = client.get(
        f"/add_to_cart/{product_id}",
        headers={"X-Requested-With": "XMLHttpRequest"},
    )
    assert cart_resp.status_code == 200
    assert cart_resp.get_json()["status"] == "ok"

    preview_resp = client.get("/api/cart_preview")
    assert preview_resp.status_code == 200
    assert preview_resp.get_json()["total_items"] >= 1
