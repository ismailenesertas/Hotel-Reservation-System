"""Yönetici raporları."""


def aylik(cur, yil, ay):
    """
    Şartname SP 3: sp_aylik_rapor PROCEDURE'ünü çağırır (OUT parametreleri tek satır döner).
    Geçersiz yıl/ay için prosedür 22023 hatası verir (API: 400).
    """
    cur.execute("CALL sp_aylik_rapor(%s, %s, NULL, NULL, NULL, NULL, NULL, NULL)", (yil, ay))
    s = cur.fetchone()
    return {
        "yil": yil,
        "ay": ay,
        "oda_sayisi": s["p_oda_sayisi"],
        "toplam_oda_gece": s["p_toplam_oda_gece"],
        "dolu_oda_gece": s["p_dolu_oda_gece"],
        "doluluk_orani": s["p_doluluk_orani"],
        "rezervasyon_sayisi": s["p_rezervasyon_sayisi"],
        "gelir": s["p_gelir"],
    }
