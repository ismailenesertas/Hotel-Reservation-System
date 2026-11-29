"""
REPOSITORY katmanı: veritabanına erişen TEK katman.

Her repository bir tablo grubunun SQL sorgularını içerir: tablolar üzerinde CRUD,
view'lardan okuma (vw_...) ve stored procedure çağrıları (CALL sp_...).
Fonksiyonlar dışarıdan bir cursor alır; transaction'ı açan ve kapatan
service katmanıdır. Böylece birden fazla repository çağrısı tek transaction
içinde (hep birlikte commit ya da rollback) çalışabilir.
Bütün sorgular parametreli yazılır (%s).
"""
