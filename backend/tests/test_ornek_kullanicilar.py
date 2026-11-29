"""scripts/ornek_kullanicilar.py: örnek hesapların oluşturulması."""
import pytest

from scripts.ornek_kullanicilar import ornek_kullanicilari_olustur

PAROLA = "Demo.Parola123"


@pytest.fixture
def seed_benzeri_kisiler(cur):
    """seed.sql'deki gibi personel ve misafir01-05 kayıtları (yalnızca bu test transaction'ında)."""
    cur.execute("""INSERT INTO Personel (ad, soyad, gorev) VALUES
                   ('Elif', 'Yılmaz', 'yonetici'), ('Selin', 'Kaya', 'resepsiyon'),
                   ('Emre', 'Çelik', 'resepsiyon'), ('Ayten', 'Arslan', 'kat_gorevlisi')""")
    for i in range(1, 6):
        cur.execute("""INSERT INTO Misafir (ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
                       VALUES ('M', 'Test', %s, '1', %s, '1990-01-01')""",
                    (f"PYORN{i}", f"misafir{i:02d}@example.com"))


def test_hesaplar_olusturulur_ve_giris_yapilabilir(client, cur, seed_benzeri_kisiler):
    sonuc = ornek_kullanicilari_olustur(cur, PAROLA)
    assert [(ad, durum) for ad, _rol, durum in sonuc] == [
        ("yonetici", "eklendi"), ("resepsiyon1", "eklendi"), ("resepsiyon2", "eklendi"),
        ("misafir01", "eklendi"), ("misafir02", "eklendi"), ("misafir03", "eklendi"),
        ("misafir04", "eklendi"), ("misafir05", "eklendi"),
    ]

    r = client.post("/api/auth/giris", json={"kullanici_adi": "yonetici", "sifre": PAROLA})
    assert r.status_code == 200 and r.get_json()["kullanici"]["rol"] == "yonetici"
    r = client.post("/api/auth/giris", json={"kullanici_adi": "misafir03", "sifre": PAROLA})
    assert r.status_code == 200 and r.get_json()["kullanici"]["misafir_id"] is not None


def test_tekrar_calistirmak_guvenli(cur, seed_benzeri_kisiler):
    ornek_kullanicilari_olustur(cur, PAROLA)
    ikinci = ornek_kullanicilari_olustur(cur, PAROLA)
    assert {durum for _ad, _rol, durum in ikinci} == {"zaten var"}
    cur.execute("SELECT count(*) AS n FROM Kullanici")
    assert cur.fetchone()["n"] == 8


def test_kisi_yoksa_atlanir(cur):
    sonuc = ornek_kullanicilari_olustur(cur, PAROLA)
    assert all(durum.startswith("bağlanacak kişi yok") for _ad, _rol, durum in sonuc)
