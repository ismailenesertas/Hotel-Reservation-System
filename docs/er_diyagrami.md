# Otel Rezervasyon Sistemi — ER Diyagramı ve Normalizasyon

Şema: [`database/schema.sql`](../database/schema.sql) (temel şema) ve [`database/migrations/`](../database/migrations/) (sonradan yapılan değişiklikler). Diyagram, tüm migration'lar uygulandıktan sonraki son durumu gösterir.

## ER diyagramı

```mermaid
erDiagram
    ODATIPI ||--o{ ODA : "sınıflandırır"
    ODATIPI ||--o{ SEZONFIYATI : "dönemsel fiyatı"
    MISAFIR ||--o{ REZERVASYON : "yapar"
    ODA ||--o{ REZERVASYON : "rezerve edilir"
    REZERVASYON ||--o| KONAKLAMA : "check-in ile başlar"
    PERSONEL ||--o{ KONAKLAMA : "check-in yapar"
    KONAKLAMA ||--o{ KONAKLAMAHIZMETI : "harcama"
    EKHIZMET ||--o{ KONAKLAMAHIZMETI : "satılır"
    KONAKLAMA ||--o{ ODEME : "ödenir"
    ODA ||--o{ TEMIZLIKKAYDI : "temizlenir"
    PERSONEL ||--o{ TEMIZLIKKAYDI : "temizler"
    MISAFIR ||--o| KULLANICI : "giriş hesabı"
    PERSONEL ||--o| KULLANICI : "giriş hesabı"

    ODATIPI {
        int id PK
        varchar tip_adi UK
        int kapasite "CHECK > 0"
        text aciklama
        numeric temel_fiyat "CHECK >= 0"
    }
    ODA {
        int id PK
        varchar oda_no UK
        int kat
        int oda_tipi_id FK
        varchar durum "bos | dolu | temizlikte | bakimda"
    }
    SEZONFIYATI {
        int id PK
        int oda_tipi_id FK
        date baslangic_tarihi
        date bitis_tarihi "CHECK >= baslangic"
        numeric gecelik_fiyat "CHECK >= 0"
    }
    MISAFIR {
        int id PK
        varchar ad
        varchar soyad
        varchar tc_pasaport_no UK "CHECK: TC algoritması / pasaport"
        varchar telefon
        varchar eposta UK
        date dogum_tarihi
        timestamp kayit_tarihi
    }
    PERSONEL {
        int id PK
        varchar ad
        varchar soyad
        varchar gorev "resepsiyon | kat_gorevlisi | yonetici"
        date ise_giris_tarihi
        boolean aktif
    }
    KULLANICI {
        int id PK
        varchar kullanici_adi UK
        varchar sifre_hash
        varchar rol "misafir | resepsiyon | yonetici"
        int misafir_id FK,UK "NULL olabilir"
        int personel_id FK,UK "NULL olabilir"
        timestamp olusturma_tarihi
    }
    REZERVASYON {
        int id PK
        int misafir_id FK
        int oda_id FK
        date giris_tarihi
        date cikis_tarihi "CHECK > giris"
        int kisi_sayisi "CHECK > 0, <= kapasite (trigger)"
        varchar durum "beklemede | onayli | iptal | tamamlandi"
        timestamp olusturma_tarihi
    }
    KONAKLAMA {
        int id PK
        int rezervasyon_id FK,UK
        timestamp gercek_giris_zamani
        timestamp gercek_cikis_zamani "NULL: misafir otelde"
        int islemi_yapan_personel_id FK
    }
    EKHIZMET {
        int id PK
        varchar hizmet_adi UK
        numeric birim_fiyat "CHECK >= 0"
    }
    KONAKLAMAHIZMETI {
        int id PK
        int konaklama_id FK
        int hizmet_id FK
        int adet "CHECK > 0"
        timestamp tarih
    }
    ODEME {
        int id PK
        int konaklama_id FK
        numeric tutar "CHECK >= 0"
        varchar odeme_turu "nakit | kart"
        timestamp tarih
    }
    TEMIZLIKKAYDI {
        int id PK
        int oda_id FK
        int personel_id FK
        timestamp tarih
        varchar durum "temizlendi | kontrol_bekliyor | bakimda"
    }
    ISLEMLOG {
        int id PK
        varchar tablo_adi "rezervasyon | odeme"
        varchar islem_turu "INSERT | UPDATE | DELETE"
        int kayit_id
        jsonb eski_veri
        jsonb yeni_veri
        timestamp islem_tarihi
        text aciklama
    }
```

