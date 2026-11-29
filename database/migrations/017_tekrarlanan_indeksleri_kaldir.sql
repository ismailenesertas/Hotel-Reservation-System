-- =============================================================================
-- MIGRATION 017: UNIQUE kısıtlarıyla aynı sütundaki kopya indeksleri kaldırma
--
-- Sorun : PostgreSQL her UNIQUE kısıtı için otomatik olarak bir B-tree indeks
--         oluşturur. Baseline şemada aynı sütunlara ikinci kez indeks tanımlanmıştı:
--           idx_oda_no          = oda_oda_no_key               (Oda.oda_no)
--           idx_misafir_eposta  = misafir_eposta_key           (Misafir.eposta)
--           idx_misafir_tc      = misafir_tc_pasaport_no_key   (Misafir.tc_pasaport_no)
--         İkinci indeks okumayı hızlandırmaz; her INSERT/UPDATE'te iki indeksin
--         güncellenmesine ve fazladan disk kullanımına yol açar.
-- Sonuç : Oda numarası ve e-posta sorguları UNIQUE kısıtının indeksini kullanmaya
--         devam eder (şartnamedeki indeks gereksinimi bu indekslerle karşılanır;
--         bkz. database/performance/indeks_karsilastirma.sql).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

DROP INDEX IF EXISTS idx_oda_no;
DROP INDEX IF EXISTS idx_misafir_eposta;
DROP INDEX IF EXISTS idx_misafir_tc;

COMMIT;
