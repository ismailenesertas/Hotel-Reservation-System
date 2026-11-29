from dataclasses import asdict, dataclass, fields
from datetime import datetime
from typing import Optional


@dataclass
class Konaklama:
    """Fiili konaklama: check-in ile başlar, check-out ile (gercek_cikis_zamani) kapanır."""
    id: int
    rezervasyon_id: int
    gercek_giris_zamani: datetime
    islemi_yapan_personel_id: int
    gercek_cikis_zamani: Optional[datetime] = None

    @classmethod
    def satirdan(cls, satir):
        return cls(**{f.name: satir[f.name] for f in fields(cls) if f.name in satir})

    @property
    def acik_mi(self):
        return self.gercek_cikis_zamani is None

    def sozluk(self):
        sonuc = asdict(self)
        sonuc["durum"] = "devam_ediyor" if self.acik_mi else "tamamlandi"
        return sonuc
