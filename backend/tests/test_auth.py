"""Kayıt, giriş ve /api/auth/ben uç noktaları."""
import pytest
from werkzeug.security import generate_password_hash

from app.repositories import kullanici_repository

GECERLI_KAYIT = {
    "kullanici_adi": "pytest_ayse",
    "sifre": "Guclu.Parola1",
    "ad": "Ayşe",
    "soyad": "Yılmaz",
    "tc_pasaport_no": "PYA0000001",
    "telefon": "05321112233",
    "eposta": "Pytest.Ayse@Example.com",
    "dogum_tarihi": "1995-04-12",
}


def _kayit(client, **degisiklik):
    return client.post("/api/auth/kayit", json={**GECERLI_KAYIT, **degisiklik})


# --------------------------------------------------------------------------- kayıt

def test_kayit_basarili_token_ve_kayitlar(client, cur):
    r = _kayit(client)
    assert r.status_code == 201
    govde = r.get_json()
    assert govde["token_type"] == "Bearer" and govde["access_token"]
    assert govde["kullanici"]["rol"] == "misafir"
    assert govde["misafir"]["eposta"] == "pytest.ayse@example.com"   # küçük harfe çevrildi
    assert govde["misafir"]["dogum_tarihi"] == "1995-04-12"          # ISO tarih

    cur.execute("SELECT sifre_hash FROM Kullanici WHERE kullanici_adi = 'pytest_ayse'")
    sifre_hash = cur.fetchone()["sifre_hash"]
    assert "Guclu.Parola1" not in sifre_hash and sifre_hash.startswith("scrypt:")
    assert "sifre_hash" not in r.get_data(as_text=True)


def test_tc_ile_kayit_yanitta_maskeli_veritabaninda_tam(client, cur):
    r = _kayit(client, tc_pasaport_no="123 456 789 50")
    assert r.status_code == 201
    assert r.get_json()["misafir"]["tc_pasaport_no"] == "123******50"
    assert "12345678950" not in r.get_data(as_text=True)

    token = r.get_json()["access_token"]
    ben = client.get("/api/auth/ben", headers={"Authorization": f"Bearer {token}"})
    assert ben.get_json()["misafir"]["tc_pasaport_no"] == "123******50"

    cur.execute("SELECT tc_pasaport_no FROM Misafir WHERE eposta = 'pytest.ayse@example.com'")
    assert cur.fetchone()["tc_pasaport_no"] == "12345678950"      # veritabanında tam hali


@pytest.mark.parametrize("no,beklenen", [
    ("12345678901", "Geçersiz TC kimlik numarası"),
    ("AB-123", "Geçersiz pasaport numarası"),
])
def test_gecersiz_kimlik_no_ile_kayit_400(client, no, beklenen):
    r = _kayit(client, tc_pasaport_no=no)
    assert r.status_code == 400
    assert r.get_json()["hata"]["mesaj"].startswith(beklenen)


