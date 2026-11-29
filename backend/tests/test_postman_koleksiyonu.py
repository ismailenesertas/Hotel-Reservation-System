"""postman/ koleksiyonundaki her isteğin gerçek bir uç noktaya karşılık geldiği."""
import json
import re
from pathlib import Path

KOLEKSIYON = Path(__file__).resolve().parents[2] / "postman" / "Otel_API.postman_collection.json"


def _istekler(ogeler):
    for oge in ogeler:
        if "item" in oge:
            yield from _istekler(oge["item"])
        else:
            yield oge


def _rota_desenleri(app):
    desenler = []
    for kural in app.url_map.iter_rules():
        if kural.rule.startswith("/api/"):
            desen = "^" + re.sub(r"<[^>]+>", r"[^/]+", kural.rule) + "$"
            desenler.append((re.compile(desen), kural.methods))
    return desenler


def test_koleksiyon_gecerli_json_ve_v21():
    koleksiyon = json.loads(KOLEKSIYON.read_text(encoding="utf-8"))
    assert koleksiyon["info"]["schema"].endswith("/v2.1.0/collection.json")
    assert len(list(_istekler(koleksiyon["item"]))) >= 40


def test_her_istek_var_olan_bir_uc_noktaya_gider(app):
    koleksiyon = json.loads(KOLEKSIYON.read_text(encoding="utf-8"))
    desenler = _rota_desenleri(app)
    for istek in _istekler(koleksiyon["item"]):
        yontem = istek["request"]["method"]
        yol = "/" + "/".join(istek["request"]["url"]["path"])
        yol = re.sub(r"\{\{[^}]+\}\}", "1", yol)          # {{rezervasyon_id}} -> 1
        assert any(d.match(yol) and yontem in m for d, m in desenler), \
            f"Koleksiyondaki '{istek['name']}' isteği için uç nokta yok: {yontem} {yol}"
