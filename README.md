# 🤖 Twitter Ekonomi Botu

Gemini AI destekli, otomatik tweet atan ekonomi botu. ABD finans haberlerini Türkçeye çevirip yatırım tüyoları paylaşır.

## ✨ Özellikler

- 🤖 **Gemini AI** ile akıllı tweet üretimi
- 📰 **10+ ABD haber kaynağı** (Zacks, TipRanks, CNBC, vb.)
- 📱 **Telegram ile yönetim** (onaylı tweet sistemi)
- ⏰ **Otomatik zamanlama** (günde 3 tweet)
- 🎭 **İnsansı kişilik** (rastgele ses tonu, zamanlama)
- 📊 **Piyasa verileri** (Dolar, Euro)

## 🚀 Kurulum

```bash
# Klonla
git clone https://github.com/susayanokyanus/twitter-ekonomi-botu.git
cd twitter-ekonomi-botu

# Virtual environment
python3 -m venv venv
source venv/bin/activate

# Bağımlılıklar
pip install -r requirements.txt

# Ortam değişkenleri
cp .env.example .env
# .env dosyasını düzenle
```

## ⚙️ Yapılandırma

`.env` dosyasına ekle:

```env
GEMINI_API_KEY=your_gemini_api_key
TWITTER_API_KEY=your_twitter_api_key
TWITTER_API_SECRET=your_twitter_api_secret
TWITTER_ACCESS_TOKEN=your_access_token
TWITTER_ACCESS_TOKEN_SECRET=your_access_token_secret
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
```

## 📱 Kullanım

### Telegram Bot (Önerilen)
```bash
python telegram_bot.py
```
Telegram'dan `/start` yazarak başla.

### Manuel Tweet
```bash
./run_twitter_bot.sh now tip
```

### Otomatik Zamanlayıcı
```bash
./run_twitter_bot.sh background
```

## 📁 Dosya Yapısı

```
twitter_bot/
├── telegram_bot.py      # Telegram yönetim paneli
├── gemini_manager.py    # AI tweet üretimi
├── twitter_api.py       # Twitter API
├── news_scraper.py      # Haber kaynakları
├── auto_scheduler.py    # Otomatik zamanlama
├── run_twitter_bot.sh   # Bash komutları
├── .env                 # API anahtarları (gizli)
└── data/                # Log dosyaları
```

## 📰 Haber Kaynakları

| Kaynak | Tür |
|--------|-----|
| Zacks | Hisse seçimleri |
| TipRanks | Analist tavsiyeleri |
| Finviz | Hisse taraması |
| Barron's | Yatırım haberleri |
| The Street | Hisse tüyoları |
| Seeking Alpha | Derinlemesine analiz |
| Motley Fool | Yatırım ipuçları |
| Investopedia | Eğitim |
| CNBC | Haberler |
| MarketWatch | Haberler |

## ⏰ Tweet Zamanları

- **09:00-09:15** - Sabah piyasa tweeti
- **14:00-14:15** - Öğlen yatırım tüyosu
- **19:00-19:15** - Akşam özet

*Rastgele dakika ile insansı zamanlama*

## 📜 Lisans

MIT License
