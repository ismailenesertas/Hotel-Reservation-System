"""Oda tipleri ve boş oda arama (sp_bos_odalar) uç noktaları."""
import pytest


def _py_odalari(yanit):
    """Yanıttaki yalnızca bu testin odaları: {oda_no: toplam_fiyat}."""
    return {o["oda_no"]: o["toplam_fiyat"] for o in yanit.get_json() if o["oda_no"].startswith("PY-")}


def test_oda_tipleri_herkese_acik(client, otel):
    r = client.get("/api/oda-tipleri")
    assert r.status_code == 200
    tipler = {t["tip_adi"]: t for t in r.get_json()}
    assert tipler["py_suit"] == {"id": otel.suit, "tip_adi": "py_suit", "kapasite": 4,
                                 "temel_fiyat": 3000.0, "aciklama": None}


def test_bos_odalar_prosedur_sonucu_ve_sezon_fiyati(client, otel):
    # 29 Mayıs - 2 Haziran 2031: suit için 29, 30, 31 Mayıs temel (3000) + 1 Haziran sezon (5000)
    r = client.get("/api/odalar/bos?giris=2031-05-29&cikis=2031-06-02")
    assert r.status_code == 200
    assert _py_odalari(r) == {"PY-101": 4000.0, "PY-102": 4000.0, "PY-201": 14000.0}
    oda = next(o for o in r.get_json() if o["oda_no"] == "PY-201")
    assert (oda["oda_tipi"], oda["kapasite"], oda["gece_sayisi"]) == ("py_suit", 4, 4)


def test_bos_odalar_tip_ve_kisi_filtresi(client, otel):
    r = client.get(f"/api/odalar/bos?giris=2031-07-01&cikis=2031-07-03&oda_tipi_id={otel.standart}")
    assert set(_py_odalari(r)) == {"PY-101", "PY-102"}
    r = client.get("/api/odalar/bos?giris=2031-07-01&cikis=2031-07-03&kisi_sayisi=3")
    assert set(_py_odalari(r)) == {"PY-201"}


def test_dolu_oda_listelenmez(client, cur, otel):
    cur.execute("""INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                   VALUES (%s, %s, '2031-07-01', '2031-07-05', 1)""", (otel.ayse, otel.oda101))
    r = client.get("/api/odalar/bos?giris=2031-07-03&cikis=2031-07-04")
    assert "PY-101" not in _py_odalari(r)
    r = client.get("/api/odalar/bos?giris=2031-07-05&cikis=2031-07-06")   # çıkış günü yeniden boş
    assert "PY-101" in _py_odalari(r)


def test_ayni_istekte_iki_arama_cursor_kapatiliyor(client, otel):
    """Prosedürün cursor'ı kapatılmasaydı ikinci arama 'cursor already exists' hatası verirdi."""
    assert client.get("/api/odalar/bos?giris=2031-07-01&cikis=2031-07-02").status_code == 200
    assert client.get("/api/odalar/bos?giris=2031-07-01&cikis=2031-07-02").status_code == 200


@pytest.mark.parametrize("sorgu,beklenen", [
    ("giris=2031-07-03&cikis=2031-07-01", "Geçersiz tarih aralığı"),     # prosedürün 22023 hatası
    ("giris=2031-07-01", "Eksik alanlar: cikis"),
    ("giris=01.07.2031&cikis=2031-07-02", "YYYY-AA-GG"),
    ("giris=2031-07-01&cikis=2031-07-02&kisi_sayisi=0", "Geçersiz kişi sayısı"),
    ("giris=2031-07-01&cikis=2031-07-02&oda_tipi_id=abc", "tam sayı"),
])
def test_bos_odalar_hatali_parametre_400(client, otel, sorgu, beklenen):
    r = client.get(f"/api/odalar/bos?{sorgu}")
    assert r.status_code == 400
    assert beklenen in r.get_json()["hata"]["mesaj"]
