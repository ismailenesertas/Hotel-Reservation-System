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


def test_json_govdesi_nesne_olmali(app):
    with app.test_request_context("/", method="POST", data="[1, 2]", content_type="application/json"):
        assert "JSON nesnesi" in _hata_mesaji(d.json_govdesi)
    with app.test_request_context("/", method="POST", json={"a": 1}):
        assert d.json_govdesi() == {"a": 1}
