# Otel Rezervasyon ve Konaklama Yönetim Sistemi 🏨

Bu proje, bir otel işletmesinin rezervasyon, konaklama, ödeme ve personel süreçlerini uçtan uca yönetmek amacıyla geliştirilmiş kapsamlı bir otomasyon sistemidir. İlişkisel veritabanı mimarisi (3NF), katmanlı backend yapısı ve RESTful API prensipleri kullanılarak tasarlanmıştır.

🎬 **Tanıtım videosu:** https://youtu.be/PwtaeQqsP7o

## 🚀 Kullanılan Teknolojiler

- **Backend:** Flask / Python
- **Mimari:** Katmanlı Mimari (Entity, Repository, Service, Controller Blueprint yapısı)
- **Veritabanı:** PostgreSQL
- **Kimlik Doğrulama:** JWT (JSON Web Token)
- **API Belgelendirme ve Test:** Swagger (Flasgger), Postman

## 🏗️ Veritabanı Mimarisi ve İş Kuralları

Sistem, iş kurallarını yalnızca uygulama katmanında değil, doğrudan veritabanı seviyesinde koruyacak şekilde tasarlanmıştır:
- **3NF Normalizasyon:** En az 13 tablodan oluşan (Oda, Misafir, Rezervasyon, Konaklama vb.) optimize edilmiş yapı.
- **Tetikleyiciler (Triggers):** 
  - Çakışan tarihli rezervasyonları engelleme.
  - Check-in/out anında oda durumlarını (dolu, temizlikte vb.) otomatik güncelleme.
  - Sistemdeki kritik değişiklikleri `IslemLog` tablosuna kaydetme.
- **Saklı Yordamlar (Stored Procedures):** Boş oda arama, sezonluk fiyat + ek hizmetlere göre toplam tutar hesaplama ve aylık doluluk/gelir raporları üretme.
- **Görünümler (Views):** Günlük giriş/çıkış listeleri ve anlık oda durumlarının takibi.
- **İşlemler (Transactions):** Check-out ve ödeme süreçlerinde veri tutarlılığını sağlamak için ROLLBACK yapısı.

## 👥 Kullanıcı Rolleri ve Özellikler

Sistem, JWT tabanlı rol yetkilendirmesi ile 3 farklı kullanıcı tipine hizmet verir:
1. **Misafir:** Kayıt/giriş yapabilir, boş oda arayabilir, rezervasyon oluşturabilir/iptal edebilir ve geçmiş konaklamalarını görüntüleyebilir.
2. **Resepsiyon:** Günlük misafir listesini yönetir, check-in ve check-out işlemlerini gerçekleştirir, konaklama hesabına ek hizmet (spa, oda servisi vb.) yazar ve ödeme alır.
3. **Yönetici (Admin):** Oda, oda tipi, sezon fiyatı ve personel bilgilerini yönetir (CRUD). Sistemin aylık mali ve doluluk raporlarını inceler.

## ⚙️ Kurulum ve Çalıştırma

Gereksinimler: Python 3.10+, Docker Desktop. Komutlar proje kök dizininde PowerShell ile çalıştırılır.

### 1. Ortam değişkenleri
```powershell
Copy-Item backend\.env.example backend\.env
python -c "import secrets; print(secrets.token_hex(32))"   # SECRET_KEY için
python -c "import secrets; print(secrets.token_hex(32))"   # JWT_SECRET_KEY için
```
`backend/.env` içinde `SECRET_KEY`, `JWT_SECRET_KEY` ve `DB_PASS` değerlerini doldurun. Bu üç değer zorunludur; eksikse uygulama açık bir hata mesajıyla durur.
Gerçek değerler yalnızca `backend/.env` dosyasına yazılır. Bu dosya Git'e eklenmez; `.env.example` yalnızca şablondur.

