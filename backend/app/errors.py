"""
Hata yönetimi: bütün hatalar istemciye aynı JSON biçiminde döner.

    {"hata": {"kod": "cakisma", "mesaj": "Rezervasyon çakışması: ..."}}

PostgreSQL hataları SQLSTATE koduna göre HTTP durumuna çevrilir. İş kuralları
veritabanında (trigger / CHECK / prosedür) uygulandığı için uygulama katmanı
aynı kuralı tekrar yazmaz; veritabanının verdiği hatayı anlamlı bir HTTP
yanıtına dönüştürür. Beklenmeyen hataların ayrıntısı istemciye gösterilmez,
yalnızca sunucu loguna yazılır.
"""
import psycopg2
from flask import current_app, jsonify
from werkzeug.exceptions import HTTPException


class ApiHatasi(Exception):
    """Servis/controller katmanının bilerek fırlattığı hata (ör. 403, 404, 400)."""

    def __init__(self, mesaj, durum=400, kod="gecersiz_istek"):
        super().__init__(mesaj)
        self.mesaj = mesaj
        self.durum = durum
        self.kod = kod


# SQLSTATE -> (HTTP durumu, hata kodu)
PG_HATA_ESLEME = {
    "23P01": (409, "cakisma"),             # exclusion_violation: rezervasyon / sezon çakışması (trigger 004, 005)
    "23505": (409, "kayit_zaten_var"),     # unique_violation: aynı e-posta, oda no ...
    "23514": (400, "kural_ihlali"),        # check_violation: CHECK kısıtı veya kapasite trigger'ı (006)
    "23503": (400, "iliskili_kayit"),      # foreign_key_violation (silmede 409'a çevrilir, aşağıda)
    "23502": (400, "eksik_alan"),          # not_null_violation
    "22023": (400, "gecersiz_parametre"),  # invalid_parameter_value: prosedür parametreleri
    "22007": (400, "gecersiz_parametre"),  # invalid_datetime_format
    "22P02": (400, "gecersiz_parametre"),  # invalid_text_representation (ör. sayı yerine metin)
    "P0002": (404, "bulunamadi"),          # no_data_found: prosedürde kayıt yok
    "55000": (409, "gecersiz_durum"),      # object_not_in_prerequisite_state: ör. ikinci check-out
}


# Kullanıcıya teknik kısıt adı yerine gösterilecek Türkçe mesajlar
KISIT_MESAJLARI = {
    "misafir_eposta_key": "Bu e-posta adresi zaten kayıtlı",
    "misafir_tc_pasaport_no_key": "Bu TC / pasaport numarası zaten kayıtlı",
    "kullanici_kullanici_adi_key": "Bu kullanıcı adı alınmış",
    "uq_kullanici_misafir": "Bu misafirin zaten bir kullanıcı hesabı var",
    "uq_kullanici_personel": "Bu personelin zaten bir kullanıcı hesabı var",
    "oda_oda_no_key": "Bu oda numarası zaten var",
    "odatipi_tip_adi_key": "Bu oda tipi adı zaten var",
    "ekhizmet_hizmet_adi_key": "Bu ek hizmet adı zaten var",
    "konaklama_rezervasyon_id_key": "Bu rezervasyon için check-in zaten yapılmış",
    "rezervasyon_oda_id_fkey": "Böyle bir oda yok",
    "konaklamahizmeti_hizmet_id_fkey": "Böyle bir ek hizmet yok",
    "odeme_odeme_turu_check": "Ödeme türü 'nakit' veya 'kart' olmalı",
}


def _pg_mesaji(e):
    """İstemciye gösterilecek mesaj. Kendi RAISE mesajlarımız aynen, kısıt hataları özetlenerek."""
    diag = e.diag
    kod = e.pgcode
    if diag.constraint_name in KISIT_MESAJLARI and kod in ("23505", "23514", "23503"):
        return KISIT_MESAJLARI[diag.constraint_name]
    if kod == "23505":
        return f"Bu kayıt zaten var ({diag.constraint_name})"
    if kod == "23503":
        if "still referenced" in (diag.message_detail or ""):
            return f"Kayıt başka kayıtlar tarafından kullanıldığı için silinemez ({diag.constraint_name})"
        return f"İlişkili kayıt bulunamadı ({diag.constraint_name})"
    if kod == "23502":
        return f"Zorunlu alan eksik: {diag.column_name}"
    if kod == "23514" and diag.constraint_name:
        return f"Geçersiz değer ({diag.constraint_name})"
    # Trigger ve prosedürlerdeki RAISE EXCEPTION mesajları (Türkçe, kullanıcıya yönelik)
    return diag.message_primary or "Veritabanı işlemi reddedildi"


def hata_yaniti(e):
    """Bir istisnayı (JSON gövdesi, HTTP durumu) ikilisine çevirir."""
    if isinstance(e, ApiHatasi):
        return {"hata": {"kod": e.kod, "mesaj": e.mesaj}}, e.durum

    if isinstance(e, HTTPException):
        # Flask/Werkzeug'un kendi hataları (adres yok, yöntem yok, bozuk JSON...)
        bilinen = {
            400: ("gecersiz_istek", "İstek okunamadı (geçersiz JSON veya parametre)"),
            401: ("kimlik_dogrulama_gerekli", "Bu işlem için giriş yapmalısınız"),
            403: ("yetkisiz", "Bu işlem için yetkiniz yok"),
            404: ("bulunamadi", "İstenen adres bulunamadı"),
            405: ("yontem_desteklenmiyor", "Bu adres bu HTTP yöntemini desteklemiyor"),
        }
        kod, mesaj = bilinen.get(e.code, ("http_hatasi", e.description))
        return {"hata": {"kod": kod, "mesaj": mesaj}}, e.code

    # Önce SQLSTATE: psycopg2 bazı iş kuralı hatalarını da (ör. 55000) OperationalError
    # sınıfına koyar; bu yüzden sınıfa değil koda bakmak gerekir.
    if isinstance(e, psycopg2.Error) and e.pgcode in PG_HATA_ESLEME:
        durum, kod = PG_HATA_ESLEME[e.pgcode]
        if e.pgcode == "23503" and "still referenced" in (e.diag.message_detail or ""):
            durum, kod = 409, "kayit_kullaniliyor"
        return {"hata": {"kod": kod, "mesaj": _pg_mesaji(e)}}, durum

    # Kodu olmayan OperationalError: bağlantı kurulamadı / koptu
    if isinstance(e, psycopg2.OperationalError) and e.pgcode is None:
        current_app.logger.error("Veritabanına erişilemedi: %s", e)
        return {"hata": {"kod": "veritabani_erisilemez", "mesaj": "Veritabanına şu anda erişilemiyor"}}, 503

    # Beklenmeyen hata: ayrıntı yalnızca logda
    current_app.logger.exception("Beklenmeyen hata")
    return {"hata": {"kod": "sunucu_hatasi", "mesaj": "Beklenmeyen bir hata oluştu"}}, 500


def hata_yakalayicilari_kaydet(app):
    @app.errorhandler(Exception)
    def _tum_hatalar(e):
        govde, durum = hata_yaniti(e)
        return jsonify(govde), durum
