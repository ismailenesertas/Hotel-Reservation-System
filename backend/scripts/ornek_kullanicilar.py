"""
Örnek (demo) kullanıcı hesaplarını oluşturur.

Hesaplar örnek verideki (database/seed.sql) kişilere bağlanır:
    yonetici              -> ilk 'yonetici' görevli personel
    resepsiyon1, resepsiyon2 -> ilk iki 'resepsiyon' görevli personel
    misafir01 ... misafir05  -> misafir01@example.com ... misafir05@example.com

Parola sırasıyla --sifre argümanından, ORNEK_SIFRE ortam değişkeninden alınır ya da
sorulur; koda/repoya parola YAZILMAZ.
Bütün hesaplar aynı parolayı kullanır (yalnızca yerel demo içindir).
Var olan kullanıcı adları ve zaten hesabı olan kişiler atlanır: betiği tekrar
çalıştırmak güvenlidir. Tüm hesaplar tek transaction'da eklenir.

Kullanım (backend klasöründe):
    ..\\.venv\\Scripts\\python -m scripts.ornek_kullanicilar
    ..\\.venv\\Scripts\\python -m scripts.ornek_kullanicilar --sifre "<en az 8 karakter>"
"""
import argparse
import getpass
import os
import sys

from werkzeug.security import generate_password_hash

from app.repositories import kullanici_repository

# (kullanıcı adı, rol, kaynak tablo, kaynağı bulan sorgu)
ORNEK_HESAPLAR = [
    ("yonetici", "yonetici", "personel",
     "SELECT id FROM Personel WHERE gorev = 'yonetici' AND aktif ORDER BY id LIMIT 1 OFFSET 0"),
    ("resepsiyon1", "resepsiyon", "personel",
     "SELECT id FROM Personel WHERE gorev = 'resepsiyon' AND aktif ORDER BY id LIMIT 1 OFFSET 0"),
    ("resepsiyon2", "resepsiyon", "personel",
     "SELECT id FROM Personel WHERE gorev = 'resepsiyon' AND aktif ORDER BY id LIMIT 1 OFFSET 1"),
] + [
    (f"misafir{i:02d}", "misafir", "misafir",
     f"SELECT id FROM Misafir WHERE eposta = 'misafir{i:02d}@example.com'")
    for i in range(1, 6)
]


def ornek_kullanicilari_olustur(cur, sifre):
    """Hesapları ekler; her hesap için (kullanici_adi, rol, durum) döndürür."""
    sonuc = []
    for kullanici_adi, rol, kaynak, sorgu in ORNEK_HESAPLAR:
        cur.execute("SELECT 1 FROM Kullanici WHERE kullanici_adi = %s", (kullanici_adi,))
        if cur.fetchone():
            sonuc.append((kullanici_adi, rol, "zaten var"))
            continue

        cur.execute(sorgu)
        satir = cur.fetchone()
        if satir is None:
            sonuc.append((kullanici_adi, rol, "bağlanacak kişi yok (seed.sql yüklü mü?)"))
            continue

        sutun = "misafir_id" if kaynak == "misafir" else "personel_id"
        cur.execute(f"SELECT 1 FROM Kullanici WHERE {sutun} = %s", (satir["id"],))
        if cur.fetchone():
            sonuc.append((kullanici_adi, rol, "bu kişinin zaten hesabı var"))
            continue

        kullanici_repository.ekle(
            cur, kullanici_adi, generate_password_hash(sifre), rol,
            **{sutun: satir["id"]},
        )
        sonuc.append((kullanici_adi, rol, "eklendi"))
    return sonuc


def _gizli_giris_destekleniyor():
    """
    getpass, Windows'ta gerçek bir konsol yoksa (ör. VS Code'daki Git Bash terminali)
    tuşları okuyamayıp takılabilir. Böyle terminallerde görünür girişe geçilir.
    """
    return sys.stdin.isatty() and "MSYSTEM" not in os.environ


def _sor(istem):
    if _gizli_giris_destekleniyor():
        return getpass.getpass(istem)
    return input(istem + "(yazdığınız görünecek) ")


def _parola_al(arguman):
    if arguman is not None:
        return arguman
    if os.getenv("ORNEK_SIFRE"):
        return os.environ["ORNEK_SIFRE"]
    print("Not: parola yazarken ekranda karakter görünmeyebilir; yazıp Enter'a basın.")
    sifre = _sor("Örnek hesapların parolası (en az 8 karakter): ")
    if _sor("Parola (tekrar): ") != sifre:
        sys.exit("Parolalar eşleşmiyor, hiçbir şey yapılmadı.")
    return sifre


def main():
    parser = argparse.ArgumentParser(description="Örnek (demo) kullanıcı hesaplarını oluşturur.")
    parser.add_argument("--sifre", help="Tüm örnek hesapların parolası (verilmezse sorulur)")
    args = parser.parse_args()

    sifre = _parola_al(args.sifre)
    if len(sifre) < 8:
        sys.exit("Parola en az 8 karakter olmalı, hiçbir şey yapılmadı.")

    from app import create_app
    from app.utils.db import transaction

    app = create_app()
    with app.app_context():
        print(f"Veritabanı: {app.config['DB_NAME']}")
        with transaction() as cur:
            sonuc = ornek_kullanicilari_olustur(cur, sifre)

    for kullanici_adi, rol, durum in sonuc:
        print(f"  {kullanici_adi:<12} {rol:<11} {durum}")


if __name__ == "__main__":
    main()
