"""EkHizmet tablosu sorguları."""
from app.entities.ek_hizmet import EkHizmet


def tumu(cur):
    cur.execute("SELECT id, hizmet_adi, birim_fiyat FROM EkHizmet ORDER BY hizmet_adi")
    return [EkHizmet.satirdan(s) for s in cur.fetchall()]
