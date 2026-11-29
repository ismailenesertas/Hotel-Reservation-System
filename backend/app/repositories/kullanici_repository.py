"""Kullanici tablosu sorguları."""
from app.entities.kullanici import Kullanici

_SUTUNLAR = "k.id, k.kullanici_adi, k.rol, k.misafir_id, k.personel_id"


def giris_bilgisi(cur, kullanici_adi):
    """
    Giriş kontrolü için hesap + parola hash'i + (varsa) personelin aktiflik durumu.
    Hash yalnızca bu fonksiyondan döner ve yalnızca auth_service kullanır.
    """
    cur.execute(
        f"""SELECT {_SUTUNLAR}, k.sifre_hash, p.aktif AS personel_aktif
              FROM Kullanici k
              LEFT JOIN Personel p ON p.id = k.personel_id
             WHERE k.kullanici_adi = %s""",
        (kullanici_adi,),
    )
    return cur.fetchone()


def id_ile_bul(cur, kullanici_id):
    cur.execute(f"SELECT {_SUTUNLAR} FROM Kullanici k WHERE k.id = %s", (kullanici_id,))
    satir = cur.fetchone()
    return Kullanici.satirdan(satir) if satir else None


def ekle(cur, kullanici_adi, sifre_hash, rol, misafir_id=None, personel_id=None):
    cur.execute(
        """INSERT INTO Kullanici (kullanici_adi, sifre_hash, rol, misafir_id, personel_id)
           VALUES (%s, %s, %s, %s, %s)
           RETURNING id, kullanici_adi, rol, misafir_id, personel_id""",
        (kullanici_adi, sifre_hash, rol, misafir_id, personel_id),
    )
    return Kullanici.satirdan(cur.fetchone())
