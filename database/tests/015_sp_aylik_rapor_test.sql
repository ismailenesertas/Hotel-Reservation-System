-- =============================================================================
-- TEST: Migration 015 - sp_aylik_rapor (Şartname SP 3)
-- Ön koşul: schema.sql ve migrations/001-015 uygulanmış olmalı.
-- Test dönemi Mart 2035: örnek veride bu aya ait kayıt yoktur. Oda sayısı
-- veritabanındaki tüm odaları kapsadığı için beklenen değerler dinamik hesaplanır.
-- Tek transaction içinde çalışır ve ROLLBACK ile biter.
-- =============================================================================

BEGIN;
\ir _yardimci.sql

-- OUT değerlerini "oda|toplam_gece|dolu_gece|oran|rez_sayisi|gelir" metnine çeviren yardımcı
CREATE FUNCTION pg_temp.rapor_metni(p_yil INT, p_ay INT)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE oda INT; toplam INT; dolu INT; oran NUMERIC; rez INT; gelir NUMERIC;
BEGIN
    CALL sp_aylik_rapor(p_yil, p_ay, oda, toplam, dolu, oran, rez, gelir);
    RETURN oda || '|' || toplam || '|' || dolu || '|' || oran || '|' || rez || '|' || gelir;
END $$;

INSERT INTO OdaTipi (id, tip_adi, kapasite, temel_fiyat) VALUES (91501, 'test_tip_015', 2, 1000);
INSERT INTO Oda (id, oda_no, kat, oda_tipi_id) VALUES
    (91501, 'T-91501', 1, 91501), (91502, 'T-91502', 1, 91501),
    (91503, 'T-91503', 1, 91501), (91504, 'T-91504', 1, 91501);
INSERT INTO Misafir (id, ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
    VALUES (91501, 'Test', 'Misafir', 'T0000091501', '1', 't91501@example.com', '1990-01-01');
INSERT INTO Personel (id, ad, soyad, gorev) VALUES (91501, 'Test', 'Resepsiyon', 'resepsiyon');

-- Mart 2035 (31 gün) için dolu geceler:
--   91501: 27 Şub - 3 Mar -> Mart'a düşen 2 gece (1, 2 Mart)
--   91502: 10 - 15 Mar    -> 5 gece
--   91503: 30 Mar - 2 Nis -> Mart'a düşen 2 gece (30, 31 Mart)
--   91504: 5 - 20 Mar iptal -> sayılmaz
--   91504: 1 - 5 Nis      -> Mart dışı, sayılmaz
INSERT INTO Rezervasyon (id, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi, durum) VALUES
    (91501, 91501, 91501, '2035-02-27', '2035-03-03', 1, 'tamamlandi'),
    (91502, 91501, 91502, '2035-03-10', '2035-03-15', 1, 'tamamlandi'),
    (91503, 91501, 91503, '2035-03-30', '2035-04-02', 1, 'onayli'),
    (91504, 91501, 91504, '2035-03-05', '2035-03-20', 1, 'iptal'),
    (91505, 91501, 91504, '2035-04-01', '2035-04-05', 1, 'onayli');

-- Gelir: Mart içinde 2 ödeme (3000 + 4500); Şubat ve Nisan ödemeleri sayılmaz
INSERT INTO Konaklama (id, rezervasyon_id, gercek_giris_zamani, gercek_cikis_zamani, islemi_yapan_personel_id) VALUES
    (91501, 91501, '2035-02-27 14:00', '2035-03-03 11:00', 91501),
    (91502, 91502, '2035-03-10 14:00', '2035-03-15 11:00', 91501);
INSERT INTO Odeme (konaklama_id, tutar, odeme_turu, tarih) VALUES
    (91501, 1000, 'nakit', '2035-02-28 18:00'),   -- Şubat
    (91501, 3000, 'kart',  '2035-03-03 11:00'),   -- Mart
    (91502, 4500, 'kart',  '2035-03-31 23:59'),   -- Mart (son dakika)
    (91502,  500, 'nakit', '2035-04-01 00:00');   -- Nisan (ay sınırı)

SELECT pg_temp.esit_bekle('Mart 2035 raporu',
    $q$SELECT pg_temp.rapor_metni(2035, 3)$q$,
    (SELECT n || '|' || n * 31 || '|9|' || round(100.0 * 9 / (n * 31), 2) || '|3|7500.00'
       FROM (SELECT count(*)::int AS n FROM Oda) x));

SELECT pg_temp.esit_bekle('Şubat 2035: 91501 rezervasyonunun Şubat gecesi 2 (27, 28)',
    $q$SELECT split_part(pg_temp.rapor_metni(2035, 2), '|', 3) || '|' || split_part(pg_temp.rapor_metni(2035, 2), '|', 6)$q$,
    '2|1000.00');

SELECT pg_temp.esit_bekle('Hiç kaydı olmayan ay: doluluk 0, gelir 0',
    $q$SELECT split_part(pg_temp.rapor_metni(2036, 1), '|', 4) || '|' || split_part(pg_temp.rapor_metni(2036, 1), '|', 6)$q$,
    '0.00|0.00');

SELECT pg_temp.basari_bekle('psql CALL sözdizimi',
    $q$CALL sp_aylik_rapor(2035, 3, NULL, NULL, NULL, NULL, NULL, NULL)$q$);
SELECT pg_temp.hata_bekle('Geçersiz ay (13)', '22023',
    $q$CALL sp_aylik_rapor(2035, 13, NULL, NULL, NULL, NULL, NULL, NULL)$q$);

\echo 'MIGRATION 015 TESTLERİ GEÇTİ (değişiklikler geri alınıyor)'
ROLLBACK;
