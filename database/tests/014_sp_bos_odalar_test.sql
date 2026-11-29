-- =============================================================================
-- TEST: Migration 014 - sp_bos_odalar (Şartname SP 1)
-- Ön koşul: schema.sql ve migrations/001-014 uygulanmış olmalı.
-- Tek transaction içinde çalışır ve ROLLBACK ile biter.
-- =============================================================================

BEGIN;
\ir _yardimci.sql

-- Prosedürü çağırıp cursor'daki TEST odalarını "oda_no:fiyat,..." metnine çeviren yardımcı
CREATE FUNCTION pg_temp.bos_odalar(p_giris DATE, p_cikis DATE, p_tip INT, p_kisi INT)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    cur   refcursor := 'test_bos_odalar';
    satir record;
    sonuc text := '';
BEGIN
    CALL sp_bos_odalar(p_giris, p_cikis, p_tip, p_kisi, cur);
    LOOP
        FETCH cur INTO satir;
        EXIT WHEN NOT FOUND;
        IF satir.oda_no LIKE 'T-914%' THEN   -- yalnızca bu testin odaları
            sonuc := sonuc || satir.oda_no || ':' || satir.toplam_fiyat || ',';
        END IF;
    END LOOP;
    CLOSE cur;
    RETURN rtrim(sonuc, ',');
END $$;

INSERT INTO OdaTipi (id, tip_adi, kapasite, temel_fiyat) VALUES
    (91401, 'test_standart_014', 2, 1000),
    (91402, 'test_suit_014',     4, 3000);
INSERT INTO Oda (id, oda_no, kat, oda_tipi_id, durum) VALUES
    (91401, 'T-91401', 1, 91401, 'bos'),
    (91402, 'T-91402', 1, 91401, 'bos'),
    (91403, 'T-91403', 1, 91402, 'bos'),
    (91404, 'T-91404', 1, 91401, 'bakimda');   -- bakımda: listelenmez
INSERT INTO Misafir (id, ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
    VALUES (91401, 'Test', 'Misafir', 'T0000091401', '1', 't91401@example.com', '1990-01-01');

-- 91401: 10-15 Mart dolu; 91402: iptal edilmiş rezervasyon (odayı bloke etmez)
INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi, durum) VALUES
    (91401, 91401, '2035-03-10', '2035-03-15', 1, 'onayli'),
    (91401, 91402, '2035-03-10', '2035-03-15', 1, 'iptal');

SELECT pg_temp.esit_bekle('Tüm tipler, 11-13 Mart: dolu ve bakımdaki oda yok; fiyata göre sıralı',
    $q$SELECT pg_temp.bos_odalar('2035-03-11', '2035-03-13', NULL, NULL)$q$,
    'T-91402:2000.00,T-91403:6000.00');
SELECT pg_temp.esit_bekle('Oda tipi filtresi (standart)',
    $q$SELECT pg_temp.bos_odalar('2035-03-11', '2035-03-13', 91401, NULL)$q$,
    'T-91402:2000.00');
SELECT pg_temp.esit_bekle('Kişi sayısı filtresi (3 kişi -> yalnızca suit)',
    $q$SELECT pg_temp.bos_odalar('2035-03-11', '2035-03-13', NULL, 3)$q$,
    'T-91403:6000.00');
SELECT pg_temp.esit_bekle('Çıkış günü giriş yapan (15-16 Mart): 91401 yeniden boş',
    $q$SELECT pg_temp.bos_odalar('2035-03-15', '2035-03-16', 91401, NULL)$q$,
    'T-91401:1000.00,T-91402:1000.00');
SELECT pg_temp.esit_bekle('Kesişen aralık (14-16 Mart): 91401 dolu',
    $q$SELECT pg_temp.bos_odalar('2035-03-14', '2035-03-16', 91401, NULL)$q$,
    'T-91402:2000.00');

-- Hatalı parametreler
SELECT pg_temp.hata_bekle('Çıkış girişten önce', '22023',
    $q$CALL sp_bos_odalar('2035-03-13', '2035-03-11', NULL, NULL)$q$);
SELECT pg_temp.hata_bekle('Sıfır gece', '22023',
    $q$CALL sp_bos_odalar('2035-03-13', '2035-03-13', NULL, NULL)$q$);
SELECT pg_temp.hata_bekle('Kişi sayısı 0', '22023',
    $q$CALL sp_bos_odalar('2035-03-11', '2035-03-13', NULL, 0)$q$);

\echo 'MIGRATION 014 TESTLERİ GEÇTİ (değişiklikler geri alınıyor)'
ROLLBACK;
