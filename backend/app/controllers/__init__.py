"""
CONTROLLER katmanı: HTTP uç noktaları (Flask Blueprint).

İsteği okur ve doğrular, ilgili service fonksiyonunu çağırır, sonucu JSON ve
uygun HTTP durum koduyla döndürür. SQL içermez.
"""


def blueprintleri_kaydet(app):
    """Tüm controller blueprint'lerini uygulamaya kaydeder."""
    from app.controllers.auth_controller import auth_bp
    from app.controllers.misafir_controller import misafir_bp
    from app.controllers.oda_controller import oda_bp
    from app.controllers.resepsiyon_controller import resepsiyon_bp
    from app.controllers.saglik_controller import saglik_bp
    from app.controllers.web_controller import web_bp
    from app.controllers.yonetici_controller import yonetici_bp

    app.register_blueprint(saglik_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(oda_bp)          # herkese açık: oda arama
    app.register_blueprint(misafir_bp)      # rol: misafir
    app.register_blueprint(resepsiyon_bp)   # rol: resepsiyon, yonetici
    app.register_blueprint(yonetici_bp)     # rol: yonetici
    app.register_blueprint(web_bp)          # HTML sayfaları (veri API'den gelir)