**E-posta bildirimi (isteğe bağlı):** Rezervasyon alındığında, **onaylandığında** ve iptal edildiğinde, check-in'de ve check-out'ta (hesap özeti) misafire e-posta gider. `SMTP_HOST` boşsa özellik kapalıdır. Gmail ile kullanmak için `backend/.env` dosyasına ekleyin ve sunucuyu yeniden başlatın:
```ini
SMTP_HOST=smtp.gmail.com
SMTP_KULLANICI=<gmail adresiniz>
SMTP_SIFRE=<16 haneli uygulama şifresi>
```
`SMTP_SIFRE` normal Gmail parolası değildir; Google hesabında 2 adımlı doğrulama açıkken <https://myaccount.google.com/apppasswords> adresinden oluşturulur. Örnek verideki `example.com` adreslerine gerçek sunucudan e-posta gönderilmez.

### 2. Veritabanı (PostgreSQL, Docker)
```powershell
docker compose --env-file backend/.env up -d --wait
```
- Kullanıcı, parola, veritabanı adı ve port `backend/.env` dosyasından okunur. Port yalnızca `127.0.0.1` üzerinden açılır.
- Parola yalnızca veritabanı volume'ü **ilk** oluşturulurken uygulanır; `.env`'deki parolayı sonradan değiştirmek mevcut veritabanının parolasını değiştirmez.

Veritabanı betiklerini konteynere kopyalama (her güncellemeden sonra tekrarlanır):
```powershell
docker exec otel_postgres_db rm -rf /tmp/database
docker cp database/. otel_postgres_db:/tmp/database
```

Temel şemayı yükleme (**yalnızca ilk kurulumda** — `schema.sql` mevcut tabloları silip yeniden oluşturur):
```powershell
docker exec otel_postgres_db psql -U postgres -d otel_db -v ON_ERROR_STOP=1 -f /tmp/database/schema.sql
```

Şema değişikliklerini (migration) uygulama — `database/migrations/` altındaki dosyalar numara sırasıyla çalışır; tekrar çalıştırmak güvenlidir:
```powershell
docker exec otel_postgres_db psql -U postgres -d otel_db -v ON_ERROR_STOP=1 -f /tmp/database/migrate.sql
```

Örnek veri (20 oda, 50 misafir, 200+ rezervasyon; tarihler bugüne göre üretilir). Yalnızca **boş** veritabanında çalışır, mevcut veriyi silmez:
```powershell
docker exec otel_postgres_db psql -U postgres -d otel_db -v ON_ERROR_STOP=1 -f /tmp/database/seed.sql
docker exec otel_postgres_db psql -U postgres -d otel_db -v ON_ERROR_STOP=1 -f /tmp/database/tests/seed_kontrol.sql
```

Veritabanı testleri — her test kendi transaction'ında çalışır ve `ROLLBACK` ile biter, veri bırakmaz:
```powershell
docker exec otel_postgres_db psql -U postgres -d otel_db -v ON_ERROR_STOP=1 -f /tmp/database/tests/run_all.sql
```

### 3. Backend (Flask)
```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
cd backend
..\.venv\Scripts\python run.py
```
Sunucu varsayılan olarak `http://127.0.0.1:5000` adresinde, debug kapalı çalışır (geliştirme için `backend/.env` içinde `FLASK_DEBUG=1`).
Veritabanı bağlantı testi: `http://127.0.0.1:5000/api/db-test`

### 4. Backend testleri (pytest)
Testler asıl veritabanına dokunmaz; ayrı bir `otel_db_test` veritabanında çalışır ve her test sonunda değişiklikleri geri alır.
```powershell
# Test veritabanını oluştur / temiz şemaya döndür (yalnızca otel_db_test etkilenir)
docker exec otel_postgres_db rm -rf /tmp/database
docker cp database/. otel_postgres_db:/tmp/database
docker exec otel_postgres_db psql -U postgres -d postgres -v ON_ERROR_STOP=1 -f /tmp/database/test_veritabani_kur.sql

# Test bağımlılıkları ve testler
.venv\Scripts\python -m pip install -r requirements-dev.txt
cd backend
..\.venv\Scripts\python -m pytest
```

