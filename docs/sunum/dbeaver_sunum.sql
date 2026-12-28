-- =============================================================================
-- DBEAVER SUNUM BETİĞİ - Otel Rezervasyon Sistemi
--
-- Kullanım : İmleci komutun içine koyup Ctrl+Enter ile TEK TEK çalıştırın.
--            Betiğin tamamını birden (Alt+X) çalıştırmayın: bazı komutlar bilerek hata verir.
-- Güvenlik : Veri değiştiren her bölüm BEGIN ile başlar, ROLLBACK ile biter.
--            Hata görünce sıradaki ROLLBACK satırını mutlaka çalıştırın.
-- Commit   : DBeaver araç çubuğunda "Auto" modu seçili kalsın.
-- =============================================================================


-- ############ BÖLÜM 1: TABLOLAR, İLİŞKİLER, ÖRNEK VERİ ############

-- 1.1 Örnek veri miktarı (şartname: en az 20 oda, 50 misafir, 200 rezervasyon)
SELECT (SELECT count(*) FROM Oda)         AS oda,
       (SELECT count(*) FROM Misafir)     AS misafir,
       (SELECT count(*) FROM Rezervasyon) AS rezervasyon;

-- 1.2 Dört tablolu JOIN: rezervasyon + misafir + oda + oda tipi
SELECT r.id, m.ad || ' ' || m.soyad AS misafir, o.oda_no, ot.tip_adi,
       r.giris_tarihi, r.cikis_tarihi, r.durum
  FROM Rezervasyon r
  JOIN Misafir m  ON m.id  = r.misafir_id
  JOIN Oda o      ON o.id  = r.oda_id
  JOIN OdaTipi ot ON ot.id = o.oda_tipi_id
 WHERE r.giris_tarihi <= CURRENT_DATE
 ORDER BY r.giris_tarihi DESC
 LIMIT 10;

-- 1.3 Gruplama: oda tipine göre rezervasyon ve gece sayısı
SELECT ot.tip_adi,
       count(r.id)                                        AS rezervasyon_sayisi,
       coalesce(sum(r.cikis_tarihi - r.giris_tarihi), 0)  AS toplam_gece
  FROM OdaTipi ot
  LEFT JOIN Oda o         ON o.oda_tipi_id = ot.id
  LEFT JOIN Rezervasyon r ON r.oda_id = o.id AND r.durum <> 'iptal'
 GROUP BY ot.tip_adi
 ORDER BY rezervasyon_sayisi DESC;


-- ############ BÖLÜM 2: TRIGGER'LAR ############

-- 2.1 Projedeki trigger'lar
SELECT tgrelid::regclass AS tablo, tgname AS trigger_adi, tgfoid::regproc AS calistirdigi_fonksiyon
  FROM pg_trigger
 WHERE NOT tgisinternal
 ORDER BY 1, 2;

-- 2.2 TRIGGER 1 - Çakışan rezervasyon: var olan bir rezervasyonun aynısını eklemeyi dene
BEGIN;

-- BEKLENEN HATA: Rezervasyon çakışması: oda ... numaralı rezervasyonla ... çakışıyor
INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
SELECT misafir_id, oda_id, giris_tarihi, cikis_tarihi, 1
  FROM Rezervasyon
 WHERE durum IN ('beklemede', 'onayli') AND giris_tarihi > CURRENT_DATE
 ORDER BY id
 LIMIT 1;

ROLLBACK;

-- 2.3 TRIGGER 3 - IslemLog: rezervasyonu değiştir, log satırı kendiliğinden oluşsun
BEGIN;

UPDATE Rezervasyon SET durum = 'onayli'
 WHERE id = (SELECT min(id) FROM Rezervasyon WHERE durum = 'beklemede');

SELECT tablo_adi, islem_turu, kayit_id,
       eski_veri ->> 'durum' AS eski_durum,
       yeni_veri ->> 'durum' AS yeni_durum,
       islem_tarihi, aciklama
  FROM IslemLog
 ORDER BY id DESC
 LIMIT 1;

ROLLBACK;

-- TRIGGER 2 (oda durumu) Bölüm 4'te check-out ile gösterilir.


-- ############ BÖLÜM 3: STORED PROCEDURE VE VIEW ############

-- 3.1 Hangisi PROCEDURE, hangisi FUNCTION?
SELECT proname AS ad,
       CASE prokind WHEN 'p' THEN 'PROCEDURE' ELSE 'FUNCTION' END AS tur
  FROM pg_proc
 WHERE pronamespace = 'public'::regnamespace
 ORDER BY tur DESC, ad;

