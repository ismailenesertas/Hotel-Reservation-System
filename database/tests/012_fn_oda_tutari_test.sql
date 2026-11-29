-- =============================================================================
-- TEST: Migration 012 - fn_oda_tutari (yardımcı fonksiyon)
-- Ön koşul: schema.sql ve migrations/001-012 uygulanmış olmalı.
-- Tek transaction içinde çalışır ve ROLLBACK ile biter.
-- =============================================================================

BEGIN;
\ir _yardimci.sql

-- Temel fiyat 1000; 1-10 Haziran 2035 sezonu 2000, 11-20 Haziran sezonu 3000
INSERT INTO OdaTipi (id, tip_adi, kapasite, temel_fiyat) VALUES (91201, 'test_tip_012', 2, 1000);
INSERT INTO SezonFiyati (oda_tipi_id, baslangic_tarihi, bitis_tarihi, gecelik_fiyat) VALUES
    (91201, '2035-06-01', '2035-06-10', 2000),
    (91201, '2035-06-11', '2035-06-20', 3000);

SELECT pg_temp.esit_bekle('Tek gece, sezon içinde',
    $q$SELECT fn_oda_tutari(91201, '2035-06-05', '2035-06-06')::text$q$, '2000.00');
SELECT pg_temp.esit_bekle('Sezon geçişi: 9,10 (2000) + 11,12 (3000)',
    $q$SELECT fn_oda_tutari(91201, '2035-06-09', '2035-06-13')::text$q$, '10000.00');
SELECT pg_temp.esit_bekle('Sezon dışı + sezon: 30,31 Mayıs (temel 1000) + 1 Haziran (2000)',
    $q$SELECT fn_oda_tutari(91201, '2035-05-30', '2035-06-02')::text$q$, '4000.00');
SELECT pg_temp.esit_bekle('Çıkış gecesi sayılmaz: 20 Haziran girişi, 21 çıkışı = 1 gece',
    $q$SELECT fn_oda_tutari(91201, '2035-06-20', '2035-06-21')::text$q$, '3000.00');
SELECT pg_temp.esit_bekle('Sıfır gece (giriş = çıkış) -> 0',
    $q$SELECT fn_oda_tutari(91201, '2035-06-05', '2035-06-05')::text$q$, '0.00');
SELECT pg_temp.esit_bekle('Var olmayan oda tipi -> 0',
    $q$SELECT fn_oda_tutari(999999, '2035-06-05', '2035-06-06')::text$q$, '0.00');

\echo 'MIGRATION 012 TESTLERİ GEÇTİ (değişiklikler geri alınıyor)'
ROLLBACK;
