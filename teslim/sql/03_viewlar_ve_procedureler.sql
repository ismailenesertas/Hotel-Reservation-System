-- =============================================================================
-- OTEL REZERVASYON VE KONAKLAMA YÖNETİM SİSTEMİ - TESLİM SQL BETİĞİ 3/5
-- 2 VIEW, 4 STORED PROCEDURE, 1 yardımcı FUNCTION (migration 010-016)
-- Hazırlayan: İsmail Enes ERTAŞ | PostgreSQL 15
-- sp_checkout: konaklama + ödeme + oda durumu tek TRANSACTION; hata olursa ROLLBACK.
-- Çalıştırma sırası: 01 -> 02 -> 03 -> 04 (05 isteğe bağlı). psql, pgAdmin ve DBeaver ile çalışır.
-- =============================================================================

-- =============================================================================
-- MIGRATION 010: VIEW - Bugün giriş ve çıkış yapacak misafirler
-- (Şartname: Zorunlu View 1)
--
-- İçerik: Giriş tarihi bugün olan (gelecek misafir) ve çıkış tarihi bugün olan
--         (ayrılacak misafir) aktif rezervasyonlar. İptal edilenler gösterilmez.
--         Resepsiyon için işlemin yapılıp yapılmadığı da gösterilir
--         (check_in_yapildi / check_out_yapildi).
-- Kullanım: SELECT * FROM vw_bugun_giris_cikis ORDER BY hareket, oda_no;
-- Not   : "Bugün" = CURRENT_DATE (veritabanı sunucusunun tarihi).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

DROP VIEW IF EXISTS vw_bugun_giris_cikis;

CREATE VIEW vw_bugun_giris_cikis AS
SELECT
    CASE WHEN r.giris_tarihi = CURRENT_DATE THEN 'giris' ELSE 'cikis' END AS hareket,
    r.id                AS rezervasyon_id,
    m.id                AS misafir_id,
    m.ad || ' ' || m.soyad AS misafir_adi,
    m.telefon,
    o.oda_no,
    ot.tip_adi          AS oda_tipi,
    r.giris_tarihi,
    r.cikis_tarihi,
    r.kisi_sayisi,
    r.durum             AS rezervasyon_durumu,
    k.id                AS konaklama_id,
    (k.id IS NOT NULL)                      AS check_in_yapildi,
    (k.gercek_cikis_zamani IS NOT NULL)     AS check_out_yapildi
FROM Rezervasyon r
JOIN Misafir  m  ON m.id  = r.misafir_id
JOIN Oda      o  ON o.id  = r.oda_id
JOIN OdaTipi  ot ON ot.id = o.oda_tipi_id
LEFT JOIN Konaklama k ON k.rezervasyon_id = r.id   -- check-in yapılmamışsa NULL
WHERE r.durum <> 'iptal'
  AND (r.giris_tarihi = CURRENT_DATE OR r.cikis_tarihi = CURRENT_DATE);

COMMENT ON VIEW vw_bugun_giris_cikis IS
    'Bugün giriş (hareket=giris) ve çıkış (hareket=cikis) yapacak misafirler; resepsiyon günlük listesi';

COMMIT;

-- =============================================================================
-- MIGRATION 011: VIEW - Oda bazında güncel durum ve son temizlik tarihi
-- (Şartname: Zorunlu View 2)
--
-- İçerik: Her oda için numara, kat, tip, kapasite, güncel durum,
--         son temizlik tarihi ve temizleyen personel ('temizlendi' kayıtlarından),
--         odada şu an kalan misafir ve planlanan çıkış tarihi (varsa).
-- Teknik: LEFT JOIN LATERAL ile her oda için "en son temizlik kaydı" ve
--         "aktif konaklama" alt sorgusu çalıştırılır; temizlik kaydı veya
--         misafiri olmayan odalar da listede yer alır (LEFT JOIN).
-- Kullanım: SELECT * FROM vw_oda_durumu ORDER BY oda_no;
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

DROP VIEW IF EXISTS vw_oda_durumu;

CREATE VIEW vw_oda_durumu AS
SELECT
    o.id            AS oda_id,
    o.oda_no,
    o.kat,
    ot.tip_adi      AS oda_tipi,
    ot.kapasite,
    o.durum,
    st.tarih        AS son_temizlik_tarihi,
    st.personel_adi AS son_temizleyen,
    ak.misafir_adi  AS mevcut_misafir,
    ak.cikis_tarihi AS planlanan_cikis
