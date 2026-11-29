"""Konaklama tablosu sorguları, ek hizmetler ve konaklama prosedürleri."""
from app.entities.konaklama import Konaklama

_SUTUNLAR = "id, rezervasyon_id, gercek_giris_zamani, gercek_cikis_zamani, islemi_yapan_personel_id"


def ekle(cur, rezervasyon_id, personel_id):
    """Check-in: Konaklama satırı eklenir; trigger 007 odayı 'dolu' yapar."""
    cur.execute(
        f"""INSERT INTO Konaklama (rezervasyon_id, islemi_yapan_personel_id)
            VALUES (%s, %s) RETURNING {_SUTUNLAR}""",
        (rezervasyon_id, personel_id),
    )
    return Konaklama.satirdan(cur.fetchone())


_OZET_SORGUSU = """
    SELECT k.id AS konaklama_id, r.id AS rezervasyon_id, o.oda_no, ot.tip_adi AS oda_tipi,
           m.ad || ' ' || m.soyad AS misafir_adi, m.telefon,
           r.giris_tarihi, r.cikis_tarihi, r.kisi_sayisi,
           k.gercek_giris_zamani, k.gercek_cikis_zamani,
           CASE WHEN k.gercek_cikis_zamani IS NULL THEN 'devam_ediyor' ELSE 'tamamlandi' END AS durum
      FROM Konaklama k
      JOIN Rezervasyon r ON r.id = k.rezervasyon_id
      JOIN Misafir m     ON m.id = r.misafir_id
      JOIN Oda o         ON o.id = r.oda_id
      JOIN OdaTipi ot    ON ot.id = o.oda_tipi_id
"""


def acik_konaklamalar(cur):
    """Şu an otelde kalanlar (check-in yapılmış, check-out yapılmamış), çıkış tarihine göre."""
    cur.execute(_OZET_SORGUSU + " WHERE k.gercek_cikis_zamani IS NULL ORDER BY r.cikis_tarihi, o.oda_no")
    return cur.fetchall()


def ozet(cur, konaklama_id):
    cur.execute(_OZET_SORGUSU + " WHERE k.id = %s", (konaklama_id,))
    return cur.fetchone()


def kilitle(cur, konaklama_id):
    cur.execute(f"SELECT {_SUTUNLAR} FROM Konaklama WHERE id = %s FOR UPDATE", (konaklama_id,))
    satir = cur.fetchone()
    return Konaklama.satirdan(satir) if satir else None


def hizmet_ekle(cur, konaklama_id, hizmet_id, adet):
    cur.execute(
        """INSERT INTO KonaklamaHizmeti (konaklama_id, hizmet_id, adet)
           VALUES (%s, %s, %s) RETURNING id, konaklama_id, hizmet_id, adet, tarih""",
        (konaklama_id, hizmet_id, adet),
    )
    return cur.fetchone()


def hizmetler(cur, konaklama_id):
    """Konaklamaya yazılmış ek hizmetler (adet x birim fiyat)."""
    cur.execute(
        """SELECT kh.id, eh.hizmet_adi, kh.adet, eh.birim_fiyat,
                  kh.adet * eh.birim_fiyat AS tutar, kh.tarih
             FROM KonaklamaHizmeti kh
             JOIN EkHizmet eh ON eh.id = kh.hizmet_id
            WHERE kh.konaklama_id = %s
            ORDER BY kh.tarih, kh.id""",
        (konaklama_id,),
    )
    return cur.fetchall()


def misafir_konaklamalari(cur, misafir_id):
    """Misafirin bütün konaklamaları (devam eden ve tamamlanmış), en yeni önce."""
    cur.execute(
        """SELECT k.id AS konaklama_id, r.id AS rezervasyon_id, o.oda_no, ot.tip_adi AS oda_tipi,
                  r.giris_tarihi, r.cikis_tarihi, r.kisi_sayisi,
                  k.gercek_giris_zamani, k.gercek_cikis_zamani,
                  CASE WHEN k.gercek_cikis_zamani IS NULL THEN 'devam_ediyor' ELSE 'tamamlandi' END AS durum
             FROM Konaklama k
             JOIN Rezervasyon r ON r.id = k.rezervasyon_id
             JOIN Oda o         ON o.id = r.oda_id
             JOIN OdaTipi ot    ON ot.id = o.oda_tipi_id
            WHERE r.misafir_id = %s
            ORDER BY k.gercek_giris_zamani DESC""",
        (misafir_id,),
    )
    return cur.fetchall()


def tutar(cur, konaklama_id):
    """
    Şartname SP 2: sp_konaklama_tutari PROCEDURE'ünü çağırır.
    OUT parametrelerinin yerine NULL verilir; prosedür sonucu tek satır olarak döner.
    Konaklama yoksa prosedür P0002 hatası verir (API: 404).
    """
    cur.execute("CALL sp_konaklama_tutari(%s, NULL, NULL, NULL, NULL, NULL)", (konaklama_id,))
    s = cur.fetchone()
    return {
        "oda_tutari": s["p_oda_tutari"],
        "hizmet_tutari": s["p_hizmet_tutari"],
        "toplam": s["p_toplam"],
        "odenen": s["p_odenen"],
        "kalan": s["p_kalan"],
    }


def check_out(cur, konaklama_id, odeme_turu):
    """
    Şartname TRANSACTION: sp_checkout PROCEDURE'ünü çağırır (konaklamayı kapat +
    kalan ödemeyi kaydet + oda durumu + rezervasyonu tamamla). Herhangi bir adım
    hata verirse prosedürün yaptığı her şey, çağıran transaction ile birlikte
    geri alınır. Alınan ödeme tutarını döndürür.
    """
    cur.execute("CALL sp_checkout(%s, %s, NULL)", (konaklama_id, odeme_turu))
    return cur.fetchone()["p_alinan_odeme"]
