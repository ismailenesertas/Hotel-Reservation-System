-- =============================================================================
-- OTEL REZERVASYON VE KONAKLAMA YÖNETİM SİSTEMİ - TESLİM SQL BETİĞİ 2/5
-- Ek kısıtlar ve 7 TRIGGER (migration 001-009, 017, 018)
-- Hazırlayan: İsmail Enes ERTAŞ | PostgreSQL 15
-- Çakışma, kapasite, oda durumu, temizlik, sezon ve IslemLog tetikleyicileri.
-- Çalıştırma sırası: 01 -> 02 -> 03 -> 04 (05 isteğe bağlı). psql, pgAdmin ve DBeaver ile çalışır.
-- =============================================================================

-- =============================================================================
-- MIGRATION 001: Durum / rol değerlerini tek (ASCII) yazıma indirme
--
-- Sorun : Baseline şemada (schema.sql) aynı anlam iki farklı değerle saklanabiliyordu
--         ('bos' ve 'boş', 'yonetici' ve 'yönetici' ...). Bu durum sorgularda ve
--         tetikleyicilerde tutarsızlığa yol açar (WHERE durum = 'bos' 'boş'u bulmaz).
-- Çözüm : Her değer için tek, ASCII yazım. Ekranda Türkçe etiketle gösterilir.
--
-- Sıra  : Önce eski CHECK kısıtları kaldırılır, sonra mevcut veri yeni yazıma
--         dönüştürülür, en son yeni CHECK kısıtları eklenir.
-- Tekrar çalıştırılabilir (idempotent) ve tek transaction içindedir: herhangi bir
-- adım hata verirse hiçbir değişiklik kalıcı olmaz.
-- =============================================================================

BEGIN;

-- 1) Eski kısıtları kaldır
ALTER TABLE Oda           DROP CONSTRAINT IF EXISTS oda_durum_check;
ALTER TABLE Personel      DROP CONSTRAINT IF EXISTS personel_gorev_check;
ALTER TABLE Kullanici     DROP CONSTRAINT IF EXISTS kullanici_rol_check;
ALTER TABLE Kullanici     DROP CONSTRAINT IF EXISTS chk_kullanici_iliski;
ALTER TABLE Rezervasyon   DROP CONSTRAINT IF EXISTS rezervasyon_durum_check;
ALTER TABLE TemizlikKaydi DROP CONSTRAINT IF EXISTS temizlikkaydi_durum_check;

-- 2) Mevcut veriyi yeni yazıma dönüştür
UPDATE Oda SET durum = 'bos'     WHERE durum = 'boş';
UPDATE Oda SET durum = 'bakimda' WHERE durum = 'bakımda';

UPDATE Personel SET gorev = 'kat_gorevlisi' WHERE gorev IN ('kat gorevlisi', 'kat görevlisi');
UPDATE Personel SET gorev = 'yonetici'      WHERE gorev = 'yönetici';

UPDATE Kullanici SET rol = 'yonetici' WHERE rol = 'yönetici';

UPDATE Rezervasyon SET durum = 'onayli'     WHERE durum = 'onaylı';
UPDATE Rezervasyon SET durum = 'tamamlandi' WHERE durum = 'tamamlandı';

UPDATE TemizlikKaydi SET durum = 'bakimda' WHERE durum = 'bakımda';

-- 3) Yeni kısıtları ekle (aynı adlarla)
ALTER TABLE Oda ADD CONSTRAINT oda_durum_check
    CHECK (durum IN ('bos', 'dolu', 'temizlikte', 'bakimda'));

ALTER TABLE Personel ADD CONSTRAINT personel_gorev_check
    CHECK (gorev IN ('resepsiyon', 'kat_gorevlisi', 'yonetici'));

ALTER TABLE Kullanici ADD CONSTRAINT kullanici_rol_check
    CHECK (rol IN ('misafir', 'resepsiyon', 'yonetici'));

