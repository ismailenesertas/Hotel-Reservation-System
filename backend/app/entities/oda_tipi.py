from dataclasses import asdict, dataclass, fields
from decimal import Decimal
from typing import Optional


@dataclass
class OdaTipi:
    """Oda kategorisi: kapasite ve temel (sezon dışı) gecelik fiyat."""
    id: int
    tip_adi: str
    kapasite: int
    temel_fiyat: Decimal
    aciklama: Optional[str] = None

    @classmethod
    def satirdan(cls, satir):
        return cls(**{f.name: satir[f.name] for f in fields(cls) if f.name in satir})

    def sozluk(self):
        return asdict(self)
