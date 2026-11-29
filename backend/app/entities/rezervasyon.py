from dataclasses import asdict, dataclass, fields
from datetime import date, datetime
from typing import Optional


@dataclass
class Rezervasyon:
    """Rezervasyon tablosu satırı."""
    id: int
    misafir_id: int
    oda_id: int
    giris_tarihi: date
    cikis_tarihi: date
    kisi_sayisi: int
    durum: str                          # beklemede | onayli | iptal | tamamlandi
    olusturma_tarihi: Optional[datetime] = None

    @classmethod
    def satirdan(cls, satir):
        return cls(**{f.name: satir[f.name] for f in fields(cls) if f.name in satir})

    @property
    def gece_sayisi(self):
        return (self.cikis_tarihi - self.giris_tarihi).days

    def sozluk(self):
        sonuc = asdict(self)
        sonuc["gece_sayisi"] = self.gece_sayisi
        return sonuc
