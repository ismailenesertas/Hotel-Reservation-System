"""crud_repository: güvenli dinamik SQL ile ortak CRUD sorguları."""
from decimal import Decimal

from app.repositories import crud_repository as crud

SUTUNLAR = ("hizmet_adi", "birim_fiyat")


def test_ekle_getir_guncelle_sil(cur):
    kayit = crud.ekle(cur, "ekhizmet", SUTUNLAR, {"hizmet_adi": "py_otopark", "birim_fiyat": Decimal("150")})
    assert kayit["hizmet_adi"] == "py_otopark" and kayit["birim_fiyat"] == Decimal("150.00")

    assert crud.getir(cur, "ekhizmet", SUTUNLAR, kayit["id"]) == kayit
    guncel = crud.guncelle(cur, "ekhizmet", SUTUNLAR, kayit["id"], {"hizmet_adi": "py_vale", "birim_fiyat": 200})
    assert guncel["hizmet_adi"] == "py_vale"
    assert any(s["id"] == kayit["id"] for s in crud.listele(cur, "ekhizmet", SUTUNLAR, ("hizmet_adi",)))

    assert crud.sil(cur, "ekhizmet", kayit["id"]) is True
    assert crud.sil(cur, "ekhizmet", kayit["id"]) is False
    assert crud.getir(cur, "ekhizmet", SUTUNLAR, kayit["id"]) is None


def test_degerler_parametre_olarak_gider_sql_enjeksiyonu_calismaz(cur):
    kotu = "x'); DROP TABLE EkHizmet; --"
    kayit = crud.ekle(cur, "ekhizmet", SUTUNLAR, {"hizmet_adi": kotu, "birim_fiyat": 1})
    assert kayit["hizmet_adi"] == kotu   # metin olduğu gibi saklandı, komut çalışmadı
    cur.execute("SELECT to_regclass('ekhizmet') IS NOT NULL AS var")
    assert cur.fetchone()["var"] is True
