"""Entity sınıfları: satırdan oluşturma ve sözlüğe çevirme."""
from datetime import date, datetime
from decimal import Decimal

from app.entities.ek_hizmet import EkHizmet
from app.entities.konaklama import Konaklama
from app.entities.oda_tipi import OdaTipi
from app.entities.rezervasyon import Rezervasyon


def test_konaklama_durumu():
    k = Konaklama.satirdan({"id": 1, "rezervasyon_id": 2, "gercek_giris_zamani": datetime(2031, 1, 1, 14),
                            "islemi_yapan_personel_id": 3, "gercek_cikis_zamani": None})
    assert k.acik_mi and k.sozluk()["durum"] == "devam_ediyor"
    k.gercek_cikis_zamani = datetime(2031, 1, 3, 11)
    assert not k.acik_mi and k.sozluk()["durum"] == "tamamlandi"


def test_ek_hizmet_sozluk():
    h = EkHizmet.satirdan({"id": 1, "hizmet_adi": "Spa", "birim_fiyat": Decimal("900.00")})
    assert h.sozluk() == {"id": 1, "hizmet_adi": "Spa", "birim_fiyat": Decimal("900.00")}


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
