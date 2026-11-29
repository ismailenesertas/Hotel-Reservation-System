"""utils/dogrulama.py: girdi doğrulama yardımcıları (veritabanı gerekmez)."""
from datetime import date, timedelta

import pytest

from app.errors import ApiHatasi
from app.utils import dogrulama as d


def _hata_mesaji(fonk, *args, **kwargs):
    with pytest.raises(ApiHatasi) as e:
        fonk(*args, **kwargs)
    assert e.value.durum == 400
    return e.value.mesaj


def test_zorunlu_alanlar_eksikleri_tek_mesajda_bildirir():
    mesaj = _hata_mesaji(d.zorunlu_alanlar, {"ad": "Ali", "soyad": "  "}, ["ad", "soyad", "eposta"])
    assert mesaj == "Eksik alanlar: soyad, eposta"


def test_metin_bosluklari_kirpar_ve_uzunluk_denetler():
    assert d.metin({"ad": "  Ayşe "}, "ad", 50) == "Ayşe"
    assert "1-3 karakter" in _hata_mesaji(d.metin, {"ad": "Ayşe"}, "ad", 3)
    assert "metin olmalı" in _hata_mesaji(d.metin, {"ad": 5}, "ad", 50)


@pytest.mark.parametrize("deger", ["ali@example.com", "Ali.Veli@Example.COM"])
def test_eposta_gecerli_ve_kucuk_harfe_cevrilir(deger):
    assert d.eposta({"eposta": deger}) == deger.lower()


@pytest.mark.parametrize("deger", ["ali", "ali@", "@example.com", "ali @example.com", "ali@example"])
def test_eposta_gecersiz(deger):
    assert "e-posta" in _hata_mesaji(d.eposta, {"eposta": deger})


def test_kullanici_adi_karakter_kurali():
    assert d.kullanici_adi({"kullanici_adi": "enes.ertas_1"}) == "enes.ertas_1"
    for kotu in ["ab", "boşluk var", "türkçe", "x" * 51]:
        _hata_mesaji(d.kullanici_adi, {"kullanici_adi": kotu})


def test_sifre_uzunlugu():
    assert d.sifre({"sifre": "12345678"}) == "12345678"
    assert "en az 8" in _hata_mesaji(d.sifre, {"sifre": "1234567"})
    _hata_mesaji(d.sifre, {"sifre": 12345678})


def test_tarih():
    assert d.tarih({"t": "2026-12-01"}, "t") == date(2026, 12, 1)
    assert "YYYY-AA-GG" in _hata_mesaji(d.tarih, {"t": "01.12.2026"}, "t")
    yarin = (date.today() + timedelta(days=1)).isoformat()
    assert "gelecekte olamaz" in _hata_mesaji(d.tarih, {"t": yarin}, "t", gelecek_olabilir=False)


def test_tamsayi():
    assert d.tamsayi({"n": "3"}, "n", en_az=1) == 3
    assert d.tamsayi({}, "n", zorunlu=False) is None
    assert "arasında" in _hata_mesaji(d.tamsayi, {"n": 0}, "n", en_az=1)
    assert "tam sayı" in _hata_mesaji(d.tamsayi, {"n": "iki"}, "n")
    assert "tam sayı" in _hata_mesaji(d.tamsayi, {"n": True}, "n")   # bool da int sayılmasın


def test_ondalik():
    from decimal import Decimal
    assert d.ondalik({"f": "1500.5"}, "f", en_az=0) == Decimal("1500.50")
    assert d.ondalik({"f": 1500}, "f") == Decimal("1500.00")
    assert d.ondalik({"f": 0.1}, "f") == Decimal("0.10")        # float'tan metne çevrilip okunur
    assert "arasında" in _hata_mesaji(d.ondalik, {"f": -1}, "f", en_az=0)
    for kotu in ["abc", True, None, "NaN", "Infinity"]:
        assert "sayı olmalı" in _hata_mesaji(d.ondalik, {"f": kotu}, "f")


def test_mantiksal_ve_secenek():
    assert d.mantiksal({"a": False}, "a") is False
    assert "true veya false" in _hata_mesaji(d.mantiksal, {"a": "false"}, "a")
    assert d.secenek({"g": "yonetici"}, "g", ("resepsiyon", "yonetici")) == "yonetici"
    assert "şunlardan biri" in _hata_mesaji(d.secenek, {"g": "asci"}, "g", ("resepsiyon",))


def test_istege_bagli_metin():
    assert d.istege_bagli_metin({}, "a", 10) is None
    assert d.istege_bagli_metin({"a": "  "}, "a", 10) is None
    assert d.istege_bagli_metin({"a": " x "}, "a", 10) == "x"


@pytest.mark.parametrize("no", ["10000000146", "12345678950", " 123 456 789 50 "])
def test_gecerli_tc(no):
    assert d.kimlik_no({"k": no}, "k") == no.replace(" ", "")


@pytest.mark.parametrize("no", ["12345678940", "12345678951", "01234567890", "1234567895", "123456789501"])
def test_gecersiz_tc(no):
    assert "TC kimlik" in _hata_mesaji(d.kimlik_no, {"k": no}, "k")


def test_pasaport_normalize_ve_bicim():
    assert d.kimlik_no({"k": "u 1234 5678"}, "k") == "U12345678"     # boşluk atılır, büyük harf
    for kotu in ["AB-12345", "AB123", "Ü1234567"]:
        assert "pasaport" in _hata_mesaji(d.kimlik_no, {"k": kotu}, "k")


def test_kimlik_maskeleme():
    from app.utils.maskeleme import kimlik_no_maskele
    assert kimlik_no_maskele("12345678950") == "123******50"
    assert kimlik_no_maskele("U12345678") == "U1*****78"
    assert kimlik_no_maskele("ABC123") == "AB**23"
    assert kimlik_no_maskele("") == ""


def test_json_govdesi_nesne_olmali(app):
    with app.test_request_context("/", method="POST", data="[1, 2]", content_type="application/json"):
        assert "JSON nesnesi" in _hata_mesaji(d.json_govdesi)
    with app.test_request_context("/", method="POST", json={"a": 1}):
        assert d.json_govdesi() == {"a": 1}
