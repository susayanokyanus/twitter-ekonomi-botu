"""Ortak ayarlar: tüm modüller değerleri buradan okur (.env üzerinden)."""

import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _env(name: str, default: str = "") -> str:
    """Boş bırakılmış .env satırını da tanımsız say (varsayılan kullanılır)."""
    return (os.getenv(name) or "").strip() or default


DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "bot.db"

# --- Gemini ---
GEMINI_API_KEY = _env("GEMINI_API_KEY", "")
# "gemini-flash-latest" Google'ın güncel Flash modeline giden takma adı;
# belirli bir sürüme sabitlemek için .env'de GEMINI_MODEL ayarla.
GEMINI_MODEL = _env("GEMINI_MODEL", "gemini-flash-latest")

# --- X (Twitter) ---
X_USERNAME = _env("X_USERNAME", "SusayanOkyanus")
# manual: onaylanan taslak kopyalanmaya hazır gelir, sen X'te paylaşırsın (API gerekmez).
# api: onaylanan taslak X API ile otomatik gönderilir (ücretli X API planı gerekir).
POST_MODE = _env("POST_MODE", "manual").lower()
# Son tweetin altına ayrı satırda eklenecek not (ör. YTD). Boşsa hiçbir şey eklenmez.
DISCLAIMER = _env("DISCLAIMER", "")

# --- Telegram ---
TELEGRAM_BOT_TOKEN = _env("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_ALLOWED_USERS = {
    int(x) for x in _env("TELEGRAM_ALLOWED_USERS", "").replace(" ", "").split(",") if x
}

# --- Raporlar ---
_default_reports = (
    Path.home() / "Desktop" / "Yatırım Araştırmaları" / "EBSCO Dergiler" / "00 - Yatırım Raporları"
)
REPORT_DIRS = [
    Path(p).expanduser()
    for p in _env("REPORT_DIRS", str(_default_reports)).split(os.pathsep)
    if p.strip()
]

# --- Zamanlama ---
TIMEZONE = ZoneInfo(_env("TIMEZONE", "Europe/Istanbul"))
# Her gün bu saatlerde, her gün yeniden seçilen rastgele bir dakikada taslak hazırlanır.
TWEET_HOURS = [int(h) for h in _env("TWEET_HOURS", "9,14,19").split(",") if h.strip()]
MAX_RANDOM_MINUTE = int(_env("MAX_RANDOM_MINUTE", "40"))
# Bir slotun rapor fırsatı (diğerleri haber tweeti) olma olasılığı.
OPPORTUNITY_RATIO = float(_env("OPPORTUNITY_RATIO", "0.7"))
# Thread'e uygun bir fırsatın thread olarak yazılma olasılığı. 0 = her şey tek gönderi.
THREAD_RATIO = float(_env("THREAD_RATIO", "0"))
# Her tweetin sonuna eklenecek, Türkiye'deki okura yönelik konu hashtag'i sayısı (0 = hashtag yok).
HASHTAG_COUNT = int(_env("HASHTAG_COUNT", "2"))
