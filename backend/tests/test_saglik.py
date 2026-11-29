"""Sağlık kontrolü: /api/db-test"""
import os

from app import create_app


def test_veritabani_baglantisi_basarili(client):
    r = client.get("/api/db-test")
    assert r.status_code == 200
    govde = r.get_json()
    assert govde["status"] == "success"
    assert govde["version"].startswith("PostgreSQL")


def test_veritabani_erisilemezse_503(monkeypatch):
    # Ayrı bir uygulama: yanlış porta bağlanmaya çalışır (test bağlantısı kullanılmaz)
    monkeypatch.setitem(os.environ, "DB_NAME", "otel_db_test")
    monkeypatch.setitem(os.environ, "DB_PORT", "1")
    app = create_app()
    r = app.test_client().get("/api/db-test")
    assert r.status_code == 503
    assert r.get_json()["hata"]["kod"] == "veritabani_erisilemez"
