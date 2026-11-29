"""Konaklama tablosu sorguları ve konaklama tutarı prosedürü."""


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
