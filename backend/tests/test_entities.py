"""Entity sınıfları: satırdan oluşturma ve sözlüğe çevirme."""
from datetime import date
from decimal import Decimal

from app.entities.oda_tipi import OdaTipi
from app.entities.rezervasyon import Rezervasyon


def test_rezervasyon_gece_sayisi_ve_sozluk():
    r = Rezervasyon.satirdan({
        "id": 1, "misafir_id": 2, "oda_id": 3, "giris_tarihi": date(2031, 1, 10),
        "cikis_tarihi": date(2031, 1, 13), "kisi_sayisi": 2, "durum": "beklemede",
        "fazladan_sutun": "yok sayılır",
    })
    assert r.gece_sayisi == 3
    assert r.sozluk()["gece_sayisi"] == 3
    assert "fazladan_sutun" not in r.sozluk()


def test_oda_tipi_sozluk():
    t = OdaTipi.satirdan({"id": 1, "tip_adi": "suit", "kapasite": 4, "temel_fiyat": Decimal("4000.00")})
    assert t.sozluk() == {"id": 1, "tip_adi": "suit", "kapasite": 4,
                          "temel_fiyat": Decimal("4000.00"), "aciklama": None}
