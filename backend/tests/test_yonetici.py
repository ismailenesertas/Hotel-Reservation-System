"""Yönetici uç noktaları: CRUD (oda tipi, oda, sezon fiyatı, ek hizmet, personel) ve raporlar."""
import pytest

API = "/api/yonetici"
KAYNAKLAR = ["oda-tipleri", "odalar", "sezon-fiyatlari", "ek-hizmetler", "personel"]


# --------------------------------------------------------------------- yetki

@pytest.mark.parametrize("kaynak", KAYNAKLAR + ["raporlar/aylik"])
def test_yalnizca_yonetici(client, otel, kaynak):
    assert client.get(f"{API}/{kaynak}").status_code == 401
    assert client.get(f"{API}/{kaynak}", headers=otel.ayse_baslik).status_code == 403
    assert client.get(f"{API}/{kaynak}", headers=otel.resepsiyon_baslik).status_code == 403
    assert client.get(f"{API}/{kaynak}", headers=otel.yonetici_baslik).status_code == 200


# --------------------------------------------------------------------- oda tipleri: tam CRUD döngüsü

def test_oda_tipi_crud_dongusu(client, otel):
    h = otel.yonetici_baslik
    r = client.post(f"{API}/oda-tipleri", headers=h,
                    json={"tip_adi": "py_aile", "kapasite": 5, "temel_fiyat": "3500.5", "aciklama": " Geniş "})
    assert r.status_code == 201
    tip = r.get_json()
    assert (tip["tip_adi"], tip["kapasite"], tip["temel_fiyat"], tip["aciklama"]) == ("py_aile", 5, 3500.5, "Geniş")

    assert any(t["id"] == tip["id"] for t in client.get(f"{API}/oda-tipleri", headers=h).get_json())
    assert client.get(f"{API}/oda-tipleri/{tip['id']}", headers=h).get_json()["tip_adi"] == "py_aile"

    r = client.put(f"{API}/oda-tipleri/{tip['id']}", headers=h,
                   json={"tip_adi": "py_aile", "kapasite": 6, "temel_fiyat": 3800})
    assert r.status_code == 200 and r.get_json()["kapasite"] == 6 and r.get_json()["aciklama"] is None

    r = client.delete(f"{API}/oda-tipleri/{tip['id']}", headers=h)
    assert r.status_code == 204 and r.get_data() == b""
    assert client.get(f"{API}/oda-tipleri/{tip['id']}", headers=h).status_code == 404


@pytest.mark.parametrize("govde,durum,mesaj", [
    ({"tip_adi": "py_standart", "kapasite": 2, "temel_fiyat": 1}, 409, "Bu oda tipi adı zaten var"),
    ({"tip_adi": "x", "kapasite": 0, "temel_fiyat": 1}, 400, "'kapasite'"),
    ({"tip_adi": "x", "kapasite": 2, "temel_fiyat": -5}, 400, "'temel_fiyat'"),
    ({"tip_adi": "x"}, 400, "Eksik alanlar: kapasite, temel_fiyat"),
])
def test_oda_tipi_hatalari(client, otel, govde, durum, mesaj):
    r = client.post(f"{API}/oda-tipleri", json=govde, headers=otel.yonetici_baslik)
    assert r.status_code == durum and mesaj in r.get_json()["hata"]["mesaj"]


def test_odasi_olan_oda_tipi_silinemez(client, otel):
    r = client.delete(f"{API}/oda-tipleri/{otel.standart}", headers=otel.yonetici_baslik)
    assert r.status_code == 409
    assert r.get_json()["hata"]["mesaj"] == "Bu oda tipine bağlı odalar olduğu için silinemez"


# --------------------------------------------------------------------- odalar

def test_oda_ekle_ve_hatalar(client, otel):
    h = otel.yonetici_baslik
    r = client.post(f"{API}/odalar", json={"oda_no": "PY-301", "kat": 3, "oda_tipi_id": otel.suit}, headers=h)
    assert r.status_code == 201 and r.get_json()["durum"] == "bos"

    r = client.post(f"{API}/odalar", json={"oda_no": "PY-301", "kat": 3, "oda_tipi_id": otel.suit}, headers=h)
    assert r.status_code == 409 and r.get_json()["hata"]["mesaj"] == "Bu oda numarası zaten var"
    r = client.post(f"{API}/odalar", json={"oda_no": "PY-999", "kat": 9, "oda_tipi_id": 123456789}, headers=h)
    assert r.status_code == 400 and r.get_json()["hata"]["mesaj"] == "Böyle bir oda tipi yok"
    r = client.post(f"{API}/odalar", json={"oda_no": "PY-998", "kat": 9, "oda_tipi_id": otel.suit, "durum": "dolu"},
                    headers=h)
    assert r.status_code == 400 and "'durum'" in r.get_json()["hata"]["mesaj"]


