"""errors.py: veritabanı ve uygulama hatalarının HTTP yanıtlarına çevrilmesi."""
import pytest


def _sql(client, sql):
    return client.post("/_test/sql", json={"sql": sql})


@pytest.fixture
def ornek_veri(cur):
    """Bir oda tipi, oda, misafir ve 10-15 Ocak 2031 rezervasyonu."""
    cur.execute("INSERT INTO OdaTipi (id, tip_adi, kapasite, temel_fiyat) VALUES (99001, 'pytest_tip', 2, 100)")
    cur.execute("INSERT INTO Oda (id, oda_no, kat, oda_tipi_id) VALUES (99001, 'PY-101', 1, 99001)")
    cur.execute("""INSERT INTO Misafir (id, ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
                   VALUES (99001, 'Py', 'Test', 'PY99001', '1', 'py99001@example.com', '1990-01-01')""")
    cur.execute("""INSERT INTO Rezervasyon (id, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                   VALUES (99001, 99001, 99001, '2031-01-10', '2031-01-15', 1)""")


def test_cakisan_rezervasyon_409_ve_trigger_mesaji(client, ornek_veri):
    r = _sql(client, """INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                        VALUES (99001, 99001, '2031-01-12', '2031-01-14', 1)""")
    assert r.status_code == 409
    hata = r.get_json()["hata"]
    assert hata["kod"] == "cakisma"
    assert hata["mesaj"].startswith("Rezervasyon çakışması")


def test_kapasite_asimi_400(client, ornek_veri):
    r = _sql(client, """INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                        VALUES (99001, 99001, '2031-02-01', '2031-02-02', 5)""")
    assert r.status_code == 400
    assert r.get_json()["hata"]["mesaj"].startswith("Kapasite aşımı")


def test_tekrarlanan_eposta_409(client, ornek_veri):
    r = _sql(client, """INSERT INTO Misafir (ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
                        VALUES ('A', 'B', 'PYX000001', '1', 'py99001@example.com', '1990-01-01')""")
    assert r.status_code == 409
    assert r.get_json()["hata"] == {"kod": "kayit_zaten_var", "mesaj": "Bu e-posta adresi zaten kayıtlı"}


def test_veritabani_kimlik_no_kisiti_400(client):
    """API doğrulaması atlansa bile veritabanındaki CHECK kısıtı geçersiz TC'yi reddeder."""
    r = _sql(client, """INSERT INTO Misafir (ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
                        VALUES ('A', 'B', '11111111111', '1', 'kimlik@example.com', '1990-01-01')""")
    assert r.status_code == 400
    assert r.get_json()["hata"] == {"kod": "kural_ihlali", "mesaj": "Geçersiz TC kimlik veya pasaport numarası"}


def test_not_null_eksik_alan_adini_bildirir(client, ornek_veri):
    r = _sql(client, "INSERT INTO Konaklama (rezervasyon_id, islemi_yapan_personel_id) VALUES (99001, NULL)")
    assert r.status_code == 400
    assert r.get_json()["hata"] == {"kod": "eksik_alan", "mesaj": "Zorunlu alan eksik: islemi_yapan_personel_id"}


def test_check_kisiti_400(client, ornek_veri):
    r = _sql(client, "UPDATE Oda SET durum = 'yok_boyle' WHERE id = 99001")
    assert r.status_code == 400
    assert r.get_json()["hata"] == {"kod": "kural_ihlali", "mesaj": "Geçersiz değer (oda_durum_check)"}


def test_kullanilan_kayit_silinemez_409(client, ornek_veri):
    r = _sql(client, "DELETE FROM Oda WHERE id = 99001")
    assert r.status_code == 409
    assert r.get_json()["hata"] == {"kod": "kayit_kullaniliyor",
                                    "mesaj": "Bu odanın rezervasyonları olduğu için silinemez"}


