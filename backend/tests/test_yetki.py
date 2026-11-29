"""utils/yetki.py: JWT doğrulama ve rol bazlı yetkilendirme."""
from datetime import timedelta

import pytest

from app.utils.yetki import rol_gerekli


def test_token_yoksa_401(client):
    r = client.get("/_test/sadece-yonetici")
    assert r.status_code == 401
    assert r.get_json()["hata"]["kod"] == "kimlik_dogrulama_gerekli"


def test_gecersiz_token_401(client):
    r = client.get("/_test/sadece-yonetici", headers={"Authorization": "Bearer bozuk.token.degeri"})
    assert r.status_code == 401
    assert r.get_json()["hata"]["kod"] == "gecersiz_token"


def test_baska_anahtarla_imzalanmis_token_401(client):
    # Doğru biçimde ama farklı gizli anahtarla imzalanmış (sahte) token
    import jwt as pyjwt
    sahte = pyjwt.encode({"sub": "1", "rol": "yonetici", "type": "access", "fresh": False,
                          "jti": "x", "nbf": 0, "iat": 0, "exp": 4102444800},
                         "saldirganin-bildigi-baska-bir-gizli-anahtar", algorithm="HS256")
    r = client.get("/_test/sadece-yonetici", headers={"Authorization": f"Bearer {sahte}"})
    assert r.status_code == 401
    assert r.get_json()["hata"]["kod"] == "gecersiz_token"


def test_suresi_dolmus_token_401(client, token_baslik):
    r = client.get("/_test/sadece-yonetici",
                   headers=token_baslik("yonetici", expires_delta=timedelta(seconds=-1)))
    assert r.status_code == 401
    assert r.get_json()["hata"]["kod"] == "token_suresi_doldu"


@pytest.mark.parametrize("rol", ["misafir", "resepsiyon"])
def test_yetkisiz_rol_403(client, token_baslik, rol):
    r = client.get("/_test/sadece-yonetici", headers=token_baslik(rol))
    assert r.status_code == 403
    assert r.get_json()["hata"] == {"kod": "yetkisiz", "mesaj": "Bu işlem için yetkiniz yok"}


def test_dogru_rol_ve_token_bilgisi(client, token_baslik):
    r = client.get("/_test/sadece-yonetici", headers=token_baslik("yonetici", kullanici_id=7, personel_id=3))
    assert r.status_code == 200
    assert r.get_json()["kullanici"] == {"id": 7, "rol": "yonetici", "misafir_id": None, "personel_id": 3}


@pytest.mark.parametrize("rol,beklenen", [("resepsiyon", 200), ("yonetici", 200), ("misafir", 403)])
def test_birden_fazla_rol(client, token_baslik, rol, beklenen):
    assert client.get("/_test/personel", headers=token_baslik(rol)).status_code == beklenen


def test_bilinmeyen_rol_tanimi_hata_verir():
    with pytest.raises(ValueError):
        rol_gerekli("admin")
    with pytest.raises(ValueError):
        rol_gerekli()
