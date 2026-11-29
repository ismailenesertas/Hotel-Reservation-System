"""Kullanıcı / misafir repository'leri ve entity'ler."""
from datetime import date, datetime

from app.repositories import kullanici_repository, misafir_repository


def test_misafir_ekle_ve_bul(cur):
    m = misafir_repository.ekle(cur, "Ayşe", "Test", "PYR00001", "0532", "pyr1@example.com", date(1990, 5, 1))
    assert m.id and m.ad == "Ayşe" and m.dogum_tarihi == date(1990, 5, 1)
    assert isinstance(m.kayit_tarihi, datetime)
    assert misafir_repository.id_ile_bul(cur, m.id) == m
    assert misafir_repository.id_ile_bul(cur, -1) is None


def test_kullanici_ekle_bul_ve_hash_entityde_yok(cur):
    m = misafir_repository.ekle(cur, "Ali", "Test", "PYR00002", "0532", "pyr2@example.com", date(1990, 1, 1))
    k = kullanici_repository.ekle(cur, "pyr_ali", "HASH-DEGERI", "misafir", misafir_id=m.id)
    assert k.sozluk() == {"id": k.id, "kullanici_adi": "pyr_ali", "rol": "misafir",
                          "misafir_id": m.id, "personel_id": None}
    assert "sifre_hash" not in k.sozluk()
    assert kullanici_repository.id_ile_bul(cur, k.id) == k


def test_giris_bilgisi_hash_ve_personel_aktifligi(cur):
    cur.execute("INSERT INTO Personel (ad, soyad, gorev, aktif) VALUES ('P', 'Test', 'resepsiyon', false) RETURNING id")
    personel_id = cur.fetchone()["id"]
    kullanici_repository.ekle(cur, "pyr_resepsiyon", "HASH", "resepsiyon", personel_id=personel_id)

    bilgi = kullanici_repository.giris_bilgisi(cur, "pyr_resepsiyon")
    assert bilgi["sifre_hash"] == "HASH"
    assert bilgi["personel_aktif"] is False
    assert kullanici_repository.giris_bilgisi(cur, "olmayan_kullanici") is None
