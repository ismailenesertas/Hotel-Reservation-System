"""
Kimlik doğrulama uç noktaları.

POST /api/auth/kayit  : misafir kaydı (herkese açık) -> 201 + token
POST /api/auth/giris  : giriş (herkese açık)         -> 200 + token
GET  /api/auth/ben    : giriş yapmış kullanıcının bilgisi (token gerekli)
"""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from app.services import auth_service
from app.utils import dogrulama as d
from app.utils.yetki import aktif_kullanici

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

KAYIT_ALANLARI = ["kullanici_adi", "sifre", "ad", "soyad", "tc_pasaport_no", "telefon", "eposta", "dogum_tarihi"]


def _oturum_yaniti(kullanici, token, misafir=None):
    govde = {"access_token": token, "token_type": "Bearer", "kullanici": kullanici.sozluk()}
    if misafir is not None:
        govde["misafir"] = misafir.sozluk()
    return govde


@auth_bp.post("/kayit")
def kayit():
    veri = d.json_govdesi()
    d.zorunlu_alanlar(veri, KAYIT_ALANLARI)
    kullanici, misafir = auth_service.misafir_kaydet(
        kullanici_adi=d.kullanici_adi(veri),
        sifre=d.sifre(veri),
        ad=d.metin(veri, "ad", 50),
        soyad=d.metin(veri, "soyad", 50),
        tc_pasaport_no=d.metin(veri, "tc_pasaport_no", 30),
        telefon=d.metin(veri, "telefon", 20),
        eposta=d.eposta(veri),
        dogum_tarihi=d.tarih(veri, "dogum_tarihi", gelecek_olabilir=False),
    )
    token = auth_service.token_olustur(kullanici)
    return jsonify(_oturum_yaniti(kullanici, token, misafir)), 201


@auth_bp.post("/giris")
def giris():
    veri = d.json_govdesi()
    d.zorunlu_alanlar(veri, ["kullanici_adi", "sifre"])
    kullanici, token = auth_service.giris_yap(str(veri["kullanici_adi"]).strip(), str(veri["sifre"]))
    return jsonify(_oturum_yaniti(kullanici, token)), 200


@auth_bp.get("/ben")
@jwt_required()
def ben():
    kullanici, misafir = auth_service.kullanici_bilgisi(aktif_kullanici()["id"])
    govde = {"kullanici": kullanici.sozluk()}
    if misafir is not None:
        govde["misafir"] = misafir.sozluk()
    return jsonify(govde), 200