`IslemLog` tablosunun yabancı anahtarı yoktur. Bu bilinçli bir tercih: log kaydı, silinen bir rezervasyon veya ödemeden sonra da kalmalıdır. Kayıt, `tablo_adi` ve `kayit_id` ile mantıksal olarak bağlanır ve trigger'lar tarafından doldurulur (migration 009).

## İlişkiler ve kardinaliteler

| İlişki | Kardinalite | Uygulama | Silme davranışı |
|---|---|---|---|
| OdaTipi – Oda | 1:N | `Oda.oda_tipi_id` | RESTRICT (odası olan tip silinemez) |
| OdaTipi – SezonFiyati | 1:N | `SezonFiyati.oda_tipi_id` | CASCADE (tip silinirse fiyatları da silinir) |
| Misafir – Rezervasyon | 1:N | `Rezervasyon.misafir_id` | RESTRICT |
| Oda – Rezervasyon | 1:N | `Rezervasyon.oda_id` | RESTRICT |
| Rezervasyon – Konaklama | 1:0..1 | `Konaklama.rezervasyon_id` (UNIQUE) | RESTRICT |
| Personel – Konaklama | 1:N | `Konaklama.islemi_yapan_personel_id` | RESTRICT |
| Konaklama – EkHizmet | N:M | `KonaklamaHizmeti` ara tablosu (adet, tarih) | Konaklama silinirse CASCADE, hizmet RESTRICT |
| Konaklama – Odeme | 1:N | `Odeme.konaklama_id` (ön ödeme ve kalan ödeme ayrı kayıtlar) | RESTRICT |
| Oda – TemizlikKaydi | 1:N | `TemizlikKaydi.oda_id` | RESTRICT |
| Personel – TemizlikKaydi | 1:N | `TemizlikKaydi.personel_id` | RESTRICT |
| Misafir – Kullanici | 1:0..1 | `Kullanici.misafir_id` (UNIQUE, migration 002) | CASCADE |
| Personel – Kullanici | 1:0..1 | `Kullanici.personel_id` (UNIQUE, migration 002) | CASCADE |

Kullanıcı ile rol arasındaki tutarlılık `chk_kullanici_iliski` kısıtıyla sağlanır:
- **misafir** rolündeki hesap yalnızca bir misafire bağlıdır.
- **resepsiyon** ve **yonetici** rolündeki hesaplar yalnızca bir personele bağlıdır.
- **yonetici** rolünde hiçbir kayda bağlı olmayan bir sistem yöneticisi hesabı da olabilir.

## Normalizasyon (3NF)

**1NF:** Bütün sütunlar atomiktir; tekrarlayan grup veya liste tutan sütun yoktur. Bir konaklamanın ek hizmetleri tek bir sütunda liste olarak değil, `KonaklamaHizmeti` tablosunda ayrı satırlar olarak tutulur.

**2NF:** Her tablonun birincil anahtarı tek sütunlu bir yapay anahtardır (`id SERIAL`). Bu yüzden bileşik anahtarın bir parçasına bağımlılık (kısmi bağımlılık) oluşamaz. Doğal aday anahtarlar ayrıca `UNIQUE` ile korunur: `oda_no`, `tip_adi`, `eposta`, `tc_pasaport_no`, `kullanici_adi`, `hizmet_adi` ve `Konaklama.rezervasyon_id`.

**3NF:** Anahtar olmayan hiçbir sütun başka bir anahtar olmayan sütun üzerinden anahtara bağlı değildir (geçişli bağımlılık yoktur). Bunun için özellikle şu kararlar alındı:

