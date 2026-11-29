-- =============================================================================
-- TÜM VERİTABANI TESTLERİNİ ÇALIŞTIRIR
-- Ön koşul: schema.sql ve migrate.sql uygulanmış olmalı.
-- Her test dosyası kendi transaction'ında çalışır ve ROLLBACK ile biter;
-- veritabanında kalıcı değişiklik olmaz. İlk başarısız testte durur.
-- =============================================================================
\set ON_ERROR_STOP on

\ir schema_constraints_test.sql
\ir 001_durum_degerleri_test.sql
\ir 002_kullanici_tekil_hesap_test.sql
\ir 003_konaklama_cikis_test.sql
\ir 004_sezon_fiyati_cakisma_test.sql
\ir 005_rezervasyon_cakisma_test.sql
\ir 006_rezervasyon_kapasite_test.sql
\ir 007_oda_durumu_checkin_checkout_test.sql
\ir 008_temizlik_oda_durumu_test.sql
\ir 009_islem_log_test.sql
\ir 010_view_bugun_giris_cikis_test.sql
\ir 011_view_oda_durumu_test.sql
\ir 012_fn_oda_tutari_test.sql
\ir 013_sp_konaklama_tutari_test.sql
\ir 014_sp_bos_odalar_test.sql
\ir 015_sp_aylik_rapor_test.sql
\ir 016_sp_checkout_test.sql
\ir 017_indeksler_test.sql
\ir 018_kimlik_no_test.sql

\echo '=== TÜM VERİTABANI TESTLERİ GEÇTİ ==='
