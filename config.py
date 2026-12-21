import os

# ------------------------------------------------------------------
# Canan Tuna AI Influencer Yapılandırması
# GÜVENLİK: Hiçbir token/şifre bu dosyaya YAZILMAZ.
# - Render: Dashboard -> Environment bölümünden okunur
# - GitHub Actions: Repository Secrets'tan okunur
# - Ev PC'si: Bu klasördeki .env dosyasından okunur (.env GitHub'a yüklenmez)
# ------------------------------------------------------------------


def _load_local_env():
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key, val = key.strip(), val.strip().strip('"').strip("'")
                if key and val and not os.environ.get(key):
                    os.environ[key] = val
    except Exception:
        pass


_load_local_env()

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHANNEL = os.environ.get("TELEGRAM_CHANNEL", "-1004438153704")  # @canantunaaa

# Bağımsız Sayfa: Canan tunau (Instagram'a bağlı resmi sayfa)
FACEBOOK_PAGE_ID = os.environ.get("FACEBOOK_PAGE_ID", "1355526950985735")
FACEBOOK_ACCESS_TOKEN = os.environ.get("FACEBOOK_ACCESS_TOKEN", "")
INSTAGRAM_ACCOUNT_ID = os.environ.get("INSTAGRAM_ACCOUNT_ID", "17841458805624158")

# Facebook Yıldızlar (Stars) Özelliği (Açıldığı gün Render Environment'ta true yap)
FACEBOOK_STARS_ENABLED = os.environ.get("FACEBOOK_STARS_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on")

# Sıkı Beyaz Liste (True iken yalnızca yeni canan_meta_ocak_ / subat_ / ... serileri kullanılır; eski arşiv %0 çıkar!)
STRICT_PREMIUM_ALLOWLIST = os.environ.get("STRICT_PREMIUM_ALLOWLIST", "true").strip().lower() in ("1", "true", "yes", "on")

# İsteğe Bağlı Ücretsiz Gemini API Anahtarı (Render Environment'a eklenirse her yazı %100 sıfırdan insan gibi üretilir)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

# Botun Render sunucusu adresi (Meta video/resim çekimi için)
BASE_URL = os.environ.get("BASE_URL", "https://cananbot.onrender.com")
