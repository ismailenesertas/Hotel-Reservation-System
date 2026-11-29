"""HTTP güvenlik başlıkları."""


def test_api_yanitinda_guvenlik_basliklari(client):
    r = client.get("/api/oda-tipleri")
    assert r.headers["Content-Security-Policy"].startswith("default-src 'self'")
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Referrer-Policy"] == "same-origin"


def test_hata_yanitinda_da_basliklar(client):
    r = client.get("/api/olmayan")
    assert r.status_code == 404 and "Content-Security-Policy" in r.headers


def test_swagger_arayuzunde_csp_yok(client):
    """Flasgger satır içi betik kullanır; CSP orada uygulanırsa arayüz çalışmaz."""
    r = client.get("/apidocs/")
    assert r.status_code == 200
    assert "Content-Security-Policy" not in r.headers
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_yerel_kutuphaneler_servis_ediliyor(client):
    for yol in ("/static/vendor/bootstrap-5.3.9/bootstrap.min.css",
                "/static/vendor/bootstrap-5.3.9/bootstrap.bundle.min.js",
                "/static/vendor/chartjs-4.6.2/chart.umd.min.js"):
        r = client.get(yol)
        assert r.status_code == 200, yol
        r.close()
