# IDE ve SQL Sunum Rehberi

Bu rehber, veritabanını VS Code (veya Cursor) üzerinden açıp hocaya canlı olarak göstermek için
adım adım komutları ve **denenmiş** SQL sorgularını içerir. Her sorgu `otel_db` üzerinde çalıştırılıp
sonucu kontrol edilmiştir.

> **Güvenlik kuralı:** Bu rehberdeki değişiklik yapan bütün gösterimler `BEGIN … ROLLBACK` ile
> sarılmıştır; veritabanında iz bırakmaz. Kalıcı değişiklik yalnızca 8.2'deki COMMIT gösteriminde
> yapılır ve hemen ardından geri temizlenir. `DROP`, `TRUNCATE` veya `docker volume rm` kullanmayın.

## İçindekiler

0. [Sunum öncesi hazırlık](#0-sunum-öncesi-hazırlık)
1. [VS Code'dan PostgreSQL'e bağlanma](#1-vs-codedan-postgresqle-bağlanma)
2. [Tabloları ve sütunları görüntüleme](#2-tabloları-ve-sütunları-görüntüleme)
3. [Primary Key / Foreign Key ilişkileri](#3-primary-key--foreign-key-ilişkileri)
4. [JOIN sorguları](#4-join-sorguları)
5. [Trigger'lar](#5-triggerlar)
6. [Stored procedure ve function'lar](#6-stored-procedure-ve-functionlar)
7. [View'lar](#7-viewlar)
8. [Transaction: COMMIT, ROLLBACK, SAVEPOINT](#8-transaction-commit-rollback-savepoint)
9. [İşlem günlüğü ve indeksler](#9-işlem-günlüğü-ve-indeksler)
10. [10 dakikalık sunum akışı](#10-10-dakikalık-sunum-akışı)
11. [Hocanın sorabileceği sorular](#11-hocanın-sorabileceği-sorular)
12. [Sorun giderme](#12-sorun-giderme)

---

## 0. Sunum öncesi hazırlık

PowerShell'i proje klasöründe açın.

```powershell
# 1) Docker Desktop açık olmalı; veritabanı konteyneri çalışıyor mu?
docker ps --format "{{.Names}} {{.Status}}"
#   otel_postgres_db  Up ... (healthy)  görünmeli. Görünmüyorsa:
docker compose --env-file backend/.env up -d

# 2) Web sunucusunu başlatın (ayrı bir terminalde açık kalsın)
cd backend
..\.venv\Scripts\python run.py
#   Tarayıcı: http://127.0.0.1:5000/      Swagger: http://127.0.0.1:5000/apidocs/
```

### 0.1 Yönetici ve resepsiyon hesapları (ilk kez bir defa)

Personel hesapları şemayla ya da örnek veriyle **gelmez**; parolayı sizin belirlemeniz için ayrı bir
betikle oluşturulur. Hesap yoksa giriş ekranı "Kullanıcı adı veya parola hatalı" der.

```powershell
cd backend
..\.venv\Scripts\python -m scripts.ornek_kullanicilar
#   Parola sorulur (en az 8 karakter), iki kez yazın. Ekranda karakter görünmeyebilir.
```

Git Bash'te parola sorusu takılırsa parolayı doğrudan verin:

```powershell
..\.venv\Scripts\python -m scripts.ornek_kullanicilar --sifre "BurayaParolaniz"
```

Oluşan hesaplar (hepsinin parolası aynıdır):

| Kullanıcı adı | Rol | Girişten sonra açılan sayfa |
|---|---|---|
| `yonetici` | Yönetici | `/yonetici` (Raporlar) + resepsiyon ekranları |
| `resepsiyon1`, `resepsiyon2` | Resepsiyon | `/resepsiyon` (Günlük İşlemler) |
| `misafir01` … `misafir05` | Misafir | `/` (Oda arama) |

Betik var olan hesapları atlar, tekrar çalıştırmak güvenlidir. Hesapların oluştuğunu SQL ile görmek için
(parola özetleri gösterilmez):

```sql
SELECT id, kullanici_adi, rol, personel_id, misafir_id FROM Kullanici ORDER BY rol, kullanici_adi;
```

Giriş ekranı: `http://127.0.0.1:5000/giris` → kullanıcı adı `yonetici`, belirlediğiniz parola.

---

## 1. VS Code'dan PostgreSQL'e bağlanma

Bağlantı bilgileri `backend/.env` dosyasındadır (parolayı oradan okuyun, hiçbir yere kopyalamayın):

| Alan | Değer |
|---|---|
| Sunucu (host) | `127.0.0.1` |
| Port | `5432` (`DB_PORT`) |
| Veritabanı | `otel_db` |
| Kullanıcı | `postgres` (`DB_USER`) |
| Parola | `backend/.env` içindeki `DB_PASS` |
| SSL | Kapalı (yerel bağlantı) |

### 1.1 Yöntem A — SQLTools (VS Code'da kurulu)

Eklentiler: **SQLTools** (`mtxr.sqltools`) ve **SQLTools PostgreSQL/Cockroach Driver** (`mtxr.sqltools-driver-pg`).

1. Sol çubukta **SQLTools** simgesine (silindir) tıklayın → **Add New Connection** → **PostgreSQL**.
2. Alanları doldurun:
   - Connection name: `Otel DB (yerel)`
   - Server address: `127.0.0.1`, Port: `5432`
   - Database: `otel_db`, Username: `postgres`
   - Password mode: **Ask on connect** (parola ayarlara kaydedilmez)
3. **Test Connection** → **Save Connection** → bağlantının yanındaki fişe tıklayıp bağlanın.
4. Sol ağaçta **Schemas → public → Tables / Views** altında tablolar ve sütunlar görünür.
5. Sorgu yazmak için bağlantıya sağ tıklayın → **New SQL File**.
   - İmlecin bulunduğu sorguyu çalıştırmak: `Ctrl+E Ctrl+E`
   - Seçili bölümü çalıştırmak: bölümü seçip `Ctrl+E Ctrl+E`

> **Önemli (transaction gösterimi):** `BEGIN … ROLLBACK` bloklarını **tamamını seçip tek seferde**
> çalıştırın. Satırları tek tek çalıştırırsanız eklenti her satırı farklı bir bağlantıdan gönderebilir ve
> `BEGIN` ile `ROLLBACK` aynı oturumda olmaz. Transaction gösterimi için en güvenilir yol 1.3'teki
> terminaldir.

### 1.2 Yöntem B — Microsoft PostgreSQL eklentisi (Cursor'da kurulu)

1. Sol çubukta **PostgreSQL** (fil) simgesi → **Add Connection**.
2. Server name `127.0.0.1`, authentication **Password**, user `postgres`, parola `DB_PASS`,
   database `otel_db`, port `5432` → **Connect**.
3. Nesne gezgininde **Databases → otel_db → Schemas → public** altında Tables, Views, Functions,
   Procedures görünür. Bir tabloya sağ tıklayıp **Select Top 1000** ile içeriği açabilirsiniz.
4. Yeni sorgu: bağlantıya sağ tıklayın → **New Query**, sorguyu editörün üstündeki ▷ (**Run**) düğmesiyle
   çalıştırın; sonuç alttaki tabloda görünür.

### 1.3 Yöntem C — VS Code terminalinde psql (transaction gösterimi için önerilen)

VS Code'da üst menüden **Terminal → New Terminal** ile terminal açın:

```powershell
docker exec -it otel_postgres_db psql -U postgres -d otel_db
```

Konteyner içinden bağlandığı için parola sorulmaz. Kullanışlı psql komutları:

| Komut | Ne yapar |
|---|---|
| `\dt` | Tabloları listeler |
| `\d rezervasyon` | Tablonun sütunları, PK, FK, CHECK, indeks ve trigger'ları |
| `\dv` | View'ları listeler |
| `\df` | Function ve procedure'leri listeler |
| `\sf sp_checkout` | Bir procedure/function'ın kaynak kodunu gösterir |
| `\d+ vw_oda_durumu` | View'ın tanımını (SELECT'ini) gösterir |
| `\x` | Geniş satırları alt alta gösterir (aç/kapa) |
| `\q` | Çıkış |

Bir SQL dosyasını çalıştırmak (ör. veritabanı testleri, hepsi ROLLBACK ile biter):

```powershell
docker cp database/. otel_postgres_db:/tmp/database
docker exec otel_postgres_db psql -U postgres -d otel_db -f /tmp/database/tests/run_all.sql
```

---

## 2. Tabloları ve sütunları görüntüleme

```sql
-- Bütün tablo ve view'lar (13 tablo + 2 view)
SELECT table_name, table_type
  FROM information_schema.tables
 WHERE table_schema = 'public'
 ORDER BY table_type, table_name;

-- Bir tablonun sütunları, veri tipleri, NULL olabilir mi, varsayılan değer
SELECT column_name, data_type, is_nullable, column_default
  FROM information_schema.columns
 WHERE table_schema = 'public' AND table_name = 'rezervasyon'
 ORDER BY ordinal_position;

-- Tablo içeriği
SELECT * FROM OdaTipi;
SELECT * FROM Oda ORDER BY oda_no;
SELECT id, ad, soyad, eposta FROM Misafir ORDER BY id LIMIT 10;
```

> PostgreSQL tırnaksız adları küçük harfe çevirir: `Rezervasyon` ile `rezervasyon` aynı tablodur.
> `information_schema` sorgularında ad **küçük harfle** yazılır.

Şemanın tamamı (CREATE TABLE betiği): [`database/schema.sql`](../database/schema.sql).
ER diyagramı: [`docs/er_diyagrami.md`](er_diyagrami.md).

---

## 3. Primary Key / Foreign Key ilişkileri

```sql
-- Her tablonun birincil anahtarı (PK)
SELECT tc.table_name, kcu.column_name
  FROM information_schema.table_constraints tc
  JOIN information_schema.key_column_usage kcu ON kcu.constraint_name = tc.constraint_name
 WHERE tc.constraint_type = 'PRIMARY KEY' AND tc.table_schema = 'public'
 ORDER BY tc.table_name;

-- Bütün yabancı anahtarlar (FK): hangi tablo hangi tabloya bağlı, silmede ne olur
SELECT conrelid::regclass         AS tablo,
       conname                    AS kisit,
       pg_get_constraintdef(oid)  AS tanim
  FROM pg_constraint
 WHERE contype = 'f' AND connamespace = 'public'::regnamespace
 ORDER BY 1, 2;

-- CHECK kısıtları (iş kurallarının veritabanındaki hali)
SELECT conrelid::regclass AS tablo, conname, pg_get_constraintdef(oid)
  FROM pg_constraint
 WHERE contype = 'c' AND connamespace = 'public'::regnamespace
 ORDER BY 1, 2;
```

**Anlatırken:** `tanim` sütununda örneğin `FOREIGN KEY (oda_id) REFERENCES oda(id) ON DELETE RESTRICT`
görünür. `RESTRICT`, rezervasyonu olan bir odanın silinmesini engeller. Bunu canlı göstermek için
(hata beklenir, iz bırakmaz):

```sql
BEGIN;
DELETE FROM OdaTipi WHERE tip_adi = 'standart';   -- HATA: odası olan oda tipi silinemez
ROLLBACK;
```

---

## 4. JOIN sorguları

```sql
-- 4.1 Rezervasyon + misafir + oda + oda tipi (4 tablolu INNER JOIN)
SELECT r.id AS rezervasyon, m.ad || ' ' || m.soyad AS misafir, o.oda_no, ot.tip_adi,
       r.giris_tarihi, r.cikis_tarihi, r.durum
  FROM Rezervasyon r
  JOIN Misafir  m  ON m.id  = r.misafir_id
  JOIN Oda      o  ON o.id  = r.oda_id
  JOIN OdaTipi  ot ON ot.id = o.oda_tipi_id
 ORDER BY r.giris_tarihi DESC
 LIMIT 10;

-- 4.2 Oda tipine göre rezervasyon ve gece sayısı (LEFT JOIN + GROUP BY)
--     LEFT JOIN: hiç rezervasyonu olmayan oda tipi de listede kalır (sayı 0)
SELECT ot.tip_adi,
       count(r.id)                              AS rezervasyon_sayisi,
       sum(r.cikis_tarihi - r.giris_tarihi)     AS toplam_gece
  FROM OdaTipi ot
  LEFT JOIN Oda o         ON o.oda_tipi_id = ot.id
  LEFT JOIN Rezervasyon r ON r.oda_id = o.id AND r.durum <> 'iptal'
 GROUP BY ot.tip_adi
 ORDER BY rezervasyon_sayisi DESC;

-- 4.3 Konaklama başına ek hizmet toplamı ve ödenen tutar (6 tablo, alt sorgu)
SELECT k.id AS konaklama, o.oda_no, m.ad || ' ' || m.soyad AS misafir,
       coalesce(sum(kh.adet * eh.birim_fiyat), 0) AS hizmet_toplami,
       (SELECT coalesce(sum(od.tutar), 0) FROM Odeme od WHERE od.konaklama_id = k.id) AS odenen
  FROM Konaklama k
  JOIN Rezervasyon r ON r.id = k.rezervasyon_id
  JOIN Misafir m     ON m.id = r.misafir_id
  JOIN Oda o         ON o.id = r.oda_id
  LEFT JOIN KonaklamaHizmeti kh ON kh.konaklama_id = k.id
  LEFT JOIN EkHizmet eh         ON eh.id = kh.hizmet_id
 GROUP BY k.id, o.oda_no, m.ad, m.soyad
 ORDER BY k.id DESC
 LIMIT 10;
```

**Anlatırken:** `JOIN` (INNER) yalnızca iki tarafta da eşleşen satırları getirir. `LEFT JOIN` soldaki
tablonun bütün satırlarını getirir, eşleşme yoksa sağ taraf `NULL` olur; `coalesce(..., 0)` bu `NULL`'u
0'a çevirir.

---

## 5. Trigger'lar

### 5.1 Listeleme ve kodunu görme

```sql
SELECT event_object_table AS tablo, trigger_name, action_timing AS zaman,
       string_agg(event_manipulation, ', ') AS olaylar
  FROM information_schema.triggers
 GROUP BY 1, 2, 3
 ORDER BY 1, 2;

-- Trigger tanımı (hangi olayda, hangi fonksiyonu çağırır)
SELECT pg_get_triggerdef(oid) FROM pg_trigger WHERE tgname = 'trg_rezervasyon_cakisma';
```

Trigger'ın çalıştırdığı kod bir **trigger fonksiyonudur** (`RETURNS trigger`):
psql'de `\sf fn_rezervasyon_cakisma_kontrol`, SQLTools/PostgreSQL eklentisinde **Functions** altında.

| Trigger | Tablo, zaman | Ne yapar |
|---|---|---|
| `trg_rezervasyon_cakisma` | Rezervasyon, BEFORE | Aynı odaya çakışan tarih → hata |
| `trg_rezervasyon_kapasite` | Rezervasyon, BEFORE | Kişi sayısı > kapasite → hata |
| `trg_sezon_cakisma` | SezonFiyati, BEFORE | Aynı oda tipinde çakışan sezon → hata |
| `trg_konaklama_oda_durumu` | Konaklama, AFTER | Check-in → oda `dolu`, check-out → `temizlikte` |
| `trg_temizlik_oda_durumu` | TemizlikKaydi, AFTER | `temizlendi` → oda `bos`, `bakimda` → `bakimda` |
| `trg_rezervasyon_log`, `trg_odeme_log` | AFTER | Değişikliği `IslemLog`'a yazar |

### 5.2 Canlı gösterim (hepsi ROLLBACK ile biter)

```sql
-- a) Çakışma trigger'ı: var olan bir rezervasyonun aynısını eklemeye çalış
BEGIN;
INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
SELECT misafir_id, oda_id, giris_tarihi, cikis_tarihi, 1
  FROM Rezervasyon
 WHERE durum IN ('beklemede', 'onayli') AND cikis_tarihi > CURRENT_DATE
 LIMIT 1;
--  ERROR: Rezervasyon çakışması: oda .. için .. tarihleri, #.. numaralı rezervasyonla çakışıyor
ROLLBACK;

-- b) Kapasite trigger'ı: 2 kişilik odaya 9 kişi
BEGIN;
INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
VALUES ((SELECT min(id) FROM Misafir), (SELECT min(id) FROM Oda), '2031-01-10', '2031-01-12', 9);
--  ERROR: Kapasite aşımı: oda .. en fazla 2 kişiliktir, 9 kişi istendi
ROLLBACK;

-- c) AFTER trigger oda durumunu değiştirir (temizlik kaydı → bakımda), sonra geri alınır
BEGIN;
SELECT id, oda_no, durum FROM Oda WHERE oda_no = '101';                 -- bos
INSERT INTO TemizlikKaydi (oda_id, personel_id, durum)
VALUES ((SELECT id FROM Oda WHERE oda_no = '101'),
        (SELECT id FROM Personel WHERE gorev = 'kat_gorevlisi' AND aktif LIMIT 1), 'bakimda');
SELECT id, oda_no, durum FROM Oda WHERE oda_no = '101';                 -- bakimda (trigger yaptı)
ROLLBACK;
SELECT id, oda_no, durum FROM Oda WHERE oda_no = '101';                 -- yine bos
```

**Anlatırken:** (c)'de Oda tablosuna hiç `UPDATE` yazmadık; durumu `trg_temizlik_oda_durumu` değiştirdi.
ROLLBACK, trigger'ın yaptığı değişikliği de geri aldı, çünkü trigger aynı transaction içinde çalışır.

---

## 6. Stored procedure ve function'lar

```sql
-- Listeleme: hangisi PROCEDURE, hangisi FUNCTION?
SELECT p.proname AS ad,
       CASE p.prokind WHEN 'p' THEN 'PROCEDURE' WHEN 'f' THEN 'FUNCTION' END AS tur,
       pg_get_function_arguments(p.oid) AS parametreler
  FROM pg_proc p
 WHERE p.pronamespace = 'public'::regnamespace
 ORDER BY tur, ad;

-- Kaynak kodu
SELECT pg_get_functiondef('sp_checkout'::regproc);       -- psql'de kısaca: \sf sp_checkout
```

| Ad | Tür | Ne yapar |
|---|---|---|
| `sp_bos_odalar` | PROCEDURE | Tarih aralığında boş odalar + sezon fiyatlı toplam (sonucu CURSOR ile döner) |
| `sp_konaklama_tutari` | PROCEDURE | Oda + ek hizmet + ödenen + kalan (OUT parametreleri) |
| `sp_aylik_rapor` | PROCEDURE | Aylık doluluk oranı ve gelir (OUT parametreleri) |
| `sp_checkout` | PROCEDURE | Check-out: tek transaction (bkz. 8.3) |
| `fn_oda_tutari` | FUNCTION | Gece gece sezon fiyatıyla oda tutarı |
| `fn_kimlik_no_gecerli` | FUNCTION | TC kimlik / pasaport numarası doğrulama |
| `fn_*_kontrol`, `fn_*_durumu`, `fn_islem_log` | FUNCTION (trigger) | Trigger'ların çalıştırdığı kod |

**FUNCTION ile PROCEDURE farkı:** FUNCTION bir değer döndürür ve `SELECT` içinde kullanılır.
PROCEDURE `CALL` ile çağrılır, sonucu OUT parametreleriyle verir ve içinde transaction kontrolü yapılabilir.

### Çalıştırma

```sql
-- FUNCTION: SELECT içinde (suit odada bugünden itibaren 3 gece)
SELECT fn_oda_tutari((SELECT id FROM OdaTipi WHERE tip_adi = 'suit'), CURRENT_DATE, CURRENT_DATE + 3) AS suit_3_gece;

-- PROCEDURE + OUT parametreleri: OUT yerine NULL yazılır, sonuç satır olarak döner
CALL sp_aylik_rapor(2026, 11, NULL, NULL, NULL, NULL, NULL, NULL);

-- CALL parametresinde alt sorgu (SELECT) KULLANILAMAZ. Önce id'yi bulun, sonra sayıyı yazın:
SELECT max(id) FROM Konaklama;                                   -- ör. 412
CALL sp_konaklama_tutari(412, NULL, NULL, NULL, NULL, NULL);     -- 412 yerine bulduğunuz sayı

-- PROCEDURE + CURSOR: aynı transaction içinde FETCH edilir (yalnızca okur)
BEGIN;
CALL sp_bos_odalar(CURRENT_DATE + 7, CURRENT_DATE + 10, NULL, 2, 'bos_odalar');
FETCH ALL FROM bos_odalar;
CLOSE bos_odalar;
COMMIT;
```

---

## 7. View'lar

```sql
-- View 1: bugün giriş ve çıkış yapacaklar
SELECT * FROM vw_bugun_giris_cikis;

-- View 2: odaların güncel durumu, içerideki misafir, son temizlik
SELECT oda_no, durum, mevcut_misafir, son_temizlik_tarihi, son_temizleyen
  FROM vw_oda_durumu
 ORDER BY oda_no;

-- View üzerinde gruplama (normal tablo gibi sorgulanır)
SELECT durum, count(*) FROM vw_oda_durumu GROUP BY durum;

-- View'ın tanımı (arkasındaki SELECT)
SELECT pg_get_viewdef('vw_oda_durumu'::regclass, true);   -- psql'de: \d+ vw_oda_durumu
```

**Anlatırken:** View veri saklamaz, kaydedilmiş bir SELECT'tir; her sorgulandığında güncel veriyle
yeniden hesaplanır. Web arayüzündeki "Günlük İşlemler" ve "Oda Durumu" ekranları bu iki view'dan beslenir.

---

## 8. Transaction: COMMIT, ROLLBACK, SAVEPOINT

Bu bölümü **terminaldeki psql**'de (1.3) gösterin; her komut aynı oturumda çalışır.

### 8.1 ROLLBACK: değişiklik geri alınır

```sql
BEGIN;
INSERT INTO EkHizmet (hizmet_adi, birim_fiyat) VALUES ('Sunum: Vale', 150);
SELECT * FROM EkHizmet WHERE hizmet_adi LIKE 'Sunum:%';   -- görünür
ROLLBACK;
SELECT * FROM EkHizmet WHERE hizmet_adi LIKE 'Sunum:%';   -- yok
```

### 8.2 COMMIT: değişiklik kalıcı olur (sonra temizlenir)

```sql
BEGIN;
INSERT INTO EkHizmet (hizmet_adi, birim_fiyat) VALUES ('Sunum: Vale', 150);
COMMIT;
```

Şimdi web arayüzünde **Yönetici → Tanımlar → Ek hizmetler** sekmesini açın: kayıt orada görünür
(başka bir oturum da görebilir, çünkü COMMIT edildi). Gösterimden sonra temizleyin:

```sql
BEGIN;
DELETE FROM EkHizmet WHERE hizmet_adi = 'Sunum: Vale';
COMMIT;
```

### 8.3 Projedeki asıl transaction: `sp_checkout`

`sp_checkout` tek transaction içinde şunları yapar: tutarı hesaplar → konaklamayı kapatır
(trigger odayı `temizlikte` yapar) → kalan tutarı `Odeme`'ye yazar → rezervasyonu `tamamlandi` yapar.

```sql
-- Açık (check-out yapılmamış) bir konaklama bul
SELECT k.id AS konaklama_id, o.oda_no, o.durum
  FROM Konaklama k
  JOIN Rezervasyon r ON r.id = k.rezervasyon_id
  JOIN Oda o ON o.id = r.oda_id
 WHERE k.gercek_cikis_zamani IS NULL
 ORDER BY k.id LIMIT 1;                     -- ör. konaklama 44, oda 102, dolu
```

**a) Başarılı check-out, ama ROLLBACK ile geri alınır:**

```sql
BEGIN;
CALL sp_checkout(44, 'kart', NULL);                   -- 44 yerine bulduğunuz id
SELECT oda_no, durum FROM Oda WHERE oda_no = '102';   -- temizlikte
ROLLBACK;
SELECT oda_no, durum FROM Oda WHERE oda_no = '102';   -- yine dolu: hiçbir adım kalmadı
```

**b) Hatalı ödeme türü → prosedür yarıda kesilir, önceki adımlar da geri alınır:**

```sql
BEGIN;
CALL sp_checkout(44, 'cek', NULL);
--  ERROR: new row for relation "odeme" violates check constraint "odeme_odeme_turu_check"
ROLLBACK;
SELECT oda_no, durum FROM Oda WHERE oda_no = '102';   -- dolu; konaklama açık, ödeme yok
```

**Anlatırken:** Hata 4. adımda (ödeme) oluştu; 3. adımda kapatılan konaklama ve trigger'ın değiştirdiği
oda durumu da geri alındı. "Ya hepsi ya hiçbiri" (atomicity). Web arayüzünde de aynı şey olur:
Flask'taki `transaction()` yardımcısı hata olursa `ROLLBACK` yapar (`backend/app/utils/db.py`).
Aynı gösterim API'den: Postman "6. Video senaryosu" 13–15. adımlar.

### 8.4 SAVEPOINT: transaction'ın bir kısmını geri almak

```sql
BEGIN;
INSERT INTO EkHizmet (hizmet_adi, birim_fiyat) VALUES ('Sunum: Vale', 150);
SAVEPOINT ara_nokta;
INSERT INTO EkHizmet (hizmet_adi, birim_fiyat) VALUES ('Sunum: Hatalı', -5);   -- CHECK hatası
ROLLBACK TO SAVEPOINT ara_nokta;                       -- yalnızca hatalı kısım geri alınır
SELECT hizmet_adi, birim_fiyat FROM EkHizmet WHERE hizmet_adi LIKE 'Sunum:%';   -- Vale duruyor
ROLLBACK;                                              -- gösterim bitti, hepsini geri al
```

### 8.5 (İsteğe bağlı) Eşzamanlılık: iki oturum aynı odayı ister

İki ayrı terminalde psql açın (A ve B).

```sql
-- A oturumu
BEGIN;
INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
VALUES ((SELECT min(id) FROM Misafir), (SELECT id FROM Oda WHERE oda_no = '101'), '2031-03-01', '2031-03-03', 1);

-- B oturumu (aynı oda, aynı tarihler) → A bitene kadar BEKLER
BEGIN;
INSERT INTO Rezervasyon (misafir_id, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
VALUES ((SELECT max(id) FROM Misafir), (SELECT id FROM Oda WHERE oda_no = '101'), '2031-03-01', '2031-03-03', 1);

-- A oturumu
COMMIT;      -- B hemen "Rezervasyon çakışması" hatası alır
-- B oturumu
ROLLBACK;

-- Temizlik (A'nın kaydı kalıcı oldu, silin)
DELETE FROM Rezervasyon WHERE giris_tarihi = '2031-03-01' AND oda_id = (SELECT id FROM Oda WHERE oda_no = '101');
```

**İz bırakmayan varyant:** Son adımda A `COMMIT` yerine `ROLLBACK` yaparsa B'nin beklemesi biter ve
kaydı **başarılı** olur (çakışacak kayıt kalmadı); ardından B de `ROLLBACK` yapar. Temizlik gerekmez.
Bu varyant denendi: B oturumu A bitene kadar bekledi, veritabanında kayıt kalmadı.

**Anlatırken:** Çakışma trigger'ı odanın satırını kilitler (`FOR UPDATE`), bu yüzden ikinci oturum
bekler ve birincinin sonucunu görerek karar verir. Kilit olmasaydı iki oturum da "çakışma yok" görüp
aynı odayı iki kez satabilirdi.

---

## 9. İşlem günlüğü ve indeksler

```sql
-- Trigger'ların yazdığı işlem günlüğü (kim, hangi tablo, eski/yeni veri)
SELECT tablo_adi, islem_turu, kayit_id, islem_tarihi, aciklama
  FROM IslemLog ORDER BY id DESC LIMIT 5;

-- İndeksler
SELECT tablename, indexname, indexdef
  FROM pg_indexes WHERE schemaname = 'public'
 ORDER BY tablename, indexname;

-- Sorgu planı: çakışma kontrolünün kullandığı indeks
EXPLAIN ANALYZE
SELECT * FROM Rezervasyon
 WHERE oda_id = 18 AND giris_tarihi < '2026-12-20' AND cikis_tarihi > '2026-12-15';
```

Örnek veride tablolar küçük olduğu için PostgreSQL `Seq Scan` seçebilir. İndeksli/indekssiz farkı
500.000 satırla ölçülmüştür: [`docs/indeks_performans.md`](indeks_performans.md)
(betik: `database/performance/indeks_karsilastirma.sql`, ROLLBACK ile biter).

---

## 10. 10 dakikalık sunum akışı

| Süre | Ne gösterilir | Nerede |
|---|---|---|
| 1 dk | Şema: tablolar, PK/FK (2, 3) + ER diyagramı | SQLTools ağacı + `docs/er_diyagrami.md` |
| 1 dk | 4 tablolu JOIN (4.1) | SQLTools |
| 2 dk | Misafir: oda ara → rezervasyon; aynı odayı tekrar dene → **çakışma** mesajı | Web `/` |
| 1 dk | Aynı trigger'ı SQL'den tetikle (5.2 a) | psql |
| 2 dk | Resepsiyon: onayla → check-in → oda **dolu** (View 2) → ek hizmet → check-out → oda **temizlikte** → temizlik kaydı → **boş** | Web `/resepsiyon` |
| 2 dk | Transaction: `sp_checkout` + ROLLBACK (8.3 a, b) | psql |
| 1 dk | Yönetici raporları: `sp_aylik_rapor`, grafik; `CALL sp_aylik_rapor(...)` | Web `/yonetici` + psql |

Alternatif olarak API tarafını Postman "6. Video senaryosu" klasörüyle (Runner) baştan sona otomatik
gösterebilirsiniz.

---

## 11. Hocanın sorabileceği sorular

| Soru | Kısa cevap |
|---|---|
| Neden iş kuralları veritabanında? | Uygulama hangi yoldan yazarsa yazsın (web, Postman, psql) kural çalışır; çakışma kontrolü kilitle birlikte tek yerde, yarış durumu olmaz. |
| BEFORE ile AFTER trigger farkı? | BEFORE satır yazılmadan çalışır ve hata vererek reddedebilir (çakışma, kapasite). AFTER satır yazıldıktan sonra başka tabloları günceller (oda durumu, log). |
| FUNCTION mı PROCEDURE mı? | `sp_*` olanlar PROCEDURE (`CALL`), `fn_*` olanlar FUNCTION (`SELECT`). Trigger'ların kodu da FUNCTION'dır (`RETURNS trigger`). |
| ROLLBACK'ten sonra id neden atlıyor? | `SERIAL` sıra numaraları (sequence) transaction'a bağlı değildir; geri alınan INSERT'in aldığı numara tekrar kullanılmaz. Bu beklenen davranıştır, veri bütünlüğünü bozmaz. |
| View ile tablo farkı? | View veri saklamaz; kayıtlı SELECT'tir, her sorguda güncel hesaplanır. |
| ON DELETE RESTRICT ne işe yarar? | Başka kayıtların başvurduğu satırın silinmesini engeller (ör. rezervasyonu olan oda). Personel silinemiyorsa `aktif = false` yapılır. |
| Parolalar nasıl saklanıyor? | Düz metin değil, `werkzeug` ile tuzlanmış özet (`sifre_hash`). Giriş başarılı olunca JWT token verilir. |
| Transaction uygulamada nerede? | `backend/app/utils/db.py` içindeki `transaction()`: blok hatasız biterse COMMIT, hata olursa ROLLBACK. |

---

## 12. Sorun giderme

| Belirti | Çözüm |
|---|---|
| Web'de giriş olmuyor ("Kullanıcı adı veya parola hatalı") | Personel hesapları oluşturulmamış olabilir: `SELECT kullanici_adi, rol FROM Kullanici;` ile bakın, yoksa 0.1'deki betiği çalıştırın. Parolayı unuttuysanız aşağıdaki satıra bakın. |
| Parolayı unuttum | Betik var olan hesabı değiştirmez. Yeni hesap açmak yerine, `backend` klasöründe bir parola özeti üretip yalnızca o hesabı güncelleyin (aşağıdaki komut). |
| `connection refused` / port 5432 | Docker Desktop kapalı ya da konteyner durmuş: `docker compose --env-file backend/.env up -d` |
| `password authentication failed` | Parolayı `backend/.env` içindeki `DB_PASS`'ten alın. psql'i `docker exec` ile açarsanız parola gerekmez. |
| `current transaction is aborted` | Transaction içinde bir hata oldu; `ROLLBACK;` yazıp yeniden başlayın. |
| `cannot use subquery in CALL argument` | `CALL` parametresine `(SELECT ...)` yazılamaz; önce id'yi bulup sayıyı yazın (bölüm 6). |
| Sayfa eski görünüyor | Tarayıcıda `Ctrl+F5`; sunucuyu yeniden başlatın (şablonlar sunucu açıkken önbelleğe alınır). |

**Parola sıfırlama** (yalnızca kendi yerel demo hesabınız için; parolayı komutta görünür yazmamak için
sorulur):

```powershell
cd backend
..\.venv\Scripts\python -c "from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass('Yeni parola: ')))"
```

Çıkan `scrypt:...` metnini kopyalayıp psql'de:

```sql
BEGIN;
UPDATE Kullanici SET sifre_hash = '<kopyaladığınız metin>' WHERE kullanici_adi = 'yonetici';
COMMIT;
```
