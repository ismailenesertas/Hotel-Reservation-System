"""
Kimlik doğrulama iş akışları: misafir kaydı, giriş ve token üretimi.

Parolalar werkzeug.security ile tuzlu hash olarak saklanır (varsayılan: scrypt).
Veritabanında düz parola hiçbir zaman tutulmaz; giriş sırasında yalnızca
hash karşılaştırılır.
"""
from flask_jwt_extended import create_access_token
from werkzeug.security import check_password_hash, generate_password_hash

from app.entities.kullanici import Kullanici
from app.errors import ApiHatasi
from app.repositories import kullanici_repository, misafir_repository
from app.utils.db import transaction

# Kullanıcı adı bulunamadığında da bir hash karşılaştırması yapılır; böylece yanıt
# süresi, kullanıcı adının kayıtlı olup olmadığını ele vermez (zamanlama saldırısı).
_SAHTE_HASH = generate_password_hash("zamanlama-esitleme-icin-sahte-parola")

# Kullanıcı adı yanlış da olsa parola yanlış da olsa AYNI mesaj: hangi kullanıcı
# adlarının kayıtlı olduğu dışarıdan öğrenilemez.
_GIRIS_HATASI = "Kullanıcı adı veya parola hatalı"


def token_olustur(kullanici: Kullanici):
    return create_access_token(
        identity=str(kullanici.id),
        additional_claims={
            "rol": kullanici.rol,
            "misafir_id": kullanici.misafir_id,
            "personel_id": kullanici.personel_id,
        },
    )


def misafir_kaydet(kullanici_adi, sifre, ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi):
    """
    Misafir ve ona bağlı 'misafir' rolündeki kullanıcı hesabını TEK transaction'da
    oluşturur. Örneğin kullanıcı adı alınmışsa misafir kaydı da geri alınır;
    hesabı olmayan yarım bir misafir kaydı kalmaz.
    """
    sifre_hash = generate_password_hash(sifre)
    with transaction() as cur:
        misafir = misafir_repository.ekle(cur, ad, soyad, tc_pasaport_no, telefon, eposta, dogum_tarihi)
        kullanici = kullanici_repository.ekle(cur, kullanici_adi, sifre_hash, "misafir", misafir_id=misafir.id)
    return kullanici, misafir


def giris_yap(kullanici_adi, sifre):
    """Bilgiler doğruysa (Kullanici, token) döndürür; değilse 401 / 403."""
    with transaction() as cur:
        bilgi = kullanici_repository.giris_bilgisi(cur, kullanici_adi)

    if bilgi is None:
        check_password_hash(_SAHTE_HASH, sifre)
        raise ApiHatasi(_GIRIS_HATASI, durum=401, kod="giris_basarisiz")
    if not check_password_hash(bilgi["sifre_hash"], sifre):
        raise ApiHatasi(_GIRIS_HATASI, durum=401, kod="giris_basarisiz")
    if bilgi["personel_aktif"] is False:
        raise ApiHatasi("Hesabınız pasif durumda, lütfen yöneticiyle görüşün", durum=403, kod="hesap_pasif")

    kullanici = Kullanici.satirdan(bilgi)
    return kullanici, token_olustur(kullanici)


def kullanici_bilgisi(kullanici_id):
    """Token sahibinin güncel hesap bilgisi (+ misafirse misafir kaydı)."""
    with transaction() as cur:
        kullanici = kullanici_repository.id_ile_bul(cur, kullanici_id)
        if kullanici is None:
            raise ApiHatasi("Hesap bulunamadı", durum=401, kod="gecersiz_token")
        misafir = misafir_repository.id_ile_bul(cur, kullanici.misafir_id) if kullanici.misafir_id else None
    return kullanici, misafir