| Kaçınılan tekrar | Tasarım |
|---|---|
| Odada kapasite ve fiyat tutmak | `Oda` yalnızca `oda_tipi_id` tutar; kapasite ve temel fiyat `OdaTipi`'nde durur (oda → oda tipi → kapasite geçişli bağımlılığı önlenir). |
| Konaklamada oda tutmak | `Konaklama` yalnızca `rezervasyon_id` tutar; oda bilgisine `Konaklama → Rezervasyon → Oda` yolu ile ulaşılır. |
| Rezervasyonda toplam tutar tutmak | Tutar saklanmaz; sezon fiyatları ve ek hizmetlerden türetilir (`fn_oda_tutari`, `sp_konaklama_tutari`). |
| Misafir adını rezervasyonda tekrar etmek | Yalnızca `misafir_id` tutulur. |
| Hizmet fiyatını konaklama satırına kopyalamak | `KonaklamaHizmeti` yalnızca `hizmet_id` ve `adet` tutar; birim fiyat `EkHizmet`'tedir. |

**Bilinçli tercihler ve tartışmaya açık noktalar:**
- **`Odeme.tutar`:** Türetilmiş bir değer değil, o anda **tahsil edilen** paranın kaydıdır. Ön ödeme ve kalan ödeme farklı tutarlarda olabilir. Bu yüzden saklanması 3NF'yi bozmaz. Ödemelerin hesapla tutarlı olduğu `seed_kontrol.sql` ile doğrulanır.
- **`Oda.durum`:** Odanın anlık operasyonel durumudur. `dolu` ve `temizlikte` durumları konaklama ve temizlik kayıtlarından türetilebilir; ama `bakimda` durumu bir yönetici kararıdır ve türetilemez. Durumu sorgu anında hesaplamak yerine trigger'larla (007 ve 008) güncel tutmak bilinçli bir tercihtir: resepsiyon ekranı odaların durumunu tek bir okuma ile görür. Tutarlılığı trigger'lar ve `seed_kontrol.sql` içindeki "açık konaklaması olan odalar = dolu odalar" kontrolü sağlar.
- **`Kullanici.rol` ile `Personel.gorev`:** Bunlar farklı kavramlardır. `gorev`, personelin işletmedeki görevidir (kat görevlisinin sisteme giriş hesabı olmayabilir). `rol` ise yetkilendirme rolüdür (hiçbir personele bağlı olmayan bir sistem yöneticisinin de rolü vardır). `rol`, `personel_id` üzerinden fonksiyonel olarak belirlenmediği için geçişli bağımlılık oluşmaz.
- **Ek hizmet fiyat geçmişi:** `KonaklamaHizmeti` satış anındaki birim fiyatı saklamaz (normalizasyon tercihi). Bunun sonucu olarak bir hizmetin fiyatı güncellenirse geçmiş konaklamaların hesaplanan tutarı da değişir; tahsil edilmiş ödemeler (`Odeme.tutar`) ise değişmez.

## Veritabanı nesneleri

| Tür | Nesne | Migration | Şartname |
|---|---|---|---|
| TRIGGER | `trg_rezervasyon_cakisma` | 005 | Trigger 1: çakışan rezervasyon |
| TRIGGER | `trg_konaklama_oda_durumu` | 007 | Trigger 2: check-in → dolu, check-out → temizlikte |
| TRIGGER | `trg_rezervasyon_log`, `trg_odeme_log` | 009 | Trigger 3: IslemLog |
| TRIGGER | `trg_sezon_cakisma`, `trg_rezervasyon_kapasite`, `trg_temizlik_oda_durumu` | 004, 006, 008 | Ek iş kuralları |
| PROCEDURE | `sp_bos_odalar` | 014 | SP 1: boş odalar |
| PROCEDURE | `sp_konaklama_tutari` | 013 | SP 2: toplam tutar |
| PROCEDURE | `sp_aylik_rapor` | 015 | SP 3: doluluk ve gelir |
| PROCEDURE | `sp_checkout` | 016 | TRANSACTION: check-out |
| FUNCTION | `fn_oda_tutari` | 012 | Yardımcı (SP sayılmaz) |
| FUNCTION | `fn_kimlik_no_gecerli` | 018 | Yardımcı (SP sayılmaz): kimlik no CHECK kısıtı |
| VIEW | `vw_bugun_giris_cikis` | 010 | View 1 |
| VIEW | `vw_oda_durumu` | 011 | View 2 |
| INDEX | bkz. [indeks_performans.md](indeks_performans.md) | — | İndeksleme |
