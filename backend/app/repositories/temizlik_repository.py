"""
Temizlik kayıtları (TemizlikKaydi) ve kat görevlileri.

TemizlikKaydi'na satır eklendiğinde oda durumunu veritabanındaki AFTER INSERT
tetikleyicisi (trg_temizlik_oda_durumu, migration 008) değiştirir:
    'temizlendi'       -> oda 'temizlikte' / 'bakimda' ise 'bos' olur
    'bakimda'          -> oda 'dolu' değilse 'bakimda' olur
    'kontrol_bekliyor' -> oda durumu değişmez
Bu yüzden burada Oda tablosuna UPDATE yazılmaz.
"""


def kat_gorevlileri(cur):
    """Temizlik kaydı için seçilebilecek aktif kat görevlileri."""
    cur.execute(
        """SELECT id, ad, soyad, ad || ' ' || soyad AS ad_soyad
             FROM Personel
            WHERE gorev = 'kat_gorevlisi' AND aktif
            ORDER BY ad, soyad""")
    return cur.fetchall()


def kat_gorevlisi_mi(cur, personel_id):
    """Personel aktif bir kat görevlisi mi?"""
    cur.execute("SELECT EXISTS (SELECT 1 FROM Personel WHERE id = %s AND gorev = 'kat_gorevlisi' AND aktif) AS var",
                (personel_id,))
    return cur.fetchone()["var"]


def ekle(cur, oda_id, personel_id, durum):
    cur.execute(
        """INSERT INTO TemizlikKaydi (oda_id, personel_id, durum)
           VALUES (%s, %s, %s)
           RETURNING id, oda_id, personel_id, tarih, durum""",
        (oda_id, personel_id, durum))
    return cur.fetchone()


def oda_durumu(cur, oda_id):
    """Tetikleyici çalıştıktan sonra odanın güncel durumu (aynı transaction içinde)."""
    cur.execute("SELECT id AS oda_id, oda_no, durum FROM Oda WHERE id = %s", (oda_id,))
    return cur.fetchone()