-- Rol ile bağlı kayıt tutarlılığı:
--  misafir            -> yalnızca misafir_id dolu
--  resepsiyon/yonetici -> yalnızca personel_id dolu
--  yonetici           -> hiçbir kayda bağlı olmayan sistem yöneticisi de olabilir
ALTER TABLE Kullanici ADD CONSTRAINT chk_kullanici_iliski CHECK (
    (rol = 'misafir' AND misafir_id IS NOT NULL AND personel_id IS NULL) OR
    (rol IN ('resepsiyon', 'yonetici') AND personel_id IS NOT NULL AND misafir_id IS NULL) OR
    (rol = 'yonetici' AND personel_id IS NULL AND misafir_id IS NULL)
);

ALTER TABLE Rezervasyon ADD CONSTRAINT rezervasyon_durum_check
    CHECK (durum IN ('beklemede', 'onayli', 'iptal', 'tamamlandi'));

ALTER TABLE TemizlikKaydi ADD CONSTRAINT temizlikkaydi_durum_check
    CHECK (durum IN ('temizlendi', 'kontrol_bekliyor', 'bakimda'));

COMMIT;

-- =============================================================================
-- MIGRATION 002: Her misafir ve personel için en fazla bir kullanıcı hesabı
--
-- Sorun : Kullanici.misafir_id ve Kullanici.personel_id UNIQUE değildi; aynı
--         misafire/personele birden fazla giriş hesabı açılabiliyordu
--         (ilişki fiilen 1:N oluyordu).
-- Çözüm : İki sütuna UNIQUE kısıtı -> ilişki 1:0..1 olur.
--         PostgreSQL'de UNIQUE sütunda birden fazla NULL'a izin verilir; bu yüzden
--         misafir_id'si NULL olan personel hesapları birbirini engellemez.
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

ALTER TABLE Kullanici DROP CONSTRAINT IF EXISTS uq_kullanici_misafir;
ALTER TABLE Kullanici ADD CONSTRAINT uq_kullanici_misafir UNIQUE (misafir_id);

ALTER TABLE Kullanici DROP CONSTRAINT IF EXISTS uq_kullanici_personel;
ALTER TABLE Kullanici ADD CONSTRAINT uq_kullanici_personel UNIQUE (personel_id);

COMMIT;

-- =============================================================================
-- MIGRATION 003: Konaklama çıkış zamanı giriş zamanından önce olamaz
--
-- Sorun : Konaklama.gercek_cikis_zamani için tarih sırası kontrolü yoktu;
--         hatalı bir check-out kaydı giriş zamanından önceye yazılabiliyordu.
-- Çözüm : CHECK kısıtı. Çıkış henüz yapılmadıysa (NULL) kural uygulanmaz.
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

ALTER TABLE Konaklama DROP CONSTRAINT IF EXISTS chk_konaklama_cikis;
ALTER TABLE Konaklama ADD CONSTRAINT chk_konaklama_cikis CHECK (
    gercek_cikis_zamani IS NULL OR gercek_cikis_zamani >= gercek_giris_zamani
);

COMMIT;

