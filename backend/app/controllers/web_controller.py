"""
Web sayfaları (Jinja2 şablonları).

Sayfalar veri İÇERMEZ: yalnızca iskeleti (menü, form, boş tablo) çizer. Veri, sayfanın
JavaScript dosyası tarafından REST API'den (token ile) alınır. Bu yüzden sayfa adresleri
herkese açıktır; yetki kontrolü API'de yapılır. Sayfadaki rol bilgisi (sayfa_rolu)
yalnızca kullanıcıyı doğru sayfaya yönlendirmek içindir, güvenlik sağlamaz.
"""
from flask import Blueprint, render_template

web_bp = Blueprint("web", __name__)

# adres -> (şablon, başlık, sayfa betiği, gereken roller)
SAYFALAR = {
    "/": ("anasayfa.html", "Oda Ara", "anasayfa.js", None),
    "/giris": ("giris.html", "Giriş", "giris.js", None),
    "/kayit": ("kayit.html", "Kayıt Ol", "kayit.js", None),
    "/misafir/rezervasyonlarim": ("misafir/rezervasyonlarim.html", "Rezervasyonlarım", "rezervasyonlarim.js", "misafir"),
    "/misafir/konaklamalarim": ("misafir/konaklamalarim.html", "Konaklamalarım", "konaklamalarim.js", "misafir"),
    "/resepsiyon": ("resepsiyon/gunluk.html", "Günlük İşlemler", "resepsiyon_gunluk.js", "resepsiyon yonetici"),
    "/resepsiyon/odalar": ("resepsiyon/odalar.html", "Oda Durumu", "oda_durumu.js", "resepsiyon yonetici"),
    "/resepsiyon/konaklamalar": ("resepsiyon/konaklamalar.html", "Otelde Kalanlar", "otelde_kalanlar.js",
                                 "resepsiyon yonetici"),
    "/resepsiyon/hesap": ("resepsiyon/hesap.html", "Konaklama Hesabı", "hesap.js", "resepsiyon yonetici"),
    "/yonetici": ("yonetici/raporlar.html", "Raporlar", "yonetici_raporlar.js", "yonetici"),
    "/yonetici/tanimlar": ("yonetici/tanimlar.html", "Tanımlar", "yonetici_tanimlar.js", "yonetici"),
}


def _sayfa_ekle(adres, sablon, baslik, betik, roller):
    def goster():
        return render_template(sablon, baslik=baslik, sayfa_betigi=betik, sayfa_rolu=roller or "")
    uc_adi = "sayfa_" + (adres.strip("/").replace("/", "_").replace("-", "_") or "anasayfa")
    web_bp.add_url_rule(adres, uc_adi, goster, methods=["GET"])


for _adres, (_sablon, _baslik, _betik, _roller) in SAYFALAR.items():
    _sayfa_ekle(_adres, _sablon, _baslik, _betik, _roller)
