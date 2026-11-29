"""
HTTP güvenlik başlıkları.

Content-Security-Policy (CSP): tarayıcı yalnızca bu sunucudan gelen betik, stil ve
görselleri çalıştırır; satır içi (inline) betik ve başka sitelerden betik reddedilir.
Bir saldırgan sayfaya bir şekilde <script> sokmayı başarsa bile çalışmaz (XSS'e karşı
ikinci savunma hattı; birincisi verinin her zaman textContent ile yazılmasıdır).

Swagger arayüzü (Flasgger) satır içi betik kullandığı için CSP onun adreslerinde uygulanmaz.
"""

CSP = "; ".join([
    "default-src 'self'",
    "img-src 'self' data:",          # Bootstrap'in SVG ikonları data: adresi kullanır
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])

CSP_DISI = ("/apidocs", "/apispec", "/flasgger_static")


def guvenlik_basliklarini_ayarla(app):
    @app.after_request
    def _basliklar(yanit):
        yanit.headers.setdefault("X-Content-Type-Options", "nosniff")
        yanit.headers.setdefault("Referrer-Policy", "same-origin")
        from flask import request
        if not request.path.startswith(CSP_DISI):
            yanit.headers.setdefault("Content-Security-Policy", CSP)
            yanit.headers.setdefault("X-Frame-Options", "DENY")
        return yanit