-- =============================================================================
-- MIGRATION 004: Aynı oda tipi için sezon fiyatı dönemleri çakışamaz (TRIGGER)
--
-- Neden : Toplam tutar "her gecenin o geceye ait sezon fiyatı" ile hesaplanır.
--         Aynı gece için iki sezon fiyatı olursa hangisinin kullanılacağı belirsizdir.
-- Kural : Aynı oda tipinin iki dönemi tek bir günde bile kesişemez.
--         Dönemler kapalı aralıktır: [baslangic_tarihi, bitis_tarihi]
--         (bitiş günü de sezona dahildir), örn. 1-10 Haziran ile 10-20 Haziran çakışır.
-- Eşzamanlılık: Kontrol öncesi ilgili OdaTipi satırı FOR UPDATE ile kilitlenir;
--         aynı oda tipine aynı anda gelen iki ekleme sırayla değerlendirilir.
-- Not   : fn_sezon_cakisma_kontrol bir trigger FONKSİYONUDUR (RETURNS trigger).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE FUNCTION fn_sezon_cakisma_kontrol()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    cakisan_id INT;
BEGIN
    -- Geçersiz aralık (bitiş < başlangıç): BEFORE trigger CHECK'ten önce çalışır.
    -- daterange() burada kendi hatasını verirdi; değerlendirmeyi anlamlı hata
    -- mesajı veren chk_sezon_tarih kısıtına bırakıyoruz.
    IF NEW.bitis_tarihi < NEW.baslangic_tarihi THEN
        RETURN NEW;
    END IF;

    -- Aynı oda tipine yapılan eşzamanlı eklemeleri sıraya sok
    PERFORM 1 FROM OdaTipi WHERE id = NEW.oda_tipi_id FOR UPDATE;

    SELECT s.id INTO cakisan_id
    FROM SezonFiyati s
    WHERE s.oda_tipi_id = NEW.oda_tipi_id
      AND s.id <> NEW.id                       -- güncellemede kaydın kendisi hariç
      AND daterange(s.baslangic_tarihi, s.bitis_tarihi, '[]')
       && daterange(NEW.baslangic_tarihi, NEW.bitis_tarihi, '[]')   -- && : kesişiyor mu?
    LIMIT 1;

    IF cakisan_id IS NOT NULL THEN
        RAISE EXCEPTION 'Sezon fiyatı çakışması: oda tipi % için % - % dönemi, #% numaralı sezon fiyatıyla kesişiyor',
            NEW.oda_tipi_id, NEW.baslangic_tarihi, NEW.bitis_tarihi, cakisan_id
            USING ERRCODE = 'exclusion_violation';   -- SQLSTATE 23P01
    END IF;

    RETURN NEW;   -- BEFORE trigger: NEW döndürülürse işlem devam eder
END;
$$;

DROP TRIGGER IF EXISTS trg_sezon_cakisma ON SezonFiyati;
CREATE TRIGGER trg_sezon_cakisma
    BEFORE INSERT OR UPDATE OF oda_tipi_id, baslangic_tarihi, bitis_tarihi
    ON SezonFiyati
    FOR EACH ROW
    EXECUTE FUNCTION fn_sezon_cakisma_kontrol();

COMMIT;

