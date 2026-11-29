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
