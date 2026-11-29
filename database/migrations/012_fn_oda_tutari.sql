-- =============================================================================
-- MIGRATION 012: fn_oda_tutari - gece gece sezon fiyatı toplamı (YARDIMCI FUNCTION)
--
-- Not   : Bu nesne bir FUNCTION'dır ve şartnamedeki 3 stored procedure'den biri
--         olarak SAYILMAZ. Prosedürlerin (sp_bos_odalar, sp_konaklama_tutari)
--         ortak kullandığı hesaplama mantığıdır; fiyat hesabı tek yerde durur.
-- Kural : Toplam = [giris, cikis) aralığındaki HER GECE için o geceye ait sezon
--         fiyatının toplamı. O gece için tanımlı sezon yoksa oda tipinin
--         temel fiyatı kullanılır. (Şartname: "toplam tutar, konaklanan her gece
--         için o geceye ait sezon fiyatı toplanarak hesaplanır")
-- STABLE: Aynı sorgu içinde aynı girdiye aynı sonucu verir, veri değiştirmez.
-- round(..., 2): PostgreSQL fonksiyon dönüş tipindeki NUMERIC(10,2) hassasiyetini
--         uygulamaz; para değeri her zaman 2 ondalıkla dönsün diye açıkça yuvarlanır.
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE FUNCTION fn_oda_tutari(p_oda_tipi_id INT, p_giris DATE, p_cikis DATE)
RETURNS NUMERIC(10, 2)
LANGUAGE sql
STABLE
AS $$
    SELECT round(COALESCE(sum(
               COALESCE(
                   (SELECT sf.gecelik_fiyat
                      FROM SezonFiyati sf
                     WHERE sf.oda_tipi_id = ot.id
                       AND gece::date BETWEEN sf.baslangic_tarihi AND sf.bitis_tarihi),
                   ot.temel_fiyat)
           ), 0), 2)
    FROM OdaTipi ot
    CROSS JOIN generate_series(p_giris, p_cikis - 1, interval '1 day') AS gece
    WHERE ot.id = p_oda_tipi_id;
$$;

COMMENT ON FUNCTION fn_oda_tutari(INT, DATE, DATE) IS
    'Yardımcı fonksiyon: [giris, cikis) gecelerinin sezon fiyatı toplamı (sezon yoksa temel fiyat)';

COMMIT;
