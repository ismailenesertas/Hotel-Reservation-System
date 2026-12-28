# Otel Rezervasyon ve Konaklama Yönetim Sistemi — Proje Raporu

| | |
|---|---|
| **Ders** | Veritabanı Yönetim Sistemleri |
| **Öğrenci** | İsmail Enes Ertaş — Karadeniz Teknik Üniversitesi, Yazılım Mühendisliği |
| **Depo** | https://github.com/ismailenesertas/Hotel-Reservation-System |
| **Tanıtım videosu** | https://youtu.be/PwtaeQqsP7o |
| **Teknolojiler** | PostgreSQL 15 (Docker), Python 3.10, Flask 3.1, Flask-JWT-Extended, Jinja2, Bootstrap 5.3, Chart.js 4.6 |
| **Rapor tarihi** | Kasım 2026 |

---

## İçindekiler
1. [Özet](#1-özet)
2. [Sistem mimarisi](#2-sistem-mimarisi)
3. [Veritabanı tasarımı ve normalizasyon](#3-veritabanı-tasarımı-ve-normalizasyon)
4. [Veritabanı nesneleri: trigger, procedure, view, transaction](#4-veritabanı-nesneleri)
5. [Performans: indeksleme](#5-performans-indeksleme)
6. [Örnek veri](#6-örnek-veri)
7. [Backend: REST API, katmanlı mimari, JWT](#7-backend)
8. [Frontend ekranları](#8-frontend-ekranları)
9. [Testler ve test senaryoları](#9-testler-ve-test-senaryoları)
10. [Güvenlik](#10-güvenlik)
11. [Karşılaşılan sorunlar ve çözümler](#11-karşılaşılan-sorunlar-ve-çözümler)
12. [Şartname karşılama tablosu](#12-şartname-karşılama-tablosu)
13. [Kurulum](#13-kurulum)

---

## 1. Özet

Bu proje, bir otelin oda, oda tipi, sezon fiyatı, misafir, rezervasyon, konaklama, ek hizmet, ödeme, temizlik ve personel süreçlerini yöneten bir sistemdir. Üç rol vardır: **misafir**, **resepsiyon** ve **yönetici**.

Tasarımın temel ilkesi: **iş kuralları veritabanındadır.** Sistemin en önemli kuralı olan "aynı oda çakışan tarihlerde iki kez rezerve edilemez", uygulama kodunda değil, bir PostgreSQL tetikleyicisinde (trigger) uygulanır. Fiyat hesabı, check-out işlemi ve raporlar saklı yordamlarla (procedure) yapılır. Uygulama katmanı bu kuralları tekrar yazmaz; veritabanının verdiği hataları anlamlı HTTP yanıtlarına çevirir.

**Sayılarla proje**

| | |
|---|---|
| Tablo | 13 (3NF) |
| Migration | 18 |
| Trigger | 7 (şartnamedeki 3 zorunlu + 4 ek kural) |
| Stored procedure | 4 (`CREATE PROCEDURE`) + 2 yardımcı fonksiyon |
| View | 2 |
| REST uç noktası | 34 adres, 49 işlem (GET/POST/PUT/DELETE) |
| Web sayfası | 11 (3 rol) |
| Örnek veri | 20 oda, 50 misafir, 595 rezervasyon |
| Otomatik test | 189 SQL + 238 pytest + 29 uçtan uca tarayıcı + 70 Postman kontrolü |
| Commit | 110'dan fazla, küçük ve konuya göre ayrılmış |

---

## 2. Sistem mimarisi

```mermaid
flowchart LR
    T[Tarayıcı<br/>Jinja2 + Bootstrap + JS] -- "fetch + JWT" --> C
    P[Postman / Swagger] -- "HTTP + JWT" --> C
    subgraph Flask
      C[Controller<br/>Blueprint, doğrulama] --> S[Service<br/>iş akışı, transaction] --> R[Repository<br/>SQL, CALL, VIEW]
      R -. "satır -> Entity" .-> E[Entity<br/>dataclass]
    end
    R -- "psycopg2<br/>bağlantı havuzu" --> D[(PostgreSQL 15<br/>trigger · procedure · view)]
```

| Katman | Klasör | Sorumluluk |
|---|---|---|
| **Entity** | `backend/app/entities/` | Tablo satırlarına karşılık gelen veri sınıfları (`Rezervasyon`, `Konaklama`...). Parola hash'i bilerek entity'de yoktur. |
| **Repository** | `backend/app/repositories/` | Veritabanına erişen tek katman: parametreli SQL, `CALL sp_...`, `SELECT * FROM vw_...` |
| **Service** | `backend/app/services/` | İş akışı ve transaction sınırı (`with transaction() as cur:`), sahiplik kontrolleri |
| **Controller** | `backend/app/controllers/` | HTTP uç noktaları: girdiyi doğrular, servisi çağırır, JSON döndürür |

**Transaction yöneticisi** (`backend/app/utils/db.py`): `with transaction(kullanici_id=..) as cur:` bloğu hatasız biterse `COMMIT`, herhangi bir satırda hata olursa `ROLLBACK` yapar. İşlemi yapan kullanıcının kimliği `SET LOCAL app.kullanici_id` ile veritabanına iletilir ve işlem günlüğü tetikleyicisi tarafından kaydedilir.

**Hata eşleme** (`backend/app/errors.py`): PostgreSQL hata kodları HTTP yanıtlarına çevrilir.

| SQLSTATE | Anlamı | HTTP |
|---|---|---|
| `23P01` | Çakışma (rezervasyon / sezon tetikleyicisi) | 409 |
| `23514` | CHECK ihlali, kapasite tetikleyicisi | 400 |
| `23505` | Benzersizlik ihlali | 409 |
| `23503` | Yabancı anahtar: kayıt yok (400) / kayıt kullanılıyor (409) | 400 / 409 |
| `P0002` | Prosedürde kayıt bulunamadı | 404 |
| `55000` | Geçersiz durum (ör. ikinci check-out) | 409 |
| `22023` | Geçersiz prosedür parametresi | 400 |

---

## 3. Veritabanı tasarımı ve normalizasyon

Ayrıntılı ER diyagramı, ilişki tablosu ve normalizasyon gerekçeleri: **[er_diyagrami.md](er_diyagrami.md)**

```mermaid
erDiagram
    ODATIPI ||--o{ ODA : "sınıflandırır"
    ODATIPI ||--o{ SEZONFIYATI : "fiyatı"
    MISAFIR ||--o{ REZERVASYON : "yapar"
    ODA ||--o{ REZERVASYON : "rezerve edilir"
    REZERVASYON ||--o| KONAKLAMA : "check-in"
    PERSONEL ||--o{ KONAKLAMA : "işlem yapar"
    KONAKLAMA ||--o{ KONAKLAMAHIZMETI : "harcama"
    EKHIZMET ||--o{ KONAKLAMAHIZMETI : "satılır"
    KONAKLAMA ||--o{ ODEME : "ödenir"
    ODA ||--o{ TEMIZLIKKAYDI : "temizlenir"
    PERSONEL ||--o{ TEMIZLIKKAYDI : "temizler"
    MISAFIR ||--o| KULLANICI : "hesap"
    PERSONEL ||--o| KULLANICI : "hesap"
```

**13 tablo:** OdaTipi, Oda, SezonFiyati, Misafir, Kullanici, Personel, Rezervasyon, Konaklama, EkHizmet, KonaklamaHizmeti, Odeme, TemizlikKaydi, IslemLog.

**Bütünlük kısıtları**
- Her tabloda `SERIAL` birincil anahtar; doğal anahtarlar `UNIQUE` (oda no, e-posta, TC/pasaport, kullanıcı adı, tip adı, hizmet adı).
- Yabancı anahtarlarda bilinçli silme davranışı: geçmiş kayıtlar `ON DELETE RESTRICT` ile korunur (ör. rezervasyonu olan oda silinemez); bağımlı ayrıntılar `CASCADE` (ör. konaklama silinirse hizmet kalemleri).
- `CHECK` kısıtları: durum değerleri, pozitif kapasite/fiyat/adet, çıkış > giriş, rol ile bağlı kayıt tutarlılığı.

**3NF özeti**
- Tüm sütunlar atomik (1NF); tek sütunlu yapay anahtar olduğu için kısmi bağımlılık yok (2NF).
- Geçişli bağımlılıklardan kaçınıldı (3NF): oda kapasite/fiyat tutmaz (oda tipindedir); konaklama oda tutmaz (rezervasyon üzerinden); rezervasyon tutar tutmaz (sezon fiyatlarından türetilir).
- Bilinçli tercihler (ayrıntısı [er_diyagrami.md](er_diyagrami.md)'de): `Odeme.tutar` türetilmiş değil, tahsil edilen paradır; `Oda.durum` operasyonel durumdur ve tetikleyicilerle tutarlı tutulur.

**Migration yaklaşımı:** İlk şema (`database/schema.sql`) bir kez kurulur; sonraki bütün değişiklikler numaralı ve tekrar çalıştırılabilir migration dosyalarıyla (`database/migrations/001…018`) yapılır. Her migration kendi transaction'ındadır: yarıda hata olursa şema yarım kalmaz.

---

## 4. Veritabanı nesneleri

### 4.1 Tetikleyiciler (TRIGGER)

| Tetikleyici | Tablo / olay | Kural | Şartname |
|---|---|---|---|
| `trg_rezervasyon_cakisma` | Rezervasyon, BEFORE INSERT/UPDATE | Aynı odada tarihleri kesişen iki aktif rezervasyon olamaz (`daterange [giriş, çıkış) &&`). Oda satırı `FOR UPDATE` ile kilitlenir: eşzamanlı iki istek sırayla değerlendirilir. | **Trigger 1** |
| `trg_konaklama_oda_durumu` | Konaklama, AFTER INSERT/UPDATE | Check-in → oda `dolu`, check-out → oda `temizlikte` | **Trigger 2** |
| `trg_rezervasyon_log`, `trg_odeme_log` | Rezervasyon, Odeme, AFTER INSERT/UPDATE/DELETE | Eski/yeni satır JSONB olarak ve işlemi yapan kullanıcıyla `IslemLog`'a yazılır | **Trigger 3** |
| `trg_sezon_cakisma` | SezonFiyati | Aynı oda tipinin sezon dönemleri çakışamaz | Ek |
| `trg_rezervasyon_kapasite` | Rezervasyon | Kişi sayısı oda tipinin kapasitesini aşamaz | Ek |
| `trg_temizlik_oda_durumu` | TemizlikKaydi | `temizlendi` → oda `bos`; `bakimda` → oda `bakimda` (oda yaşam döngüsünü tamamlar) | Ek |

Örnek: çakışan rezervasyon denemesi
```
ERROR:  Rezervasyon çakışması: oda 18 için 2026-11-27 - 2026-11-29 tarihleri,
        #158 numaralı rezervasyonla (2026-11-25 - 2026-11-30) çakışıyor
```

**Eşzamanlılık testi:** İki ayrı oturum aynı odaya aynı anda rezervasyon yapmayı denediğinde ikinci oturum birincinin bitmesini **2,8 saniye bekledi** ve ardından çakışma hatası aldı; odada tek rezervasyon kaldı.

### 4.2 Saklı yordamlar (STORED PROCEDURE)

Üçü de `CREATE PROCEDURE` ile tanımlanmış gerçek prosedürlerdir (`pg_proc.prokind = 'p'`). PostgreSQL'de prosedür doğrudan tablo döndüremediği için tek satırlık sonuçlar **OUT parametreleriyle**, liste ise **refcursor** ile döner.

| Prosedür | Şartname | Kullanım |
|---|---|---|
| `sp_bos_odalar(giris, cikis, oda_tipi_id, kisi_sayisi, INOUT refcursor)` | **SP 1** | `CALL sp_bos_odalar('2026-12-06','2026-12-09',NULL,2,'bos_odalar'); FETCH ALL FROM bos_odalar;` |
| `sp_konaklama_tutari(konaklama_id, OUT oda, OUT hizmet, OUT toplam, OUT odenen, OUT kalan)` | **SP 2** | Toplam = her gecenin **o geceye ait** sezon fiyatı + ek hizmetler |
| `sp_aylik_rapor(yil, ay, OUT oda_sayisi, OUT toplam_oda_gece, OUT dolu_oda_gece, OUT doluluk_orani, OUT rezervasyon_sayisi, OUT gelir)` | **SP 3** | Doluluk = iptal edilmemiş rezervasyonların o aya düşen geceleri / (oda × gün) |
| `sp_checkout(konaklama_id, odeme_turu, INOUT alinan_odeme)` | **TRANSACTION** | Bkz. 4.4 |
| `fn_oda_tutari(oda_tipi_id, giris, cikis)` | Yardımcı **FUNCTION** (SP sayılmaz) | Gece gece sezon fiyatı toplamı; SP 1 ve SP 2 ortak kullanır |
| `fn_kimlik_no_gecerli(no)` | Yardımcı **FUNCTION** (SP sayılmaz) | TC algoritması / pasaport biçimi; `Misafir` tablosunun CHECK kısıtında kullanılır |

Örnek çıktılar (örnek veri üzerinde):
```
CALL sp_konaklama_tutari(50, NULL, NULL, NULL, NULL, NULL);
 p_oda_tutari | p_hizmet_tutari | p_toplam | p_odenen | p_kalan
      2700.00 |         1200.00 |  3900.00 |     0.00 | 3900.00

CALL sp_aylik_rapor(2026, 11, NULL, NULL, NULL, NULL, NULL, NULL);
 p_oda_sayisi | p_toplam_oda_gece | p_dolu_oda_gece | p_doluluk_orani | p_rezervasyon_sayisi |  p_gelir
           20 |               600 |             319 |           53.17 |                  101 | 722550.00
```

### 4.3 Görünümler (VIEW)

| View | Şartname | İçerik |
|---|---|---|
| `vw_bugun_giris_cikis` | **View 1** | Bugün giriş ve çıkış yapacak misafirler; check-in / check-out yapılıp yapılmadığı |
| `vw_oda_durumu` | **View 2** | Her oda için güncel durum, **son temizlik tarihi** ve temizleyen personel (`LEFT JOIN LATERAL`), odadaki misafir |

### 4.4 Transaction: check-out ve ROLLBACK

`sp_checkout` tek bir transaction içinde şu adımları yapar:
1. Konaklama satırını `FOR UPDATE` ile kilitler, açık olduğunu doğrular.
2. Kalan tutarı hesaplar (`CALL sp_konaklama_tutari`).
3. Konaklamayı kapatır → **trigger 2** odayı `temizlikte` yapar.
4. Kalan tutarı ödeme olarak kaydeder → **trigger 3** `IslemLog`'a yazar.
5. Rezervasyonu `tamamlandi` yapar.

Herhangi bir adım başarısız olursa **hiçbiri kalıcı olmaz**. Gösterim (psql):
```
önce : acik | oda 102: dolu | rez: onayli | odeme sayisi: 0
BEGIN; CALL sp_checkout(50, 'cek', NULL);
  HATA: new row for relation "odeme" violates check constraint "odeme_odeme_turu_check"
ROLLBACK;
sonra: acik | oda 102: dolu | rez: onayli | odeme sayisi: 0      <- değişmedi
```
3. adımda kapatılan konaklama ve tetikleyicinin `temizlikte` yaptığı oda da geri alınmıştır. Aynı gösterim API'den (Postman "Video senaryosu" adım 13-15) ve otomatik testlerle (`test_basarisiz_check_out_rollback`) de yapılır; testler hatanın gerçekten 4. adımdaki kısıttan geldiğini hata mesajındaki kısıt adıyla doğrular.

---

## 5. Performans: indeksleme

Ayrıntı: **[indeks_performans.md](indeks_performans.md)** — betik: `database/performance/indeks_karsilastirma.sql`

Ölçüm 500.000 rezervasyon, 200.000 misafir ve 50.000 oda ile yapıldı (örnek veride tablolar indeks farkını göstermeyecek kadar küçüktür). Betik veriyi ve indeks kaldırma işlemini tek transaction içinde yapıp `ROLLBACK` ile bitirir; veritabanında iz bırakmaz.

| Sorgu | İndeksli plan | İndeksli | İndekssiz | Hızlanma |
|---|---|---:|---:|---:|
| Rezervasyon tarihleri (bir haftalık girişler) | Index Only Scan `idx_rezervasyon_tarihler` | 0,036 ms | 17,2 ms | ~477× |
| Oda numarası ile arama | Index Scan `oda_oda_no_key` | 0,023 ms | 2,2 ms | ~95× |
| Misafir e-postası ile arama | Index Scan `misafir_eposta_key` | 0,023 ms | 13,3 ms | ~576× |
| Çakışma kontrolü (trigger 1 sorgusu) | Bitmap Heap Scan `idx_rezervasyon_oda_tarih` | 0,046 ms | 18,5 ms | ~402× |

UNIQUE kısıtlarının kendiliğinden oluşturduğu indekslerle aynı sütunlara ikinci kez tanımlanmış üç kopya indeks, okumayı hızlandırmadığı halde yazma maliyeti getirdiği için migration 017 ile kaldırıldı.

---

## 6. Örnek veri

`database/seed.sql` — tarihler çalıştırıldığı güne göre üretilir; böylece "bugün giriş/çıkış" listesi ve aylık raporlar her zaman doludur. Veri **tetikleyiciler açıkken** eklenir: çakışma ve kapasite kuralları örnek veriyi de doğrular, oda durumları check-in/out ve temizlik tetikleyicileriyle oluşur.

| Tablo | Kayıt | Şartname |
|---|---:|---|
| Oda | 20 | ≥ 20 ✅ |
| Misafir | 50 | ≥ 50 ✅ |
| Rezervasyon | 595 | ≥ 200 ✅ |
| Konaklama / Ödeme / Ek hizmet kalemi / Temizlik kaydı | 374 / 366 / 660 / 365 | — |

`database/tests/seed_kontrol.sql` 14 tutarlılık kontrolü yapar: çakışma yok, kapasite aşımı yok, her ödeme tutarı sezon fiyatlı geceler + ek hizmetler toplamına eşit, açık konaklaması olan odalar = `dolu` odalar.

---

## 7. Backend

**Kimlik doğrulama ve yetkilendirme**
- Parolalar `scrypt` ile tuzlu hash olarak saklanır; giriş başarılıysa JWT (8 saat) verilir. Token'da rol, misafir_id ve personel_id bulunur.
- `@rol_gerekli("resepsiyon", "yonetici")` dekoratörü: token yoksa **401**, rol yetmiyorsa **403**.
- Misafir yalnızca kendi kayıtlarına erişir; misafir kimliği istek gövdesinden değil imzalı token'dan alınır. Başkasının rezervasyonu istenirse **404** döner (kaydın varlığı ele verilmez).

**Uç noktalar** (tam liste: README ve Swagger `/apidocs/`)

| Grup | Örnek uç noktalar | Veritabanı nesnesi |
|---|---|---|
| Kimlik | `POST /api/auth/kayit`, `POST /api/auth/giris`, `GET /api/auth/ben` | Misafir + Kullanıcı tek transaction'da |
| Oda arama | `GET /api/odalar/bos?giris=&cikis=` | **sp_bos_odalar** |
| Misafir | `POST /api/rezervasyonlar`, `POST /api/rezervasyonlar/<id>/iptal`, `GET /api/konaklamalar/benim` | trigger 1, kapasite trigger'ı, **sp_konaklama_tutari** |
| Resepsiyon | `GET /api/resepsiyon/bugun`, `/odalar`, `POST .../check-in`, `POST .../check-out`, `POST /api/resepsiyon/odalar/<id>/temizlik` | **View 1**, **View 2**, trigger 2, **sp_checkout**, temizlik trigger'ı |
| Yönetici | `GET/POST/PUT/DELETE /api/yonetici/<kaynak>[/<id>]`, `GET /api/yonetici/raporlar/aylik` | **sp_aylik_rapor**, sezon trigger'ı |

**E-posta bildirimi (ek puan):** Resepsiyon rezervasyonu onayladığında misafire oda, tarih ve tutar bilgilerini içeren bir e-posta gönderilir; ayrıca rezervasyon alındığında, iptal edildiğinde, check-in'de ve check-out'ta (hesap özeti) da bildirim gider (`backend/app/utils/eposta.py`, standart `smtplib`, STARTTLS). E-posta **COMMIT'ten sonra** ve ayrı bir iş parçacığında gönderilir: geri alınan bir işlem (ör. başarısız check-out) için e-posta gitmez, e-posta sunucusuna ulaşılamaması da işlemi bozmaz. SMTP bilgileri yalnızca `backend/.env`'dedir; `SMTP_HOST` boşsa özellik kapalıdır.

**API dokümantasyonu:** Swagger (OpenAPI 3) `http://127.0.0.1:5000/apidocs/` (teslim dosyası: `swagger/Otel_API_swagger.json`) ve Postman koleksiyonu (`postman/`). Bir test, Swagger tanımındaki adreslerle koddaki rotaların birebir aynı olduğunu; bir diğeri Postman koleksiyonundaki her isteğin var olan bir uç noktaya gittiğini denetler.

---

## 8. Frontend ekranları

Sayfaları Jinja2 çizer; veri, sayfanın JavaScript'i tarafından REST API'den (JWT ile) alınır. Böylece ekran ve API aynı iş kurallarını kullanır. Ekran görüntüleri test veritabanındaki örnek veriden otomatik alınmıştır (`e2e\calistir.ps1 -EkranGoruntuleri`).

### Misafir
**Boş oda arama ve rezervasyon** — fiyatlar `sp_bos_odalar` ile gece gece sezon fiyatından hesaplanır.
![Oda arama](ekran_goruntuleri/01_oda_arama.png)

**Konaklamalarım** — her konaklamanın tutar dökümü `sp_konaklama_tutari`'dan gelir.
![Konaklamalarım](ekran_goruntuleri/03_konaklamalarim.png)

Rezervasyonlarım (iptal): [02_rezervasyonlarim.png](ekran_goruntuleri/02_rezervasyonlarim.png)

### Resepsiyon
**Günlük işlemler** — bugünkü giriş/çıkışlar `vw_bugun_giris_cikis`'ten; onay ve check-in düğmeleri.
![Günlük işlemler](ekran_goruntuleri/04_resepsiyon_gunluk.png)

**Oda durumu panosu** — `vw_oda_durumu`: güncel durum, son temizlik tarihi, odadaki misafir. Temizlikteki oda için "Temizlik kaydı", boş oda için "Bakıma al" düğmesi `TemizlikKaydi`'na kayıt ekler; oda durumunu `trg_temizlik_oda_durumu` değiştirir.
![Oda durumu](ekran_goruntuleri/05_oda_durumu.png)

**Konaklama hesabı ve check-out** — ek hizmet ekleme, tutar dökümü, `sp_checkout` ile check-out.
![Hesap ve check-out](ekran_goruntuleri/07_hesap_checkout.png)

Otelde kalanlar: [06_otelde_kalanlar.png](ekran_goruntuleri/06_otelde_kalanlar.png)

### Yönetici
**Raporlar** — `sp_aylik_rapor` özet kartları, 12 aylık doluluk/gelir grafiği (Chart.js, ek puan maddesi), anlık oda durumu grafiği (`vw_oda_durumu`), yıllık özet ve CSV olarak indirilebilen aylık döküm tablosu.
![Raporlar](ekran_goruntuleri/08_yonetici_raporlar.png)

**Tanımlar** — oda tipi, oda, sezon fiyatı, ek hizmet ve personel için ekle/düzenle/sil; tabloda arama.
![Tanımlar](ekran_goruntuleri/09_yonetici_tanimlar.png)

Swagger dokümantasyonu: [10_swagger.png](ekran_goruntuleri/10_swagger.png)

---

## 9. Testler ve test senaryoları

| Katman | Araç | Sayı | Ne doğrular | Çalıştırma |
|---|---|---:|---|---|
| Veritabanı | SQL (`database/tests/`) | **189** | Her kısıt, trigger, prosedür, view; her test `ROLLBACK` ile biter | `psql -f database/tests/run_all.sql` |
| Örnek veri | SQL | 15 | Örnek verinin iş kurallarıyla tutarlılığı | `psql -f database/tests/seed_kontrol.sql` |
| Backend | pytest (`backend/tests/`) | **238** | Transaction, hata eşleme, kimlik doğrulama, tüm uç noktalar, sayfalar, güvenlik başlıkları | `python -m pytest` |
| Arayüz | Uçtan uca (başsız Edge, `e2e/`) | **29** | Üç rolün ekranları gerçek tarayıcıda; konsol ve CSP hataları | `e2e\calistir.ps1` |
| API | Postman / newman | **70** kontrol, 53 istek | Uç noktalar ve video senaryosu | `npx newman run postman/...` |

Testler asıl veritabanına dokunmaz: pytest ve uçtan uca testler ayrı bir `otel_db_test` veritabanında çalışır ve her test sonunda değişiklikleri geri alır.

**Testlerin yakaladığı gerçek hatalar** de geliştirme sürecinin parçasıydı; örnekler 11. bölümde.

### Başlıca test senaryoları

| # | Senaryo | Beklenen | Doğrulayan test | Sonuç |
|---|---|---|---|---|
| T1 | Dolu odaya aynı tarihlerde ikinci rezervasyon | Reddedilir (409, tetikleyici mesajı) | `005_rezervasyon_cakisma_test.sql`, `test_misafir.py`, Postman 06 | ✅ |
| T2 | Çıkış günü aynı odaya yeni giriş | Kabul edilir (yarı açık aralık) | `005_...test.sql` | ✅ |
| T3 | İptal edilen rezervasyonun tarihleri | Yeniden rezerve edilebilir | `005_...test.sql`, `test_misafir.py` | ✅ |
| T4 | Aynı odaya eşzamanlı iki rezervasyon | İkincisi bekler, sonra reddedilir | İki oturumlu psql testi | ✅ |
| T5 | Kapasiteyi aşan kişi sayısı | Reddedilir (400) | `006_...test.sql`, Postman 07 | ✅ |
| T6 | Check-in | Oda `dolu` olur | `007_...test.sql`, `test_resepsiyon.py`, E2E | ✅ |
| T7 | Check-out | Oda `temizlikte`, rezervasyon `tamamlandi`, kalan 0 | `016_sp_checkout_test.sql`, E2E | ✅ |
| T8 | **Geçersiz ödeme türüyle check-out** | **ROLLBACK:** konaklama açık, oda dolu, ödeme yok, log yok | `016_...test.sql`, `test_basarisiz_check_out_rollback`, Postman 13-15 | ✅ |
| T9 | İkinci kez check-out | Reddedilir (409) | `016_...test.sql`, Postman 18 | ✅ |
| T10 | Rezervasyon ve ödeme değişiklikleri | `IslemLog`'a kullanıcıyla yazılır; reddedilen işlem yazılmaz | `009_islem_log_test.sql`, `test_misafir.py` | ✅ |
| T11 | Toplam tutar (sezon geçişi) | Her gece kendi sezon fiyatıyla | `012_...`, `013_...test.sql` | ✅ |
| T12 | Aylık rapor (ay sınırını aşan rezervasyon) | Yalnızca o aya düşen geceler sayılır | `015_sp_aylik_rapor_test.sql` | ✅ |
| T13 | Çakışan sezon fiyatı | Reddedilir (409) | `004_...test.sql`, `test_yonetici.py`, E2E | ✅ |
| T14 | Başka misafirin rezervasyonunu iptal | 404 | `test_misafir.py` | ✅ |
| T15 | Misafir resepsiyon/yönetici uç noktası | 403 | `test_resepsiyon.py`, `test_yonetici.py` | ✅ |
| T16 | Yanlış parola / olmayan kullanıcı | Aynı mesaj (401) | `test_auth.py` | ✅ |
| T17 | Sahte veya süresi dolmuş token | 401 | `test_yetki.py` | ✅ |
| T18 | Kullanılan kaydı silme (oda tipi, personel) | 409 + açıklama ("pasif yapın") | `test_yonetici.py`, E2E | ✅ |
| T19 | SQL enjeksiyonu denemesi | Metin olarak saklanır, çalışmaz | `test_crud_repository.py` | ✅ |
| T20 | XSS: misafir adında `<img onerror=...>` | Resepsiyon ekranında düz metin, kod çalışmaz | E2E | ✅ |
| T21 | İndeksli / indekssiz sorgu | İndeksli sorgu yüzlerce kat hızlı | `indeks_karsilastirma.sql` | ✅ |
| T22 | Algoritmaya uymayan TC numarasıyla kayıt | 400 (API) ve CHECK ihlali (veritabanı) | `018_kimlik_no_test.sql`, `test_auth.py`, `test_hatalar.py` | ✅ |
| T23 | Kayıt / profil yanıtında TC numarası | Maskelenmiş (`123******50`), veritabanında tam | `test_auth.py` | ✅ |
| T24 | Check-out sonrası temizlik kaydı | Oda `temizlikte` → `bos`, yeniden kiralanabilir | `008_...test.sql`, `test_check_out_sonrasi_temizlik_odayi_bosaltir`, Postman 19-21 | ✅ |
| T25 | Misafir içerideyken bakıma alma | Reddedilir (409); günlük temizlik odayı boşaltmaz | `test_dolu_oda_temizlik_kurallari` | ✅ |
| T26 | Rezervasyon onayı | Misafire doğru içerikli e-posta gider; reddedilen onayda gitmez | `test_eposta.py` (yerel SMTP sunucusu) | ✅ |
| T27 | E-posta sunucusu kapalıyken onay | Onay başarılı, hata yalnızca loga yazılır | `test_eposta.py` | ✅ |
| T28 | Rezervasyon, iptal, check-in, check-out bildirimleri | Her olayda doğru e-posta; başarısız check-out'ta (ROLLBACK) gitmez | `test_eposta.py` | ✅ |

---

## 10. Güvenlik

| Konu | Önlem |
|---|---|
| Gizli bilgiler | Parola ve anahtarlar yalnızca `backend/.env`'de (Git'e girmez); eksikse uygulama başlamaz. Git geçmişinde kalan eski anahtarlar yenilendi. Docker parolası ortam değişkeninden okunur. |
| Ağ | PostgreSQL portu yalnızca `127.0.0.1`'e açık; Flask varsayılan olarak `127.0.0.1` ve debug kapalı. |
| SQL enjeksiyonu | Bütün sorgular parametreli (`%s`); dinamik tablo/sütun adları yalnızca sabit listelerden ve `psycopg2.sql.Identifier` ile. |
| Parolalar | `scrypt` ile tuzlu hash; kullanıcı adının var olup olmadığı yanıt mesajından ve süresinden anlaşılmaz. |
| TC kimlik / pasaport no | **Geçerlilik:** TC algoritması (11 hane, kontrol haneleri) veya pasaport biçimi; hem API'de hem veritabanında (`fn_kimlik_no_gecerli` + `CHECK`, migration 018). **Gizlilik (KVKK):** API yanıtlarında ve ekranlarda maskelenir (`123******50`); tam hali yalnızca veritabanında. |
| Yetki | JWT + rol dekoratörü; sahiplik kontrolü sunucuda. Tarayıcıdaki kontrol yalnızca yönlendirme içindir. |
| XSS | Veriler yalnızca `textContent` ile yazılır (`innerHTML` yasağı testle denetlenir) ve `Content-Security-Policy: default-src 'self'`. |
| Diğer başlıklar | `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin` |
| Hata ayrıntısı | Beklenmeyen hataların ayrıntısı yalnızca sunucu loguna yazılır; istemci genel mesaj alır. |

---

## 11. Karşılaşılan sorunlar ve çözümler

| Sorun | Sebep | Çözüm |
|---|---|---|
| Ters tarih aralığında anlamsız hata (`22000`) | BEFORE tetikleyici CHECK kısıtından önce çalışır; `daterange()` kendi hatasını verdi | Tetikleyici geçersiz aralıkta değerlendirmeyi CHECK kısıtına bırakır; test eklendi |
| Sıfır tutarın `0` olarak dönmesi | PostgreSQL fonksiyon/prosedür parametresindeki `NUMERIC(10,2)` hassasiyetini uygulamaz | Para değerleri açıkça `round(..., 2)` |
| ROLLBACK testinin yanlış sebeple geçmesi | İki farklı kısıt aynı hata kodunu (`23514`) veriyordu | Test, hata mesajındaki kısıt adını da doğrular |
| İkinci check-out'un 409 yerine 503 dönmesi | psycopg2, `55000` kodunu bağlantı hatalarıyla aynı sınıfa (`OperationalError`) koyar | Hata eşleme önce SQLSTATE koduna bakar |
| Kapasite testinde 400 yerine 409 | Aynı olaydaki BEFORE tetikleyiciler **ad sırasıyla** çalışır; çakışma tetikleyicisi önce çalıştı | Senaryo çakışmasız tarih kullanır; sıra belgelendi |
| Her bağlantıda ~2 sn gecikme | Windows'ta `localhost` önce IPv6'ya çözülür, port yalnızca IPv4'e açık | Varsayılan host `127.0.0.1` |
| Testlerin yanlışlıkla asıl veriyi değiştirme riski | — | Ayrı `otel_db_test`; adı `_test` ile bitmeyen veritabanında testler hiç başlamaz |

---

## 12. Şartname karşılama tablosu

| Şartname maddesi | Durum | Yeri |
|---|---|---|
| 13 tablo, en az 3NF, ER diyagramı | ✅ | `database/schema.sql`, `docs/er_diyagrami.md` |
| ≥20 oda, ≥50 misafir, ≥200 rezervasyon | ✅ 20 / 50 / 595 | `database/seed.sql` |
| Trigger 1: çakışan rezervasyon (veritabanı seviyesinde) | ✅ | migration 005 |
| Trigger 2: check-in → dolu, check-out → temizlikte | ✅ | migration 007 |
| Trigger 3: rezervasyon ve ödeme → IslemLog | ✅ | migration 009 |
| SP 1: boş odalar (tarih + oda tipi) | ✅ PROCEDURE | migration 014 |
| SP 2: toplam tutar (sezon fiyatları + ek hizmet) | ✅ PROCEDURE | migration 013 |
| SP 3: aylık doluluk ve gelir | ✅ PROCEDURE | migration 015 |
| View 1: bugün giriş/çıkış | ✅ | migration 010 |
| View 2: oda durumu + son temizlik | ✅ | migration 011 |
| Transaction: check-out + ROLLBACK | ✅ | migration 016, bölüm 4.4 |
| İndeksler + indeksli/indekssiz süre karşılaştırması | ✅ | `docs/indeks_performans.md` |
| REST API (GET/POST/PUT/DELETE) | ✅ 34 adres / 49 işlem | `backend/app/controllers/` |
| Katmanlı mimari (Entity, Repository, Service, Controller) | ✅ | `backend/app/` |
| JWT + rol bazlı yetki (misafir, resepsiyon, yönetici) | ✅ | `backend/app/utils/yetki.py` |
| SP ve view'ların API üzerinden çağrılması | ✅ 4 prosedür + 2 view | Bölüm 7 |
| Misafir, resepsiyon, yönetici ekranları | ✅ 11 sayfa | Bölüm 8 |
| Postman / Swagger koleksiyonu | ✅ ikisi de | `swagger/Otel_API_swagger.json`, `/apidocs/`, `postman/` |
| Test senaryoları | ✅ | Bölüm 9 |
| Tanıtım videosu (YouTube) | ✅ Çekildi | https://youtu.be/PwtaeQqsP7o |
| Ek puan: raporların grafikle gösterimi | ✅ | Yönetici raporlar sayfası |
| Ek puan: rezervasyon onayında e-posta bildirimi | ✅ | `backend/app/utils/eposta.py`, bölüm 7 |
| Ek puan: çoklu otel | — | Kapsam dışı bırakıldı |

---

## 13. Kurulum

Ayrıntılı adımlar README'dedir. Özet:
```powershell
# 1) Ortam değişkenleri
Copy-Item backend\.env.example backend\.env      # SECRET_KEY, JWT_SECRET_KEY, DB_PASS doldurulur

# 2) Veritabanı
docker compose --env-file backend/.env up -d --wait
docker cp database/. otel_postgres_db:/tmp/database
docker exec otel_postgres_db psql -U postgres -d otel_db -v ON_ERROR_STOP=1 -f /tmp/database/schema.sql
docker exec otel_postgres_db psql -U postgres -d otel_db -v ON_ERROR_STOP=1 -f /tmp/database/migrate.sql
docker exec otel_postgres_db psql -U postgres -d otel_db -v ON_ERROR_STOP=1 -f /tmp/database/seed.sql

# 3) Uygulama
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
cd backend
..\.venv\Scripts\python -m scripts.ornek_kullanicilar     # örnek hesaplar (parola sorulur; ya da --sifre "...")
..\.venv\Scripts\python run.py                            # http://127.0.0.1:5000
```
