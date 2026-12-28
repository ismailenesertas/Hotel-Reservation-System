"""Rezervasyon tablosu sorguları."""
from app.entities.rezervasyon import Rezervasyon

_SUTUNLAR = "id, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi, durum, olusturma_tarihi"


def ekle(cur, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi):
    """
    Çakışma (trigger 005) ve kapasite (trigger 006) kuralları bu INSERT sırasında
    veritabanında kontrol edilir; ihlalde psycopg2 hatası yukarı iletilir.
    """
    cur.execute(
        f"""INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING {_SUTUNLAR}""",
        (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi),
    )
    return Rezervasyon.satirdan(cur.fetchone())


def kilitle(cur, rezervasyon_id):
    """Satırı FOR UPDATE ile kilitleyerek getirir (iptal / check-in gibi durum değişiklikleri için)."""
    cur.execute(f"SELECT {_SUTUNLAR} FROM Rezervasyon WHERE id = %s FOR UPDATE", (rezervasyon_id,))
    satir = cur.fetchone()
    return Rezervasyon.satirdan(satir) if satir else None


def konaklamasi_var_mi(cur, rezervasyon_id):
    cur.execute("SELECT EXISTS (SELECT 1 FROM Konaklama WHERE rezervasyon_id = %s) AS var", (rezervasyon_id,))
    return cur.fetchone()["var"]


def durum_guncelle(cur, rezervasyon_id, durum):
    cur.execute(f"UPDATE Rezervasyon SET durum = %s WHERE id = %s RETURNING {_SUTUNLAR}", (durum, rezervasyon_id))
    return Rezervasyon.satirdan(cur.fetchone())


def tahmini_tutar(cur, rezervasyon_id):
    """Konaklanacak gecelerin sezon fiyatlı toplamı (yardımcı fonksiyon fn_oda_tutari)."""
    cur.execute(
        """SELECT fn_oda_tutari(o.oda_tipi_id, r.giris_tarihi, r.cikis_tarihi) AS tutar
             FROM Rezervasyon r JOIN Oda o ON o.id = r.oda_id
            WHERE r.id = %s""",
        (rezervasyon_id,),
    )
    return cur.fetchone()["tutar"]


def bildirim_bilgisi(cur, rezervasyon_id):
    """Onay e-postasında yer alan bilgiler (misafir, oda, tarihler, sezon fiyatlı tutar)."""
    cur.execute(
        """SELECT r.id, m.ad, m.soyad, m.eposta, o.oda_no, ot.tip_adi,
                  r.giris_tarihi, r.cikis_tarihi, r.kisi_sayisi,
                  fn_oda_tutari(o.oda_tipi_id, r.giris_tarihi, r.cikis_tarihi) AS tutar
             FROM Rezervasyon r
             JOIN Misafir m  ON m.id = r.misafir_id
             JOIN Oda o      ON o.id = r.oda_id
             JOIN OdaTipi ot ON ot.id = o.oda_tipi_id
            WHERE r.id = %s""",
        (rezervasyon_id,),
    )
    return cur.fetchone()


def bugunun_hareketleri(cur, hareket=None):
    """Şartname View 1: vw_bugun_giris_cikis (bugün giriş / çıkış yapacak misafirler)."""
    cur.execute(
        """SELECT * FROM vw_bugun_giris_cikis
            WHERE %(hareket)s::text IS NULL OR hareket = %(hareket)s
            ORDER BY hareket, oda_no""",
        {"hareket": hareket},
    )
    return cur.fetchall()


def yaklasan_rezervasyonlar(cur, durum=None):
    """Çıkış tarihi bugün veya sonrası olan rezervasyonlar (resepsiyon listesi)."""
    cur.execute(
        """SELECT r.id, r.giris_tarihi, r.cikis_tarihi, r.kisi_sayisi, r.durum,
                  m.id AS misafir_id, m.ad || ' ' || m.soyad AS misafir_adi, m.telefon,
                  o.oda_no, ot.tip_adi AS oda_tipi, (k.id IS NOT NULL) AS check_in_yapildi
             FROM Rezervasyon r
             JOIN Misafir m  ON m.id = r.misafir_id
             JOIN Oda o      ON o.id = r.oda_id
             JOIN OdaTipi ot ON ot.id = o.oda_tipi_id
             LEFT JOIN Konaklama k ON k.rezervasyon_id = r.id
            WHERE r.cikis_tarihi >= CURRENT_DATE
              AND (%(durum)s::text IS NULL OR r.durum = %(durum)s)
            ORDER BY r.giris_tarihi, o.oda_no
            LIMIT 500""",
        {"durum": durum},
    )
    return cur.fetchall()


def misafir_rezervasyonlari(cur, misafir_id):
    """Misafirin bütün rezervasyonları; oda bilgisi, tahmini tutar ve check-in durumu ile."""
    cur.execute(
        """SELECT r.id, r.oda_id, o.oda_no, ot.tip_adi AS oda_tipi,
                  r.giris_tarihi, r.cikis_tarihi, (r.cikis_tarihi - r.giris_tarihi) AS gece_sayisi,
                  r.kisi_sayisi, r.durum, r.olusturma_tarihi,
                  fn_oda_tutari(o.oda_tipi_id, r.giris_tarihi, r.cikis_tarihi) AS tahmini_tutar,
                  (k.id IS NOT NULL) AS check_in_yapildi
             FROM Rezervasyon r
             JOIN Oda o      ON o.id = r.oda_id
             JOIN OdaTipi ot ON ot.id = o.oda_tipi_id
             LEFT JOIN Konaklama k ON k.rezervasyon_id = r.id
            WHERE r.misafir_id = %s
            ORDER BY r.giris_tarihi DESC, r.id DESC""",
        (misafir_id,),
    )
    return cur.fetchall()
