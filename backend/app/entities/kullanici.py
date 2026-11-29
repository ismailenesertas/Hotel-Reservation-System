from dataclasses import asdict, dataclass
from typing import Optional


@dataclass
class Kullanici:
    """
    Sisteme giriş yapan hesap. Parola hash'i bilerek bu sınıfta YOKTUR:
    entity JSON'a çevrildiğinde hash'in yanlışlıkla istemciye gitmesi imkânsızdır.
    """
    id: int
    kullanici_adi: str
    rol: str                         # misafir | resepsiyon | yonetici
    misafir_id: Optional[int] = None
    personel_id: Optional[int] = None

    @classmethod
    def satirdan(cls, satir):
        return cls(
            id=satir["id"],
            kullanici_adi=satir["kullanici_adi"],
            rol=satir["rol"],
            misafir_id=satir["misafir_id"],
            personel_id=satir["personel_id"],
        )

    def sozluk(self):
        return asdict(self)
