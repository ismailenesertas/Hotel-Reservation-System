"""Misafir tablosu sorguları."""
from app.entities.misafir import Misafir

_SUTUNLAR = "id, ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi, kayit_tarihi"


def ekle(cur, ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi):
    cur.execute(
        f"""INSERT INTO Misafir (ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING {_SUTUNLAR}""",
        (ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi),
    )
    return Misafir.satirdan(cur.fetchone())


def id_ile_bul(cur, misafir_id):
    cur.execute(f"SELECT {_SUTUNLAR} FROM Misafir WHERE id = %s", (misafir_id,))
    satir = cur.fetchone()
    return Misafir.satirdan(satir) if satir else None
