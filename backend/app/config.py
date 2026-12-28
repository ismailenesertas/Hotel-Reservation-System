"""
Uygulama ayarlarının tek kaynağı.

Tüm ayarlar ortam değişkenlerinden (backend/.env) okunur. Gizli değerlerin
koddaki varsayılanı YOKTUR: eksikse uygulama açık bir hata mesajıyla durur
(fail-fast). Böylece yanlış/eksik yapılandırma sessizce gözden kaçmaz.
"""
import os
from datetime import timedelta

# Değeri mutlaka .env'de verilmesi gereken gizli ayarlar
REQUIRED_SECRETS = ("SECRET_KEY", "JWT_SECRET_KEY", "DB_PASS")


class ConfigError(RuntimeError):
    """Zorunlu bir ortam değişkeni eksik olduğunda fırlatılır."""


def load_config():
    """Ortam değişkenlerinden Flask config sözlüğünü oluşturur."""
    missing = [name for name in REQUIRED_SECRETS if not os.getenv(name)]
    if missing:
        raise ConfigError(
            "Eksik ortam değişkenleri: " + ", ".join(missing)
            + ". backend/.env.example dosyasını backend/.env olarak kopyalayıp doldurun."
        )

    return {
        "SECRET_KEY": os.getenv("SECRET_KEY"),
        "JWT_SECRET_KEY": os.getenv("JWT_SECRET_KEY"),
        # Token geçerlilik süresi (saat); süre dolunca kullanıcı tekrar giriş yapar
        "JWT_ACCESS_TOKEN_EXPIRES": timedelta(hours=int(os.getenv("JWT_SURE_SAAT", "8"))),
        # Gizli olmayan bağlantı ayarları için güvenli varsayılanlar
        # 127.0.0.1: Windows'ta "localhost" önce IPv6'ya (::1) çözülür; Docker portu
        # yalnızca IPv4'e açık olduğu için her bağlantı ~2 sn gecikirdi.
        "DB_HOST": os.getenv("DB_HOST", "127.0.0.1"),
        "DB_PORT": os.getenv("DB_PORT", "5432"),
        "DB_NAME": os.getenv("DB_NAME", "otel_db"),
        "DB_USER": os.getenv("DB_USER", "postgres"),
        "DB_PASS": os.getenv("DB_PASS"),
        # Bağlantı havuzundaki en fazla bağlantı sayısı
        "DB_POOL_MAX": int(os.getenv("DB_POOL_MAX", "10")),
        # E-posta bildirimi (isteğe bağlı): SMTP_HOST boşsa kapalıdır
        "SMTP_HOST": os.getenv("SMTP_HOST", "").strip(),
        "SMTP_PORT": int(os.getenv("SMTP_PORT") or "587"),
        "SMTP_TLS": os.getenv("SMTP_TLS", "1") != "0",
        "SMTP_KULLANICI": os.getenv("SMTP_KULLANICI", ""),
        "SMTP_SIFRE": os.getenv("SMTP_SIFRE", ""),
        "SMTP_GONDEREN": os.getenv("SMTP_GONDEREN") or os.getenv("SMTP_KULLANICI") or "otel@localhost",
    }