### 4b. Uçtan uca (E2E) tarayıcı testleri
Gerçek bir tarayıcıda (başsız Edge veya Chrome) kullanıcı gibi form doldurup düğmelere basarak üç rolün ekranlarını sınar:
check-in, ek hizmet, check-out, rezervasyon/iptal, CRUD, rapor grafiği, sezon çakışması ve bir **XSS denemesi**.
Konsol hataları ve Content-Security-Policy ihlalleri de raporlanır. Ek paket gerekmez (Node.js 22+ yeterli).
```powershell
powershell -ExecutionPolicy Bypass -File e2e\calistir.ps1
```
Rapor için ekran görüntülerini (`docs/ekran_goruntuleri/`) yeniden almak: `powershell -ExecutionPolicy Bypass -File e2e\calistir.ps1 -EkranGoruntuleri`

Betik yalnızca `otel_db_test` veritabanını kullanır: temiz şema + örnek veri kurar, örnek hesapları **her seferinde rastgele bir parolayla** oluşturur, test sunucusunu **5001** portunda çalıştırır ve sonunda test veritabanını yeniden temizler. Asıl `otel_db`'ye dokunmaz.

### 5. Kimlik doğrulama ve örnek hesaplar
Bütün korumalı uç noktalar `Authorization: Bearer <token>` başlığı bekler. Token, giriş veya kayıt yanıtındaki `access_token` alanıdır.

