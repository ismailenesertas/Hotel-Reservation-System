-- =============================================================================
-- TEST: Migration 013 - sp_konaklama_tutari (Şartname SP 2)
-- Ön koşul: schema.sql ve migrations/001-013 uygulanmış olmalı.
-- Tek transaction içinde çalışır ve ROLLBACK ile biter.
-- =============================================================================

BEGIN;
\ir _yardimci.sql

-- Prosedürün OUT değerlerini "oda|hizmet|toplam|odenen|kalan" metnine çeviren yardımcı
CREATE FUNCTION pg_temp.tutar_metni(p_konaklama_id INT)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE oda NUMERIC; hizmet NUMERIC; toplam NUMERIC; odenen NUMERIC; kalan NUMERIC;
BEGIN
    CALL sp_konaklama_tutari(p_konaklama_id, oda, hizmet, toplam, odenen, kalan);
    RETURN oda || '|' || hizmet || '|' || toplam || '|' || odenen || '|' || kalan;
END $$;

INSERT INTO OdaTipi (id, tip_adi, kapasite, temel_fiyat) VALUES (91301, 'test_tip_013', 2, 1000);
INSERT INTO SezonFiyati (oda_tipi_id, baslangic_tarihi, bitis_tarihi, gecelik_fiyat)
    VALUES (91301, '2035-06-01', '2035-06-10', 2000);
INSERT INTO Oda (id, oda_no, kat, oda_tipi_id) VALUES (91301, 'T-91301', 1, 91301);
INSERT INTO Misafir (id, ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
    VALUES (91301, 'Test', 'Misafir', 'T0000091301', '1', 't91301@example.com', '1990-01-01');
INSERT INTO Personel (id, ad, soyad, gorev) VALUES (91301, 'Test', 'Resepsiyon', 'resepsiyon');
INSERT INTO EkHizmet (id, hizmet_adi, birim_fiyat) VALUES
    (91301, 'test_kahvalti_013', 250),
    (91302, 'test_spa_013', 900);

-- 9-13 Haziran: 9,10 sezon (2000x2) + 11,12 temel (1000x2) = 6000
INSERT INTO Rezervasyon (id, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi, durum)
    VALUES (91301, 91301, 91301, '2035-06-09', '2035-06-13', 2, 'onayli');
INSERT INTO Konaklama (id, rezervasyon_id, gercek_giris_zamani, islemi_yapan_personel_id)
    VALUES (91301, 91301, '2035-06-09 14:00', 91301);

SELECT pg_temp.esit_bekle('Ek hizmet ve ödeme yokken',
    $q$SELECT pg_temp.tutar_metni(91301)$q$, '6000.00|0.00|6000.00|0.00|6000.00');

-- Ek hizmetler: 2 kahvaltı (500) + 1 spa (900) = 1400
INSERT INTO KonaklamaHizmeti (konaklama_id, hizmet_id, adet) VALUES (91301, 91301, 2), (91301, 91302, 1);
SELECT pg_temp.esit_bekle('Ek hizmetlerle toplam 7400',
    $q$SELECT pg_temp.tutar_metni(91301)$q$, '6000.00|1400.00|7400.00|0.00|7400.00');

-- Ön ödeme 1000 -> kalan 6400
INSERT INTO Odeme (konaklama_id, tutar, odeme_turu) VALUES (91301, 1000, 'nakit');
SELECT pg_temp.esit_bekle('Ön ödeme sonrası kalan 6400',
    $q$SELECT pg_temp.tutar_metni(91301)$q$, '6000.00|1400.00|7400.00|1000.00|6400.00');

-- psql'deki doğrudan CALL kullanımı da çalışıyor (OUT yerine NULL)
SELECT pg_temp.basari_bekle('CALL ... (NULL, NULL, ...) sözdizimi',
    $q$CALL sp_konaklama_tutari(91301, NULL, NULL, NULL, NULL, NULL)$q$);

SELECT pg_temp.hata_bekle('Var olmayan konaklama', 'P0002',
    $q$CALL sp_konaklama_tutari(999999, NULL, NULL, NULL, NULL, NULL)$q$);

\echo 'MIGRATION 013 TESTLERİ GEÇTİ (değişiklikler geri alınıyor)'
ROLLBACK;
