from dataclasses import asdict, dataclass, fields
from datetime import date, datetime
from typing import Optional

from app.utils.maskeleme import kimlik_no_maskele


@dataclass
class Misafir:
    """Otelde kalan veya rezervasyon yapan konuk (Misafir tablosu)."""
    id: int
    ad: str
    soyad: str
    tc_pasaport_no: str
    telefon: str
    eposta: str
    dogum_tarihi: date
    kayit_tarihi: Optional[datetime] = None

    @classmethod
    def satirdan(cls, satir):
        return cls(**{f.name: satir[f.name] for f in fields(cls) if f.name in satir})

    def sozluk(self):
        """API'ye giden biçim: kimlik numarası maskelenir (tam hali yalnızca veritabanında)."""
        sonuc = asdict(self)
        sonuc["tc_pasaport_no"] = kimlik_no_maskele(self.tc_pasaport_no)
        return sonuc
