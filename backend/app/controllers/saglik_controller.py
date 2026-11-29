"""
Sağlık kontrolü: uygulama ayakta mı, veritabanına bağlanabiliyor mu?

Veritabanına erişilemezse transaction() bağlantı hatası (OperationalError)
fırlatır; errors.py bunu 503 yanıtına çevirir.
"""
from flask import Blueprint, jsonify

from app.repositories import saglik_repository
from app.utils.db import transaction

saglik_bp = Blueprint("saglik", __name__, url_prefix="/api")


@saglik_bp.get("/db-test")
def db_test():
    with transaction() as cur:
        bilgi = saglik_repository.veritabani_bilgisi(cur)
    return jsonify({
        "status": "success",
        "message": "Veritabanı bağlantısı başarılı!",
        "version": bilgi["surum"],
    }), 200
