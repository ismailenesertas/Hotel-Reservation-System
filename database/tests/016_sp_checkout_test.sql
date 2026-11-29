-- =============================================================================
-- TEST: Migration 016 - sp_checkout (Şartname TRANSACTION + ROLLBACK)
-- Ön koşul: schema.sql ve migrations/001-016 uygulanmış olmalı.
-- Tek transaction içinde çalışır ve ROLLBACK ile biter.
-- Not: hata_bekle her denemeyi bir SAVEPOINT içinde çalıştırır; başarısız
--      check-out'un geri alınması, gerçek bir transaction ROLLBACK'i ile aynıdır.
-- =============================================================================

BEGIN;
\ir _yardimci.sql

-- Konaklama, oda ve rezervasyonun anlık durumunu tek satırda veren yardımcı
CREATE FUNCTION pg_temp.durum(p_konaklama_id INT)
RETURNS text LANGUAGE sql AS $$
    SELECT CASE WHEN k.gercek_cikis_zamani IS NULL THEN 'acik' ELSE 'kapali' END
           || '|oda:' || o.durum
           || '|rez:' || r.durum
           || '|odeme:' || (SELECT COALESCE(sum(tutar), 0) FROM Odeme WHERE konaklama_id = k.id)
      FROM Konaklama k
      JOIN Rezervasyon r ON r.id = k.rezervasyon_id
      JOIN Oda o         ON o.id = r.oda_id
     WHERE k.id = p_konaklama_id;
$$;

-- sp_checkout'u çağırıp INOUT p_alinan_odeme değerini döndüren yardımcı
CREATE FUNCTION pg_temp.checkout_tutari(p_konaklama_id INT, p_tur VARCHAR)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE alinan NUMERIC(10, 2);
BEGIN
    CALL sp_checkout(p_konaklama_id, p_tur, alinan);
    RETURN alinan::text;
END $$;

INSERT INTO OdaTipi (id, tip_adi, kapasite, temel_fiyat) VALUES (91601, 'test_tip_016', 2, 1000);
INSERT INTO Oda (id, oda_no, kat, oda_tipi_id) VALUES (91601, 'T-91601', 1, 91601), (91602, 'T-91602', 1, 91601);
INSERT INTO Misafir (id, ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
    VALUES (91601, 'Test', 'Misafir', 'T0000091601', '1', 't91601@example.com', '1990-01-01');
INSERT INTO Personel (id, ad, soyad, gorev) VALUES (91601, 'Test', 'Resepsiyon', 'resepsiyon');
INSERT INTO EkHizmet (id, hizmet_adi, birim_fiyat) VALUES (91601, 'test_spa_016', 900);

-- Konaklama 91601: 3 gece x 1000 = 3000 + 1 spa (900) = 3900
-- Tarihler bugüne göre: sp_checkout çıkış zamanı olarak now() yazar ve çıkış
-- girişten önce olamaz (chk_konaklama_cikis).
INSERT INTO Rezervasyon (id, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi, durum)
    VALUES (91601, 91601, 91601, CURRENT_DATE - 3, CURRENT_DATE, 1, 'onayli');
INSERT INTO Konaklama (id, rezervasyon_id, gercek_giris_zamani, islemi_yapan_personel_id)
    VALUES (91601, 91601, now() - interval '3 days', 91601);
INSERT INTO KonaklamaHizmeti (konaklama_id, hizmet_id, adet) VALUES (91601, 91601, 1);

SELECT pg_temp.esit_bekle('Check-out öncesi durum',
    $q$SELECT pg_temp.durum(91601)$q$, 'acik|oda:dolu|rez:onayli|odeme:0');

-- ---------------------------------------------------------------------------
-- 1) BAŞARISIZ check-out -> ROLLBACK: geçersiz ödeme türü 4. adımda reddedilir.
--    3. adımda kapatılan konaklama ve trigger'ın 'temizlikte' yaptığı oda da
--    geri alınmalı.
-- ---------------------------------------------------------------------------
-- Hata, ödeme adımındaki odeme_turu kısıtından gelmeli (konaklama kısıtından değil):
-- böylece 3. adımın (konaklama kapatma) gerçekten çalışıp geri alındığı kanıtlanır.
SELECT pg_temp.hata_bekle_mesaj('Geçersiz ödeme türü ("cek") 4. adımda reddedilir', '23514',
    'odeme_odeme_turu_check',
    $q$CALL sp_checkout(91601, 'cek', NULL)$q$);
SELECT pg_temp.esit_bekle('ROLLBACK: hiçbir adım kalıcı olmadı (konaklama açık, oda dolu, ödeme yok)',
    $q$SELECT pg_temp.durum(91601)$q$, 'acik|oda:dolu|rez:onayli|odeme:0');
SELECT pg_temp.esit_bekle('ROLLBACK: IslemLog''a da kayıt düşmedi',
    $q$SELECT count(*)::text FROM IslemLog WHERE tablo_adi = 'odeme' AND (yeni_veri->>'konaklama_id')::int = 91601$q$, '0');

-- ---------------------------------------------------------------------------
-- 2) BAŞARILI check-out
-- ---------------------------------------------------------------------------
SELECT pg_temp.esit_bekle('Check-out: alınan ödeme = 3900',
    $q$SELECT pg_temp.checkout_tutari(91601, 'kart')$q$, '3900.00');
SELECT pg_temp.esit_bekle('Check-out sonrası: kapalı, oda temizlikte, rezervasyon tamamlandı, ödeme 3900',
    $q$SELECT pg_temp.durum(91601)$q$, 'kapali|oda:temizlikte|rez:tamamlandi|odeme:3900.00');
SELECT pg_temp.esit_bekle('Ödeme IslemLog''a yazıldı',
    $q$SELECT count(*)::text FROM IslemLog WHERE tablo_adi = 'odeme' AND (yeni_veri->>'konaklama_id')::int = 91601$q$, '1');

SELECT pg_temp.hata_bekle('İkinci kez check-out reddedilir', '55000',
    $q$CALL sp_checkout(91601, 'kart', NULL)$q$);
SELECT pg_temp.hata_bekle('Var olmayan konaklama', 'P0002',
    $q$CALL sp_checkout(999999, 'kart', NULL)$q$);

-- ---------------------------------------------------------------------------
-- 3) Ön ödemesi tamamlanmış konaklama: yeni ödeme oluşmaz, yine de kapanır
-- ---------------------------------------------------------------------------
INSERT INTO Rezervasyon (id, misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi, durum)
    VALUES (91602, 91601, 91602, CURRENT_DATE - 2, CURRENT_DATE, 1, 'onayli');
INSERT INTO Konaklama (id, rezervasyon_id, gercek_giris_zamani, islemi_yapan_personel_id)
    VALUES (91602, 91602, now() - interval '2 days', 91601);
INSERT INTO Odeme (konaklama_id, tutar, odeme_turu) VALUES (91602, 2000, 'kart');
SELECT pg_temp.esit_bekle('Ön ödemeli check-out: alınan ödeme 0',
    $q$SELECT pg_temp.checkout_tutari(91602, 'nakit')$q$, '0.00');
SELECT pg_temp.esit_bekle('Ön ödemeli check-out sonrası durum (toplam ödeme hâlâ 2000)',
    $q$SELECT pg_temp.durum(91602)$q$, 'kapali|oda:temizlikte|rez:tamamlandi|odeme:2000.00');

\echo 'MIGRATION 016 TESTLERİ GEÇTİ (değişiklikler geri alınıyor)'
ROLLBACK;
