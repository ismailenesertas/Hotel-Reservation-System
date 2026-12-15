"""Resepsiyon uç noktaları: view'lar, onay, check-in, ek hizmet, tutar ve check-out (ROLLBACK dahil)."""
import pytest

API = "/api/resepsiyon"


def _rezervasyon(cur, misafir, oda, giris_gun, cikis_gun, durum="beklemede", kisi=1):
    """Bugüne göre (CURRENT_DATE + gün) rezervasyon ekler, id döndürür."""
    cur.execute(
        """INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi, durum)
           VALUES (%s, %s, CURRENT_DATE + %s, CURRENT_DATE + %s, %s, %s) RETURNING id""",
        (misafir, oda, giris_gun, cikis_gun, kisi, durum),
    )
    return cur.fetchone()["id"]


def _konaklama(cur, otel, rezervasyon_id, gun_once=1):
    cur.execute(
        """INSERT INTO Konaklama (rezervasyon_id, gercek_giris_zamani, islemi_yapan_personel_id)
           VALUES (%s, now() - make_interval(days => %s), %s) RETURNING id""",
        (rezervasyon_id, gun_once, otel.resepsiyon_personel),
    )
    return cur.fetchone()["id"]


def _durum(cur, konaklama_id):
    cur.execute(
        """SELECT (k.gercek_cikis_zamani IS NULL) AS acik, o.durum AS oda, r.durum AS rez,
                  (SELECT count(*) FROM Odeme WHERE konaklama_id = k.id) AS odeme_sayisi
             FROM Konaklama k JOIN Rezervasyon r ON r.id = k.rezervasyon_id JOIN Oda o ON o.id = r.oda_id
            WHERE k.id = %s""", (konaklama_id,))
    return cur.fetchone()


@pytest.fixture
def otelde_misafir(cur, otel):
    """PY-201'de 2 gecedir kalan ve bugün çıkacak Ayşe: 2 gece x 3000 (suit temel fiyatı) = 6000."""
    rez = _rezervasyon(cur, otel.ayse, otel.oda201, -2, 0, durum="onayli", kisi=2)
    return _konaklama(cur, otel, rez, gun_once=2)


# --------------------------------------------------------------------- yetki

@pytest.mark.parametrize("adres", ["/bugun", "/odalar", "/rezervasyonlar", "/ek-hizmetler"])
def test_misafir_resepsiyon_ekranlarina_giremez(client, otel, adres):
    assert client.get(API + adres, headers=otel.ayse_baslik).status_code == 403
    assert client.get(API + adres).status_code == 401


# --------------------------------------------------------------------- view'lar

def test_bugun_view_1(client, cur, otel, otelde_misafir):
    _rezervasyon(cur, otel.mehmet, otel.oda101, 0, 2, durum="onayli")          # bugün giriş
    r = client.get(API + "/bugun", headers=otel.resepsiyon_baslik)
    assert r.status_code == 200
    hareketler = {(h["hareket"], h["oda_no"], h["check_in_yapildi"]) for h in r.get_json()}
    assert hareketler == {("giris", "PY-101", False), ("cikis", "PY-201", True)}

    r = client.get(API + "/bugun?hareket=cikis", headers=otel.resepsiyon_baslik)
    assert [h["oda_no"] for h in r.get_json()] == ["PY-201"]
    assert client.get(API + "/bugun?hareket=yarin", headers=otel.resepsiyon_baslik).status_code == 400


def test_oda_durumu_view_2(client, otel, otelde_misafir):
    r = client.get(API + "/odalar", headers=otel.yonetici_baslik)   # yönetici de görebilir
    assert r.status_code == 200
    odalar = {o["oda_no"]: o for o in r.get_json() if o["oda_no"].startswith("PY-")}
    assert odalar["PY-201"]["durum"] == "dolu" and odalar["PY-201"]["mevcut_misafir"] == "Ayşe Py"
    assert odalar["PY-101"]["durum"] == "bos" and odalar["PY-101"]["mevcut_misafir"] is None


