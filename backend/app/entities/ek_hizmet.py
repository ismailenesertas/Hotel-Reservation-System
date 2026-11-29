from dataclasses import asdict, dataclass, fields
from decimal import Decimal


@dataclass
class EkHizmet:
    """Konaklama hesabına yazılabilen ücretli hizmet (kahvaltı, spa, otopark...)."""
    id: int
    hizmet_adi: str
    birim_fiyat: Decimal

    @classmethod
    def satirdan(cls, satir):
        return cls(**{f.name: satir[f.name] for f in fields(cls) if f.name in satir})

    def sozluk(self):
        return asdict(self)
