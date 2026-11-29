-- =============================================================================
-- TEST VERİTABANI KURULUMU (otel_db_test)
-- Python testleri (pytest) asıl veritabanına (otel_db) dokunmadan bu ayrı
-- veritabanında çalışır. Bu betik:
--   1) otel_db_test yoksa oluşturur (varsa dokunmaz),
--   2) otel_db_test'e bağlanır,
--   3) temel şemayı (schema.sql) ve tüm migration'ları uygular.
-- schema.sql tabloları silip yeniden oluşturduğu için betik her çalıştırıldığında
-- test veritabanı temiz şemaya döner. Bu işlem YALNIZCA otel_db_test'te yapılır.
--
-- Çalıştırma (postgres veritabanına bağlanarak):
--   docker cp database/. otel_postgres_db:/tmp/database
--   docker exec otel_postgres_db psql -U postgres -d postgres -v ON_ERROR_STOP=1 -f /tmp/database/test_veritabani_kur.sql
-- =============================================================================
\set ON_ERROR_STOP on
SET client_min_messages = warning;

SELECT 'CREATE DATABASE otel_db_test'
 WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'otel_db_test')
\gexec

-- Bağlantı başarısız olursa betik burada durur (ON_ERROR_STOP);
-- aşağıdaki şema komutları asla başka bir veritabanında çalışmaz.
\c otel_db_test

SELECT current_database() = 'otel_db_test' AS dogru_veritabani \gset
\if :dogru_veritabani
    \ir schema.sql
    \ir migrate.sql
    \echo 'TEST VERİTABANI (otel_db_test) HAZIR'
\else
    \echo 'HATA: otel_db_test veritabanına bağlanılamadı, hiçbir şey yapılmadı.'
    \quit 1
\endif