def test_yaklasan_rezervasyonlar_durum_filtresi(client, cur, otel):
    _rezervasyon(cur, otel.ayse, otel.oda101, 3, 5)
    _rezervasyon(cur, otel.mehmet, otel.oda102, 3, 5, durum="onayli")
    r = client.get(API + "/rezervasyonlar?durum=beklemede", headers=otel.resepsiyon_baslik)
    assert [x["misafir_adi"] for x in r.get_json()] == ["Ayşe Py"]


# --------------------------------------------------------------------- onay

def test_onayla(client, cur, otel):
    rez = _rezervasyon(cur, otel.ayse, otel.oda101, 3, 5)
    r = client.post(f"{API}/rezervasyonlar/{rez}/onayla", headers=otel.resepsiyon_baslik)
    assert r.status_code == 200 and r.get_json()["rezervasyon"]["durum"] == "onayli"
    r = client.post(f"{API}/rezervasyonlar/{rez}/onayla", headers=otel.resepsiyon_baslik)
    assert r.status_code == 409
    assert client.post(f"{API}/rezervasyonlar/123456789/onayla", headers=otel.resepsiyon_baslik).status_code == 404


# --------------------------------------------------------------------- check-in

def test_check_in_oda_dolu_ve_personel_tokendan(client, cur, otel):
    rez = _rezervasyon(cur, otel.ayse, otel.oda101, 0, 2)   # beklemede, bugün giriş
    r = client.post(f"{API}/rezervasyonlar/{rez}/check-in", headers=otel.resepsiyon_baslik)
    assert r.status_code == 201
    konaklama = r.get_json()["konaklama"]
    assert konaklama["islemi_yapan_personel_id"] == otel.resepsiyon_personel and konaklama["durum"] == "devam_ediyor"
    durum = _durum(cur, konaklama["id"])
    assert (durum["oda"], durum["rez"]) == ("dolu", "onayli")   # trigger 007 + otomatik onay


def test_ayni_rezervasyona_ikinci_check_in_409(client, cur, otel):
    rez = _rezervasyon(cur, otel.ayse, otel.oda101, 0, 2, durum="onayli")
    assert client.post(f"{API}/rezervasyonlar/{rez}/check-in", headers=otel.resepsiyon_baslik).status_code == 201
    assert client.post(f"{API}/rezervasyonlar/{rez}/check-in", headers=otel.resepsiyon_baslik).status_code == 409


@pytest.mark.parametrize("giris,cikis,durum,mesaj", [
    (2, 4, "onayli", "Giriş tarihi henüz gelmedi"),
    (0, 2, "iptal", "'iptal' durumundaki"),
    (-3, 0, "onayli", "çıkış tarihi geçmiş"),
])
def test_check_in_kurallari_409(client, cur, otel, giris, cikis, durum, mesaj):
    rez = _rezervasyon(cur, otel.ayse, otel.oda101, giris, cikis, durum=durum)
    r = client.post(f"{API}/rezervasyonlar/{rez}/check-in", headers=otel.resepsiyon_baslik)
    assert r.status_code == 409 and mesaj in r.get_json()["hata"]["mesaj"]


def test_bakimdaki_odaya_check_in_yapilamaz(client, cur, otel):
    cur.execute("UPDATE Oda SET durum = 'bakimda' WHERE id = %s", (otel.oda101,))
    rez = _rezervasyon(cur, otel.ayse, otel.oda101, 0, 2, durum="onayli")
    r = client.post(f"{API}/rezervasyonlar/{rez}/check-in", headers=otel.resepsiyon_baslik)
    assert r.status_code == 409 and "bakimda" in r.get_json()["hata"]["mesaj"]


def test_personel_baglantisi_olmayan_yonetici_check_in_yapamaz(client, cur, otel):
    rez = _rezervasyon(cur, otel.ayse, otel.oda101, 0, 2, durum="onayli")
    r = client.post(f"{API}/rezervasyonlar/{rez}/check-in", headers=otel.yonetici_baslik)
    assert r.status_code == 403


# --------------------------------------------------------------------- ek hizmet ve tutar

