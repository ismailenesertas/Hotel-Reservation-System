"""
Misafirin rezervasyon iş akışları.

Çakışma ve kapasite kuralları veritabanındadır (trigger 005, 006); burada tekrar
yazılmaz. Servis yalnızca veritabanının bilemeyeceği kuralları uygular:
rezervasyonun kime ait olduğu ve tarihin geçmişte olmaması.
"""
from datetime import date

from app.errors import ApiHatasi
from app.repositories import rezervasyon_repository as repo
from app.utils import eposta
from app.utils.db import transaction

IPTAL_EDILEBILIR = ("beklemede", "onayli")


def _bulunamadi():
    # Başkasına ait rezervasyon için de 404: rezervasyonun var olduğu bile ele verilmez
    return ApiHatasi("Rezervasyon bulunamadı", durum=404, kod="bulunamadi")


def olustur(kullanici, oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi):
    if giris_tarihi < date.today():
        raise ApiHatasi("Geçmiş bir tarih için rezervasyon yapılamaz", durum=400, kod="gecersiz_tarih")
    with transaction(kullanici_id=kullanici["id"]) as cur:
        rezervasyon = repo.ekle(cur, kullanici["misafir_id"], oda_id, giris_tarihi, cikis_tarihi, kisi_sayisi)
        tutar = repo.tahmini_tutar(cur, rezervasyon.id)
        bilgi = repo.bildirim_bilgisi(cur, rezervasyon.id)
    return rezervasyon, tutar, eposta.rezervasyon_alindi(bilgi)   # COMMIT'ten sonra


def misafirin_rezervasyonlari(misafir_id):
    with transaction() as cur:
        return repo.misafir_rezervasyonlari(cur, misafir_id)


def iptal_et(kullanici, rezervasyon_id):
    with transaction(kullanici_id=kullanici["id"]) as cur:
        # FOR UPDATE: aynı anda yapılan check-in ile iptal birbirini beklesin
        rezervasyon = repo.kilitle(cur, rezervasyon_id)
        if rezervasyon is None or rezervasyon.misafir_id != kullanici["misafir_id"]:
            raise _bulunamadi()
        if rezervasyon.durum not in IPTAL_EDILEBILIR:
            raise ApiHatasi(f"'{rezervasyon.durum}' durumundaki rezervasyon iptal edilemez",
                            durum=409, kod="gecersiz_durum")
        if repo.konaklamasi_var_mi(cur, rezervasyon_id):
            raise ApiHatasi("Check-in yapılmış rezervasyon iptal edilemez", durum=409, kod="gecersiz_durum")
        if rezervasyon.giris_tarihi < date.today():
            raise ApiHatasi("Giriş tarihi geçmiş rezervasyon iptal edilemez", durum=409, kod="gecersiz_durum")
        rezervasyon = repo.durum_guncelle(cur, rezervasyon_id, "iptal")
        bilgi = repo.bildirim_bilgisi(cur, rezervasyon_id)
    return rezervasyon, eposta.rezervasyon_iptal_edildi(bilgi)
