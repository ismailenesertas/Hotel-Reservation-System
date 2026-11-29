-- =============================================================================
-- MIGRATION 013: sp_konaklama_tutari - konaklama toplam tutarı
-- (Şartname: Zorunlu Stored Procedure 2)
--
-- Tür   : PROCEDURE (CREATE PROCEDURE, CALL ile çağrılır). Sonuçlar OUT
--         parametreleriyle tek satır olarak döner (PostgreSQL 14+).
-- Hesap : oda_tutari    = rezervasyon tarihlerindeki her gecenin sezon fiyatı
--                         (fn_oda_tutari; sezon yoksa temel fiyat)
--         hizmet_tutari = konaklamaya yazılan ek hizmetler (adet x birim fiyat)
--         toplam        = oda_tutari + hizmet_tutari
--         odenen        = bu konaklama için alınmış ödemeler
--         kalan         = toplam - odenen
-- Kullanım (psql):
--   CALL sp_konaklama_tutari(42, NULL, NULL, NULL, NULL, NULL);
--   (OUT parametrelerinin yerine NULL yazılır; sonuç tek satır döner)
-- Hata  : Konaklama yoksa P0002 (no_data_found).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE PROCEDURE sp_konaklama_tutari(
    p_konaklama_id      INT,
    OUT p_oda_tutari    NUMERIC(10, 2),
    OUT p_hizmet_tutari NUMERIC(10, 2),
    OUT p_toplam        NUMERIC(10, 2),
    OUT p_odenen        NUMERIC(10, 2),
    OUT p_kalan         NUMERIC(10, 2)
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_oda_tipi_id INT;
    v_giris       DATE;
    v_cikis       DATE;
BEGIN
    SELECT o.oda_tipi_id, r.giris_tarihi, r.cikis_tarihi
      INTO v_oda_tipi_id, v_giris, v_cikis
      FROM Konaklama k
      JOIN Rezervasyon r ON r.id = k.rezervasyon_id
      JOIN Oda o         ON o.id = r.oda_id
     WHERE k.id = p_konaklama_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Konaklama bulunamadı: #%', p_konaklama_id
            USING ERRCODE = 'no_data_found';   -- SQLSTATE P0002
    END IF;

    p_oda_tutari := fn_oda_tutari(v_oda_tipi_id, v_giris, v_cikis);

    SELECT COALESCE(sum(kh.adet * eh.birim_fiyat), 0)
      INTO p_hizmet_tutari
      FROM KonaklamaHizmeti kh
      JOIN EkHizmet eh ON eh.id = kh.hizmet_id
     WHERE kh.konaklama_id = p_konaklama_id;

    SELECT COALESCE(sum(tutar), 0)
      INTO p_odenen
      FROM Odeme
     WHERE konaklama_id = p_konaklama_id;

    -- Parametre tipindeki (10,2) hassasiyet uygulanmadığı için açıkça 2 ondalık
    p_hizmet_tutari := round(p_hizmet_tutari, 2);
    p_odenen        := round(p_odenen, 2);
    p_toplam        := round(p_oda_tutari + p_hizmet_tutari, 2);
    p_kalan         := round(p_toplam - p_odenen, 2);
END;
$$;

COMMENT ON PROCEDURE sp_konaklama_tutari(INT, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC) IS
    'SP 2: Konaklamanın oda (sezon fiyatlı) + ek hizmet toplamı, ödenen ve kalan tutar';

COMMIT;
