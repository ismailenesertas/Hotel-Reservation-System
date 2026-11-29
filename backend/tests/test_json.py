"""utils/json_saglayici.py: API'nin JSON çıktı biçimi."""
import json
from datetime import date, datetime
from decimal import Decimal


def test_json_tarih_iso_ve_para_sayi(app):
    with app.app_context():
        metin = app.json.dumps({"t": date(2026, 12, 1), "z": datetime(2026, 12, 1, 14, 30),
                                "tutar": Decimal("3900.00"), "ad": "Çağrı"})
    assert json.loads(metin) == {"t": "2026-12-01", "z": "2026-12-01T14:30:00", "tutar": 3900.0, "ad": "Çağrı"}
    assert "Çağrı" in metin   # Ç gibi kaçış dizisi değil
