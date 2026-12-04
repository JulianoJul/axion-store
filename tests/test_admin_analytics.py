"""Tests for authenticated admin dashboard, analytics views, and CSV exports."""

from __future__ import annotations

from app import Categoria


def test_admin_routes_require_authentication(client):
    resp = client.get("/admin", follow_redirects=False)
    assert resp.status_code == 302
    assert "/login" in resp.headers["Location"]

    analytics_resp = client.get("/admin/analytics", follow_redirects=False)
    assert analytics_resp.status_code == 302


def test_non_admin_cannot_access_admin_panel(client):
    client.post(
        "/login",
        data={"email": "camila.vega@example.test", "password": "SyntheticDemo2026!"},
        follow_redirects=True,
    )
    resp = client.get("/admin/analytics", follow_redirects=False)
    assert resp.status_code == 302
    assert "/home" in resp.headers["Location"]


def test_admin_dashboard_and_analytics_render(seeded_app, admin_client):
    dash = admin_client.get("/admin")
    assert dash.status_code == 200
    assert b"Dashboard" in dash.data

    analytics = admin_client.get("/admin/analytics")
    assert analytics.status_code == 200
    assert b"Panel de Analytics" in analytics.data

    with seeded_app.app_context():
        category = Categoria.query.first()
        cat_id = category.ID_Categoria

    cat_detail = admin_client.get(f"/admin/analytics/categoria/{cat_id}")
    assert cat_detail.status_code == 200
    assert category.nombre.encode("utf-8") in cat_detail.data


def test_admin_csv_export_endpoints(admin_client):
    for endpoint, expected_header in [
        ("/admin/exportar/usuarios_csv", b"ID,Nombre,Email"),
        ("/admin/exportar/productos_csv", b"ID,Nombre,Precio"),
        ("/admin/exportar/ventas_csv?formato=simple", b"ID_Pedido,Fecha,Usuario"),
    ]:
        resp = admin_client.get(endpoint)
        assert resp.status_code == 200
        assert "text/csv" in resp.content_type
        assert expected_header in resp.data
