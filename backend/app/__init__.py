from flask import Flask
from dotenv import load_dotenv

from app.config import load_config

def create_app():
    load_dotenv()

    app = Flask(__name__)
    # Eksik gizli ayar varsa ConfigError ile burada durur
    app.config.update(load_config())

    # JSON: tarihler ISO 8601, para değerleri sayı
    from app.utils.json_saglayici import OtelJSONSaglayici
    app.json = OtelJSONSaglayici(app)

    # JWT kimlik doğrulama (token hataları da JSON döner)
    from app.utils.yetki import jwt_ayarla
    jwt_ayarla(app)

    # Tüm hatalar {"hata": {"kod", "mesaj"}} JSON biçiminde döner
    from app.errors import hata_yakalayicilari_kaydet
    hata_yakalayicilari_kaydet(app)

    # Controller (Blueprint) kayıtları
    from app.controllers import blueprintleri_kaydet
    blueprintleri_kaydet(app)

    # Swagger arayüzü: /apidocs/  (tanım: app/api_dokumani.yaml)
    from app.utils.swagger import swagger_ayarla
    swagger_ayarla(app)

    # Güvenlik başlıkları (CSP, nosniff, clickjacking koruması)
    from app.utils.guvenlik_basliklari import guvenlik_basliklarini_ayarla
    guvenlik_basliklarini_ayarla(app)

    return app