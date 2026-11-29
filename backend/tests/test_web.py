"""Web sayfaları (Jinja2): açılış, güvenlik başlıkları, statik dosyalar ve JavaScript sözdizimi."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.controllers.web_controller import SAYFALAR

JS_KLASORU = Path(__file__).resolve().parents[1] / "app" / "static" / "js"


@pytest.mark.parametrize("adres", list(SAYFALAR))
def test_sayfa_acilir_ve_guvenli(client, adres):
    r = client.get(adres)
    assert r.status_code == 200
    assert r.content_type.startswith("text/html")
    html = r.get_data(as_text=True)

    sablon, baslik, betik, rol = SAYFALAR[adres]
    assert f"<title>{baslik} · Otel Rezervasyon</title>" in html
    assert f"/static/js/sayfalar/{betik}" in html
    assert f'data-sayfa-rolu="{rol or ""}"' in html

    assert r.headers["Content-Security-Policy"].startswith("default-src 'self'")
    # CSP satır içi betiği engellediği için sayfada <script> yalnızca src ile olmalı
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html), "Satır içi <script> var"
    assert " on" not in re.sub(r"<script.*?</script>", "", html, flags=re.S).lower().replace(" onay", ""), \
        "HTML'de satır içi olay işleyicisi (onclick=...) var"


@pytest.mark.parametrize("adres", list(SAYFALAR))
def test_sayfanin_kullandigi_statik_dosyalar_var(client, adres):
    html = client.get(adres).get_data(as_text=True)
    for yol in re.findall(r'(?:src|href)="(/static/[^"]+)"', html):
        r = client.get(yol)
        assert r.status_code == 200, yol
        r.close()


def test_misafir_sayfalari_rol_isaretli(client):
    assert 'data-sayfa-rolu="misafir"' in client.get("/misafir/rezervasyonlarim").get_data(as_text=True)
    assert 'data-sayfa-rolu=""' in client.get("/").get_data(as_text=True)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js kurulu değil")
@pytest.mark.parametrize("dosya", sorted(p.relative_to(JS_KLASORU).as_posix() for p in JS_KLASORU.rglob("*.js")))
def test_javascript_sozdizimi(dosya):
    sonuc = subprocess.run(["node", "--check", str(JS_KLASORU / dosya)], capture_output=True, text=True)
    assert sonuc.returncode == 0, sonuc.stderr


def test_javascript_innerhtml_kullanmaz():
    """XSS'e karşı: sunucudan gelen veri innerHTML ile yazılmamalı (Otel.el / textContent kullanılır)."""
    tehlikeli = re.compile(r"\.(innerHTML|outerHTML)\s*\+?=|insertAdjacentHTML|document\.write")
    for dosya in JS_KLASORU.rglob("*.js"):
        assert not tehlikeli.search(dosya.read_text(encoding="utf-8")), dosya.name
