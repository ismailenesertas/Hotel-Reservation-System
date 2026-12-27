"""
Teslim edilecek Swagger (OpenAPI 3) koleksiyonunu üretir: swagger/Otel_API_swagger.json

Kaynak app/api_dokumani.yaml dosyasıdır; JSON elle düzenlenmez. Uygulama içindeki
Swagger arayüzü tanımı kendi sunucusundan aldığı için adres içermez; dosya dışarıda
(Swagger Editor, Postman) açılacağından yerel sunucu adresi burada eklenir.

Kullanım (backend klasöründe):
    ..\\.venv\\Scripts\\python -m scripts.swagger_disa_aktar
"""
import json
from pathlib import Path

from app.utils.swagger import api_tanimi

HEDEF = Path(__file__).resolve().parents[2] / "swagger" / "Otel_API_swagger.json"
SUNUCULAR = [{"url": "http://127.0.0.1:5000", "description": "Yerel sunucu (backend/run.py)"}]


def koleksiyon():
    return {**api_tanimi(), "servers": SUNUCULAR}


def main():
    HEDEF.parent.mkdir(exist_ok=True)
    metin = json.dumps(koleksiyon(), ensure_ascii=False, indent=2) + "\n"
    HEDEF.write_text(metin, encoding="utf-8")
    print(f"Yazıldı: {HEDEF}")


if __name__ == "__main__":
    main()
