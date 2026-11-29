"""Misafir uç noktaları: rezervasyon oluşturma, listeleme, iptal ve konaklamalarım."""
from datetime import date, timedelta

import pytest


def _rezervasyon(client, otel, baslik=None, **degisiklik):
    govde = {"oda_id": otel.oda201, "giris_tarihi": "2031-06-09", "cikis_tarihi": "2031-06-12", "kisi_sayisi": 3}
    govde.update(degisiklik)
    return client.post("/api/rezervasyonlar", json=govde, headers=baslik or otel.ayse_baslik)


# --------------------------------------------------------------------------- oluşturma

def test_rezervasyon_olustur_201_ve_tahmini_tutar(client, otel):
    r = _rezervasyon(client, otel)
    assert r.status_code == 201
    rez = r.get_json()["rezervasyon"]
    assert (rez["misafir_id"], rez["oda_id"], rez["durum"], rez["gece_sayisi"]) == (otel.ayse, otel.oda201, "beklemede", 3)
    assert r.get_json()["tahmini_tutar"] == 15000.0   # 3 gece x Haziran sezon fiyatı 5000


def test_misafir_kimligi_tokendan_gelir(client, otel):
    """Gövdeye başka misafir_id yazılsa bile rezervasyon token sahibine açılır."""
    r = _rezervasyon(client, otel, misafir_id=otel.mehmet)
    assert r.get_json()["rezervasyon"]["misafir_id"] == otel.ayse


def test_islem_loguna_kullanici_yazilir(client, cur, otel):
    rez_id = _rezervasyon(client, otel).get_json()["rezervasyon"]["id"]
    cur.execute("SELECT aciklama FROM IslemLog WHERE tablo_adi = 'rezervasyon' AND kayit_id = %s", (rez_id,))
    assert cur.fetchone()["aciklama"] == "Kullanıcı: 99101"


def test_cakisan_rezervasyon_409_trigger_mesaji(client, otel):
    assert _rezervasyon(client, otel).status_code == 201
    r = _rezervasyon(client, otel, baslik=otel.mehmet_baslik, giris_tarihi="2031-06-11", cikis_tarihi="2031-06-14")
    assert r.status_code == 409
    assert r.get_json()["hata"]["kod"] == "cakisma"
    assert r.get_json()["hata"]["mesaj"].startswith("Rezervasyon çakışması")


def test_kapasite_asimi_400(client, otel):
    r = _rezervasyon(client, otel, oda_id=otel.oda101, kisi_sayisi=3)
    assert r.status_code == 400
    assert r.get_json()["hata"]["mesaj"].startswith("Kapasite aşımı")


def test_olmayan_oda_400(client, otel):
    r = _rezervasyon(client, otel, oda_id=123456789)
    assert r.status_code == 400
    assert r.get_json()["hata"]["mesaj"] == "Böyle bir oda yok"


def test_gecmis_tarih_400(client, otel):
    dun = (date.today() - timedelta(days=1)).isoformat()
    r = _rezervasyon(client, otel, giris_tarihi=dun, cikis_tarihi=date.today().isoformat())
    assert r.status_code == 400
    assert r.get_json()["hata"]["kod"] == "gecersiz_tarih"


def test_cikis_giristen_once_400(client, otel):
    r = _rezervasyon(client, otel, giris_tarihi="2031-06-12", cikis_tarihi="2031-06-10")
    assert r.status_code == 400
    assert r.get_json()["hata"]["mesaj"] == "Geçersiz değer (chk_rezervasyon_tarih)"


@pytest.mark.parametrize("baslik_adi,durum", [("resepsiyon_baslik", 403), ("yonetici_baslik", 403)])
def test_personel_misafir_adina_rezervasyon_acamaz(client, otel, baslik_adi, durum):
    assert _rezervasyon(client, otel, baslik=getattr(otel, baslik_adi)).status_code == durum


def test_token_olmadan_401(client, otel):
    r = client.post("/api/rezervasyonlar", json={})
    assert r.status_code == 401


# --------------------------------------------------------------------------- listeleme

def test_benim_rezervasyonlarim_yalnizca_kendi(client, otel):
    _rezervasyon(client, otel)
    _rezervasyon(client, otel, baslik=otel.mehmet_baslik, oda_id=otel.oda101, kisi_sayisi=1)
    r = client.get("/api/rezervasyonlar/benim", headers=otel.ayse_baslik)
    assert r.status_code == 200
    liste = r.get_json()
    assert len(liste) == 1
    assert (liste[0]["oda_no"], liste[0]["oda_tipi"], liste[0]["tahmini_tutar"], liste[0]["check_in_yapildi"]) \
        == ("PY-201", "py_suit", 15000.0, False)


# --------------------------------------------------------------------------- iptal

