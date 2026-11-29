"""
Yönetici iş akışları: tanım tablolarının CRUD işlemleri ve raporlar.

Her kaynak için tablo, sütunlar ve doğrulama fonksiyonu KAYNAKLAR sözlüğünde
tanımlıdır. Benzersizlik, CHECK, yabancı anahtar ve sezon çakışması kuralları
veritabanındadır (errors.py bunları 400/409'a çevirir); burada yalnızca girdi
biçimi ve veritabanının bilemeyeceği kurallar denetlenir.
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import Callable

from app.errors import ApiHatasi
from app.repositories import crud_repository as crud
from app.repositories import rapor_repository
from app.utils import dogrulama as d
from app.utils.db import transaction

GOREVLER = ("resepsiyon", "kat_gorevlisi", "yonetici")
YONETICI_ODA_DURUMLARI = ("bos", "bakimda")   # 'dolu' ve 'temizlikte'yi trigger'lar yönetir


# --------------------------------------------------------------------- doğrulayıcılar
# Her biri istek gövdesinden temizlenmiş {sütun: değer} sözlüğü döndürür.

def _oda_tipi(v):
    d.zorunlu_alanlar(v, ["tip_adi", "kapasite", "temel_fiyat"])
    return {"tip_adi": d.metin(v, "tip_adi", 50), "kapasite": d.tamsayi(v, "kapasite", 1, 20),
            "temel_fiyat": d.ondalik(v, "temel_fiyat", en_az=Decimal(0)),
            "aciklama": d.istege_bagli_metin(v, "aciklama", 500)}


def _oda(v):
    d.zorunlu_alanlar(v, ["oda_no", "kat", "oda_tipi_id"])
    sonuc = {"oda_no": d.metin(v, "oda_no", 10), "kat": d.tamsayi(v, "kat", -5, 200),
             "oda_tipi_id": d.tamsayi(v, "oda_tipi_id", en_az=1)}
    if v.get("durum") is not None:
        sonuc["durum"] = d.secenek(v, "durum", YONETICI_ODA_DURUMLARI)
    return sonuc


def _sezon_fiyati(v):
    d.zorunlu_alanlar(v, ["oda_tipi_id", "baslangic_tarihi", "bitis_tarihi", "gecelik_fiyat"])
    return {"oda_tipi_id": d.tamsayi(v, "oda_tipi_id", en_az=1),
            "baslangic_tarihi": d.tarih(v, "baslangic_tarihi"), "bitis_tarihi": d.tarih(v, "bitis_tarihi"),
            "gecelik_fiyat": d.ondalik(v, "gecelik_fiyat", en_az=Decimal(0))}


def _ek_hizmet(v):
    d.zorunlu_alanlar(v, ["hizmet_adi", "birim_fiyat"])
    return {"hizmet_adi": d.metin(v, "hizmet_adi", 100),
            "birim_fiyat": d.ondalik(v, "birim_fiyat", en_az=Decimal(0))}


def _personel(v):
    d.zorunlu_alanlar(v, ["ad", "soyad", "gorev"])
    sonuc = {"ad": d.metin(v, "ad", 50), "soyad": d.metin(v, "soyad", 50),
             "gorev": d.secenek(v, "gorev", GOREVLER)}
    if v.get("ise_giris_tarihi") is not None:
        sonuc["ise_giris_tarihi"] = d.tarih(v, "ise_giris_tarihi", gelecek_olabilir=False)
    if v.get("aktif") is not None:
        sonuc["aktif"] = d.mantiksal(v, "aktif")
    return sonuc


@dataclass(frozen=True)
class Kaynak:
    ad: str                      # mesajlarda kullanılan Türkçe ad
    tablo: str
    sutunlar: tuple              # id dışında döndürülen sütunlar
    sirala: tuple
    dogrula: Callable


KAYNAKLAR = {
    "oda-tipleri": Kaynak("Oda tipi", "odatipi", ("tip_adi", "kapasite", "temel_fiyat", "aciklama"),
                          ("temel_fiyat",), _oda_tipi),
    "odalar": Kaynak("Oda", "oda", ("oda_no", "kat", "oda_tipi_id", "durum"), ("oda_no",), _oda),
    "sezon-fiyatlari": Kaynak("Sezon fiyatı", "sezonfiyati",
                              ("oda_tipi_id", "baslangic_tarihi", "bitis_tarihi", "gecelik_fiyat"),
                              ("oda_tipi_id", "baslangic_tarihi"), _sezon_fiyati),
    "ek-hizmetler": Kaynak("Ek hizmet", "ekhizmet", ("hizmet_adi", "birim_fiyat"), ("hizmet_adi",), _ek_hizmet),
    "personel": Kaynak("Personel", "personel", ("ad", "soyad", "gorev", "ise_giris_tarihi", "aktif"),
                       ("soyad", "ad"), _personel),
}


def _kaynak(ad):
    return KAYNAKLAR[ad]   # adlar controller'da sabit; bilinmeyen ad programlama hatasıdır


def _bulunamadi(kaynak):
    return ApiHatasi(f"{kaynak.ad} bulunamadı", durum=404, kod="bulunamadi")


# --------------------------------------------------------------------- CRUD

def listele(kaynak_adi):
    k = _kaynak(kaynak_adi)
    with transaction() as cur:
        return crud.listele(cur, k.tablo, k.sutunlar, k.sirala)


def getir(kaynak_adi, kayit_id):
    k = _kaynak(kaynak_adi)
    with transaction() as cur:
        kayit = crud.getir(cur, k.tablo, k.sutunlar, kayit_id)
    if kayit is None:
        raise _bulunamadi(k)
    return kayit


def ekle(kullanici, kaynak_adi, veri):
    k = _kaynak(kaynak_adi)
    temiz = k.dogrula(veri)
    with transaction(kullanici_id=kullanici["id"]) as cur:
        return crud.ekle(cur, k.tablo, k.sutunlar, temiz)


def guncelle(kullanici, kaynak_adi, kayit_id, veri):
    """PUT: kaydın tamamı gönderilir (POST ile aynı doğrulama)."""
    k = _kaynak(kaynak_adi)
    temiz = k.dogrula(veri)
    with transaction(kullanici_id=kullanici["id"]) as cur:
        mevcut = crud.getir(cur, k.tablo, k.sutunlar, kayit_id, kilitle=True)
        if mevcut is None:
            raise _bulunamadi(k)
        if kaynak_adi == "odalar" and "durum" in temiz and temiz["durum"] != mevcut["durum"] \
                and mevcut["durum"] in ("dolu", "temizlikte"):
            raise ApiHatasi(f"Oda şu anda '{mevcut['durum']}'; bu durumu check-out ve temizlik işlemleri değiştirir",
                            durum=409, kod="gecersiz_durum")
        return crud.guncelle(cur, k.tablo, k.sutunlar, kayit_id, temiz)


def sil(kullanici, kaynak_adi, kayit_id):
    k = _kaynak(kaynak_adi)
    with transaction(kullanici_id=kullanici["id"]) as cur:
        if not crud.sil(cur, k.tablo, kayit_id):
            raise _bulunamadi(k)


# --------------------------------------------------------------------- raporlar

def aylik_rapor(yil, ay):
    with transaction() as cur:
        return rapor_repository.aylik(cur, yil, ay)


def yillik_rapor(yil):
    """12 ayın raporu (her ay için sp_aylik_rapor); grafik için seri."""
    with transaction() as cur:
        return [rapor_repository.aylik(cur, yil, ay) for ay in range(1, 13)]