-- 3.2 SP 1 - Boş odalar (7 gün sonra, 3 gece, 2 kişi).
--     Prosedür sonucu CURSOR ile verir. DO bloğu DBeaver için: sürücü, doğrudan
--     CALL sonucundaki cursor'ı kendisi okuyup kapatabilir, FETCH'e satır kalmaz.
BEGIN;

DO $$
DECLARE
    sonuc refcursor := 'bos_odalar';
BEGIN
    CALL sp_bos_odalar(CURRENT_DATE + 7, CURRENT_DATE + 10, NULL, 2, sonuc);
END $$;

FETCH ALL FROM bos_odalar;

ROLLBACK;

-- 3.3 SP 3 - Aylık doluluk ve gelir raporu (yıl, ay)
CALL sp_aylik_rapor(2026, 12, NULL, NULL, NULL, NULL, NULL, NULL);

-- 3.4 VIEW 1 - Bugün giriş ve çıkış yapacaklar
SELECT hareket, misafir_adi, oda_no, giris_tarihi, cikis_tarihi, check_in_yapildi, check_out_yapildi
  FROM vw_bugun_giris_cikis;

-- 3.5 VIEW 2 - Oda durumu ve son temizlik
SELECT oda_no, durum, mevcut_misafir, son_temizlik_tarihi, son_temizleyen
  FROM vw_oda_durumu
 ORDER BY oda_no;


-- ############ BÖLÜM 4: TRANSACTION (CHECK-OUT) VE TRIGGER 2 ############

-- 4.0 ÖNCE BUNU ÇALIŞTIRIN: açık konaklamayı bulun.
--     Aşağıdaki bütün 404'leri buradaki konaklama_id ile değiştirin (Ctrl+F, Replace).
SELECT k.id AS konaklama_id, o.oda_no, o.durum AS oda_durumu, r.durum AS rezervasyon_durumu
  FROM Konaklama k
  JOIN Rezervasyon r ON r.id = k.rezervasyon_id
  JOIN Oda o         ON o.id = r.oda_id
 WHERE k.gercek_cikis_zamani IS NULL
 ORDER BY k.id;

-- 4.1 SP 2 - Hesap: oda tutarı, ek hizmet, toplam, ödenen, kalan
CALL sp_konaklama_tutari(404, NULL, NULL, NULL, NULL, NULL);

-- 4.2 Durum sorgusu (her adımdan sonra tekrar çalıştırılacak)
SELECT o.oda_no, o.durum AS oda_durumu, r.durum AS rezervasyon_durumu,
       k.gercek_cikis_zamani,
       (SELECT count(*) FROM Odeme od WHERE od.konaklama_id = k.id) AS odeme_sayisi
  FROM Konaklama k
  JOIN Rezervasyon r ON r.id = k.rezervasyon_id
  JOIN Oda o         ON o.id = r.oda_id
 WHERE k.id = 404;

-- 4.3 BAŞARISIZ CHECK-OUT: 'cek' geçersiz bir ödeme türü
BEGIN;

-- BEKLENEN HATA: ... violates check constraint "odeme_odeme_turu_check"
CALL sp_checkout(404, 'cek', NULL);

ROLLBACK;

-- Şimdi 4.2'yi tekrar çalıştırın: oda hâlâ dolu, çıkış zamanı boş, ödeme sayısı aynı.

-- 4.4 BAŞARILI CHECK-OUT + TRIGGER 2: oda 'temizlikte' olur (sonra geri alınır)
BEGIN;

CALL sp_checkout(404, 'kart', NULL);

SELECT o.oda_no, o.durum AS oda_durumu, r.durum AS rezervasyon_durumu,
       k.gercek_cikis_zamani,
       (SELECT count(*) FROM Odeme od WHERE od.konaklama_id = k.id) AS odeme_sayisi
  FROM Konaklama k
  JOIN Rezervasyon r ON r.id = k.rezervasyon_id
  JOIN Oda o         ON o.id = r.oda_id
 WHERE k.id = 404;

ROLLBACK;

-- 4.2'yi son kez çalıştırın: her şey eski haline döndü.


-- ############ BÖLÜM 5: İNDEKSLER ############

SELECT tablename AS tablo, indexname AS indeks, indexdef AS tanim
  FROM pg_indexes
 WHERE schemaname = 'public' AND tablename IN ('rezervasyon', 'oda', 'misafir')
 ORDER BY 1, 2;

-- İndeksli / indekssiz süre farkı için docs/indeks_performans.md tablosunu gösterin.