def test_kayit_sonrasi_token_ile_ben(client):
    token = _kayit(client).get_json()["access_token"]
    r = client.get("/api/auth/ben", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.get_json()["kullanici"]["kullanici_adi"] == "pytest_ayse"
    assert r.get_json()["misafir"]["ad"] == "Ayşe"


def test_ayni_eposta_409(client):
    assert _kayit(client).status_code == 201
    r = _kayit(client, kullanici_adi="pytest_baska", tc_pasaport_no="PYA0000002")
    assert r.status_code == 409
    assert r.get_json()["hata"]["mesaj"] == "Bu e-posta adresi zaten kayıtlı"


def test_alinmis_kullanici_adi_409_ve_misafir_kaydi_geri_alinir(client, cur):
    """Transaction: kullanıcı INSERT'i başarısız olursa aynı istekteki misafir INSERT'i de geri alınır."""
    assert _kayit(client).status_code == 201
    r = _kayit(client, eposta="yeni@example.com", tc_pasaport_no="PYA0000003")
    assert r.status_code == 409
    assert r.get_json()["hata"]["mesaj"] == "Bu kullanıcı adı alınmış"
    cur.execute("SELECT count(*) AS n FROM Misafir WHERE eposta = 'yeni@example.com'")
    assert cur.fetchone()["n"] == 0


@pytest.mark.parametrize("degisiklik,beklenen", [
    ({"sifre": "kisa"}, "en az 8"),
    ({"eposta": "gecersiz"}, "e-posta"),
    ({"kullanici_adi": "a b"}, "kullanici_adi"),
    ({"dogum_tarihi": "2999-01-01"}, "gelecekte olamaz"),
    ({"dogum_tarihi": "12.04.1995"}, "YYYY-AA-GG"),
    ({"ad": ""}, "Eksik alanlar: ad"),
])
def test_kayit_dogrulama_400(client, degisiklik, beklenen):
    r = _kayit(client, **degisiklik)
    assert r.status_code == 400
    assert beklenen in r.get_json()["hata"]["mesaj"]


def test_kayit_json_olmayan_govde_400(client):
    r = client.post("/api/auth/kayit", data="kullanici_adi=x", content_type="application/x-www-form-urlencoded")
    assert r.status_code == 400
    assert r.get_json()["hata"]["kod"] == "gecersiz_istek"


# --------------------------------------------------------------------------- giriş

def test_giris_basarili(client):
    _kayit(client)
    r = client.post("/api/auth/giris", json={"kullanici_adi": "pytest_ayse", "sifre": "Guclu.Parola1"})
    assert r.status_code == 200
    assert r.get_json()["kullanici"]["rol"] == "misafir"
    token = r.get_json()["access_token"]
    assert client.get("/api/auth/ben", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_yanlis_parola_ve_olmayan_kullanici_ayni_mesaj(client):
    _kayit(client)
    yanlis_parola = client.post("/api/auth/giris", json={"kullanici_adi": "pytest_ayse", "sifre": "yanlis-parola"})
    olmayan = client.post("/api/auth/giris", json={"kullanici_adi": "boyle_biri_yok", "sifre": "Guclu.Parola1"})
    assert yanlis_parola.status_code == olmayan.status_code == 401
    assert yanlis_parola.get_json() == olmayan.get_json() == {
        "hata": {"kod": "giris_basarisiz", "mesaj": "Kullanıcı adı veya parola hatalı"}}


def _personel_hesabi(cur, kullanici_adi, rol, aktif):
    cur.execute("INSERT INTO Personel (ad, soyad, gorev, aktif) VALUES ('P', 'Test', %s, %s) RETURNING id",
                (rol, aktif))
    personel_id = cur.fetchone()["id"]
    kullanici_repository.ekle(cur, kullanici_adi, generate_password_hash("Personel.Parola1"), rol,
                              personel_id=personel_id)
    return personel_id


def test_personel_girisi_token_rol_ve_personel_id(client, cur):
    personel_id = _personel_hesabi(cur, "pytest_resepsiyon", "resepsiyon", True)
    r = client.post("/api/auth/giris", json={"kullanici_adi": "pytest_resepsiyon", "sifre": "Personel.Parola1"})
    assert r.status_code == 200
    k = r.get_json()["kullanici"]
    assert (k["rol"], k["personel_id"], k["misafir_id"]) == ("resepsiyon", personel_id, None)


def test_pasif_personel_giris_yapamaz_403(client, cur):
    _personel_hesabi(cur, "pytest_eski", "resepsiyon", False)
    r = client.post("/api/auth/giris", json={"kullanici_adi": "pytest_eski", "sifre": "Personel.Parola1"})
    assert r.status_code == 403
    assert r.get_json()["hata"]["kod"] == "hesap_pasif"


def test_giris_eksik_alan_400(client):
    r = client.post("/api/auth/giris", json={"kullanici_adi": "x"})
    assert r.status_code == 400
    assert r.get_json()["hata"]["mesaj"] == "Eksik alanlar: sifre"


# --------------------------------------------------------------------------- ben

def test_ben_token_olmadan_401(client):
    assert client.get("/api/auth/ben").status_code == 401


def test_ben_silinmis_hesap_401(client, token_baslik):
    r = client.get("/api/auth/ben", headers=token_baslik("misafir", kullanici_id=987654321))
    assert r.status_code == 401
    assert r.get_json()["hata"]["mesaj"] == "Hesap bulunamadı"
