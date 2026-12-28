-- =============================================================================
-- OTEL REZERVASYON VE KONAKLAMA YÖNETİM SİSTEMİ - TESLİM SQL BETİĞİ 5/5
-- İndeksli / indekssiz sorgu süresi karşılaştırması
-- Hazırlayan: İsmail Enes ERTAŞ | PostgreSQL 15
-- Geçici büyük veri üretir ve ROLLBACK ile biter; kalıcı değişiklik yapmaz.
-- Çalıştırma sırası: 01 -> 02 -> 03 -> 04 (05 isteğe bağlı). psql, pgAdmin ve DBeaver ile çalışır.
-- =============================================================================

-- =============================================================================
-- İNDEKS PERFORMANS KARŞILAŞTIRMASI (EXPLAIN ANALYZE)
-- Şartname: "Sık sorgulanan sütunlara (rezervasyon tarihleri, oda numarası,
--            misafir e-postası) indeks tanımlanmalı ve indeksli/indekssiz sorgu
--            süresi farkı raporda gösterilmelidir."
--
-- Yöntem:
--   1) Küçük örnek veride fark görünmez (PostgreSQL küçük tabloyu zaten sıralı
--      okur). Bu yüzden geçici olarak büyük veri üretilir:
--      200.000 misafir, 50.000 oda, 500.000 rezervasyon.
--   2) Her sorgu indeksler VARKEN ölçülür (1 ısınma + 5 ölçüm, ortalama ve en iyi).
--   3) İndeksler aynı transaction içinde kaldırılır ve sorgular tekrar ölçülür.
--   4) Sonunda ROLLBACK: üretilen veri ve kaldırılan indeksler geri gelir.
--      PostgreSQL'de DDL (DROP INDEX, ALTER TABLE) de transaction içindedir.
--
-- Çalıştırma: Kalıcı değişiklik yapmaz; ancak çalıştığı süre boyunca tabloları
-- kilitler. Bu yüzden ayrı bir test veritabanında / geçici konteynerde çalıştırın:
--   docker exec <konteyner> psql -U postgres -d otel_db -f /tmp/database/performance/indeks_karsilastirma.sql
-- Ön koşul: schema.sql ve migrate.sql uygulanmış olmalı.
-- =============================================================================
SET client_min_messages = warning;   -- "does not exist, skipping" gibi bilgi mesajlarını gizle

BEGIN;

-- -----------------------------------------------------------------------------
-- 1) Büyük test verisi
-- Trigger ve FK kontrolleri yalnızca bu transaction'da kapatılır (veri üretimini
-- hızlandırmak için; ölçülen sorgular SELECT olduğu için sonuçları etkilemez).
-- -----------------------------------------------------------------------------
SET LOCAL session_replication_role = replica;
SELECT setseed(0.7);

INSERT INTO OdaTipi (tip_adi, kapasite, temel_fiyat) VALUES ('perf_tip', 4, 1000);

INSERT INTO Oda (oda_no, kat, oda_tipi_id)
SELECT 'P' || i, 1 + i % 20, (SELECT id FROM OdaTipi WHERE tip_adi = 'perf_tip')
FROM generate_series(1, 50000) AS i;

INSERT INTO Misafir (ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
SELECT 'Perf', 'Misafir' || i, 'P' || lpad(i::text, 10, '0'), '0500' || lpad(i::text, 7, '0'),
       'perf' || i || '@example.com', DATE '1970-01-01' + (i % 15000)
FROM generate_series(1, 200000) AS i;

INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi, durum)
SELECT m.lo + floor(random() * (m.hi - m.lo + 1))::int,
       o.lo + floor(random() * (o.hi - o.lo + 1))::int,
       g.giris, g.giris + 1 + floor(random() * 6)::int, 1, 'tamamlandi'
FROM generate_series(1, 500000) AS i
CROSS JOIN (SELECT min(id) AS lo, max(id) AS hi FROM Misafir WHERE ad = 'Perf') m
CROSS JOIN (SELECT min(id) AS lo, max(id) AS hi FROM Oda WHERE oda_no LIKE 'P%') o
CROSS JOIN LATERAL (SELECT DATE '2016-01-01' + floor(random() * 3650)::int AS giris) g;

SET LOCAL session_replication_role = origin;
ANALYZE OdaTipi, Oda, Misafir, Rezervasyon;   -- planlayıcı istatistikleri

-- -----------------------------------------------------------------------------
-- 2) Ölçüm altyapısı
-- -----------------------------------------------------------------------------
CREATE TEMP TABLE olcum (
    sira      INT,
    sorgu     TEXT,
    durum     TEXT,      -- 'indeksli' / 'indekssiz'
    plan      TEXT,      -- tabloya erişim yöntemi (+ kullanılan indeks)
    ort_ms    NUMERIC,
    min_ms    NUMERIC
);

