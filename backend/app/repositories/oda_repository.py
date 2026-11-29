"""Oda ve oda tipi sorguları."""
from app.entities.oda_tipi import OdaTipi


def oda_tipleri(cur):
    cur.execute("SELECT id, tip_adi, kapasite, temel_fiyat, aciklama FROM OdaTipi ORDER BY temel_fiyat, id")
    return [OdaTipi.satirdan(s) for s in cur.fetchall()]


def bos_odalar(cur, giris, cikis, oda_tipi_id=None, kisi_sayisi=None):
    """
    Şartname SP 1: sp_bos_odalar PROCEDURE'ünü çağırır.

    Prosedür sonucu bir CURSOR (refcursor) olarak açar; liste aynı transaction
    içinde FETCH ile okunur ve cursor kapatılır. Cursor adı sabit olduğu için
    CLOSE edilmezse aynı transaction'da ikinci arama hata verirdi.
    """
    cur.execute("CALL sp_bos_odalar(%s, %s, %s, %s, 'bos_odalar')",
                (giris, cikis, oda_tipi_id, kisi_sayisi))
    cur.execute("FETCH ALL FROM bos_odalar")
    odalar = cur.fetchall()
    cur.execute("CLOSE bos_odalar")
    return odalar