def test_ayni_yabanci_anahtar_eklemede_farkli_mesaj(client, ornek_veri):
    """rezervasyon_oda_id_fkey: silmede 'kullanılıyor', eklemede 'böyle bir oda yok'."""
    r = _sql(client, """INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                        VALUES (99001, 123456789, '2031-03-01', '2031-03-02', 1)""")
    assert r.status_code == 400
    assert r.get_json()["hata"]["mesaj"] == "Böyle bir oda yok"


def test_var_olmayan_iliskili_kayit_400(client, ornek_veri):
    r = _sql(client, "INSERT INTO Oda (oda_no, kat, oda_tipi_id) VALUES ('PY-X', 1, 123456789)")
    assert r.status_code == 400
    assert r.get_json()["hata"]["kod"] == "iliskili_kayit"


def test_prosedur_kayit_yok_404(client):
    r = _sql(client, "CALL sp_konaklama_tutari(123456789, NULL, NULL, NULL, NULL, NULL)")
    assert r.status_code == 404
    assert r.get_json()["hata"] == {"kod": "bulunamadi", "mesaj": "Konaklama bulunamadı: #123456789"}


def test_prosedur_gecersiz_parametre_400(client):
    r = _sql(client, "CALL sp_aylik_rapor(2031, 13, NULL, NULL, NULL, NULL, NULL, NULL)")
    assert r.status_code == 400
    assert r.get_json()["hata"]["kod"] == "gecersiz_parametre"


def test_55000_is_kurali_hatasi_503_degil_409(client):
    """psycopg2 55000'i OperationalError sınıfına koyar; bağlantı hatası (503) sanılmamalı."""
    r = _sql(client, """DO $$ BEGIN RAISE EXCEPTION 'Zaten yapılmış'
                        USING ERRCODE = 'object_not_in_prerequisite_state'; END $$""")
    assert r.status_code == 409
    assert r.get_json()["hata"] == {"kod": "gecersiz_durum", "mesaj": "Zaten yapılmış"}


def test_kodu_olmayan_bilinmeyen_veritabani_hatasi_500(client):
    r = _sql(client, "SELECT * FROM boyle_bir_tablo_yok")   # 42P01: eşleme tablosunda yok
    assert r.status_code == 500
    assert r.get_json()["hata"]["kod"] == "sunucu_hatasi"


def test_hatali_istekte_veri_degismez(client, cur, ornek_veri):
    """Reddedilen istek transaction'ı geri alır: aynı SQL içindeki ilk komut da kalıcı olmaz."""
    r = _sql(client, """UPDATE Oda SET kat = 9 WHERE id = 99001;
                        INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                        VALUES (99001, 99001, '2031-01-12', '2031-01-14', 1)""")
    assert r.status_code == 409
    cur.execute("SELECT kat FROM Oda WHERE id = 99001")
    assert cur.fetchone()["kat"] == 1


def test_api_hatasi_kendi_durumuyla_doner(client):
    r = client.get("/_test/api-hatasi")
    assert r.status_code == 403
    assert r.get_json() == {"hata": {"kod": "yetkisiz", "mesaj": "Bu rezervasyon size ait değil"}}


def test_beklenmeyen_hata_ayrinti_sizdirmaz(client):
    r = client.get("/_test/beklenmeyen")
    assert r.status_code == 500
    assert r.get_json() == {"hata": {"kod": "sunucu_hatasi", "mesaj": "Beklenmeyen bir hata oluştu"}}
    assert "GIZLI" not in r.get_data(as_text=True)


def test_olmayan_adres_404_json(client):
    r = client.get("/api/olmayan-adres")
    assert r.status_code == 404
    assert r.get_json()["hata"] == {"kod": "bulunamadi", "mesaj": "İstenen adres bulunamadı"}


def test_yanlis_yontem_405_json(client):
    r = client.delete("/api/db-test")
    assert r.status_code == 405
    assert r.get_json()["hata"]["kod"] == "yontem_desteklenmiyor"
