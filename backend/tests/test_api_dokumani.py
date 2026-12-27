"""
Swagger / OpenAPI tanımı ile gerçek rotaların birebir uyumu.

Yeni bir uç nokta eklenip dokümana yazılmazsa (ya da dokümandaki bir adres
koddan silinirse) bu test başarısız olur: dokümantasyon koddan kopamaz.
"""
import json
import re

from app.utils.swagger import api_tanimi
from scripts.swagger_disa_aktar import HEDEF, koleksiyon

YONTEMLER = {"GET", "POST", "PUT", "DELETE", "PATCH"}


def _koddaki_uc_noktalar(app):
    uc = set()
    for kural in app.url_map.iter_rules():
        if not kural.rule.startswith("/api/"):
            continue                                   # /_test, /apidocs, /static hariç
        adres = re.sub(r"<(?:[^:<>]+:)?([^<>]+)>", r"{\1}", kural.rule)   # <int:id> -> {id}
        for yontem in kural.methods & YONTEMLER:
            uc.add((yontem, adres))
    return uc


def _dokumandaki_uc_noktalar():
    return {(yontem.upper(), adres)
            for adres, islemler in api_tanimi()["paths"].items()
            for yontem in islemler if yontem.upper() in YONTEMLER}


def test_dokuman_ve_kod_ayni_uc_noktalari_icerir(app):
    kod, dokuman = _koddaki_uc_noktalar(app), _dokumandaki_uc_noktalar()
    assert kod - dokuman == set(), f"Dokümanda eksik: {sorted(kod - dokuman)}"
    assert dokuman - kod == set(), f"Kodda olmayan: {sorted(dokuman - kod)}"


def test_tum_ref_baglantilari_tanimli():
    tanim = api_tanimi()
    metin = str(tanim)
    for ref in set(re.findall(r"#/components/(\w+)/(\w+)", metin)):
        assert ref[1] in tanim["components"][ref[0]], f"Tanımsız $ref: {ref}"


def test_swagger_arayuzu_ve_tanim_sunuluyor(client):
    assert client.get("/apidocs/").status_code == 200
    r = client.get("/apispec_1.json")
    assert r.status_code == 200
    spec = r.get_json()
    assert spec["openapi"] == "3.0.3"
    assert "/api/resepsiyon/konaklamalar/{konaklama_id}/check-out" in spec["paths"]
    assert spec["components"]["securitySchemes"]["bearerAuth"]["scheme"] == "bearer"


def test_teslim_edilen_swagger_koleksiyonu_guncel():
    """swagger/Otel_API_swagger.json, YAML tanımı değişince yeniden üretilmelidir."""
    dosya = json.loads(HEDEF.read_text(encoding="utf-8"))
    assert dosya == koleksiyon(), \
        "Koleksiyon eski; backend klasöründe: python -m scripts.swagger_disa_aktar"
