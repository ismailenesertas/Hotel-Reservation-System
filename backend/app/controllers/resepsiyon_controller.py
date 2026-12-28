"""
Resepsiyon uç noktaları (rol: resepsiyon, yonetici).

GET  /api/resepsiyon/bugun[?hareket=giris|cikis]       : vw_bugun_giris_cikis (View 1)
GET  /api/resepsiyon/odalar                            : vw_oda_durumu (View 2)
GET  /api/resepsiyon/rezervasyonlar[?durum=..]         : yaklaşan rezervasyonlar
POST /api/resepsiyon/rezervasyonlar/<id>/onayla        : beklemede -> onayli (+ e-posta bildirimi)
POST /api/resepsiyon/rezervasyonlar/<id>/check-in      : konaklama başlat (trigger 007: oda dolu)
GET  /api/resepsiyon/ek-hizmetler                      : hizmet listesi
GET  /api/resepsiyon/konaklamalar                      : otelde kalanlar (açık konaklamalar)
POST /api/resepsiyon/konaklamalar/<id>/hizmetler       : hesaba ek hizmet yaz
GET  /api/resepsiyon/konaklamalar/<id>/tutar           : sp_konaklama_tutari + hizmet kalemleri
POST /api/resepsiyon/konaklamalar/<id>/check-out       : sp_checkout (TRANSACTION)
GET  /api/resepsiyon/kat-gorevlileri                   : temizlik kaydı için aktif kat görevlileri
POST /api/resepsiyon/odalar/<id>/temizlik              : TemizlikKaydi (trigger 008: temizlikte -> bos)
"""
from flask import Blueprint, jsonify, request

from app.errors import ApiHatasi
from app.services import resepsiyon_service as servis
from app.utils import dogrulama as d
from app.utils.yetki import aktif_kullanici, rol_gerekli

resepsiyon_bp = Blueprint("resepsiyon", __name__, url_prefix="/api/resepsiyon")

PERSONEL = ("resepsiyon", "yonetici")
REZERVASYON_DURUMLARI = ("beklemede", "onayli", "iptal", "tamamlandi")


def _secenek(parametre, gecerli):
    deger = request.args.get(parametre)
    if deger is not None and deger not in gecerli:
        raise ApiHatasi(f"'{parametre}' şunlardan biri olmalı: {', '.join(gecerli)}", durum=400, kod="gecersiz_alan")
    return deger


@resepsiyon_bp.get("/bugun")
@rol_gerekli(*PERSONEL)
def bugun():
    return jsonify(servis.bugunun_hareketleri(_secenek("hareket", ("giris", "cikis")))), 200


@resepsiyon_bp.get("/odalar")
@rol_gerekli(*PERSONEL)
def odalar():
    return jsonify(servis.oda_durumlari()), 200


@resepsiyon_bp.get("/kat-gorevlileri")
@rol_gerekli(*PERSONEL)
def kat_gorevlileri():
    return jsonify(servis.kat_gorevlileri()), 200


@resepsiyon_bp.post("/odalar/<int:oda_id>/temizlik")
@rol_gerekli(*PERSONEL)
def temizlik(oda_id):
    veri = d.json_govdesi()
    d.zorunlu_alanlar(veri, ["personel_id"])
    durum = d.secenek(veri, "durum", servis.TEMIZLIK_DURUMLARI) if "durum" in veri else "temizlendi"
    sonuc = servis.temizlik_kaydet(aktif_kullanici(), oda_id,
                                   personel_id=d.tamsayi(veri, "personel_id", en_az=1), durum=durum)
    return jsonify(sonuc), 201


@resepsiyon_bp.get("/rezervasyonlar")
@rol_gerekli(*PERSONEL)
def rezervasyonlar():
    return jsonify(servis.yaklasan_rezervasyonlar(_secenek("durum", REZERVASYON_DURUMLARI))), 200


@resepsiyon_bp.post("/rezervasyonlar/<int:rezervasyon_id>/onayla")
@rol_gerekli(*PERSONEL)
def onayla(rezervasyon_id):
    rezervasyon, bildirim = servis.onayla(aktif_kullanici(), rezervasyon_id)
    return jsonify({"rezervasyon": rezervasyon.sozluk(), "eposta_bildirimi": bildirim}), 200


@resepsiyon_bp.post("/rezervasyonlar/<int:rezervasyon_id>/check-in")
@rol_gerekli(*PERSONEL)
def check_in(rezervasyon_id):
    konaklama, bildirim = servis.check_in(aktif_kullanici(), rezervasyon_id)
    return jsonify({"konaklama": konaklama.sozluk(), "eposta_bildirimi": bildirim}), 201


@resepsiyon_bp.get("/ek-hizmetler")
@rol_gerekli(*PERSONEL)
def ek_hizmetler():
    return jsonify([h.sozluk() for h in servis.ek_hizmetler()]), 200


@resepsiyon_bp.get("/konaklamalar")
@rol_gerekli(*PERSONEL)
def acik_konaklamalar():
    return jsonify(servis.acik_konaklamalar()), 200


@resepsiyon_bp.post("/konaklamalar/<int:konaklama_id>/hizmetler")
@rol_gerekli(*PERSONEL)
def hizmet_ekle(konaklama_id):
    veri = d.json_govdesi()
    d.zorunlu_alanlar(veri, ["hizmet_id"])
    kalem = servis.hizmet_ekle(
        aktif_kullanici(), konaklama_id,
        hizmet_id=d.tamsayi(veri, "hizmet_id", en_az=1),
        adet=d.tamsayi(veri, "adet", en_az=1, en_fazla=100, zorunlu=False) or 1,
    )
    return jsonify({"hizmet": kalem}), 201


@resepsiyon_bp.get("/konaklamalar/<int:konaklama_id>/tutar")
@rol_gerekli(*PERSONEL)
def tutar(konaklama_id):
    return jsonify(servis.hesap_dokumu(konaklama_id)), 200


@resepsiyon_bp.post("/konaklamalar/<int:konaklama_id>/check-out")
@rol_gerekli(*PERSONEL)
def check_out(konaklama_id):
    veri = d.json_govdesi()
    d.zorunlu_alanlar(veri, ["odeme_turu"])
    # Değer (nakit/kart) bilerek burada değil, veritabanındaki CHECK kısıtında denetlenir;
    # geçersiz değer sp_checkout'u yarıda keser ve tüm adımlar ROLLBACK olur.
    return jsonify(servis.check_out(aktif_kullanici(), konaklama_id, str(veri["odeme_turu"]).strip())), 200