def test_ek_hizmet_ve_tutar_sp_konaklama_tutari(client, cur, otel, otelde_misafir):
    cur.execute("INSERT INTO EkHizmet (id, hizmet_adi, birim_fiyat) VALUES (99301, 'py_spa', 900) RETURNING id")
    r = client.post(f"{API}/konaklamalar/{otelde_misafir}/hizmetler", json={"hizmet_id": 99301, "adet": 2},
                    headers=otel.resepsiyon_baslik)
    assert r.status_code == 201 and r.get_json()["hizmet"]["adet"] == 2

    r = client.get(f"{API}/konaklamalar/{otelde_misafir}/tutar", headers=otel.resepsiyon_baslik)
    assert r.status_code == 200
    assert r.get_json()["tutar"] == {"oda_tutari": 6000.0, "hizmet_tutari": 1800.0, "toplam": 7800.0,
                                     "odenen": 0.0, "kalan": 7800.0}
    assert [(h["hizmet_adi"], h["tutar"]) for h in r.get_json()["hizmetler"]] == [("py_spa", 1800.0)]


def test_otelde_kalanlar_listesi(client, cur, otel, otelde_misafir):
    # Check-out yapılmış konaklama listede olmamalı
    rez = _rezervasyon(cur, otel.mehmet, otel.oda101, -3, -1, durum="tamamlandi")
    kapali = _konaklama(cur, otel, rez, gun_once=3)
    cur.execute("UPDATE Konaklama SET gercek_cikis_zamani = now() - interval '1 day' WHERE id = %s", (kapali,))

    r = client.get(API + "/konaklamalar", headers=otel.resepsiyon_baslik)
    assert r.status_code == 200
    py = [k for k in r.get_json() if k["oda_no"].startswith("PY-")]
    assert [(k["konaklama_id"], k["oda_no"], k["misafir_adi"], k["durum"]) for k in py] == \
        [(otelde_misafir, "PY-201", "Ayşe Py", "devam_ediyor")]
    assert client.get(API + "/konaklamalar", headers=otel.ayse_baslik).status_code == 403


def test_hesap_dokumunde_konaklama_ozeti(client, otel, otelde_misafir):
    r = client.get(f"{API}/konaklamalar/{otelde_misafir}/tutar", headers=otel.resepsiyon_baslik)
    ozet = r.get_json()["konaklama"]
    assert (ozet["oda_no"], ozet["misafir_adi"], ozet["kisi_sayisi"], ozet["durum"]) == ("PY-201", "Ayşe Py", 2, "devam_ediyor")


@pytest.mark.parametrize("govde,beklenen", [
    ({"hizmet_id": 123456789}, "Böyle bir ek hizmet yok"),
    ({"hizmet_id": 1, "adet": 0}, "'adet'"),
    ({}, "Eksik alanlar: hizmet_id"),
])
def test_ek_hizmet_hatalari_400(client, otel, otelde_misafir, govde, beklenen):
    r = client.post(f"{API}/konaklamalar/{otelde_misafir}/hizmetler", json=govde, headers=otel.resepsiyon_baslik)
    assert r.status_code == 400 and beklenen in r.get_json()["hata"]["mesaj"]


def test_olmayan_konaklama_tutari_404(client, otel):
    r = client.get(f"{API}/konaklamalar/123456789/tutar", headers=otel.resepsiyon_baslik)
    assert r.status_code == 404 and r.get_json()["hata"]["mesaj"] == "Konaklama bulunamadı: #123456789"


# --------------------------------------------------------------------- check-out (TRANSACTION)