FROM Oda o
JOIN OdaTipi ot ON ot.id = o.oda_tipi_id
-- En son "temizlendi" kaydı
LEFT JOIN LATERAL (
    SELECT t.tarih, p.ad || ' ' || p.soyad AS personel_adi
    FROM TemizlikKaydi t
    JOIN Personel p ON p.id = t.personel_id
    WHERE t.oda_id = o.id AND t.durum = 'temizlendi'
    ORDER BY t.tarih DESC
    LIMIT 1
) st ON true
-- Odada şu an kalan misafir (check-in yapılmış, check-out yapılmamış)
LEFT JOIN LATERAL (
    SELECT m.ad || ' ' || m.soyad AS misafir_adi, r.cikis_tarihi
    FROM Konaklama k
    JOIN Rezervasyon r ON r.id = k.rezervasyon_id
    JOIN Misafir m     ON m.id = r.misafir_id
    WHERE r.oda_id = o.id AND k.gercek_cikis_zamani IS NULL
    ORDER BY k.gercek_giris_zamani DESC
    LIMIT 1
) ak ON true;

COMMENT ON VIEW vw_oda_durumu IS
    'Oda bazında güncel durum, son temizlik tarihi/personeli ve odadaki misafir';

COMMIT;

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

-- =============================================================================
-- MIGRATION 014: sp_bos_odalar - tarih aralığı ve oda tipine göre boş odalar
-- (Şartname: Zorunlu Stored Procedure 1)
--
-- Tür   : PROCEDURE. PostgreSQL'de prosedür doğrudan tablo döndüremez; liste,
--         prosedürün açtığı bir CURSOR (refcursor) üzerinden okunur.
-- Boş oda: [giris, cikis) aralığında iptal edilmemiş hiçbir rezervasyonla
--         kesişmeyen ve bakımda olmayan oda. (Kesişme kuralı trigger 005 ile aynı.)
-- Parametreler:
--   p_giris, p_cikis : istenen giriş ve çıkış tarihi (çıkış > giriş)
--   p_oda_tipi_id    : NULL ise tüm oda tipleri
--   p_kisi_sayisi    : NULL ise kapasite filtresi yok
--   p_sonuc          : cursor adı (INOUT); varsayılan 'bos_odalar'
-- Liste sütunları: oda_id, oda_no, kat, oda_tipi_id, oda_tipi, kapasite,
--                  gece_sayisi, toplam_fiyat (fn_oda_tutari ile sezon fiyatlı)
-- Kullanım (cursor transaction içinde yaşar):
--   BEGIN;
--   CALL sp_bos_odalar('2026-12-01', '2026-12-05', 2, NULL);
--   FETCH ALL FROM bos_odalar;
--   COMMIT;
-- Hata  : Geçersiz tarih aralığı / kişi sayısı -> 22023 (invalid_parameter_value)
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE PROCEDURE sp_bos_odalar(
    p_giris        DATE,
    p_cikis        DATE,
    p_oda_tipi_id  INT,
    p_kisi_sayisi  INT,
    INOUT p_sonuc  REFCURSOR DEFAULT 'bos_odalar'
)
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_giris IS NULL OR p_cikis IS NULL OR p_cikis <= p_giris THEN
        RAISE EXCEPTION 'Geçersiz tarih aralığı: çıkış (%) girişten (%) sonra olmalı', p_cikis, p_giris
            USING ERRCODE = 'invalid_parameter_value';   -- SQLSTATE 22023
    END IF;
    IF p_kisi_sayisi IS NOT NULL AND p_kisi_sayisi < 1 THEN
        RAISE EXCEPTION 'Geçersiz kişi sayısı: %', p_kisi_sayisi
            USING ERRCODE = 'invalid_parameter_value';
    END IF;

    OPEN p_sonuc FOR
        SELECT o.id          AS oda_id,
               o.oda_no,
               o.kat,
               ot.id         AS oda_tipi_id,
               ot.tip_adi    AS oda_tipi,
               ot.kapasite,
               (p_cikis - p_giris)                     AS gece_sayisi,
               fn_oda_tutari(ot.id, p_giris, p_cikis)  AS toplam_fiyat
          FROM Oda o
          JOIN OdaTipi ot ON ot.id = o.oda_tipi_id
         WHERE o.durum <> 'bakimda'
           AND (p_oda_tipi_id IS NULL OR o.oda_tipi_id = p_oda_tipi_id)
           AND (p_kisi_sayisi IS NULL OR ot.kapasite >= p_kisi_sayisi)
           AND NOT EXISTS (
                   SELECT 1
                     FROM Rezervasyon r
                    WHERE r.oda_id = o.id
                      AND r.durum <> 'iptal'
                      AND daterange(r.giris_tarihi, r.cikis_tarihi, '[)')
                       && daterange(p_giris, p_cikis, '[)'))
         ORDER BY toplam_fiyat, o.oda_no;
