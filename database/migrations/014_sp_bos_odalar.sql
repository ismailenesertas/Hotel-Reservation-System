-- =============================================================================
-- MIGRATION 014: sp_bos_odalar - tarih aralığı ve oda tipine göre boş odalar
-- (Şartname: Zorunlu Stored Procedure 1)
--
-- Tür   : PROCEDURE. PostgreSQL'de prosedür doğrudan tablo döndüremez; liste,
--         prosedürün açtığı bir CURSOR (refcursor) üzerinden okunur.
-- Boş oda: [giris, cikis) aralığında iptal edilmemiş hiçbir rezervasyonla
--         kesişmeyen ve bakımda olmayan oda. (Kesişme kuralı trigger 005 ile aynı.)
-- Parametreler:
--   p_giris, p_cikis : istenen giriş ve çıkış tarihi (çıkış > giriş)
--   p_oda_tipi_id    : NULL ise tüm oda tipleri
--   p_kisi_sayisi    : NULL ise kapasite filtresi yok
--   p_sonuc          : cursor adı (INOUT); varsayılan 'bos_odalar'
-- Liste sütunları: oda_id, oda_no, kat, oda_tipi_id, oda_tipi, kapasite,
--                  gece_sayisi, toplam_fiyat (fn_oda_tutari ile sezon fiyatlı)
-- Kullanım (cursor transaction içinde yaşar):
--   BEGIN;
--   CALL sp_bos_odalar('2026-12-01', '2026-12-05', 2, NULL);
--   FETCH ALL FROM bos_odalar;
--   COMMIT;
-- Hata  : Geçersiz tarih aralığı / kişi sayısı -> 22023 (invalid_parameter_value)
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE PROCEDURE sp_bos_odalar(
    p_giris        DATE,
    p_cikis        DATE,
    p_oda_tipi_id  INT,
    p_kisi_sayisi  INT,
    INOUT p_sonuc  REFCURSOR DEFAULT 'bos_odalar'
)
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_giris IS NULL OR p_cikis IS NULL OR p_cikis <= p_giris THEN
        RAISE EXCEPTION 'Geçersiz tarih aralığı: çıkış (%) girişten (%) sonra olmalı', p_cikis, p_giris
            USING ERRCODE = 'invalid_parameter_value';   -- SQLSTATE 22023
    END IF;
    IF p_kisi_sayisi IS NOT NULL AND p_kisi_sayisi < 1 THEN
        RAISE EXCEPTION 'Geçersiz kişi sayısı: %', p_kisi_sayisi
            USING ERRCODE = 'invalid_parameter_value';
    END IF;

    OPEN p_sonuc FOR
        SELECT o.id          AS oda_id,
               o.oda_no,
               o.kat,
               ot.id         AS oda_tipi_id,
               ot.tip_adi    AS oda_tipi,
               ot.kapasite,
               (p_cikis - p_giris)                     AS gece_sayisi,
               fn_oda_tutari(ot.id, p_giris, p_cikis)  AS toplam_fiyat
          FROM Oda o
          JOIN OdaTipi ot ON ot.id = o.oda_tipi_id
         WHERE o.durum <> 'bakimda'
           AND (p_oda_tipi_id IS NULL OR o.oda_tipi_id = p_oda_tipi_id)
           AND (p_kisi_sayisi IS NULL OR ot.kapasite >= p_kisi_sayisi)
           AND NOT EXISTS (
                   SELECT 1
                     FROM Rezervasyon r
                    WHERE r.oda_id = o.id
                      AND r.durum <> 'iptal'
                      AND daterange(r.giris_tarihi, r.cikis_tarihi, '[)')
                       && daterange(p_giris, p_cikis, '[)'))
         ORDER BY toplam_fiyat, o.oda_no;
END;
$$;

COMMENT ON PROCEDURE sp_bos_odalar(DATE, DATE, INT, INT, REFCURSOR) IS
    'SP 1: Tarih aralığı ve oda tipine göre boş odalar (sonuç refcursor ile döner)';

COMMIT;
