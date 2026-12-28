"""
pytest ortak ayarları (fixture'lar).

- Testler yalnızca TEST veritabanında (varsayılan: otel_db_test) çalışır.
  Veritabanı adı '_test' ile bitmiyorsa test oturumu hiç başlamaz; asıl
  veritabanına (otel_db) yanlışlıkla yazılması imkânsızdır.
- Her test kendi veritabanı transaction'ında çalışır ve test bitince bu
  transaction ROLLBACK edilir: testler birbirini etkilemez, veri bırakmaz.
  Uygulamanın transaction() çağrıları bu sırada SAVEPOINT olarak çalışır.
- Test veritabanı kurulumu: database/test_veritabani_kur.sql (README'ye bakın).
"""
import os

import psycopg2
import pytest
from flask import Blueprint

TEST_DB = os.getenv("TEST_DB_NAME", "otel_db_test")


@pytest.fixture(scope="session")
def app():
    # load_dotenv mevcut ortam değişkenlerini ezmez: DB_NAME test veritabanı olarak kalır.
    os.environ["DB_NAME"] = TEST_DB
    os.environ["SMTP_HOST"] = ""   # testler .env'deki gerçek e-posta hesabını asla kullanmaz
    from app import create_app

    app = create_app()
    app.config["TESTING"] = True

    if not app.config["DB_NAME"].endswith("_test"):
        pytest.exit(f"Güvenlik: testler yalnızca *_test veritabanında çalışır ({app.config['DB_NAME']})", 2)

    _test_rotalari_ekle(app)
    return app


@pytest.fixture
def db(app):
    """Test başına bir bağlantı; test sonunda tüm değişiklikler geri alınır."""
    cfg = app.config
    conn = psycopg2.connect(
        host=cfg["DB_HOST"], port=cfg["DB_PORT"], dbname=cfg["DB_NAME"],
        user=cfg["DB_USER"], password=cfg["DB_PASS"], connect_timeout=5,
    )
    app.extensions["db_test_baglantisi"] = conn
    try:
        yield conn
    finally:
        app.extensions.pop("db_test_baglantisi", None)
        conn.rollback()
        conn.close()


@pytest.fixture
def client(app, db):
    return app.test_client()


@pytest.fixture
def token_baslik(app):
    """
    Belirli bir rol için geçerli JWT üretip Authorization başlığını döndürür.
    Örnek: client.get(url, headers=token_baslik("yonetici", personel_id=1))
    """
    from flask_jwt_extended import create_access_token

    def _olustur(rol, kullanici_id=1, misafir_id=None, personel_id=None, **secenekler):
        with app.app_context():
            token = create_access_token(
                identity=str(kullanici_id),
                additional_claims={"rol": rol, "misafir_id": misafir_id, "personel_id": personel_id},
                **secenekler,
            )
        return {"Authorization": f"Bearer {token}"}

    return _olustur


@pytest.fixture
def otel(cur, token_baslik):
    """
    API testleri için küçük bir otel (yalnızca bu testin transaction'ında):
      oda tipleri : standart (2 kişi, 1000), suit (4 kişi, 3000; Haziran 2031 sezonu 5000)
      odalar      : PY-101, PY-102 (standart), PY-201 (suit)
      misafirler  : ayse, mehmet (+ token başlıkları)
      personel    : resepsiyon (+ token başlığı), yönetici token başlığı
    """
    from types import SimpleNamespace

    cur.execute("""INSERT INTO OdaTipi (id, tip_adi, kapasite, temel_fiyat) VALUES
                   (99101, 'py_standart', 2, 1000), (99102, 'py_suit', 4, 3000)""")
    cur.execute("""INSERT INTO SezonFiyati (oda_tipi_id, baslangic_tarihi, bitis_tarihi, gecelik_fiyat)
                   VALUES (99102, '2031-06-01', '2031-06-30', 5000)""")
    cur.execute("""INSERT INTO Oda (id, oda_no, kat, oda_tipi_id) VALUES
                   (99101, 'PY-101', 1, 99101), (99102, 'PY-102', 1, 99101), (99103, 'PY-201', 2, 99102)""")
    cur.execute("""INSERT INTO Misafir (id, ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi) VALUES
                   (99101, 'Ayşe', 'Py', 'PYM99101', '0532', 'ayse.py@example.com', '1990-01-01'),
                   (99102, 'Mehmet', 'Py', 'PYM99102', '0533', 'mehmet.py@example.com', '1985-01-01')""")
    cur.execute("INSERT INTO Personel (id, ad, soyad, gorev) VALUES (99101, 'Selin', 'Py', 'resepsiyon')")

    return SimpleNamespace(
        standart=99101, suit=99102, oda101=99101, oda102=99102, oda201=99103,
        ayse=99101, mehmet=99102, resepsiyon_personel=99101,
        ayse_baslik=token_baslik("misafir", kullanici_id=99101, misafir_id=99101),
        mehmet_baslik=token_baslik("misafir", kullanici_id=99102, misafir_id=99102),
        resepsiyon_baslik=token_baslik("resepsiyon", kullanici_id=99103, personel_id=99101),
        yonetici_baslik=token_baslik("yonetici", kullanici_id=99104),
    )


@pytest.fixture
def cur(db):
    """Testin kendisinin veri hazırlamak / kontrol etmek için kullandığı cursor."""
    from psycopg2.extras import RealDictCursor

    with db.cursor(cursor_factory=RealDictCursor) as c:
        yield c


def _test_rotalari_ekle(app):
    """
    Yalnızca testlerde var olan rotalar: hata yakalayıcısını gerçek veritabanı
    hatalarıyla denemek için verilen SQL'i transaction() içinde çalıştırır.
    """
    from flask import request

    from app.errors import ApiHatasi
    from app.utils.db import transaction
    from app.utils.yetki import aktif_kullanici, rol_gerekli

    bp = Blueprint("test_yardimci", __name__, url_prefix="/_test")

    @bp.get("/sadece-yonetici")
    @rol_gerekli("yonetici")
    def sadece_yonetici():
        return {"kullanici": aktif_kullanici()}

    @bp.get("/personel")
    @rol_gerekli("resepsiyon", "yonetici")
    def personel():
        return {"ok": True}

    @bp.post("/sql")
    def sql_calistir():
        with transaction() as c:
            c.execute(request.get_json()["sql"])
        return {"ok": True}

    @bp.get("/api-hatasi")
    def api_hatasi():
        raise ApiHatasi("Bu rezervasyon size ait değil", durum=403, kod="yetkisiz")

    @bp.get("/beklenmeyen")
    def beklenmeyen():
        raise RuntimeError("GIZLI-IC-AYRINTI")

    app.register_blueprint(bp)