END;
$$;

COMMENT ON PROCEDURE sp_bos_odalar(DATE, DATE, INT, INT, REFCURSOR) IS
    'SP 1: Tarih aralığı ve oda tipine göre boş odalar (sonuç refcursor ile döner)';

COMMIT;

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

-- =============================================================================
-- MIGRATION 016: sp_checkout - check-out işlemi (TRANSACTION)
-- (Şartname: Zorunlu TRANSACTION - "check-out tek transaction içinde yapılmalı:
--  konaklama kapatılır, ödeme kaydedilir, oda durumu güncellenir; herhangi bir
--  adım başarısız olursa tümü geri alınır (ROLLBACK)")
--
-- Tür   : PROCEDURE.
-- Adımlar (hepsi aynı transaction'da):
--   1) Konaklama satırı kilitlenir (FOR UPDATE) ve durumu kontrol edilir
--   2) Toplam ve kalan tutar hesaplanır (CALL sp_konaklama_tutari)
--   3) Konaklama kapatılır (gercek_cikis_zamani)  -> trigger 007: oda 'temizlikte'
--   4) Kalan tutar ödeme olarak kaydedilir        -> trigger 009: IslemLog
--   5) Rezervasyon 'tamamlandi' yapılır            -> trigger 009: IslemLog
-- ROLLBACK: Herhangi bir adımda hata olursa (ör. geçersiz ödeme türü 4. adımdaki
--   CHECK kısıtına takılırsa) PostgreSQL CALL komutunun tamamını geri alır:
--   3. adımda kapatılan konaklama ve trigger'ın değiştirdiği oda durumu da
--   eski haline döner. Prosedür kendi içinde COMMIT yapmaz; transaction'ı
--   çağıran taraf (backend) yönetir (BEGIN ... CALL ... COMMIT / ROLLBACK).
-- Kullanım (psql):
--   CALL sp_checkout(42, 'kart', NULL);   -- 3. parametre: alınan ödeme (OUT)
-- Hatalar:
--   P0002 konaklama yok | 55000 zaten check-out yapılmış | 23514 geçersiz ödeme türü
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE PROCEDURE sp_checkout(
    p_konaklama_id        INT,
    p_odeme_turu          VARCHAR,
    INOUT p_alinan_odeme  NUMERIC(10, 2) DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_rezervasyon_id INT;
    v_cikis          TIMESTAMP;
    v_oda            NUMERIC;
    v_hizmet         NUMERIC;
    v_toplam         NUMERIC;
    v_odenen         NUMERIC;
    v_kalan          NUMERIC;
BEGIN
    -- 1) Kilitle ve kontrol et (aynı konaklamaya eşzamanlı iki check-out sıraya girer)
    SELECT rezervasyon_id, gercek_cikis_zamani
      INTO v_rezervasyon_id, v_cikis
      FROM Konaklama
     WHERE id = p_konaklama_id
       FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Konaklama bulunamadı: #%', p_konaklama_id
            USING ERRCODE = 'no_data_found';                       -- P0002
    END IF;
    IF v_cikis IS NOT NULL THEN
        RAISE EXCEPTION 'Konaklama #% için check-out zaten % tarihinde yapılmış', p_konaklama_id, v_cikis
            USING ERRCODE = 'object_not_in_prerequisite_state';    -- 55000
    END IF;

    -- 2) Tutar (SP 2)
    CALL sp_konaklama_tutari(p_konaklama_id, v_oda, v_hizmet, v_toplam, v_odenen, v_kalan);

    -- 3) Konaklamayı kapat (trigger 007 odayı 'temizlikte' yapar)
    UPDATE Konaklama
       SET gercek_cikis_zamani = now()
     WHERE id = p_konaklama_id;

    -- 4) Kalan tutarı tahsil et (ön ödeme borcu kapattıysa yeni ödeme yok)
    IF v_kalan > 0 THEN
        INSERT INTO Odeme (konaklama_id, tutar, odeme_turu)
        VALUES (p_konaklama_id, v_kalan, p_odeme_turu);
    END IF;

    -- 5) Rezervasyonu tamamla
    UPDATE Rezervasyon
       SET durum = 'tamamlandi'
     WHERE id = v_rezervasyon_id;

    p_alinan_odeme := round(GREATEST(v_kalan, 0), 2);
END;
$$;

COMMENT ON PROCEDURE sp_checkout(INT, VARCHAR, NUMERIC) IS
    'TRANSACTION: Check-out (konaklama kapat + kalan ödeme + oda durumu + rezervasyon tamamla); hata olursa tümü geri alınır';

COMMIT;