def test_check_out_basarili(client, cur, otel, otelde_misafir):
    cur.execute("INSERT INTO Odeme (konaklama_id, tutar, odeme_turu) VALUES (%s, 1000, 'nakit')", (otelde_misafir,))
    r = client.post(f"{API}/konaklamalar/{otelde_misafir}/check-out", json={"odeme_turu": "kart"},
                    headers=otel.resepsiyon_baslik)
    assert r.status_code == 200
    govde = r.get_json()
    assert govde["alinan_odeme"] == 5000.0                       # 6000 - 1000 ön ödeme
    assert govde["tutar"]["kalan"] == 0.0 and govde["tutar"]["odenen"] == 6000.0
    durum = _durum(cur, otelde_misafir)
    assert (durum["acik"], durum["oda"], durum["rez"], durum["odeme_sayisi"]) == (False, "temizlikte", "tamamlandi", 2)

    cur.execute("SELECT aciklama FROM IslemLog WHERE tablo_adi = 'odeme' ORDER BY id DESC LIMIT 1")
    assert cur.fetchone()["aciklama"] == "Kullanıcı: 99103"      # resepsiyon kullanıcısı

    r = client.post(f"{API}/konaklamalar/{otelde_misafir}/check-out", json={"odeme_turu": "kart"},
                    headers=otel.resepsiyon_baslik)
    assert r.status_code == 409 and r.get_json()["hata"]["kod"] == "gecersiz_durum"


def test_basarisiz_check_out_rollback(client, cur, otel, otelde_misafir):
    """
    Şartname: 'başarısız check-out'ta ROLLBACK'. Geçersiz ödeme türü sp_checkout'un
    4. adımında (ödeme kaydı) reddedilir; 3. adımda kapatılan konaklama ve trigger'ın
    değiştirdiği oda durumu da geri alınır.
    """
    r = client.post(f"{API}/konaklamalar/{otelde_misafir}/check-out", json={"odeme_turu": "cek"},
                    headers=otel.resepsiyon_baslik)
    assert r.status_code == 400
    assert r.get_json()["hata"] == {"kod": "kural_ihlali", "mesaj": "Ödeme türü 'nakit' veya 'kart' olmalı"}

    durum = _durum(cur, otelde_misafir)
    assert (durum["acik"], durum["oda"], durum["rez"], durum["odeme_sayisi"]) == (True, "dolu", "onayli", 0)
    odalar = client.get(API + "/odalar", headers=otel.resepsiyon_baslik).get_json()
    assert next(o for o in odalar if o["oda_no"] == "PY-201")["durum"] == "dolu"


def test_check_out_olmayan_konaklama_404_ve_eksik_alan_400(client, otel):
    r = client.post(f"{API}/konaklamalar/123456789/check-out", json={"odeme_turu": "kart"}, headers=otel.resepsiyon_baslik)
    assert r.status_code == 404
    r = client.post(f"{API}/konaklamalar/123456789/check-out", json={}, headers=otel.resepsiyon_baslik)
    assert r.status_code == 400


def test_misafir_check_out_yapamaz(client, otel, otelde_misafir):
    r = client.post(f"{API}/konaklamalar/{otelde_misafir}/check-out", json={"odeme_turu": "kart"}, headers=otel.ayse_baslik)
    assert r.status_code == 403


# --------------------------------------------------------------------- temizlik (trigger 008)

@pytest.fixture
def kat_gorevlisi(cur):
    """Aktif (99102) ve pasif (99103) iki kat görevlisi; id'yi döndürür."""
    cur.execute("""INSERT INTO Personel (id, ad, soyad, gorev, aktif) VALUES
                   (99102, 'Murat', 'Py', 'kat_gorevlisi', TRUE),
                   (99103, 'Pasif', 'Py', 'kat_gorevlisi', FALSE)""")
    return 99102


def _oda_durumu(cur, oda_id):
    cur.execute("SELECT durum FROM Oda WHERE id = %s", (oda_id,))
    return cur.fetchone()["durum"]


def test_kat_gorevlileri_yalnizca_aktifler(client, otel, kat_gorevlisi):
    r = client.get(API + "/kat-gorevlileri", headers=otel.resepsiyon_baslik)
    assert r.status_code == 200
    idler = {p["id"] for p in r.get_json()}
    assert 99102 in idler and 99103 not in idler and otel.resepsiyon_personel not in idler
    assert client.get(API + "/kat-gorevlileri", headers=otel.ayse_baslik).status_code == 403