| Yöntem | Adres | Erişim | Açıklama |
|---|---|---|---|
| POST | `/api/auth/kayit` | Herkes | Misafir kaydı (misafir + kullanıcı tek transaction'da) → 201 + token |
| POST | `/api/auth/giris` | Herkes | `{"kullanici_adi", "sifre"}` → 200 + token |
| GET | `/api/auth/ben` | Giriş yapmış | Token sahibinin hesap bilgisi |

### 6. API uç noktaları

| Yöntem | Adres | Erişim | Veritabanı nesnesi |
|---|---|---|---|
| GET | `/api/oda-tipleri` | Herkes | `OdaTipi` |
| GET | `/api/odalar/bos?giris=&cikis=[&oda_tipi_id=][&kisi_sayisi=]` | Herkes | `sp_bos_odalar` (PROCEDURE, refcursor) |
| POST | `/api/rezervasyonlar` | misafir | INSERT → çakışma (trigger 005) **409**, kapasite (trigger 006) **400** |
| GET | `/api/rezervasyonlar/benim` | misafir | Kendi rezervasyonları + tahmini tutar (`fn_oda_tutari`) |
| POST | `/api/rezervasyonlar/<id>/iptal` | misafir | Yalnızca kendi, check-in yapılmamış, tarihi geçmemiş rezervasyon |
| GET | `/api/konaklamalar/benim` | misafir | Konaklamalar + tutar dökümü (`sp_konaklama_tutari`) |
| GET | `/api/resepsiyon/bugun[?hareket=giris\|cikis]` | resepsiyon, yonetici | `vw_bugun_giris_cikis` (View 1) |
| GET | `/api/resepsiyon/odalar` | resepsiyon, yonetici | `vw_oda_durumu` (View 2) |
| GET | `/api/resepsiyon/rezervasyonlar[?durum=]` | resepsiyon, yonetici | Yaklaşan rezervasyonlar |
| POST | `/api/resepsiyon/rezervasyonlar/<id>/onayla` | resepsiyon, yonetici | beklemede → onayli; COMMIT sonrası misafire e-posta (SMTP ayarlıysa) |
| POST | `/api/resepsiyon/rezervasyonlar/<id>/check-in` | resepsiyon, yonetici | Konaklama başlar → oda `dolu` (trigger 007) |
| GET | `/api/resepsiyon/ek-hizmetler` | resepsiyon, yonetici | Hizmet listesi |
| GET | `/api/resepsiyon/konaklamalar` | resepsiyon, yonetici | Otelde kalanlar (açık konaklamalar) |
| POST | `/api/resepsiyon/konaklamalar/<id>/hizmetler` | resepsiyon, yonetici | Hesaba ek hizmet yazma |
| GET | `/api/resepsiyon/konaklamalar/<id>/tutar` | resepsiyon, yonetici | `sp_konaklama_tutari` + hizmet kalemleri |
| POST | `/api/resepsiyon/konaklamalar/<id>/check-out` | resepsiyon, yonetici | `sp_checkout` — tek transaction; hata olursa **ROLLBACK** |
| GET | `/api/resepsiyon/kat-gorevlileri` | resepsiyon, yonetici | Temizlik kaydı için aktif kat görevlileri |
| POST | `/api/resepsiyon/odalar/<id>/temizlik` | resepsiyon, yonetici | `TemizlikKaydi` → `temizlendi`: oda `temizlikte` → `bos` (trigger 008); `bakimda`: oda bakıma alınır |
| GET, POST | `/api/yonetici/<kaynak>` | yonetici | Liste / ekle |
| GET, PUT, DELETE | `/api/yonetici/<kaynak>/<id>` | yonetici | Getir / güncelle / sil |
| GET | `/api/yonetici/raporlar/aylik?yil=&ay=` | yonetici | `sp_aylik_rapor` (PROCEDURE) |
| GET | `/api/yonetici/raporlar/yillik?yil=` | yonetici | 12 ay için `sp_aylik_rapor` (grafik serisi) |

`<kaynak>`: `oda-tipleri`, `odalar`, `sezon-fiyatlari` (çakışan dönem → trigger 004, **409**), `ek-hizmetler`, `personel`.
Başka kayıtlarca kullanılan bir kayıt silinmek istenirse **409** ve nedenini anlatan bir mesaj döner (ör. personel için "pasif yapın").

Hatalar her zaman `{"hata": {"kod": "...", "mesaj": "..."}}` biçiminde döner.

### 7. API dokümantasyonu ve Postman
- **Swagger (OpenAPI 3):** sunucu çalışırken `http://127.0.0.1:5000/apidocs/` — uç noktalar tarayıcıdan denenebilir. Girişten aldığınız `access_token` değerini **Authorize** düğmesine yapıştırın. Tanım: [`backend/app/api_dokumani.yaml`](backend/app/api_dokumani.yaml); kodla birebir uyumu `test_api_dokumani.py` ile denetlenir.
- **Swagger koleksiyonu (teslim dosyası):** [`swagger/Otel_API_swagger.json`](swagger/Otel_API_swagger.json) — [Swagger Editor](https://editor.swagger.io) veya Postman (*Import*) ile açılır. İstekleri denemek için `/apidocs/` sayfasını ya da Postman'i kullanın. YAML tanımı değişirse `backend` klasöründe yeniden üretilir: `..\.venv\Scripts\python -m scripts.swagger_disa_aktar`
- **Postman:** [`postman/`](postman/) klasöründeki koleksiyonu ve `Otel - Yerel` ortamını içe aktarın, ortamdaki `sifre` değişkenine örnek hesapların parolasını yazın.
  - `1. Kimlik` klasöründeki giriş istekleri token'ları otomatik saklar.
  - `6. Video senaryosu` klasörü Runner ile sırayla çalıştırıldığında **çakışan rezervasyon (409)**, **kapasite aşımı (400)**, **check-in → oda dolu**, **başarısız check-out → ROLLBACK** ve **başarılı check-out → oda temizlikte** ve **temizlik kaydı → oda yeniden boş** adımlarını otomatik kontrollerle gösterir. Senaryo veritabanına gerçek bir rezervasyon, konaklama, ödeme ve temizlik kaydı ekler.
  - Komut satırından: `npx newman run postman/Otel_API.postman_collection.json -e postman/Otel_Yerel.postman_environment.json --env-var "sifre=<parola>"`

Örnek hesaplar (örnek veri yüklendikten sonra; parolayı siz belirlersiniz, repoya yazılmaz):
```powershell
cd backend
..\.venv\Scripts\python -m scripts.ornek_kullanicilar
```
Parola sorusu terminalinizde takılırsa (ör. Git Bash) parolayı doğrudan verin: `..\.venv\Scripts\python -m scripts.ornek_kullanicilar --sifre "<en az 8 karakter>"`
Oluşan hesaplar: `yonetici`, `resepsiyon1`, `resepsiyon2`, `misafir01` … `misafir05`.

### 8. Web arayüzü (Jinja2 + Bootstrap)
Sunucu çalışırken `http://127.0.0.1:5000/` adresini açın.

| Sayfa | Adres | Rol |
|---|---|---|
| Oda arama ve rezervasyon | `/` | Herkes (rezervasyon için misafir girişi) |
| Giriş / Kayıt | `/giris`, `/kayit` | Herkes |
| Rezervasyonlarım (iptal) | `/misafir/rezervasyonlarim` | misafir |
| Konaklamalarım (tutar dökümü) | `/misafir/konaklamalarim` | misafir |
| Günlük işlemler: bugünkü giriş/çıkışlar (View 1), onay, check-in | `/resepsiyon` | resepsiyon, yonetici |
| Oda durumu panosu (View 2) + temizlik / bakım kaydı | `/resepsiyon/odalar` | resepsiyon, yonetici |
| Otelde kalanlar | `/resepsiyon/konaklamalar` | resepsiyon, yonetici |
| Konaklama hesabı: ek hizmet, tutar, check-out (`sp_checkout`) | `/resepsiyon/hesap?id=` | resepsiyon, yonetici |
| Raporlar: aylık doluluk/gelir (`sp_aylik_rapor`), 12 aylık Chart.js grafiği, yıllık özet, aylık döküm tablosu (CSV) | `/yonetici` | yonetici |
| Tanımlar: oda tipi, oda, sezon fiyatı, ek hizmet, personel (ekle/düzenle/sil, tabloda arama) | `/yonetici/tanimlar` | yonetici |

Sayfaları Jinja2 çizer, veriyi sayfanın JavaScript'i REST API'den (JWT ile) alır; böylece ekran ile API aynı iş kurallarını kullanır.
Misafir sayfaları üst menülü, fotoğraflı bir tasarım kullanır; resepsiyon ve yönetici sayfaları yan menülü panel düzenindedir (`templates/panel.html`).
Fotoğraflar yerel olarak `backend/app/static/img/` altındadır; kaynakları ve lisansları (CC BY-SA 4.0): [`KAYNAKLAR.txt`](backend/app/static/img/KAYNAKLAR.txt).
Güvenlik: veriler her zaman `textContent` ile yazılır (XSS'e karşı) ve sayfalar `Content-Security-Policy: default-src 'self'` ile korunur.
Bootstrap 5.3.9 ve Chart.js 4.6.2 projeye dahildir ([`backend/app/static/vendor/`](backend/app/static/vendor/)); internet bağlantısı gerekmez.

## 📚 Dokümantasyon

- **[IDE ve SQL sunum rehberi](docs/IDE_SUNUM_REHBERI.md)** — VS Code'dan bağlantı, PK/FK, JOIN, trigger, procedure, view, COMMIT/ROLLBACK gösterimleri
- **[Proje raporu](docs/proje_raporu.md)** — mimari, veritabanı nesneleri, test senaryoları, ekran görüntüleri, şartname karşılama tablosu
- [ER diyagramı, ilişkiler ve 3NF açıklaması](docs/er_diyagrami.md)
- [İndeks performans karşılaştırması (EXPLAIN ANALYZE)](docs/indeks_performans.md)

## 👨‍💻 Geliştirici
- **İsmail Enes Ertaş** - Karadeniz Teknik Üniversitesi / Yazılım Mühendisliği
