"""
Misafire e-posta bildirimleri (şartname ek puanı: rezervasyon onayında e-posta).

Bildirim gönderilen olaylar: rezervasyon alındı, onaylandı, iptal edildi, check-in, check-out.

- Ayarlar backend/.env'deki SMTP_* değişkenlerinden okunur; SMTP_HOST boşsa bildirim
  kapalıdır ve uygulama eskisi gibi çalışır. Ek paket gerekmez (smtplib standarttır).
- Gönderim ayrı bir iş parçacığında (thread) yapılır: yavaş veya kapalı bir e-posta
  sunucusu isteği bekletmez, işlemi de bozmaz; hata yalnızca loga yazılır.
- Çağıran taraf bu modülü COMMIT'ten SONRA kullanır: geri alınan bir işlem için
  misafire e-posta gitmez.
"""
import smtplib
import ssl
import threading
from email.message import EmailMessage

from flask import current_app

ZAMAN_ASIMI = 15   # saniye
YEREL_SUNUCULAR = ("127.0.0.1", "localhost")
# Örnek verideki misafirlerin adresleri; gerçek bir sunucuya gönderilirse geri döner
ORNEK_ALAN_ADLARI = ("example.com", "example.org", "example.net")

GONDERILIYOR, KAPALI, ORNEK_ADRES = "gonderiliyor", "kapali", "ornek_adres"


def _gonder(ayar, alici, konu, metin, log, referans):
    try:
        mesaj = EmailMessage()   # başlıklarda satır sonu kabul etmez (başlık enjeksiyonuna karşı)
        mesaj["Subject"] = konu
        mesaj["From"] = ayar["SMTP_GONDEREN"]
        mesaj["To"] = alici
        mesaj.set_content(metin)

        with smtplib.SMTP(ayar["SMTP_HOST"], ayar["SMTP_PORT"], timeout=ZAMAN_ASIMI,
                          local_hostname="localhost") as sunucu:
            if ayar["SMTP_TLS"]:
                sunucu.starttls(context=ssl.create_default_context())
            if ayar["SMTP_KULLANICI"]:
                sunucu.login(ayar["SMTP_KULLANICI"], ayar["SMTP_SIFRE"])
            sunucu.send_message(mesaj)
    except Exception as hata:   # bildirim hatası asıl işlemi etkilemez
        # Kişisel veri (adres) loga yazılmaz; hata metni adres içerebildiği için yalnızca türü yazılır
        log.warning("E-posta gönderilemedi (%s): %s", referans, type(hata).__name__)


def gonder(alici, konu, metin, referans):
    """E-postayı arka planda gönderir; durumu ('gonderiliyor' | 'kapali' | 'ornek_adres') döndürür."""
    ayar = {ad: current_app.config[ad] for ad in
            ("SMTP_HOST", "SMTP_PORT", "SMTP_TLS", "SMTP_KULLANICI", "SMTP_SIFRE", "SMTP_GONDEREN")}
    if not ayar["SMTP_HOST"]:
        return KAPALI
    if ayar["SMTP_HOST"] not in YEREL_SUNUCULAR and alici.lower().endswith(
            tuple("@" + alan for alan in ORNEK_ALAN_ADLARI)):
        return ORNEK_ADRES
    threading.Thread(target=_gonder, args=(ayar, alici, konu, metin, current_app.logger, referans)).start()
    return GONDERILIYOR


def _para(deger):
    """1234.5 -> '1.234,50 TL'"""
    return f"{deger:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".") + " TL"


def _rezervasyon_gonder(b, baslik, giris, kapanis, ek_satirlar=()):
    """b: rezervasyon_repository.bildirim_bilgisi() sonucu."""
    satirlar = [
        ("Oda", f"{b['oda_no']} ({b['tip_adi']})"),
        ("Giriş", f"{b['giris_tarihi']:%d.%m.%Y}"),
        ("Çıkış", f"{b['cikis_tarihi']:%d.%m.%Y}"),
        ("Kişi sayısı", b["kisi_sayisi"]),
        *ek_satirlar,
    ]
    metin = "\n".join([
        f"Sayın {b['ad']} {b['soyad']},", "", giris, "",
        *(f"{ad:<13}: {deger}" for ad, deger in satirlar), "", kapanis, "",
    ])
    return gonder(b["eposta"], f"{baslik} (#{b['id']})", metin, f"rezervasyon {b['id']}")


def rezervasyon_alindi(b):
    return _rezervasyon_gonder(
        b, "Rezervasyonunuz alındı", f"{b['id']} numaralı rezervasyonunuz alındı ve onay bekliyor.",
        "Rezervasyonunuz onaylandığında size ayrıca bilgi vereceğiz.",
        [("Oda tutarı", f"{_para(b['tutar'])} (tahmini, ek hizmetler hariç)")])


def rezervasyon_onaylandi(b):
    return _rezervasyon_gonder(
        b, "Rezervasyonunuz onaylandı", f"{b['id']} numaralı rezervasyonunuz onaylandı.",
        "Sizi ağırlamaktan mutluluk duyacağız.",
        [("Oda tutarı", f"{_para(b['tutar'])} (ek hizmetler hariç)")])


def rezervasyon_iptal_edildi(b):
    return _rezervasyon_gonder(
        b, "Rezervasyonunuz iptal edildi", f"{b['id']} numaralı rezervasyonunuz iptal edildi.",
        "Bu işlemi siz yapmadıysanız lütfen otelimizle iletişime geçin.")


def check_in_yapildi(b):
    return _rezervasyon_gonder(
        b, "Otelimize hoş geldiniz", "Giriş (check-in) işleminiz tamamlandı.", "İyi konaklamalar dileriz.")


def check_out_yapildi(b, tutar, alinan, odeme_turu):
    """tutar: sp_konaklama_tutari dökümü; alinan: sp_checkout'un kaydettiği ödeme."""
    return _rezervasyon_gonder(
        b, "Konaklama hesap özetiniz", "Çıkış (check-out) işleminiz tamamlandı. Hesap özetiniz:",
        "Bizi tercih ettiğiniz için teşekkür ederiz.",
        [("Oda tutarı", _para(tutar["oda_tutari"])),
         ("Ek hizmetler", _para(tutar["hizmet_tutari"])),
         ("Toplam", _para(tutar["toplam"])),
         ("Alınan ödeme", f"{_para(alinan)} ({odeme_turu})")])
