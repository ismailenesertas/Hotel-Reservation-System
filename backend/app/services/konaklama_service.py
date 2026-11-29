"""Konaklama iş akışları (misafir tarafı)."""
from app.repositories import konaklama_repository as repo
from app.utils.db import transaction


def misafirin_konaklamalari(misafir_id):
    """Konaklamalar ve her birinin tutar dökümü (sp_konaklama_tutari) tek transaction'da."""
    with transaction() as cur:
        konaklamalar = repo.misafir_konaklamalari(cur, misafir_id)
        for k in konaklamalar:
            k["tutar"] = repo.tutar(cur, k["konaklama_id"])
    return konaklamalar
