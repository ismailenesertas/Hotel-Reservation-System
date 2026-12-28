"""
Misafir uç noktaları (rol: misafir). Misafir kimliği token'dan alınır;
misafir yalnızca kendi kayıtlarını görebilir ve değiştirebilir.

POST /api/rezervasyonlar                 : rezervasyon oluştur -> 201
GET  /api/rezervasyonlar/benim           : rezervasyonlarım (+ tahmini tutar)
POST /api/rezervasyonlar/<id>/iptal      : rezervasyonumu iptal et
GET  /api/konaklamalar/benim             : konaklamalarım (+ sp_konaklama_tutari dökümü)
"""
from flask import Blueprint, jsonify

from app.services import konaklama_service, rezervasyon_service
from app.utils import dogrulama as d
from app.utils.yetki import aktif_kullanici, rol_gerekli

misafir_bp = Blueprint("misafir", __name__, url_prefix="/api")


@misafir_bp.post("/rezervasyonlar")
@rol_gerekli("misafir")
def rezervasyon_olustur():
    veri = d.json_govdesi()
    d.zorunlu_alanlar(veri, ["oda_id", "giris_tarihi", "cikis_tarihi", "kisi_sayisi"])
    rezervasyon, tutar, bildirim = rezervasyon_service.olustur(
        aktif_kullanici(),
        oda_id=d.tamsayi(veri, "oda_id", en_az=1),
        giris_tarihi=d.tarih(veri, "giris_tarihi"),
        cikis_tarihi=d.tarih(veri, "cikis_tarihi"),
        kisi_sayisi=d.tamsayi(veri, "kisi_sayisi", en_az=1),
    )
    return jsonify({"rezervasyon": rezervasyon.sozluk(), "tahmini_tutar": tutar,
                    "eposta_bildirimi": bildirim}), 201


@misafir_bp.get("/rezervasyonlar/benim")
@rol_gerekli("misafir")
def rezervasyonlarim():
    return jsonify(rezervasyon_service.misafirin_rezervasyonlari(aktif_kullanici()["misafir_id"])), 200


@misafir_bp.post("/rezervasyonlar/<int:rezervasyon_id>/iptal")
@rol_gerekli("misafir")
def rezervasyon_iptal(rezervasyon_id):
    rezervasyon, bildirim = rezervasyon_service.iptal_et(aktif_kullanici(), rezervasyon_id)
    return jsonify({"rezervasyon": rezervasyon.sozluk(), "eposta_bildirimi": bildirim}), 200


@misafir_bp.get("/konaklamalar/benim")
@rol_gerekli("misafir")
def konaklamalarim():
    return jsonify(konaklama_service.misafirin_konaklamalari(aktif_kullanici()["misafir_id"])), 200
