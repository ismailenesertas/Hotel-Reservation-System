"""Oda arama iş akışları."""
from app.repositories import oda_repository
from app.utils.db import transaction


def oda_tipleri():
    with transaction() as cur:
        return oda_repository.oda_tipleri(cur)


def bos_odalari_ara(giris, cikis, oda_tipi_id=None, kisi_sayisi=None):
    """
    Tarih aralığı kontrolü (çıkış > giriş, kişi sayısı >= 1) prosedürün içinde
    yapılır; geçersizse prosedürün 22023 hatası 400 olarak döner.
    """
    with transaction() as cur:
        return oda_repository.bos_odalar(cur, giris, cikis, oda_tipi_id, kisi_sayisi)
