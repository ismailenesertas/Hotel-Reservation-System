"""
E-posta bildirimi (şartname ek puanı: rezervasyon onayında misafire e-posta).

- Ayarlar backend/.env'deki SMTP_* değişkenlerinden okunur; SMTP_HOST boşsa bildirim
  kapalıdır ve uygulama eskisi gibi çalışır. Ek paket gerekmez (smtplib standarttır).
- Gönderim ayrı bir iş parçacığında (thread) yapılır: yavaş veya kapalı bir e-posta
  sunucusu resepsiyonu bekletmez, onayı da bozmaz; hata yalnızca loga yazılır.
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

        with smtplib.SMTP(ayar["SMTP_HOST"], ayar["SMTP_PORT"], timeout=ZAMAN_ASIMI) as sunucu:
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


def rezervasyon_onayi_gonder(b):
    """b: rezervasyon_repository.bildirim_bilgisi() sonucu."""
    tutar = f"{b['tutar']:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")   # 1.234,50
    metin = (
        f"Sayın {b['ad']} {b['soyad']},\n\n"
        f"{b['id']} numaralı rezervasyonunuz onaylandı.\n\n"
        f"Oda          : {b['oda_no']} ({b['tip_adi']})\n"
        f"Giriş        : {b['giris_tarihi']:%d.%m.%Y}\n"
        f"Çıkış        : {b['cikis_tarihi']:%d.%m.%Y}\n"
        f"Kişi sayısı  : {b['kisi_sayisi']}\n"
        f"Oda tutarı   : {tutar} TL (ek hizmetler hariç)\n\n"
        "Sizi ağırlamaktan mutluluk duyacağız.\n"
    )
    return gonder(b["eposta"], f"Rezervasyonunuz onaylandı (#{b['id']})", metin, f"rezervasyon {b['id']}")