-- EXPLAIN (ANALYZE, FORMAT JSON) ile sorguyu 1 ısınma + p_tekrar kez çalıştırır
CREATE FUNCTION pg_temp.olc(p_sira INT, p_ad TEXT, p_durum TEXT, p_sql TEXT, p_tekrar INT DEFAULT 5)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    j       jsonb;
    dugum   jsonb;
    sureler NUMERIC[] := '{}';
BEGIN
    EXECUTE 'EXPLAIN (ANALYZE, FORMAT JSON) ' || p_sql INTO j;   -- ısınma (önbellek)
    FOR i IN 1..p_tekrar LOOP
        EXECUTE 'EXPLAIN (ANALYZE, FORMAT JSON) ' || p_sql INTO j;
        sureler := sureler || (j -> 0 ->> 'Execution Time')::numeric;
    END LOOP;

    -- Planda tabloya erişen ilk düğüm (Seq Scan / Index Scan / Bitmap Heap Scan ...)
    dugum := jsonb_path_query_first(j, 'lax $.** ? (exists (@."Relation Name"))');

    INSERT INTO olcum VALUES (
        p_sira, p_ad, p_durum,
        -- İndeks adı Bitmap planlarında alt düğümde durur; planın tamamında aranır
        (dugum ->> 'Node Type')
            || COALESCE(' (' || (jsonb_path_query_first(j, 'lax $.**."Index Name"') #>> '{}') || ')', ''),
        round((SELECT avg(s) FROM unnest(sureler) s), 3),
        round((SELECT min(s) FROM unnest(sureler) s), 3));
END $$;

-- Ölçülen sorgular (uygulamanın gerçekten çalıştıracağı türden)
CREATE TEMP TABLE sorgular (sira INT, ad TEXT, sql TEXT);
INSERT INTO sorgular VALUES
    (1, 'Rezervasyon tarihleri: bir haftada giriş yapanlar',
        $q$SELECT count(*) FROM Rezervasyon WHERE giris_tarihi BETWEEN '2020-03-01' AND '2020-03-07'$q$),
    (2, 'Oda numarası ile oda arama',
        $q$SELECT * FROM Oda WHERE oda_no = 'P25000'$q$),
    (3, 'Misafir e-postası ile arama (giriş/kayıt)',
        $q$SELECT * FROM Misafir WHERE eposta = 'perf150000@example.com'$q$),
    -- Oda kimliği sorguya sabit olarak yazılır (trigger'da da NEW.oda_id sabittir);
    -- böylece plan, rezervasyon tablosuna erişim yöntemini gösterir.
    (4, 'Çakışma kontrolü (trigger 005 sorgusu, oda + tarih)',
        format($q$SELECT 1 FROM Rezervasyon r
            WHERE r.oda_id = %s
              AND r.durum <> 'iptal'
              AND daterange(r.giris_tarihi, r.cikis_tarihi, '[)') && daterange('2020-03-01', '2020-03-05', '[)')
            LIMIT 1$q$, (SELECT id FROM Oda WHERE oda_no = 'P25000')));

-- -----------------------------------------------------------------------------
-- 3) İndeksler VARKEN
-- -----------------------------------------------------------------------------
SELECT pg_temp.olc(sira, ad, 'indeksli', sql) FROM sorgular ORDER BY sira;

-- -----------------------------------------------------------------------------
-- 4) İndeksler YOKKEN (aynı transaction içinde kaldırılır; ROLLBACK ile geri gelir)
--    oda_no ve eposta indeksleri UNIQUE kısıtına ait olduğu için kısıt kaldırılır.
-- -----------------------------------------------------------------------------
DROP INDEX idx_rezervasyon_tarihler;
DROP INDEX idx_rezervasyon_oda_tarih;
ALTER TABLE Oda     DROP CONSTRAINT oda_oda_no_key;
ALTER TABLE Misafir DROP CONSTRAINT misafir_eposta_key;
DROP INDEX IF EXISTS idx_oda_no;           -- migration 017 öncesi şemalar için
DROP INDEX IF EXISTS idx_misafir_eposta;
ANALYZE Oda, Misafir, Rezervasyon;

SELECT pg_temp.olc(sira, ad, 'indekssiz', sql) FROM sorgular ORDER BY sira;

-- -----------------------------------------------------------------------------
-- 5) Sonuç tablosu
-- -----------------------------------------------------------------------------
SELECT a.sira                         AS "#",
       a.sorgu                        AS "Sorgu",
       a.plan                         AS "İndeksli plan",
       a.ort_ms                       AS "İndeksli (ms)",
       b.plan                         AS "İndekssiz plan",
       b.ort_ms                       AS "İndekssiz (ms)",
       round(b.ort_ms / NULLIF(a.ort_ms, 0), 1) AS "Hızlanma (kat)"
  FROM olcum a
  JOIN olcum b ON b.sira = a.sira AND b.durum = 'indekssiz'
 WHERE a.durum = 'indeksli'
 ORDER BY a.sira;

SELECT version() AS "PostgreSQL";

ROLLBACK;   -- üretilen veri ve kaldırılan indeksler geri alınır
