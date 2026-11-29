"""transaction() yöneticisinin commit / rollback davranışı."""
import psycopg2
import pytest

from app.utils.db import transaction


def _oda_tipi_ekle(cur, ad="pytest_tip"):
    cur.execute(
        "INSERT INTO OdaTipi (tip_adi, kapasite, temel_fiyat) VALUES (%s, 2, 100) RETURNING id", (ad,)
    )
    return cur.fetchone()["id"]


def test_hatasiz_blok_kalici_olur(app, db, cur):
    with app.app_context():
        with transaction() as c:
            tip_id = _oda_tipi_ekle(c)
    cur.execute("SELECT tip_adi FROM OdaTipi WHERE id = %s", (tip_id,))
    assert cur.fetchone()["tip_adi"] == "pytest_tip"


def test_python_hatasinda_geri_alinir(app, db, cur):
    with app.app_context():
        with pytest.raises(ValueError):
            with transaction() as c:
                _oda_tipi_ekle(c)
                raise ValueError("bilerek")
    cur.execute("SELECT count(*) AS n FROM OdaTipi WHERE tip_adi = 'pytest_tip'")
    assert cur.fetchone()["n"] == 0


def test_veritabani_hatasinda_onceki_adimlar_da_geri_alinir(app, db, cur):
    with app.app_context():
        with pytest.raises(psycopg2.Error) as hata:
            with transaction() as c:
                _oda_tipi_ekle(c, "pytest_ilk")
                c.execute("INSERT INTO OdaTipi (tip_adi, kapasite, temel_fiyat) VALUES ('pytest_ikinci', 0, 100)")
    assert hata.value.pgcode == "23514"   # kapasite CHECK
    cur.execute("SELECT count(*) AS n FROM OdaTipi WHERE tip_adi LIKE 'pytest_%'")
    assert cur.fetchone()["n"] == 0


def test_kullanici_id_islem_loguna_yazilir(app, db, cur):
    tip_id = _oda_tipi_ekle(cur)
    cur.execute("INSERT INTO Oda (oda_no, kat, oda_tipi_id) VALUES ('PY-1', 1, %s) RETURNING id", (tip_id,))
    oda_id = cur.fetchone()["id"]
    cur.execute("""INSERT INTO Misafir (ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
                   VALUES ('Py', 'Test', 'PY000001', '1', 'py1@example.com', '1990-01-01') RETURNING id""")
    misafir_id = cur.fetchone()["id"]

    with app.app_context():
        with transaction(kullanici_id=42) as c:
            c.execute("""INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
                         VALUES (%s, %s, '2031-01-01', '2031-01-03', 1)""", (misafir_id, oda_id))
        with transaction() as c:
            c.execute("SELECT current_setting('app.kullanici_id', true) AS k")
            sonraki_ayar = c.fetchone()["k"]

    cur.execute("SELECT aciklama FROM IslemLog ORDER BY id DESC LIMIT 1")
    assert cur.fetchone()["aciklama"] == "Kullanıcı: 42"
    assert sonraki_ayar == ""   # kullanıcı bilgisi sonraki işleme taşınmaz
