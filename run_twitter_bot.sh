#!/bin/bash
# Yatırım Tweet Botu başlatıcı
cd "$(dirname "$0")"
mkdir -p data

if [ -x venv/bin/python ]; then
    PY=venv/bin/python
else
    PY=python3
fi

case "$1" in
    start)      exec "$PY" telegram_bot.py ;;
    background)
        nohup "$PY" telegram_bot.py >> data/bot.log 2>&1 &
        echo $! > data/bot.pid
        echo "✅ Bot arka planda (PID $(cat data/bot.pid)). Log: data/bot.log"
        ;;
    stop)
        if [ -f data/bot.pid ] && kill "$(cat data/bot.pid)" 2>/dev/null; then
            # Süreç tamamen kapanana kadar bekle (en fazla 15 sn)
            for _ in $(seq 30); do kill -0 "$(cat data/bot.pid)" 2>/dev/null || break; sleep 0.5; done
            rm -f data/bot.pid; echo "✅ Bot durduruldu"
        else
            echo "Çalışan bot bulunamadı"
        fi
        ;;
    scan)       "$PY" opportunity_extractor.py "${@:2}" ;;
    reports)    "$PY" report_reader.py ;;
    test)       "$PY" twitter_api.py ;;
    log)        tail -50 data/bot.log ;;
    *)
        cat <<USAGE
Kullanım: $0 <komut>

  start       Telegram botunu başlat (zamanlayıcı + onay)
  background  Arka planda başlat
  stop        Arka plandaki botu durdur
  scan        Raporları tara, fırsat havuzunu güncelle (--force: hepsini yeniden işle)
  reports     Bulunan rapor dosyalarını listele
  test        X API bağlantı testi
  log         Son log satırları
USAGE
        ;;
esac
