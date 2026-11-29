"""
JWT kimlik doğrulama ve rol bazlı yetkilendirme.

Token içeriği (claims):
    sub         : kullanıcı id'si (metin)
    rol         : misafir | resepsiyon | yonetici
    misafir_id  : misafir hesabıysa bağlı misafir, değilse null
    personel_id : personel hesabıysa bağlı personel, değilse null

Kullanım (controller):
    @bp.get("/raporlar/aylik")
    @rol_gerekli("yonetici")
    def aylik_rapor(): ...

İstemci her istekte  Authorization: Bearer <token>  başlığını gönderir.
Token yoksa / geçersizse 401, rol yetmiyorsa 403 döner.
"""
from functools import wraps

from flask import jsonify
from flask_jwt_extended import JWTManager, get_jwt, jwt_required

from app.errors import ApiHatasi

ROLLER = ("misafir", "resepsiyon", "yonetici")


def jwt_ayarla(app):
    """JWTManager'ı kurar; JWT hatalarını da {"hata": {...}} biçimine çevirir."""
    jwt = JWTManager(app)

    def _yanit(kod, mesaj):
        return jsonify({"hata": {"kod": kod, "mesaj": mesaj}}), 401

    @jwt.unauthorized_loader
    def _token_yok(_sebep):
        return _yanit("kimlik_dogrulama_gerekli",
                      "Bu işlem için giriş yapmalısınız (Authorization: Bearer <token>)")

    @jwt.invalid_token_loader
    def _token_gecersiz(_sebep):
        return _yanit("gecersiz_token", "Oturum anahtarı (token) geçersiz")

    @jwt.expired_token_loader
    def _token_suresi_doldu(_baslik, _icerik):
        return _yanit("token_suresi_doldu", "Oturumun süresi doldu, lütfen tekrar giriş yapın")

    return jwt


def rol_gerekli(*roller):
    """Uç noktayı yalnızca verilen rollerdeki giriş yapmış kullanıcılara açar."""
    bilinmeyen = set(roller) - set(ROLLER)
    if not roller or bilinmeyen:
        raise ValueError(f"Geçersiz rol tanımı: {roller}")

    def dekorator(fonk):
        @wraps(fonk)
        @jwt_required()
        def sarici(*args, **kwargs):
            if get_jwt().get("rol") not in roller:
                raise ApiHatasi("Bu işlem için yetkiniz yok", durum=403, kod="yetkisiz")
            return fonk(*args, **kwargs)
        return sarici

    return dekorator


def aktif_kullanici():
    """Geçerli isteğin token'ındaki kullanıcı bilgisi (jwt_required/rol_gerekli içinde)."""
    icerik = get_jwt()
    return {
        "id": int(icerik["sub"]),
        "rol": icerik["rol"],
        "misafir_id": icerik.get("misafir_id"),
        "personel_id": icerik.get("personel_id"),
    }
