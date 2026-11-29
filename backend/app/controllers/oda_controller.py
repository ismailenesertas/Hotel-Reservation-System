"""
Oda arama uç noktaları (herkese açık).

GET /api/oda-tipleri
GET /api/odalar/bos?giris=YYYY-AA-GG&cikis=YYYY-AA-GG[&oda_tipi_id=..][&kisi_sayisi=..]
"""
from flask import Blueprint, jsonify, request

from app.services import oda_service
from app.utils import dogrulama as d

oda_bp = Blueprint("oda", __name__, url_prefix="/api")


@oda_bp.get("/oda-tipleri")
def oda_tipleri():
    return jsonify([t.sozluk() for t in oda_service.oda_tipleri()]), 200


@oda_bp.get("/odalar/bos")
def bos_odalar():
    parametreler = request.args.to_dict()
    d.zorunlu_alanlar(parametreler, ["giris", "cikis"])
    odalar = oda_service.bos_odalari_ara(
        giris=d.tarih(parametreler, "giris"),
        cikis=d.tarih(parametreler, "cikis"),
        oda_tipi_id=d.tamsayi(parametreler, "oda_tipi_id", en_az=1, zorunlu=False),
        kisi_sayisi=d.tamsayi(parametreler, "kisi_sayisi", zorunlu=False),
    )
    return jsonify(odalar), 200
