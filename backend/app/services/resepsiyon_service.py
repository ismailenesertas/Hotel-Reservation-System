"""
Resepsiyon iş akışları: günlük liste, onay, check-in, ek hizmet, check-out.

Bu işlemleri resepsiyon ve yönetici rolleri yapabilir. Kalıcı değişiklikler
işlemi yapan kullanıcının kimliğiyle IslemLog'a düşer (transaction(kullanici_id)).
"""
from datetime import date

from app.errors import ApiHatasi
from app.repositories import ek_hizmet_repository, konaklama_repository, oda_repository
from app.repositories import rezervasyon_repository
from app.utils.db import transaction


def _rezervasyon_yok():
    return ApiHatasi("Rezervasyon bulunamadı", durum=404, kod="bulunamadi")


def _konaklama_yok():
    return ApiHatasi("Konaklama bulunamadı", durum=404, kod="bulunamadi")


def _durum_hatasi(mesaj):
    return ApiHatasi(mesaj, durum=409, kod="gecersiz_durum")


# --------------------------------------------------------------------- listeler

def bugunun_hareketleri(hareket=None):
    with transaction() as cur:
        return rezervasyon_repository.bugunun_hareketleri(cur, hareket)


def oda_durumlari():
    with transaction() as cur:
        return oda_repository.oda_durumlari(cur)


def yaklasan_rezervasyonlar(durum=None):
    with transaction() as cur:
        return rezervasyon_repository.yaklasan_rezervasyonlar(cur, durum)


def ek_hizmetler():
    with transaction() as cur:
        return ek_hizmet_repository.tumu(cur)


def acik_konaklamalar():
    with transaction() as cur:
        return konaklama_repository.acik_konaklamalar(cur)


# --------------------------------------------------------------------- işlemler

def onayla(kullanici, rezervasyon_id):
    with transaction(kullanici_id=kullanici["id"]) as cur:
        rezervasyon = rezervasyon_repository.kilitle(cur, rezervasyon_id)
        if rezervasyon is None:
            raise _rezervasyon_yok()
        if rezervasyon.durum != "beklemede":
            raise _durum_hatasi(f"Yalnızca 'beklemede' durumundaki rezervasyon onaylanabilir (şu an: '{rezervasyon.durum}')")
        return rezervasyon_repository.durum_guncelle(cur, rezervasyon_id, "onayli")


def check_in(kullanici, rezervasyon_id):
    """
    Konaklama kaydı açar; oda durumunu trigger 007 'dolu' yapar.
    Rezervasyon ve oda FOR UPDATE ile kilitlenir: aynı odaya eşzamanlı iki
    check-in veya aynı anda yapılan iptal birbirini bekler.
    """
    personel_id = kullanici.get("personel_id")
    if personel_id is None:
        raise ApiHatasi("Check-in için personele bağlı bir hesap gerekir", durum=403, kod="yetkisiz")

    bugun = date.today()
    with transaction(kullanici_id=kullanici["id"]) as cur:
        rezervasyon = rezervasyon_repository.kilitle(cur, rezervasyon_id)
        if rezervasyon is None:
            raise _rezervasyon_yok()
        if rezervasyon.durum not in ("beklemede", "onayli"):
            raise _durum_hatasi(f"'{rezervasyon.durum}' durumundaki rezervasyon için check-in yapılamaz")
        if bugun < rezervasyon.giris_tarihi:
            raise _durum_hatasi(f"Giriş tarihi henüz gelmedi ({rezervasyon.giris_tarihi})")
        if bugun >= rezervasyon.cikis_tarihi:
            raise _durum_hatasi("Rezervasyonun çıkış tarihi geçmiş")

        oda = oda_repository.kilitle(cur, rezervasyon.oda_id)
        if oda["durum"] in ("dolu", "bakimda"):
            raise _durum_hatasi(f"Oda {oda['oda_no']} şu anda '{oda['durum']}' durumunda; önce odanın boşalması gerekir")

        if rezervasyon.durum == "beklemede":
            rezervasyon_repository.durum_guncelle(cur, rezervasyon_id, "onayli")
        konaklama = konaklama_repository.ekle(cur, rezervasyon_id, personel_id)
    return konaklama


def hizmet_ekle(kullanici, konaklama_id, hizmet_id, adet):
    with transaction(kullanici_id=kullanici["id"]) as cur:
        konaklama = konaklama_repository.kilitle(cur, konaklama_id)
        if konaklama is None:
            raise _konaklama_yok()
        if not konaklama.acik_mi:
            raise _durum_hatasi("Check-out yapılmış konaklamaya hizmet eklenemez")
        return konaklama_repository.hizmet_ekle(cur, konaklama_id, hizmet_id, adet)


def hesap_dokumu(konaklama_id):
    """
    Konaklama özeti + sp_konaklama_tutari (konaklama yoksa prosedürün P0002 hatası -> 404)
    + hizmet kalemleri.
    """
    with transaction() as cur:
        tutar = konaklama_repository.tutar(cur, konaklama_id)
        hizmetler = konaklama_repository.hizmetler(cur, konaklama_id)
        ozet = konaklama_repository.ozet(cur, konaklama_id)
    return {"konaklama_id": konaklama_id, "konaklama": ozet, "tutar": tutar, "hizmetler": hizmetler}


def check_out(kullanici, konaklama_id, odeme_turu):
    """
    Check-out tamamen sp_checkout içinde ve TEK transaction'da yapılır.
    Prosedür ya da sonrasındaki okuma hata verirse transaction() ROLLBACK yapar:
    konaklama açık, oda 'dolu', ödeme kaydedilmemiş olarak kalır.
    Ödeme türü burada bilerek denetlenmez; kuralı veritabanındaki CHECK kısıtı uygular.
    """
    with transaction(kullanici_id=kullanici["id"]) as cur:
        alinan = konaklama_repository.check_out(cur, konaklama_id, odeme_turu)
        tutar = konaklama_repository.tutar(cur, konaklama_id)
    return {"konaklama_id": konaklama_id, "alinan_odeme": alinan, "tutar": tutar}
