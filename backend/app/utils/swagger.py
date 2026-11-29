"""
Swagger (OpenAPI 3) dokümantasyonu: http://127.0.0.1:5000/apidocs/

API tanımının tamamı app/api_dokumani.yaml dosyasındadır; controller kodu
dokümantasyon metniyle doldurulmaz. Tanımın gerçek rotalarla birebir uyumlu
olduğu tests/test_api_dokumani.py ile otomatik denetlenir.
"""
from pathlib import Path

import yaml
from flasgger import Swagger

TANIM_DOSYASI = Path(__file__).resolve().parent.parent / "api_dokumani.yaml"


def api_tanimi():
    with open(TANIM_DOSYASI, encoding="utf-8") as f:
        return yaml.safe_load(f)


def swagger_ayarla(app):
    app.config["SWAGGER"] = {
        "title": "Otel Rezervasyon API",
        "openapi": "3.0.3",
        "uiversion": 3,
        "specs_route": "/apidocs/",
    }
    Swagger(app, template=api_tanimi())
