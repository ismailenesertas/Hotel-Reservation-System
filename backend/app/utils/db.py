"""
Veritabanı erişimi: bağlantı havuzu ve transaction yöneticisi.

Kullanım (repository / service katmanında):

    from app.utils.db import transaction

    with transaction(kullanici_id=5) as cur:
        cur.execute("UPDATE ... WHERE id = %s", (rez_id,))
        cur.execute("CALL sp_checkout(%s, %s, NULL)", (konaklama_id, "kart"))
    # blok hatasız biterse COMMIT, herhangi bir satırda hata olursa ROLLBACK

- Bağlantılar her istekte yeniden açılmaz; havuzdan alınıp geri verilir.
- Bütün sorgular parametreli yazılır (%s); SQL metni kullanıcı girdisiyle
  birleştirilmez (SQL injection'a karşı).
- kullanici_id verilirse işlem boyunca app.kullanici_id ayarlanır; IslemLog
  trigger'ı (migration 009) işlemi yapan kullanıcıyı buradan okur.
"""
import threading
from contextlib import contextmanager

from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool
from flask import current_app

_havuz_kilidi = threading.Lock()


def _havuz():
    """Uygulamaya ait bağlantı havuzunu döndürür; ilk kullanımda oluşturur."""
    havuz = current_app.extensions.get("db_havuzu")
    if havuz is None:
        with _havuz_kilidi:   # iki istek aynı anda iki havuz oluşturmasın
            havuz = current_app.extensions.get("db_havuzu")
            if havuz is None:
                cfg = current_app.config
                havuz = ThreadedConnectionPool(
                    minconn=1,
                    maxconn=cfg["DB_POOL_MAX"],
                    host=cfg["DB_HOST"],
                    port=cfg["DB_PORT"],
                    dbname=cfg["DB_NAME"],
                    user=cfg["DB_USER"],
                    password=cfg["DB_PASS"],
                    connect_timeout=5,   # DB kapalıysa isteği süresiz bekletme
                )
                current_app.extensions["db_havuzu"] = havuz
    return havuz


def _kullanici_ayarla(cur, kullanici_id):
    # set_config(..., true) = SET LOCAL: yalnızca bu transaction boyunca geçerli
    cur.execute(
        "SELECT set_config('app.kullanici_id', %s, true)",
        ("" if kullanici_id is None else str(kullanici_id),),
    )


@contextmanager
def transaction(kullanici_id=None):
    """
    Bir veritabanı transaction'ı açar ve sözlük döndüren bir cursor verir.
    Blok hatasız biterse COMMIT, hata olursa ROLLBACK yapılır ve hata yukarı iletilir.
    """
    test_baglantisi = current_app.extensions.get("db_test_baglantisi")
    if test_baglantisi is not None:
        # Test modu (pytest): dış transaction'ı test yönetir ve sonunda geri alır.
        # Buradaki işlem bir SAVEPOINT olur; davranış (hatada geri alma) aynıdır.
        with test_baglantisi.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SAVEPOINT uygulama_islemi")
            try:
                _kullanici_ayarla(cur, kullanici_id)
                yield cur
                cur.execute("RELEASE SAVEPOINT uygulama_islemi")
            except Exception:
                cur.execute("ROLLBACK TO SAVEPOINT uygulama_islemi")
                raise
        return

    havuz = _havuz()
    conn = havuz.getconn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            _kullanici_ayarla(cur, kullanici_id)
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        havuz.putconn(conn)

