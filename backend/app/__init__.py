from flask import Flask
from dotenv import load_dotenv

from app.config import load_config

def create_app():
    load_dotenv()

    app = Flask(__name__)
    # Eksik gizli ayar varsa ConfigError ile burada durur
    app.config.update(load_config())

    # Tüm hatalar {"hata": {"kod", "mesaj"}} JSON biçiminde döner
    from app.errors import hata_yakalayicilari_kaydet
    hata_yakalayicilari_kaydet(app)

    # Controller (Blueprint) kayıtları
    from app.controllers import blueprintleri_kaydet
    blueprintleri_kaydet(app)

    return app