-- =============================================================================
-- MIGRATION 005: Çakışan tarihli rezervasyonu engelleyen TRIGGER
-- (Şartname: Zorunlu Trigger 1 - sistemin en önemli iş kuralı)
--
-- Kural : Aynı oda, tarihleri kesişen iki AKTİF rezervasyona sahip olamaz.
--         Aktif = durumu 'iptal' olmayan rezervasyon.
--         Tarihler yarı açık aralıktır: [giris_tarihi, cikis_tarihi)
--         -> çıkış günü dahil değildir; bir misafirin çıktığı gün aynı odaya
--            yeni misafir girebilir (otelcilikteki gerçek kullanım).
-- Ne zaman: INSERT'te ve oda/tarih/durum değiştiren UPDATE'te çalışır.
--         Böylece iptal edilmiş bir rezervasyonu çakışan tarihte yeniden
--         aktif yapmak da engellenir.
-- Eşzamanlılık: Kontrol öncesi Oda satırı FOR UPDATE ile kilitlenir. Aynı odaya
--         aynı anda gelen iki istek sırayla değerlendirilir; ikinci istek ilkinin
--         sonucunu görür. (Kilit olmasaydı ikisi de "çakışma yok" görüp
--         kaydedilebilirdi.)
-- Not   : fn_rezervasyon_cakisma_kontrol bir trigger FONKSİYONUDUR (RETURNS trigger).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE FUNCTION fn_rezervasyon_cakisma_kontrol()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    cakisan RECORD;
BEGIN
    -- İptal edilen rezervasyon odayı bloke etmez; kontrole gerek yok
    IF NEW.durum = 'iptal' THEN
        RETURN NEW;
    END IF;

    -- Geçersiz aralık (çıkış <= giriş): BEFORE trigger CHECK'ten önce çalışır;
    -- değerlendirmeyi anlamlı hata veren chk_rezervasyon_tarih kısıtına bırak.
    IF NEW.cikis_tarihi <= NEW.giris_tarihi THEN
        RETURN NEW;
    END IF;

    -- Aynı odaya yapılan eşzamanlı rezervasyonları sıraya sok
    PERFORM 1 FROM Oda WHERE id = NEW.oda_id FOR UPDATE;

    SELECT r.id, r.giris_tarihi, r.cikis_tarihi INTO cakisan
    FROM Rezervasyon r
    WHERE r.oda_id = NEW.oda_id
      AND r.id <> NEW.id                         -- güncellemede kaydın kendisi hariç
      AND r.durum <> 'iptal'
      AND daterange(r.giris_tarihi, r.cikis_tarihi, '[)')
       && daterange(NEW.giris_tarihi, NEW.cikis_tarihi, '[)')
    LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION 'Rezervasyon çakışması: oda % için % - % tarihleri, #% numaralı rezervasyonla (% - %) çakışıyor',
            NEW.oda_id, NEW.giris_tarihi, NEW.cikis_tarihi,
            cakisan.id, cakisan.giris_tarihi, cakisan.cikis_tarihi
            USING ERRCODE = 'exclusion_violation';   -- SQLSTATE 23P01 (API: 409 Conflict)
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_rezervasyon_cakisma ON Rezervasyon;
CREATE TRIGGER trg_rezervasyon_cakisma
    BEFORE INSERT OR UPDATE OF oda_id, giris_tarihi, cikis_tarihi, durum
    ON Rezervasyon
    FOR EACH ROW
    EXECUTE FUNCTION fn_rezervasyon_cakisma_kontrol();

COMMIT;

-- =============================================================================
-- MIGRATION 006: Kişi sayısı oda tipinin kapasitesini aşamaz (TRIGGER)
--
-- Neden : Rezervasyon.kisi_sayisi ile OdaTipi.kapasite farklı tablolarda.
--         CHECK kısıtı başka tabloya bakamaz; bu yüzden kural trigger ile uygulanır.
-- Kural : kisi_sayisi <= (Oda -> OdaTipi).kapasite
-- Ne zaman: INSERT'te ve oda_id / kisi_sayisi değiştiren UPDATE'te.
-- Not   : fn_rezervasyon_kapasite_kontrol bir trigger FONKSİYONUDUR (RETURNS trigger).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE FUNCTION fn_rezervasyon_kapasite_kontrol()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    oda_kapasitesi INT;
BEGIN
    SELECT ot.kapasite INTO oda_kapasitesi
    FROM Oda o
    JOIN OdaTipi ot ON ot.id = o.oda_tipi_id
    WHERE o.id = NEW.oda_id;

    -- Oda yoksa kontrolü FOREIGN KEY'e bırak (anlamlı FK hatası versin)
    IF oda_kapasitesi IS NOT NULL AND NEW.kisi_sayisi > oda_kapasitesi THEN
        RAISE EXCEPTION 'Kapasite aşımı: oda % en fazla % kişiliktir, % kişi istendi',
            NEW.oda_id, oda_kapasitesi, NEW.kisi_sayisi
            USING ERRCODE = 'check_violation';   -- SQLSTATE 23514
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_rezervasyon_kapasite ON Rezervasyon;
CREATE TRIGGER trg_rezervasyon_kapasite
    BEFORE INSERT OR UPDATE OF oda_id, kisi_sayisi
    ON Rezervasyon
    FOR EACH ROW
    EXECUTE FUNCTION fn_rezervasyon_kapasite_kontrol();

