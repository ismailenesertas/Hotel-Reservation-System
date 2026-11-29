# İndeks Performans Karşılaştırması

Şartname: *"Sık sorgulanan sütunlara (rezervasyon tarihleri, oda numarası, misafir e-postası) indeks tanımlanmalı ve indeksli/indekssiz sorgu süresi farkı raporda gösterilmelidir."*

## Tanımlı indeksler

| Sütun(lar) | İndeks | Nasıl oluştu | Kullanıldığı yer |
|---|---|---|---|
| `Rezervasyon(giris_tarihi, cikis_tarihi)` | `idx_rezervasyon_tarihler` | `CREATE INDEX` (schema.sql) | Tarih aralığı sorguları, günlük giriş/çıkış listesi, raporlar |
| `Rezervasyon(oda_id, giris_tarihi, cikis_tarihi, durum)` | `idx_rezervasyon_oda_tarih` | `CREATE INDEX` (schema.sql) | Çakışma trigger'ı (005), boş oda prosedürü |
| `Oda(oda_no)` | `oda_oda_no_key` | `UNIQUE` kısıtı (otomatik) | Oda numarası ile arama |
| `Misafir(eposta)` | `misafir_eposta_key` | `UNIQUE` kısıtı (otomatik) | Giriş / kayıt sırasında e-posta araması |
| `Misafir(tc_pasaport_no)` | `misafir_tc_pasaport_no_key` | `UNIQUE` kısıtı (otomatik) | Kimlik numarası ile arama |
| `SezonFiyati(oda_tipi_id, baslangic_tarihi, bitis_tarihi)` | `idx_sezon_fiyati_tarih` | `CREATE INDEX` (schema.sql) | Gece gece fiyat hesabı |

> **Not:** PostgreSQL her `UNIQUE` kısıtı için otomatik olarak bir B-tree indeks oluşturur. İlk şemada `oda_no`, `eposta` ve `tc_pasaport_no` için ayrıca `CREATE INDEX` ile ikinci birer indeks tanımlanmıştı. Bu kopyalar okumayı hızlandırmadığı, yalnızca her eklemede iki indeksin güncellenmesine yol açtığı için **migration 017** ile kaldırıldı. Aşağıdaki ölçümler, sorguların UNIQUE indekslerini kullandığını gösteriyor.

## Yöntem

Betik: [`database/performance/indeks_karsilastirma.sql`](../database/performance/indeks_karsilastirma.sql)

1. Örnek veride (20 oda, 595 rezervasyon) fark ölçülemez; PostgreSQL bu kadar küçük tabloyu zaten sıralı okur. Bu yüzden betik tek bir transaction içinde geçici olarak **200.000 misafir, 50.000 oda ve 500.000 rezervasyon** üretir.
2. Her sorgu `EXPLAIN (ANALYZE)` ile önce bir kez ısınma için, sonra 5 kez çalıştırılır; tabloda 5 ölçümün **ortalaması** yer alır.
3. İndeksler aynı transaction içinde kaldırılır (`DROP INDEX`, `ALTER TABLE ... DROP CONSTRAINT`) ve aynı sorgular tekrar ölçülür.
4. Betik `ROLLBACK` ile biter. Üretilen veri ve kaldırılan indeksler geri gelir, çünkü PostgreSQL'de DDL komutları da transaction'a dahildir. Ölçüm öncesi ve sonrası satır ve indeks sayıları karşılaştırılarak veritabanının değişmediği doğrulandı.

Ortam: PostgreSQL 15.19 (Docker, `postgres:15-alpine`), Windows 11 üzerinde Docker Desktop.

## Sonuçlar

| # | Sorgu | İndeksli plan | İndeksli (ms) | İndekssiz plan | İndekssiz (ms) | Hızlanma |
|---|---|---|---:|---|---:|---:|
| 1 | Rezervasyon tarihleri: bir haftada giriş yapanlar | Index Only Scan (`idx_rezervasyon_tarihler`) | 0,036 | Seq Scan | 17,170 | **~477 kat** |
| 2 | Oda numarası ile oda arama | Index Scan (`oda_oda_no_key`) | 0,023 | Seq Scan | 2,184 | **~95 kat** |
| 3 | Misafir e-postası ile arama (giriş/kayıt) | Index Scan (`misafir_eposta_key`) | 0,023 | Seq Scan | 13,251 | **~576 kat** |
| 4 | Çakışma kontrolü (trigger 005 sorgusu, oda + tarih) | Bitmap Heap Scan (`idx_rezervasyon_oda_tarih`) | 0,046 | Seq Scan | 18,475 | **~402 kat** |

Ölçülen sorgular:
```sql
-- 1
SELECT count(*) FROM Rezervasyon WHERE giris_tarihi BETWEEN '2020-03-01' AND '2020-03-07';
-- 2
SELECT * FROM Oda WHERE oda_no = 'P25000';
-- 3
SELECT * FROM Misafir WHERE eposta = 'perf150000@example.com';
-- 4  (oda kimliği sabit; trigger'da NEW.oda_id olarak gelir)
SELECT 1 FROM Rezervasyon r
 WHERE r.oda_id = <id> AND r.durum <> 'iptal'
   AND daterange(r.giris_tarihi, r.cikis_tarihi, '[)') && daterange('2020-03-01', '2020-03-05', '[)')
 LIMIT 1;
```

Süreler makineye göre değişir; aynı betik iki kez daha çalıştırıldığında hızlanma oranları her sorguda 65 ile 630 kat arasında kaldı. Sonuç değişmedi: indeksli sorgular milisaniyenin altında kalırken indekssiz sorgular tablonun tamamını okuyor.

## Yorum

- **Seq Scan ve Index Scan:** İndeks yokken PostgreSQL aranan satırı bulmak için tablonun tüm satırlarını okur (500.000 rezervasyon, 200.000 misafir). B-tree indeks ise aranan değere logaritmik sayıda adımda ulaşır. Tablo büyüdükçe aradaki fark da büyür.
- **Index Only Scan (sorgu 1):** `count(*)` için gereken bütün bilgi (giriş tarihi) indeksin içinde bulunduğu için tabloya hiç gidilmez.
- **Çakışma trigger'ı (sorgu 4):** Her rezervasyon ekleme ve güncellemesinde çalışır. İndeks olmasaydı tablo büyüdükçe **her rezervasyon işlemi** yavaşlardı. `idx_rezervasyon_oda_tarih` indeksinin ilk sütunu `oda_id` olduğu için sorgu yalnızca o odanın rezervasyonlarına bakar.
- **Bedeli:** İndeksler okumayı hızlandırır, ama her INSERT/UPDATE işleminde indekslerin de güncellenmesi gerekir ve diskte yer kaplar. Bu yüzden yalnızca sık sorgulanan sütunlara indeks tanımlandı ve kopya indeksler kaldırıldı.

## Tekrar çalıştırma

Betik kalıcı değişiklik yapmaz, ama çalıştığı süre boyunca tabloları kilitler. Bu yüzden ayrı bir test veritabanında veya geçici bir konteynerde çalıştırılması önerilir:

```powershell
docker cp database/. otel_postgres_db:/tmp/database
docker exec otel_postgres_db psql -U postgres -d otel_db -f /tmp/database/performance/indeks_karsilastirma.sql
```
