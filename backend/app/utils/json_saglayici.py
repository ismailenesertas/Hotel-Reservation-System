"""
JSON çıktı biçimi.

Flask varsayılan olarak tarihleri 'Tue, 01 Dec 2026 00:00:00 GMT' biçiminde ve
Decimal (NUMERIC) değerleri metin olarak yazar. API'de:
  - date / datetime -> ISO 8601 ('2026-12-01', '2026-12-01T14:30:00')
  - Decimal (para)   -> sayı (3900.0)
"""
from datetime import date, datetime
from decimal import Decimal

from flask.json.provider import DefaultJSONProvider


class OtelJSONSaglayici(DefaultJSONProvider):
    ensure_ascii = False   # Türkçe karakterler ç yerine ç olarak yazılsın

    @staticmethod
    def default(o):
        if isinstance(o, (datetime, date)):
            return o.isoformat()
        if isinstance(o, Decimal):
            return float(o)
        return DefaultJSONProvider.default(o)
