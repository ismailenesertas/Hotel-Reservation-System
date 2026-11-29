"""Sağlık kontrolü için veritabanı bilgisi."""


def veritabani_bilgisi(cur):
    """Bağlı olunan veritabanının adı ve PostgreSQL sürümü."""
    cur.execute("SELECT current_database() AS veritabani, version() AS surum")
    return cur.fetchone()