def test_iptal_ve_tekrar_iptal(client, otel):
    rez_id = _rezervasyon(client, otel).get_json()["rezervasyon"]["id"]
    r = client.post(f"/api/rezervasyonlar/{rez_id}/iptal", headers=otel.ayse_baslik)
    assert r.status_code == 200 and r.get_json()["rezervasyon"]["durum"] == "iptal"

    r = client.post(f"/api/rezervasyonlar/{rez_id}/iptal", headers=otel.ayse_baslik)
    assert r.status_code == 409 and r.get_json()["hata"]["kod"] == "gecersiz_durum"


def test_iptal_edilen_tarihler_yeniden_rezerve_edilebilir(client, otel):
    rez_id = _rezervasyon(client, otel).get_json()["rezervasyon"]["id"]
    client.post(f"/api/rezervasyonlar/{rez_id}/iptal", headers=otel.ayse_baslik)
    assert _rezervasyon(client, otel, baslik=otel.mehmet_baslik).status_code == 201


def test_baskasinin_rezervasyonu_404(client, otel):
    rez_id = _rezervasyon(client, otel).get_json()["rezervasyon"]["id"]
    r = client.post(f"/api/rezervasyonlar/{rez_id}/iptal", headers=otel.mehmet_baslik)
    assert r.status_code == 404
    assert r.get_json()["hata"]["mesaj"] == "Rezervasyon bulunamadı"


def test_check_in_yapilmis_rezervasyon_iptal_edilemez(client, cur, otel):
    rez_id = _rezervasyon(client, otel).get_json()["rezervasyon"]["id"]
    cur.execute("INSERT INTO Konaklama (rezervasyon_id, islemi_yapan_personel_id) VALUES (%s, %s)",
                (rez_id, otel.resepsiyon_personel))
    r = client.post(f"/api/rezervasyonlar/{rez_id}/iptal", headers=otel.ayse_baslik)
    assert r.status_code == 409
    assert r.get_json()["hata"]["mesaj"] == "Check-in yapılmış rezervasyon iptal edilemez"


def test_giris_tarihi_gecmis_rezervasyon_iptal_edilemez(client, cur, otel):
    cur.execute("""INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                   VALUES (%s, %s, CURRENT_DATE - 5, CURRENT_DATE - 2, 1) RETURNING id""",
                (otel.ayse, otel.oda101))
    rez_id = cur.fetchone()["id"]
    r = client.post(f"/api/rezervasyonlar/{rez_id}/iptal", headers=otel.ayse_baslik)
    assert r.status_code == 409
    assert "geçmiş" in r.get_json()["hata"]["mesaj"]


# --------------------------------------------------------------------------- konaklamalarım

def test_konaklamalarim_sp_konaklama_tutari_ile(client, cur, otel):
    # Tamamlanmış konaklama: PY-101, 3 gece x 1000 + 2 kahvaltı (2 x 250), 1000 ön ödeme
    cur.execute("""INSERT INTO Rezervasyon (id, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi, durum)
                   VALUES (99201, %s, %s, CURRENT_DATE - 4, CURRENT_DATE - 1, 1, 'tamamlandi')""",
                (otel.ayse, otel.oda101))
    cur.execute("""INSERT INTO Konaklama (id, rezervasyon_id, gercek_giris_zamani, gercek_cikis_zamani, islemi_yapan_personel_id)
                   VALUES (99201, 99201, now() - interval '4 days', now() - interval '1 day', %s)""",
                (otel.resepsiyon_personel,))
    cur.execute("INSERT INTO EkHizmet (id, hizmet_adi, birim_fiyat) VALUES (99201, 'py_kahvalti', 250)")
    cur.execute("INSERT INTO KonaklamaHizmeti (konaklama_id, hizmet_id, adet) VALUES (99201, 99201, 2)")
    cur.execute("INSERT INTO Odeme (konaklama_id, tutar, odeme_turu) VALUES (99201, 1000, 'kart')")
    # Başka misafirin konaklaması listede görünmemeli
    cur.execute("""INSERT INTO Rezervasyon (id, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                   VALUES (99202, %s, %s, CURRENT_DATE - 1, CURRENT_DATE + 1, 1)""", (otel.mehmet, otel.oda102))
    cur.execute("INSERT INTO Konaklama (rezervasyon_id, islemi_yapan_personel_id) VALUES (99202, %s)",
                (otel.resepsiyon_personel,))

    r = client.get("/api/konaklamalar/benim", headers=otel.ayse_baslik)
    assert r.status_code == 200
    liste = r.get_json()
    assert [k["konaklama_id"] for k in liste] == [99201]
    assert liste[0]["durum"] == "tamamlandi" and liste[0]["oda_no"] == "PY-101"
    assert liste[0]["tutar"] == {"oda_tutari": 3000.0, "hizmet_tutari": 500.0, "toplam": 3500.0,
                                 "odenen": 1000.0, "kalan": 2500.0}


def test_konaklamalarim_yalnizca_misafir(client, otel):
    assert client.get("/api/konaklamalar/benim", headers=otel.resepsiyon_baslik).status_code == 403
