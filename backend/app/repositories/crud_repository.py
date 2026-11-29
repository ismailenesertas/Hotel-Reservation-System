"""
Yönetici CRUD işlemleri için ortak sorgular (oda tipi, oda, sezon fiyatı, ek hizmet, personel).

Tablo ve sütun adları SQL'e psycopg2.sql.Identifier ile eklenir: tanımlayıcılar
tırnaklanır ve kaçış uygulanır. Bu adlar zaten yalnızca servis katmanındaki sabit
listelerden gelir; kullanıcı girdisi hiçbir zaman tablo/sütun adı olamaz.
Değerler her zaman parametre (%s) olarak gönderilir.
"""
from psycopg2 import sql


def _sutun_listesi(sutunlar):
    return sql.SQL(", ").join(sql.Identifier(s) for s in sutunlar)


def listele(cur, tablo, sutunlar, sirala):
    cur.execute(sql.SQL("SELECT id, {s} FROM {t} ORDER BY {o}, id").format(
        s=_sutun_listesi(sutunlar), t=sql.Identifier(tablo), o=_sutun_listesi(sirala)))
    return cur.fetchall()


def getir(cur, tablo, sutunlar, kayit_id, kilitle=False):
    sorgu = sql.SQL("SELECT id, {s} FROM {t} WHERE id = %s").format(
        s=_sutun_listesi(sutunlar), t=sql.Identifier(tablo))
    if kilitle:
        sorgu = sorgu + sql.SQL(" FOR UPDATE")
    cur.execute(sorgu, (kayit_id,))
    return cur.fetchone()


def ekle(cur, tablo, sutunlar, veri):
    alanlar = list(veri)
    cur.execute(
        sql.SQL("INSERT INTO {t} ({a}) VALUES ({d}) RETURNING id, {s}").format(
            t=sql.Identifier(tablo), a=_sutun_listesi(alanlar),
            d=sql.SQL(", ").join(sql.Placeholder() for _ in alanlar), s=_sutun_listesi(sutunlar)),
        [veri[a] for a in alanlar],
    )
    return cur.fetchone()


def guncelle(cur, tablo, sutunlar, kayit_id, veri):
    atamalar = sql.SQL(", ").join(
        sql.SQL("{} = %s").format(sql.Identifier(a)) for a in veri)
    cur.execute(
        sql.SQL("UPDATE {t} SET {atama} WHERE id = %s RETURNING id, {s}").format(
            t=sql.Identifier(tablo), atama=atamalar, s=_sutun_listesi(sutunlar)),
        [*veri.values(), kayit_id],
    )
    return cur.fetchone()


def sil(cur, tablo, kayit_id):
    cur.execute(sql.SQL("DELETE FROM {t} WHERE id = %s").format(t=sql.Identifier(tablo)), (kayit_id,))
    return cur.rowcount == 1
