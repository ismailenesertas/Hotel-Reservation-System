"""
Yönetici uç noktaları (rol: yonetici).

Her kaynak için (oda-tipleri, odalar, sezon-fiyatlari, ek-hizmetler, personel):
    GET    /api/yonetici/<kaynak>          : liste
    GET    /api/yonetici/<kaynak>/<id>     : tek kayıt
    POST   /api/yonetici/<kaynak>          : ekle      -> 201
    PUT    /api/yonetici/<kaynak>/<id>     : güncelle (kaydın tamamı)
    DELETE /api/yonetici/<kaynak>/<id>     : sil       -> 204

Raporlar:
    GET /api/yonetici/raporlar/aylik?yil=2026&ay=11   : sp_aylik_rapor (SP 3)
    GET /api/yonetici/raporlar/yillik?yil=2026        : 12 ay için sp_aylik_rapor (grafik serisi)
"""
from datetime import date

from flask import Blueprint, jsonify, request

from app.services import yonetici_service as servis
from app.utils import dogrulama as d
from app.utils.yetki import aktif_kullanici, rol_gerekli

yonetici_bp = Blueprint("yonetici", __name__, url_prefix="/api/yonetici")
yonetici = rol_gerekli("yonetici")


def _crud_rotalari_ekle(kaynak):
    """Bir kaynak için beş CRUD rotasını kaydeder (her kaynakta aynı kalıp)."""

    def listele():
        return jsonify(servis.listele(kaynak)), 200

    def getir(kayit_id):
        return jsonify(servis.getir(kaynak, kayit_id)), 200

    def ekle():
        return jsonify(servis.ekle(aktif_kullanici(), kaynak, d.json_govdesi())), 201

    def guncelle(kayit_id):
        return jsonify(servis.guncelle(aktif_kullanici(), kaynak, kayit_id, d.json_govdesi())), 200

    def sil(kayit_id):
        servis.sil(aktif_kullanici(), kaynak, kayit_id)
        return "", 204

    adres = f"/{kaynak}"
    ad = kaynak.replace("-", "_")
    yonetici_bp.add_url_rule(adres, f"{ad}_listele", yonetici(listele), methods=["GET"])
    yonetici_bp.add_url_rule(adres, f"{ad}_ekle", yonetici(ekle), methods=["POST"])
    yonetici_bp.add_url_rule(f"{adres}/<int:kayit_id>", f"{ad}_getir", yonetici(getir), methods=["GET"])
    yonetici_bp.add_url_rule(f"{adres}/<int:kayit_id>", f"{ad}_guncelle", yonetici(guncelle), methods=["PUT"])
    yonetici_bp.add_url_rule(f"{adres}/<int:kayit_id>", f"{ad}_sil", yonetici(sil), methods=["DELETE"])


for _kaynak in servis.KAYNAKLAR:
    _crud_rotalari_ekle(_kaynak)


@yonetici_bp.get("/raporlar/aylik")
@yonetici
def aylik_rapor():
    bugun = date.today()
    parametreler = request.args.to_dict()
    yil = d.tamsayi(parametreler, "yil", zorunlu=False) or bugun.year
    ay = d.tamsayi(parametreler, "ay", zorunlu=False) or bugun.month
    # Ay/yıl aralığı prosedürde denetlenir (22023 -> 400)
    return jsonify(servis.aylik_rapor(yil, ay)), 200


@yonetici_bp.get("/raporlar/yillik")
@yonetici
def yillik_rapor():
    parametreler = request.args.to_dict()
    yil = d.tamsayi(parametreler, "yil", zorunlu=False) or date.today().year
    return jsonify(servis.yillik_rapor(yil)), 200
