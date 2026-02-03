#!/bin/bash
# Twitter Bot Başlatıcı Script (Gemini AI + İçerik Takvimi)
# =========================================================

# Dizine git
cd "$(dirname "$0")"

# Virtual environment varsa aktifleştir
if [ -d "../venv" ]; then
    source ../venv/bin/activate
fi

# Gerekli paketleri kontrol et
pip install -q schedule tweepy google-generativeai python-dotenv beautifulsoup4 requests 2>/dev/null

# Argümanlara göre çalıştır
case "$1" in
    "start")
        # Otomatik zamanlayıcıyı başlat (günde 3 tweet)
        echo "🤖 Twitter Bot Başlatılıyor..."
        echo "📅 İçerik takvimine göre günde 3 tweet"
        echo "⏰ Saatler: 09:00, 14:00, 19:00"
        echo ""
        python auto_scheduler.py --start
        ;;
    
    "now")
        # Hemen tweet at
        echo "📤 Tweet gönderiliyor..."
        python twitter_api.py --gemini "$2"
        ;;
    
    "calendar")
        # İçerik takvimini göster
        python auto_scheduler.py --calendar
        ;;
    
    "test")
        # API bağlantı testi
        echo "🧪 Bağlantı testi..."
        python twitter_api.py --test
        ;;
    
    "news")
        # Güncel haberleri göster
        echo "📰 Güncel Bloomberg HT haberleri..."
        python news_scraper.py
        ;;
    
    "generate")
        # Tweet üret (göndermeden)
        if [ -n "$2" ]; then
            echo "📝 Tweet üretiliyor (tür: $2)..."
        else
            echo "📝 Tweet üretiliyor..."
        fi
        python -c "
from gemini_manager import GeminiManager
g = GeminiManager()
r = g.generate_full_tweet('$2' if '$2' else None)
print(f'''
📝 Tweet:
{r['full_tweet']}

Karakter: {len(r['full_tweet'])}/280
Tür: {r['type']}
''')
"
        ;;
    
    "background")
        # Arka planda başlat
        echo "🚀 Bot arka planda başlatılıyor..."
        nohup python auto_scheduler.py --start > data/bot.log 2>&1 &
        echo "✅ Bot PID: $!"
        echo "📁 Log: data/bot.log"
        echo ""
        echo "Durdurmak için: kill $!"
        ;;
    
    "stop")
        # Arka plan işlemini durdur
        pkill -f "auto_scheduler.py"
        echo "✅ Bot durduruldu"
        ;;
    
    "log")
        # Log dosyasını göster
        if [ -f "data/bot.log" ]; then
            tail -50 data/bot.log
        else
            echo "Log dosyası bulunamadı"
        fi
        ;;
    
    *)
        echo "🤖 Twitter Ekonomi Botu (Gemini AI + İçerik Takvimi)"
        echo "===================================================="
        echo ""
        echo "Kullanım: $0 <komut>"
        echo ""
        echo "Komutlar:"
        echo "  start      - Zamanlayıcıyı başlat (günde 3 tweet)"
        echo "  background - Arka planda başlat"
        echo "  stop       - Arka plan botunu durdur"
        echo "  now        - Hemen tweet at [morning|afternoon|evening|tip|question]"
        echo "  generate   - Tweet üret (göndermeden)"
        echo "  calendar   - İçerik takvimini göster"
        echo "  news       - Güncel haberleri göster"
        echo "  test       - API bağlantı testi"
        echo "  log        - Log dosyasını göster"
        echo ""
        echo "Örnekler:"
        echo "  $0 start           # Botu başlat"
        echo "  $0 now morning     # Sabah tweeti at"
        echo "  $0 generate tip    # İpucu tweeti üret"
        echo "  $0 background      # Arka planda çalıştır"
        ;;
esac
