-- =============================================================================
-- MIGRATION 018: TC kimlik / pasaport numarası geçerlilik kontrolü
--
-- Sorun : Misafir.tc_pasaport_no 30 karaktere kadar HER metni kabul ediyordu;
--         uydurma veya hatalı TC numarası kaydedilebiliyordu.
-- Kural : Değer ya TC kimlik numarası ya da pasaport numarasıdır.
--   TC (yalnızca rakam): 11 hane, ilk hane 0 olamaz ve
--       10. hane = ((1+3+5+7+9. haneler) x 7 - (2+4+6+8. haneler)) mod 10
--       11. hane = (ilk 10 hanenin toplamı) mod 10
--   Pasaport: 6-20 karakter, yalnızca büyük harf ve rakam, en az bir harf
--       (tamamı rakam olan değer TC kuralına tabidir).
-- Uygulama: fn_kimlik_no_gecerli (IMMUTABLE FUNCTION) + CHECK kısıtı.
--
-- NOT VALID: Kısıt yeni eklenen ve değiştirilen kayıtlar için hemen geçerlidir;
--   tabloda zaten bulunan kayıtlar taranmaz. Eski örnek verideki uydurma numaralar
--   böylece silinmeden kalır. Veri düzeltildikten / yenilendikten sonra
--     ALTER TABLE Misafir VALIDATE CONSTRAINT chk_misafir_kimlik_no;
--   ile bütün tablo doğrulanır.
-- Not   : fn_kimlik_no_gecerli bir FUNCTION'dır (stored procedure sayılmaz).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE FUNCTION fn_kimlik_no_gecerli(p_no TEXT)
RETURNS BOOLEAN
LANGUAGE plpgsql
IMMUTABLE
AS $$
DECLARE
    h    INT[];
    tek  INT;
    cift INT;
BEGIN
    IF p_no IS NULL THEN
        RETURN false;
    END IF;

    IF p_no ~ '^[0-9]+$' THEN                       -- yalnızca rakam: TC kimlik no
        IF p_no !~ '^[1-9][0-9]{10}$' THEN
            RETURN false;
        END IF;
        h    := ARRAY(SELECT substr(p_no, i, 1)::int FROM generate_series(1, 11) AS i);
        tek  := h[1] + h[3] + h[5] + h[7] + h[9];
        cift := h[2] + h[4] + h[6] + h[8];
        -- ((x % 10) + 10) % 10: PostgreSQL'de negatif sayının modu negatif çıkar
        RETURN (((tek * 7 - cift) % 10) + 10) % 10 = h[10]
           AND (tek + cift + h[10]) % 10 = h[11];
    END IF;

    RETURN p_no ~ '^[A-Z0-9]{6,20}$';                -- pasaport
END;
$$;

COMMENT ON FUNCTION fn_kimlik_no_gecerli(TEXT) IS
    'TC kimlik numarası (algoritma) veya pasaport numarası (6-20 büyük harf/rakam) geçerli mi?';

ALTER TABLE Misafir DROP CONSTRAINT IF EXISTS chk_misafir_kimlik_no;
ALTER TABLE Misafir ADD CONSTRAINT chk_misafir_kimlik_no
    CHECK (fn_kimlik_no_gecerli(tc_pasaport_no)) NOT VALID;

COMMIT;
