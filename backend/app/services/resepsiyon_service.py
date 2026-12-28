"""
Resepsiyon iş akışları: günlük liste, onay, check-in, ek hizmet, check-out, temizlik kaydı.

Bu işlemleri resepsiyon ve yönetici rolleri yapabilir. Kalıcı değişiklikler
işlemi yapan kullanıcının kimliğiyle IslemLog'a düşer (transaction(kullanici_id)).
"""
from datetime import date

from app.errors import ApiHatasi
from app.repositories import ek_hizmet_repository, konaklama_repository, oda_repository
from app.repositories import rezervasyon_repository, temizlik_repository
from app.utils import eposta
from app.utils.db import transaction

TEMIZLIK_DURUMLARI = ("temizlendi", "kontrol_bekliyor", "bakimda")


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


def kat_gorevlileri():
    with transaction() as cur:
        return temizlik_repository.kat_gorevlileri(cur)


# --------------------------------------------------------------------- işlemler

def onayla(kullanici, rezervasyon_id):
    """Rezervasyonu onaylar; COMMIT'ten sonra misafire e-posta bildirimi gönderir."""
    with transaction(kullanici_id=kullanici["id"]) as cur:
        rezervasyon = rezervasyon_repository.kilitle(cur, rezervasyon_id)
        if rezervasyon is None:
            raise _rezervasyon_yok()
        if rezervasyon.durum != "beklemede":
            raise _durum_hatasi(f"Yalnızca 'beklemede' durumundaki rezervasyon onaylanabilir (şu an: '{rezervasyon.durum}')")
        rezervasyon = rezervasyon_repository.durum_guncelle(cur, rezervasyon_id, "onayli")
        bilgi = rezervasyon_repository.bildirim_bilgisi(cur, rezervasyon_id)
    return rezervasyon, eposta.rezervasyon_onaylandi(bilgi)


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
        bilgi = rezervasyon_repository.bildirim_bilgisi(cur, rezervasyon_id)
    return konaklama, eposta.check_in_yapildi(bilgi)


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
        rezervasyon_id = konaklama_repository.ozet(cur, konaklama_id)["rezervasyon_id"]
        bilgi = rezervasyon_repository.bildirim_bilgisi(cur, rezervasyon_id)
    bildirim = eposta.check_out_yapildi(bilgi, tutar, alinan, odeme_turu)
    return {"konaklama_id": konaklama_id, "alinan_odeme": alinan, "tutar": tutar, "eposta_bildirimi": bildirim}


def temizlik_kaydet(kullanici, oda_id, personel_id, durum):
    """
    Kat görevlisinin temizlik / kontrol sonucunu kaydeder (TemizlikKaydi).

    Oda durumunu Python değil, AFTER INSERT tetikleyicisi trg_temizlik_oda_durumu
    değiştirir: check-out sonrası 'temizlikte' kalan oda 'temizlendi' kaydıyla yeniden
    'bos' olur ve tekrar kiralanabilir. Oda FOR UPDATE ile kilitlenir; aynı anda
    yapılan bir check-in bu işlemin bitmesini bekler.
    """
    with transaction(kullanici_id=kullanici["id"]) as cur:
        oda = oda_repository.kilitle(cur, oda_id)
        if oda is None:
            raise ApiHatasi("Oda bulunamadı", durum=404, kod="bulunamadi")
        if durum == "bakimda" and oda["durum"] == "dolu":
            raise _durum_hatasi(f"Oda {oda['oda_no']} şu anda dolu; misafir çıkmadan bakıma alınamaz")
        if not temizlik_repository.kat_gorevlisi_mi(cur, personel_id):
            raise ApiHatasi("Temizlik kaydı için aktif bir kat görevlisi seçin", durum=400, kod="gecersiz_alan")
        kayit = temizlik_repository.ekle(cur, oda_id, personel_id, durum)
        guncel = temizlik_repository.oda_durumu(cur, oda_id)
    return {"temizlik": kayit, "onceki_durum": oda["durum"], "oda": guncel}
