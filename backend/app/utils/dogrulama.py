"""
İstek verisi doğrulama yardımcıları.

Controller katmanı, istemciden gelen JSON'u bu fonksiyonlarla okur ve
türlerine çevirir. Hatalı girdi ApiHatasi (400) olarak döner; veritabanına
hiç gitmeden anlaşılır bir mesaj verilir. Veritabanındaki CHECK/UNIQUE
kısıtları yine son savunma hattı olarak çalışmaya devam eder.
"""
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import request

from app.errors import ApiHatasi

EPOSTA_DESENI = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
KULLANICI_ADI_DESENI = re.compile(r"^[A-Za-z0-9_.]{3,50}$")


def _hata(mesaj, kod="gecersiz_alan"):
    return ApiHatasi(mesaj, durum=400, kod=kod)


def json_govdesi():
    """İstek gövdesini JSON nesnesi (dict) olarak döndürür."""
    veri = request.get_json(silent=True)
    if not isinstance(veri, dict):
        raise _hata("İstek gövdesi bir JSON nesnesi olmalı", "gecersiz_istek")
    return veri


def zorunlu_alanlar(veri, alanlar):
    """Eksik veya boş zorunlu alanları tek mesajda bildirir."""
    eksik = [a for a in alanlar if veri.get(a) is None or str(veri.get(a)).strip() == ""]
    if eksik:
        raise _hata("Eksik alanlar: " + ", ".join(eksik), "eksik_alan")


def metin(veri, alan, en_fazla, en_az=1):
    deger = veri.get(alan)
    if not isinstance(deger, str):
        raise _hata(f"'{alan}' metin olmalı")
    deger = deger.strip()
    if not en_az <= len(deger) <= en_fazla:
        raise _hata(f"'{alan}' {en_az}-{en_fazla} karakter olmalı")
    return deger


def eposta(veri, alan="eposta"):
    deger = metin(veri, alan, 100).lower()
    if not EPOSTA_DESENI.match(deger):
        raise _hata(f"'{alan}' geçerli bir e-posta adresi olmalı")
    return deger


def kullanici_adi(veri, alan="kullanici_adi"):
    deger = metin(veri, alan, 50)
    if not KULLANICI_ADI_DESENI.match(deger):
        raise _hata(f"'{alan}' 3-50 karakter olmalı; yalnızca harf, rakam, '_' ve '.' içerebilir")
    return deger


def sifre(veri, alan="sifre"):
    deger = veri.get(alan)
    if not isinstance(deger, str) or not 8 <= len(deger) <= 128:
        raise _hata(f"'{alan}' en az 8, en fazla 128 karakter olmalı")
    return deger


def tarih(veri, alan, gelecek_olabilir=True):
    deger = veri.get(alan)
    try:
        sonuc = date.fromisoformat(str(deger))
    except ValueError:
        raise _hata(f"'{alan}' YYYY-AA-GG biçiminde bir tarih olmalı") from None
    if not gelecek_olabilir and sonuc > date.today():
        raise _hata(f"'{alan}' gelecekte olamaz")
    return sonuc


def ondalik(veri, alan, en_az=None, en_fazla=None):
    """Para gibi ondalık değerler: Decimal döndürür (float yuvarlama hatası olmasın), 2 basamak."""
    deger = veri.get(alan)
    if isinstance(deger, bool) or not isinstance(deger, (int, float, str)):
        raise _hata(f"'{alan}' sayı olmalı")
    try:
        sonuc = Decimal(str(deger)).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise _hata(f"'{alan}' sayı olmalı") from None
    if not sonuc.is_finite():
        raise _hata(f"'{alan}' sayı olmalı")
    if (en_az is not None and sonuc < en_az) or (en_fazla is not None and sonuc > en_fazla):
        raise _hata(f"'{alan}' {en_az if en_az is not None else '-∞'} ile {en_fazla if en_fazla is not None else '∞'} arasında olmalı")
    return sonuc


def mantiksal(veri, alan):
    deger = veri.get(alan)
    if not isinstance(deger, bool):
        raise _hata(f"'{alan}' true veya false olmalı")
    return deger


def secenek(veri, alan, gecerli):
    deger = veri.get(alan)
    if deger not in gecerli:
        raise _hata(f"'{alan}' şunlardan biri olmalı: {', '.join(gecerli)}")
    return deger


def istege_bagli_metin(veri, alan, en_fazla):
    """Boş bırakılabilen metin: yoksa / boşsa None."""
    deger = veri.get(alan)
    if deger is None or (isinstance(deger, str) and deger.strip() == ""):
        return None
    return metin(veri, alan, en_fazla)


def tamsayi(veri, alan, en_az=None, en_fazla=None, zorunlu=True):
    deger = veri.get(alan)
    if deger is None and not zorunlu:
        return None
    if isinstance(deger, bool) or not isinstance(deger, (int, str)):
        raise _hata(f"'{alan}' tam sayı olmalı")
    try:
        sonuc = int(deger)
    except ValueError:
        raise _hata(f"'{alan}' tam sayı olmalı") from None
    if (en_az is not None and sonuc < en_az) or (en_fazla is not None and sonuc > en_fazla):
        raise _hata(f"'{alan}' {en_az if en_az is not None else '-∞'} ile {en_fazla if en_fazla is not None else '∞'} arasında olmalı")
    return sonuc