COMMIT;

-- =============================================================================
-- MIGRATION 007: Check-in / check-out ile oda durumunu güncelleyen TRIGGER
-- (Şartname: Zorunlu Trigger 2)
--
-- Kural : Check-in  = Konaklama kaydı eklenir           -> Oda.durum = 'dolu'
--         Check-out = gercek_cikis_zamani doldurulur    -> Oda.durum = 'temizlikte'
-- Neden AFTER: Konaklama satırı başarıyla yazıldıktan sonra oda güncellenir.
--         İşlem herhangi bir nedenle geri alınırsa (ROLLBACK) oda güncellemesi de
--         aynı transaction'da olduğu için birlikte geri alınır.
-- Not   : Oda, Konaklama -> Rezervasyon -> Oda yolu ile bulunur (Konaklama'da
--         oda_id tutulmaz; 3NF gereği oda bilgisi yalnızca Rezervasyon'dadır).
--         fn_oda_durumu_guncelle bir trigger FONKSİYONUDUR (RETURNS trigger).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE FUNCTION fn_oda_durumu_guncelle()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    v_oda_id INT;
BEGIN
    SELECT r.oda_id INTO v_oda_id
    FROM Rezervasyon r
    WHERE r.id = NEW.rezervasyon_id;

    IF TG_OP = 'INSERT' THEN
        -- Check-in
        UPDATE Oda SET durum = 'dolu' WHERE id = v_oda_id;

    ELSIF TG_OP = 'UPDATE'
          AND OLD.gercek_cikis_zamani IS NULL
          AND NEW.gercek_cikis_zamani IS NOT NULL THEN
        -- Check-out (çıkış zamanı ilk kez dolduruldu)
        UPDATE Oda SET durum = 'temizlikte' WHERE id = v_oda_id;
    END IF;

    RETURN NULL;   -- AFTER trigger: dönüş değeri kullanılmaz
END;
$$;

DROP TRIGGER IF EXISTS trg_konaklama_oda_durumu ON Konaklama;
CREATE TRIGGER trg_konaklama_oda_durumu
    AFTER INSERT OR UPDATE OF gercek_cikis_zamani
    ON Konaklama
    FOR EACH ROW
    EXECUTE FUNCTION fn_oda_durumu_guncelle();

COMMIT;

-- =============================================================================
-- MIGRATION 008: Temizlik kaydı ile oda durumunu güncelleyen TRIGGER
--
-- Neden : Trigger 2 (007) check-out'ta odayı 'temizlikte' yapar; odayı yeniden
--         'bos' yapan bir mekanizma olmazsa oda bir daha kiralanamaz.
--         Oda yaşam döngüsü: bos -> dolu -> temizlikte -> bos
-- Kural : TemizlikKaydi eklendiğinde:
--   'temizlendi'       ve oda 'temizlikte' veya 'bakimda' -> oda 'bos'
--   'bakimda'          ve oda 'dolu' değil               -> oda 'bakimda'
--   'kontrol_bekliyor'                                    -> değişiklik yok
--   Misafir içerideyken (oda 'dolu') yapılan günlük temizlik odayı boşaltmaz.
-- Not   : fn_temizlik_oda_durumu bir trigger FONKSİYONUDUR (RETURNS trigger).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE FUNCTION fn_temizlik_oda_durumu()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.durum = 'temizlendi' THEN
        UPDATE Oda SET durum = 'bos'
        WHERE id = NEW.oda_id AND durum IN ('temizlikte', 'bakimda');

    ELSIF NEW.durum = 'bakimda' THEN
        UPDATE Oda SET durum = 'bakimda'
        WHERE id = NEW.oda_id AND durum <> 'dolu';
    END IF;

    RETURN NULL;   -- AFTER trigger
END;
$$;

DROP TRIGGER IF EXISTS trg_temizlik_oda_durumu ON TemizlikKaydi;
CREATE TRIGGER trg_temizlik_oda_durumu
    AFTER INSERT
    ON TemizlikKaydi
    FOR EACH ROW
    EXECUTE FUNCTION fn_temizlik_oda_durumu();

COMMIT;

-- =============================================================================
-- MIGRATION 009: Rezervasyon ve ödeme değişikliklerini IslemLog'a yazan TRIGGER
-- (Şartname: Zorunlu Trigger 3)
--
-- Kayıt : Hangi tablo, hangi işlem (INSERT/UPDATE/DELETE), hangi kayıt, ne zaman,
--         eski ve yeni satırın tamamı (JSONB).
-- Kullanıcı: Backend işlem başında  SET LOCAL app.kullanici_id = '<id>'  çalıştırırsa
--         işlemi yapan kullanıcı 'aciklama' sütununa yazılır; ayar yoksa 'sistem'.
-- Not   : Hiçbir değeri değiştirmeyen UPDATE kaydedilmez (gereksiz log oluşmaz).
--         AFTER trigger olduğu için yalnızca başarılı değişiklikler loglanır; işlem
--         ROLLBACK olursa log satırı da geri alınır (veri ile log her zaman tutarlı).
--         Tek fonksiyon iki tabloda kullanılır: tablo adı TG_TABLE_NAME'den gelir.
--         fn_islem_log bir trigger FONKSİYONUDUR (RETURNS trigger).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE FUNCTION fn_islem_log()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    v_kullanici TEXT := NULLIF(current_setting('app.kullanici_id', true), '');
BEGIN
    IF TG_OP = 'UPDATE' AND OLD IS NOT DISTINCT FROM NEW THEN
        RETURN NULL;   -- değişiklik yok, loglama
    END IF;

    INSERT INTO IslemLog (tablo_adi, islem_turu, kayit_id, eski_veri, yeni_veri, aciklama)
    VALUES (
        TG_TABLE_NAME,
        TG_OP,
        CASE WHEN TG_OP = 'DELETE' THEN OLD.id ELSE NEW.id END,
        CASE WHEN TG_OP = 'INSERT' THEN NULL ELSE to_jsonb(OLD) END,
        CASE WHEN TG_OP = 'DELETE' THEN NULL ELSE to_jsonb(NEW) END,
        'Kullanıcı: ' || COALESCE(v_kullanici, 'sistem')
    );

    RETURN NULL;   -- AFTER trigger
END;
$$;

DROP TRIGGER IF EXISTS trg_rezervasyon_log ON Rezervasyon;
CREATE TRIGGER trg_rezervasyon_log
    AFTER INSERT OR UPDATE OR DELETE
    ON Rezervasyon
    FOR EACH ROW
    EXECUTE FUNCTION fn_islem_log();

DROP TRIGGER IF EXISTS trg_odeme_log ON Odeme;
CREATE TRIGGER trg_odeme_log
    AFTER INSERT OR UPDATE OR DELETE
    ON Odeme
    FOR EACH ROW
    EXECUTE FUNCTION fn_islem_log();

COMMIT;

-- =============================================================================
-- MIGRATION 017: UNIQUE kısıtlarıyla aynı sütundaki kopya indeksleri kaldırma
--
-- Sorun : PostgreSQL her UNIQUE kısıtı için otomatik olarak bir B-tree indeks
--         oluşturur. Baseline şemada aynı sütunlara ikinci kez indeks tanımlanmıştı:
--           idx_oda_no          = oda_oda_no_key               (Oda.oda_no)
--           idx_misafir_eposta  = misafir_eposta_key           (Misafir.eposta)
--           idx_misafir_tc      = misafir_tc_pasaport_no_key   (Misafir.tc_pasaport_no)
--         İkinci indeks okumayı hızlandırmaz; her INSERT/UPDATE'te iki indeksin
--         güncellenmesine ve fazladan disk kullanımına yol açar.
-- Sonuç : Oda numarası ve e-posta sorguları UNIQUE kısıtının indeksini kullanmaya
--         devam eder (şartnamedeki indeks gereksinimi bu indekslerle karşılanır;
--         bkz. database/performance/indeks_karsilastirma.sql).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

DROP INDEX IF EXISTS idx_oda_no;
DROP INDEX IF EXISTS idx_misafir_eposta;
DROP INDEX IF EXISTS idx_misafir_tc;

COMMIT;

-- =============================================================================
-- MIGRATION 018: TC kimlik / pasaport numarası geçerlilik kontrolü
--
-- Sorun : Misafir.tc_pasaport_no 30 karaktere kadar HER metni kabul ediyordu;
--         uydurma veya hatalı TC numarası kaydedilebiliyordu.
-- Kural : Değer ya TC kimlik numarası ya da pasaport numarasıdır.
--   TC (yalnızca rakam): 11 hane, ilk hane 0 olamaz ve
--       10. hane = ((1+3+5+7+9. haneler) x 7 - (2+4+6+8. haneler)) mod 10
--       11. hane = (ilk 10 hanenin toplamı) mod 10
--   Pasaport: 6-20 karakter, yalnızca büyük harf ve rakam, en az bir harf
--       (tamamı rakam olan değer TC kuralına tabidir).
-- Uygulama: fn_kimlik_no_gecerli (IMMUTABLE FUNCTION) + CHECK kısıtı.
--
-- NOT VALID: Kısıt yeni eklenen ve değiştirilen kayıtlar için hemen geçerlidir;
--   tabloda zaten bulunan kayıtlar taranmaz. Eski örnek verideki uydurma numaralar
--   böylece silinmeden kalır. Veri düzeltildikten / yenilendikten sonra
--     ALTER TABLE Misafir VALIDATE CONSTRAINT chk_misafir_kimlik_no;
--   ile bütün tablo doğrulanır.
-- Not   : fn_kimlik_no_gecerli bir FUNCTION'dır (stored procedure sayılmaz).
-- Tekrar çalıştırılabilir ve tek transaction içindedir.
-- =============================================================================

BEGIN;

CREATE OR REPLACE FUNCTION fn_kimlik_no_gecerli(p_no TEXT)
RETURNS BOOLEAN
LANGUAGE plpgsql
IMMUTABLE
AS $$
DECLARE
    h    INT[];
    tek  INT;
    cift INT;
BEGIN
    IF p_no IS NULL THEN
        RETURN false;
    END IF;

    IF p_no ~ '^[0-9]+$' THEN                       -- yalnızca rakam: TC kimlik no
        IF p_no !~ '^[1-9][0-9]{10}$' THEN
            RETURN false;
        END IF;
        h    := ARRAY(SELECT substr(p_no, i, 1)::int FROM generate_series(1, 11) AS i);
        tek  := h[1] + h[3] + h[5] + h[7] + h[9];
        cift := h[2] + h[4] + h[6] + h[8];
        -- ((x % 10) + 10) % 10: PostgreSQL'de negatif sayının modu negatif çıkar
        RETURN (((tek * 7 - cift) % 10) + 10) % 10 = h[10]
           AND (tek + cift + h[10]) % 10 = h[11];
    END IF;

    RETURN p_no ~ '^[A-Z0-9]{6,20}$';                -- pasaport
END;
$$;

COMMENT ON FUNCTION fn_kimlik_no_gecerli(TEXT) IS
    'TC kimlik numarası (algoritma) veya pasaport numarası (6-20 büyük harf/rakam) geçerli mi?';

ALTER TABLE Misafir DROP CONSTRAINT IF EXISTS chk_misafir_kimlik_no;
ALTER TABLE Misafir ADD CONSTRAINT chk_misafir_kimlik_no
    CHECK (fn_kimlik_no_gecerli(tc_pasaport_no)) NOT VALID;

COMMIT;