def test_oda_bakima_alinir_ama_dolu_oda_alinamaz(client, cur, otel):
    h = otel.yonetici_baslik
    govde = {"oda_no": "PY-101", "kat": 1, "oda_tipi_id": otel.standart, "durum": "bakimda"}
    r = client.put(f"{API}/odalar/{otel.oda101}", json=govde, headers=h)
    assert r.status_code == 200 and r.get_json()["durum"] == "bakimda"

    cur.execute("UPDATE Oda SET durum = 'dolu' WHERE id = %s", (otel.oda102,))
    govde = {"oda_no": "PY-102", "kat": 1, "oda_tipi_id": otel.standart, "durum": "bakimda"}
    r = client.put(f"{API}/odalar/{otel.oda102}", json=govde, headers=h)
    assert r.status_code == 409 and r.get_json()["hata"]["kod"] == "gecersiz_durum"


def test_rezervasyonu_olan_oda_silinemez(client, cur, otel):
    cur.execute("""INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                   VALUES (%s, %s, '2031-07-01', '2031-07-02', 1)""", (otel.ayse, otel.oda101))
    r = client.delete(f"{API}/odalar/{otel.oda101}", headers=otel.yonetici_baslik)
    assert r.status_code == 409
    assert r.get_json()["hata"]["mesaj"] == "Bu odanın rezervasyonları olduğu için silinemez"


# --------------------------------------------------------------------- sezon fiyatları

def test_sezon_fiyati_cakisma_trigger_409(client, otel):
    h = otel.yonetici_baslik
    govde = {"oda_tipi_id": otel.standart, "baslangic_tarihi": "2031-07-01", "bitis_tarihi": "2031-07-31",
             "gecelik_fiyat": 1400}
    assert client.post(f"{API}/sezon-fiyatlari", json=govde, headers=h).status_code == 201
    r = client.post(f"{API}/sezon-fiyatlari", json={**govde, "baslangic_tarihi": "2031-07-31",
                                                    "bitis_tarihi": "2031-08-15"}, headers=h)
    assert r.status_code == 409 and r.get_json()["hata"]["mesaj"].startswith("Sezon fiyatı çakışması")


def test_sezon_fiyati_ters_tarih_400(client, otel):
    r = client.post(f"{API}/sezon-fiyatlari", headers=otel.yonetici_baslik,
                    json={"oda_tipi_id": otel.standart, "baslangic_tarihi": "2031-07-10",
                          "bitis_tarihi": "2031-07-01", "gecelik_fiyat": 1})
    assert r.status_code == 400 and r.get_json()["hata"]["mesaj"] == "Geçersiz değer (chk_sezon_tarih)"


# --------------------------------------------------------------------- ek hizmetler ve personel

def test_kullanilan_ek_hizmet_silinemez(client, cur, otel):
    hizmet = client.post(f"{API}/ek-hizmetler", json={"hizmet_adi": "py_spa", "birim_fiyat": 900},
                         headers=otel.yonetici_baslik).get_json()
    cur.execute("""INSERT INTO Rezervasyon (id, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                   VALUES (99401, %s, %s, CURRENT_DATE - 1, CURRENT_DATE + 1, 1)""", (otel.ayse, otel.oda101))
    cur.execute("INSERT INTO Konaklama (id, rezervasyon_id, islemi_yapan_personel_id) VALUES (99401, 99401, %s)",
                (otel.resepsiyon_personel,))
    cur.execute("INSERT INTO KonaklamaHizmeti (konaklama_id, hizmet_id) VALUES (99401, %s)", (hizmet["id"],))
    r = client.delete(f"{API}/ek-hizmetler/{hizmet['id']}", headers=otel.yonetici_baslik)
    assert r.status_code == 409 and "konaklamalarda kullanıldığı" in r.get_json()["hata"]["mesaj"]