def test_check_out_sonrasi_temizlik_odayi_bosaltir(client, cur, otel, otelde_misafir, kat_gorevlisi):
    """Oda yaşam döngüsü: dolu -> (check-out) temizlikte -> (temizlik kaydı) bos -> tekrar kiralanabilir."""
    client.post(f"{API}/konaklamalar/{otelde_misafir}/check-out", json={"odeme_turu": "kart"},
                headers=otel.resepsiyon_baslik)
    assert _oda_durumu(cur, otel.oda201) == "temizlikte"

    r = client.post(f"{API}/odalar/{otel.oda201}/temizlik", json={"personel_id": kat_gorevlisi},
                    headers=otel.resepsiyon_baslik)
    assert r.status_code == 201
    govde = r.get_json()
    assert govde["onceki_durum"] == "temizlikte" and govde["oda"]["durum"] == "bos"
    assert govde["temizlik"]["durum"] == "temizlendi" and govde["temizlik"]["personel_id"] == kat_gorevlisi
    assert _oda_durumu(cur, otel.oda201) == "bos"

    odalar = client.get(API + "/odalar", headers=otel.resepsiyon_baslik).get_json()
    oda = next(o for o in odalar if o["oda_no"] == "PY-201")
    assert oda["son_temizleyen"] == "Murat Py"                     # vw_oda_durumu son temizliği gösterir


def test_bakima_alma_ve_kontrol_bekliyor(client, cur, otel, kat_gorevlisi):
    adres = f"{API}/odalar/{otel.oda101}/temizlik"
    r = client.post(adres, json={"personel_id": kat_gorevlisi, "durum": "bakimda"}, headers=otel.yonetici_baslik)
    assert r.status_code == 201 and _oda_durumu(cur, otel.oda101) == "bakimda"
    r = client.post(adres, json={"personel_id": kat_gorevlisi, "durum": "kontrol_bekliyor"}, headers=otel.resepsiyon_baslik)
    assert r.status_code == 201 and _oda_durumu(cur, otel.oda101) == "bakimda"     # durum değişmez
    r = client.post(adres, json={"personel_id": kat_gorevlisi, "durum": "temizlendi"}, headers=otel.resepsiyon_baslik)
    assert r.status_code == 201 and _oda_durumu(cur, otel.oda101) == "bos"


def test_dolu_oda_temizlik_kurallari(client, cur, otel, otelde_misafir, kat_gorevlisi):
    adres = f"{API}/odalar/{otel.oda201}/temizlik"
    r = client.post(adres, json={"personel_id": kat_gorevlisi, "durum": "bakimda"}, headers=otel.resepsiyon_baslik)
    assert r.status_code == 409 and r.get_json()["hata"]["kod"] == "gecersiz_durum"
    # Misafir içerideyken günlük temizlik kaydedilir ama oda boşalmaz
    r = client.post(adres, json={"personel_id": kat_gorevlisi}, headers=otel.resepsiyon_baslik)
    assert r.status_code == 201 and _oda_durumu(cur, otel.oda201) == "dolu"


@pytest.mark.parametrize("govde, durum", [
    ({}, 400),                                         # personel_id eksik
    ({"personel_id": 99102, "durum": "kirli"}, 400),   # geçersiz durum
    ({"personel_id": 99103}, 400),                     # pasif kat görevlisi
    ({"personel_id": 99101}, 400),                     # kat görevlisi değil (resepsiyon)
])
def test_temizlik_hatali_istekler_400(client, otel, kat_gorevlisi, govde, durum):
    r = client.post(f"{API}/odalar/{otel.oda101}/temizlik", json=govde, headers=otel.resepsiyon_baslik)
    assert r.status_code == durum


def test_temizlik_yetki_ve_olmayan_oda(client, otel, kat_gorevlisi):
    adres = f"{API}/odalar/{otel.oda101}/temizlik"
    assert client.post(adres, json={"personel_id": kat_gorevlisi}, headers=otel.ayse_baslik).status_code == 403
    assert client.post(adres, json={"personel_id": kat_gorevlisi}).status_code == 401
    r = client.post(f"{API}/odalar/123456789/temizlik", json={"personel_id": kat_gorevlisi}, headers=otel.resepsiyon_baslik)
    assert r.status_code == 404
