-- =============================================================================
-- TEST: Migration 017 - şartnamedeki indeksler var ve her sütunda tek indeks
-- Ön koşul: schema.sql ve migrations/001-017 uygulanmış olmalı.
-- Tek transaction içinde çalışır ve ROLLBACK ile biter.
-- =============================================================================

BEGIN;
\ir _yardimci.sql

-- Bir tablonun, ilk sütunu verilen sütun olan indekslerini listeler
CREATE FUNCTION pg_temp.indeksler(p_tablo text, p_sutun text)
RETURNS text LANGUAGE sql AS $$
    SELECT string_agg(i.relname, ',' ORDER BY i.relname)
      FROM pg_index x
      JOIN pg_class i     ON i.oid = x.indexrelid
      JOIN pg_attribute a ON a.attrelid = x.indrelid AND a.attnum = x.indkey[0]
     WHERE x.indrelid = p_tablo::regclass
       AND a.attname = p_sutun;
$$;

-- Bir sorgunun EXPLAIN planını satır satır döndürür
CREATE FUNCTION pg_temp.plan_satirlari(p_sql text)
RETURNS SETOF text LANGUAGE plpgsql AS $$
BEGIN
    RETURN QUERY EXECUTE 'EXPLAIN ' || p_sql;
END $$;

-- Şartname: oda numarası, misafir e-postası, rezervasyon tarihleri
SELECT pg_temp.esit_bekle('Oda.oda_no: yalnızca UNIQUE indeksi',
    $q$SELECT pg_temp.indeksler('oda', 'oda_no')$q$, 'oda_oda_no_key');
SELECT pg_temp.esit_bekle('Misafir.eposta: yalnızca UNIQUE indeksi',
    $q$SELECT pg_temp.indeksler('misafir', 'eposta')$q$, 'misafir_eposta_key');
SELECT pg_temp.esit_bekle('Misafir.tc_pasaport_no: yalnızca UNIQUE indeksi',
    $q$SELECT pg_temp.indeksler('misafir', 'tc_pasaport_no')$q$, 'misafir_tc_pasaport_no_key');
SELECT pg_temp.esit_bekle('Rezervasyon tarih indeksi duruyor',
    $q$SELECT pg_temp.indeksler('rezervasyon', 'giris_tarihi')$q$, 'idx_rezervasyon_tarihler');
SELECT pg_temp.esit_bekle('Çakışma trigger''ı için oda+tarih indeksi duruyor',
    $q$SELECT pg_temp.indeksler('rezervasyon', 'oda_id')$q$, 'idx_rezervasyon_oda_tarih');

-- Planlayıcı, büyük tabloda (sıralı okuma pahalıyken) bu indeksleri seçebiliyor
SET LOCAL enable_seqscan = off;   -- yalnızca bu transaction: küçük tabloda da indeks planını görmek için
SELECT pg_temp.esit_bekle('E-posta araması misafir_eposta_key kullanıyor',
    $q$SELECT EXISTS (SELECT 1 FROM pg_temp.plan_satirlari($p$SELECT * FROM Misafir WHERE eposta = 'x@example.com'$p$) p
                       WHERE p LIKE '%misafir_eposta_key%')::text$q$, 'true');
SELECT pg_temp.esit_bekle('Oda numarası araması oda_oda_no_key kullanıyor',
    $q$SELECT EXISTS (SELECT 1 FROM pg_temp.plan_satirlari($p$SELECT * FROM Oda WHERE oda_no = '101'$p$) p
                       WHERE p LIKE '%oda_oda_no_key%')::text$q$, 'true');

\echo 'MIGRATION 017 TESTLERİ GEÇTİ (değişiklikler geri alınıyor)'
ROLLBACK;
