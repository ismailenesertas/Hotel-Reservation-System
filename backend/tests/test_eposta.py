"""Rezervasyon onayında e-posta: gerçek SMTP konuşan küçük bir yerel sunucuyla denenir (dışarıya e-posta gitmez)."""
import queue
import socketserver
import threading
from email import message_from_bytes, policy

import pytest

API = "/api/resepsiyon/rezervasyonlar"


class _SmtpIstemcisi(socketserver.StreamRequestHandler):
    def handle(self):
        def yaz(satir):
            self.wfile.write(satir + b"\r\n")

        yaz(b"220 test")
        while komut := self.rfile.readline():
            komut = komut.strip().upper()
            if komut == b"DATA":
                yaz(b"354 devam")
                satirlar = []
                while (satir := self.rfile.readline()) != b".\r\n":
                    satirlar.append(satir)
                self.server.gelen.put(message_from_bytes(b"".join(satirlar), policy=policy.default))
                yaz(b"250 ok")
            elif komut == b"QUIT":
                yaz(b"221 bye")
                return
            else:
                yaz(b"250 ok")


@pytest.fixture
def smtp(app, monkeypatch):
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), _SmtpIstemcisi) as sunucu:
        sunucu.gelen = queue.Queue()
        threading.Thread(target=sunucu.serve_forever, daemon=True).start()
        for ad, deger in {"SMTP_HOST": "127.0.0.1", "SMTP_PORT": sunucu.server_address[1], "SMTP_TLS": False,
                          "SMTP_KULLANICI": "", "SMTP_GONDEREN": "otel@example.com"}.items():
            monkeypatch.setitem(app.config, ad, deger)
        yield sunucu
        sunucu.shutdown()


@pytest.fixture
def rezervasyon(cur, otel):
    cur.execute(
        """INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
           VALUES (%s, %s, '2031-05-10', '2031-05-12', 2) RETURNING id""", (otel.ayse, otel.oda101))
    return cur.fetchone()["id"]


def _onayla(client, otel, rezervasyon_id):
    return client.post(f"{API}/{rezervasyon_id}/onayla", headers=otel.resepsiyon_baslik)


def test_onayda_misafire_eposta_gider(client, otel, smtp, rezervasyon):
    r = _onayla(client, otel, rezervasyon)
    assert r.status_code == 200 and r.get_json()["eposta_bildirimi"] == "gonderiliyor"

    mesaj = smtp.gelen.get(timeout=10)
    assert mesaj["To"] == "ayse.py@example.com" and mesaj["From"] == "otel@example.com"
    assert mesaj["Subject"] == f"Rezervasyonunuz onaylandı (#{rezervasyon})"
    metin = mesaj.get_content()
    for beklenen in ("Ayşe Py", "PY-101", "10.05.2031", "12.05.2031", "2.000,00 TL"):
        assert beklenen in metin


def test_onaylanamayan_rezervasyon_icin_eposta_gitmez(client, otel, smtp, rezervasyon):
    _onayla(client, otel, rezervasyon)
    smtp.gelen.get(timeout=10)
    assert _onayla(client, otel, rezervasyon).status_code == 409   # ikinci onay reddedilir
    with pytest.raises(queue.Empty):
        smtp.gelen.get(timeout=0.5)


def test_eposta_sunucusu_kapaliysa_onay_yine_basarili(app, client, cur, otel, monkeypatch, rezervasyon):
    loglandi = threading.Event()
    monkeypatch.setattr(app.logger, "warning", lambda *a: loglandi.set())
    monkeypatch.setitem(app.config, "SMTP_HOST", "127.0.0.1")
    monkeypatch.setitem(app.config, "SMTP_PORT", 1)   # dinleyen yok
    assert _onayla(client, otel, rezervasyon).status_code == 200
    assert loglandi.wait(20)
    cur.execute("SELECT durum FROM Rezervasyon WHERE id = %s", (rezervasyon,))
    assert cur.fetchone()["durum"] == "onayli"


def test_ayar_yoksa_bildirim_kapali(client, otel, rezervasyon):
    r = _onayla(client, otel, rezervasyon)
    assert r.status_code == 200 and r.get_json()["eposta_bildirimi"] == "kapali"


def test_ornek_adrese_gercek_sunucudan_gonderilmez(app, client, otel, monkeypatch, rezervasyon):
    monkeypatch.setitem(app.config, "SMTP_HOST", "smtp.gecersiz.invalid")
    assert _onayla(client, otel, rezervasyon).get_json()["eposta_bildirimi"] == "ornek_adres"


def test_rezervasyon_ve_iptal_bildirimi(client, otel, smtp):
    r = client.post("/api/rezervasyonlar", headers=otel.ayse_baslik, json={
        "oda_id": otel.oda101, "giris_tarihi": "2031-05-10", "cikis_tarihi": "2031-05-12", "kisi_sayisi": 2})
    assert r.status_code == 201 and r.get_json()["eposta_bildirimi"] == "gonderiliyor"
    mesaj = smtp.gelen.get(timeout=10)
    assert "alındı" in mesaj["Subject"] and "2.000,00 TL" in mesaj.get_content()

    r = client.post(f"/api/rezervasyonlar/{r.get_json()['rezervasyon']['id']}/iptal", headers=otel.ayse_baslik)
    assert r.status_code == 200 and r.get_json()["eposta_bildirimi"] == "gonderiliyor"
    assert "iptal edildi" in smtp.gelen.get(timeout=10)["Subject"]


def test_check_in_ve_check_out_bildirimi(client, cur, otel, smtp):
    cur.execute(
        """INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
           VALUES (%s, %s, CURRENT_DATE, CURRENT_DATE + 2, 1) RETURNING id""", (otel.ayse, otel.oda101))
    r = client.post(f"{API}/{cur.fetchone()['id']}/check-in", headers=otel.resepsiyon_baslik)
    assert r.status_code == 201 and r.get_json()["eposta_bildirimi"] == "gonderiliyor"
    assert "hoş geldiniz" in smtp.gelen.get(timeout=10)["Subject"]

    adres = f"/api/resepsiyon/konaklamalar/{r.get_json()['konaklama']['id']}/check-out"
    r = client.post(adres, headers=otel.resepsiyon_baslik, json={"odeme_turu": "cek"})   # ROLLBACK
    assert r.status_code == 400
    with pytest.raises(queue.Empty):
        smtp.gelen.get(timeout=0.5)

    r = client.post(adres, headers=otel.resepsiyon_baslik, json={"odeme_turu": "kart"})
    assert r.status_code == 200 and r.get_json()["eposta_bildirimi"] == "gonderiliyor"
    mesaj = smtp.gelen.get(timeout=10)
    assert "hesap özetiniz" in mesaj["Subject"]
    assert "Alınan ödeme" in mesaj.get_content() and "(kart)" in mesaj.get_content()
