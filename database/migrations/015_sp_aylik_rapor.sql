-- =============================================================================
-- MIGRATION 015: sp_aylik_rapor - aylık doluluk oranı ve gelir raporu
-- (Şartname: Zorunlu Stored Procedure 3)
--
-- Tür   : PROCEDURE; sonuçlar OUT parametreleriyle tek satır olarak döner.
-- Tanımlar:
--   oda_sayisi        : oteldeki oda sayısı
--   toplam_oda_gece   : oda_sayisi x ayın gün sayısı (satılabilir kapasite)
--   dolu_oda_gece     : iptal edilmemiş rezervasyonların bu aya düşen geceleri
--                       (ayı aşan rezervasyonların yalnızca ay içindeki geceleri)
--   doluluk_orani     : dolu_oda_gece / toplam_oda_gece x 100 (yüzde, 2 hane)
--   rezervasyon_sayisi: bu aya en az bir gecesi düşen iptal edilmemiş rezervasyon
--   gelir             : ay içinde alınan ödemelerin toplamı (tahsilat esası)
-- Kullanım (psql):
--   CALL sp_aylik_rapor(2026, 11, NULL, NULL, NULL, NULL, NULL, NULL);
-- Hata  : Geçersiz yıl/ay -> 22023 (invalid_parameter_value)
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE PROCEDURE sp_aylik_rapor(
    p_yil                    INT,
    p_ay                     INT,
    OUT p_oda_sayisi         INT,
    OUT p_toplam_oda_gece    INT,
    OUT p_dolu_oda_gece      INT,
    OUT p_doluluk_orani      NUMERIC(5, 2),
    OUT p_rezervasyon_sayisi INT,
    OUT p_gelir              NUMERIC(12, 2)
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_ay_basi  DATE;
    v_ay_sonu  DATE;   -- ayın bir sonraki günü (yarı açık aralık: [ay_basi, ay_sonu))
BEGIN
    IF p_ay IS NULL OR p_ay NOT BETWEEN 1 AND 12 OR p_yil IS NULL OR p_yil NOT BETWEEN 2000 AND 2100 THEN
        RAISE EXCEPTION 'Geçersiz dönem: %/%', p_ay, p_yil
            USING ERRCODE = 'invalid_parameter_value';   -- SQLSTATE 22023
    END IF;

    v_ay_basi := make_date(p_yil, p_ay, 1);
    v_ay_sonu := (v_ay_basi + interval '1 month')::date;

    SELECT count(*) INTO p_oda_sayisi FROM Oda;
    p_toplam_oda_gece := p_oda_sayisi * (v_ay_sonu - v_ay_basi);

    -- Rezervasyonun ay ile kesişen gece sayısı: min(çıkış, ay_sonu) - max(giriş, ay_başı)
    SELECT COALESCE(sum(LEAST(r.cikis_tarihi, v_ay_sonu) - GREATEST(r.giris_tarihi, v_ay_basi)), 0),
           count(*)
      INTO p_dolu_oda_gece, p_rezervasyon_sayisi
      FROM Rezervasyon r
     WHERE r.durum <> 'iptal'
       AND r.giris_tarihi < v_ay_sonu
       AND r.cikis_tarihi > v_ay_basi;

    p_doluluk_orani := CASE WHEN p_toplam_oda_gece = 0 THEN 0
                            ELSE round(100.0 * p_dolu_oda_gece / p_toplam_oda_gece, 2) END;

    SELECT round(COALESCE(sum(tutar), 0), 2)   -- her zaman 2 ondalık
      INTO p_gelir
      FROM Odeme
     WHERE tarih >= v_ay_basi AND tarih < v_ay_sonu;
END;
$$;

COMMENT ON PROCEDURE sp_aylik_rapor(INT, INT, INT, INT, INT, NUMERIC, INT, NUMERIC) IS
    'SP 3: Aylık doluluk oranı (oda-gece bazında) ve gelir (tahsilat) raporu';

COMMIT;