def test_personel_ekle_pasif_yap_ve_silme_kurali(client, cur, otel):
    h = otel.yonetici_baslik
    r = client.post(f"{API}/personel", json={"ad": "Kemal", "soyad": "Py", "gorev": "kat_gorevlisi"}, headers=h)
    assert r.status_code == 201
    yeni = r.get_json()
    assert yeni["aktif"] is True and yeni["ise_giris_tarihi"]       # varsayılanlar veritabanından

    r = client.post(f"{API}/personel", json={"ad": "A", "soyad": "B", "gorev": "asci"}, headers=h)
    assert r.status_code == 400

    # İşlem kaydı olan personel silinemez; pasif yapılabilir
    cur.execute("""INSERT INTO Rezervasyon (id, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                   VALUES (99402, %s, %s, CURRENT_DATE - 1, CURRENT_DATE + 1, 1)""", (otel.ayse, otel.oda101))
    cur.execute("INSERT INTO Konaklama (rezervasyon_id, islemi_yapan_personel_id) VALUES (99402, %s)",
                (otel.resepsiyon_personel,))
    r = client.delete(f"{API}/personel/{otel.resepsiyon_personel}", headers=h)
    assert r.status_code == 409 and "pasif yapın" in r.get_json()["hata"]["mesaj"]
    r = client.put(f"{API}/personel/{otel.resepsiyon_personel}", headers=h,
                   json={"ad": "Selin", "soyad": "Py", "gorev": "resepsiyon", "aktif": False})
    assert r.status_code == 200 and r.get_json()["aktif"] is False


@pytest.mark.parametrize("yontem", ["put", "delete"])
def test_olmayan_kayit_404(client, otel, yontem):
    r = getattr(client, yontem)(f"{API}/ek-hizmetler/123456789", headers=otel.yonetici_baslik,
                                json={"hizmet_adi": "x", "birim_fiyat": 1})
    assert r.status_code == 404 and r.get_json()["hata"]["mesaj"] == "Ek hizmet bulunamadı"


# --------------------------------------------------------------------- raporlar (sp_aylik_rapor)

def test_aylik_rapor_sp_aylik_rapor(client, cur, otel):
    # Haziran 2031: PY-201'de 3 gece (9-12), 1000 TL ödeme
    cur.execute("""INSERT INTO Rezervasyon (id, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi, durum)
                   VALUES (99403, %s, %s, '2031-06-09', '2031-06-12', 2, 'tamamlandi')""", (otel.ayse, otel.oda201))
    cur.execute("""INSERT INTO Konaklama (id, rezervasyon_id, gercek_giris_zamani, gercek_cikis_zamani, islemi_yapan_personel_id)
                   VALUES (99403, 99403, '2031-06-09 14:00', '2031-06-12 11:00', %s)""", (otel.resepsiyon_personel,))
    cur.execute("INSERT INTO Odeme (konaklama_id, tutar, odeme_turu, tarih) VALUES (99403, 1000, 'kart', '2031-06-12 11:00')")
    cur.execute("SELECT count(*) AS n FROM Oda")
    oda_sayisi = cur.fetchone()["n"]

    r = client.get(f"{API}/raporlar/aylik?yil=2031&ay=6", headers=otel.yonetici_baslik)
    assert r.status_code == 200
    assert r.get_json() == {
        "yil": 2031, "ay": 6, "oda_sayisi": oda_sayisi, "toplam_oda_gece": oda_sayisi * 30,
        "dolu_oda_gece": 3, "doluluk_orani": round(100 * 3 / (oda_sayisi * 30), 2),
        "rezervasyon_sayisi": 1, "gelir": 1000.0,
    }


def test_yillik_rapor_12_ay(client, otel):
    r = client.get(f"{API}/raporlar/yillik?yil=2031", headers=otel.yonetici_baslik)
    assert r.status_code == 200
    assert [a["ay"] for a in r.get_json()] == list(range(1, 13))


def test_aylik_rapor_gecersiz_ay_prosedurden_400(client, otel):
    r = client.get(f"{API}/raporlar/aylik?yil=2031&ay=13", headers=otel.yonetici_baslik)
    assert r.status_code == 400 and r.get_json()["hata"]["kod"] == "gecersiz_parametre"
