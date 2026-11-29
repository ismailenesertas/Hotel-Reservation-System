-- =============================================================================
-- TEST: Migration 018 - TC kimlik / pasaport numarası geçerliliği
-- Ön koşul: schema.sql ve migrations/001-018 uygulanmış olmalı.
-- Tek transaction içinde çalışır ve ROLLBACK ile biter.
-- =============================================================================

BEGIN;
\ir _yardimci.sql

-- Fonksiyon: geçerli değerler
SELECT pg_temp.esit_bekle('Geçerli TC (10000000146)', $q$SELECT fn_kimlik_no_gecerli('10000000146')::text$q$, 'true');
SELECT pg_temp.esit_bekle('Geçerli TC (12345678950)', $q$SELECT fn_kimlik_no_gecerli('12345678950')::text$q$, 'true');
SELECT pg_temp.esit_bekle('Geçerli pasaport (U12345678)', $q$SELECT fn_kimlik_no_gecerli('U12345678')::text$q$, 'true');

-- Fonksiyon: geçersiz değerler
SELECT pg_temp.esit_bekle('TC: 10. hane yanlış',      $q$SELECT fn_kimlik_no_gecerli('12345678940')::text$q$, 'false');
SELECT pg_temp.esit_bekle('TC: 11. hane yanlış',      $q$SELECT fn_kimlik_no_gecerli('12345678951')::text$q$, 'false');
SELECT pg_temp.esit_bekle('TC: 0 ile başlayamaz',     $q$SELECT fn_kimlik_no_gecerli('01234567890')::text$q$, 'false');
SELECT pg_temp.esit_bekle('TC: 10 hane',              $q$SELECT fn_kimlik_no_gecerli('1234567895')::text$q$, 'false');
SELECT pg_temp.esit_bekle('Pasaport: küçük harf',     $q$SELECT fn_kimlik_no_gecerli('u12345678')::text$q$, 'false');
SELECT pg_temp.esit_bekle('Pasaport: tire',           $q$SELECT fn_kimlik_no_gecerli('AB-12345')::text$q$, 'false');
SELECT pg_temp.esit_bekle('Pasaport: 5 karakter',     $q$SELECT fn_kimlik_no_gecerli('AB123')::text$q$, 'false');
SELECT pg_temp.esit_bekle('NULL',                     $q$SELECT fn_kimlik_no_gecerli(NULL)::text$q$, 'false');

-- Kısıt: yeni kayıtlar
SELECT pg_temp.basari_bekle('Geçerli TC ile misafir eklenir',
    $q$INSERT INTO Misafir (ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
       VALUES ('A', 'B', '10000000146', '1', 'k018a@example.com', '1990-01-01')$q$);
SELECT pg_temp.hata_bekle_mesaj('Geçersiz TC ile misafir eklenemez', '23514', 'chk_misafir_kimlik_no',
    $q$INSERT INTO Misafir (ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
       VALUES ('A', 'B', '12345678901', '1', 'k018b@example.com', '1990-01-01')$q$);

-- NOT VALID: kısıttan önce eklenmiş geçersiz kayıt silinmez, ama değiştirildiğinde denetlenir
ALTER TABLE Misafir DROP CONSTRAINT chk_misafir_kimlik_no;
INSERT INTO Misafir (id, ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
    VALUES (91801, 'Eski', 'Kayit', '11111111111', '1', 'k018c@example.com', '1990-01-01');
ALTER TABLE Misafir ADD CONSTRAINT chk_misafir_kimlik_no CHECK (fn_kimlik_no_gecerli(tc_pasaport_no)) NOT VALID;
SELECT pg_temp.esit_bekle('NOT VALID: eski geçersiz kayıt duruyor',
    $q$SELECT count(*)::text FROM Misafir WHERE id = 91801$q$, '1');
SELECT pg_temp.hata_bekle_mesaj('NOT VALID: eski kayıt güncellenirken denetlenir', '23514', 'chk_misafir_kimlik_no',
    $q$UPDATE Misafir SET telefon = '2' WHERE id = 91801$q$);
SELECT pg_temp.hata_bekle_mesaj('VALIDATE: geçersiz kayıt varken tüm tablo doğrulanamaz', '23514', 'chk_misafir_kimlik_no',
    $q$ALTER TABLE Misafir VALIDATE CONSTRAINT chk_misafir_kimlik_no$q$);

\echo 'MIGRATION 018 TESTLERİ GEÇTİ (değişiklikler geri alınıyor)'
ROLLBACK;
