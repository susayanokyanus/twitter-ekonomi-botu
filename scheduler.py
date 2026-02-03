#!/usr/bin/env python3
"""
Tweet Zamanlayıcı
=================
Günde 3 tweet atmak için zamanlama sistemi.
09:00, 14:00, 19:00 saatlerinde çalışır.
"""

import os
import sys
import time
import random
from pathlib import Path
from datetime import datetime

try:
    import schedule
except ImportError:
    os.system(f"{sys.executable} -m pip install schedule")
    import schedule

from twitter_bot import TwitterBot


class TweetScheduler:
    """Günlük tweet zamanlayıcı."""
    
    DEFAULT_TIMES = ["09:00", "14:00", "19:00"]
    
    def __init__(self, times: list = None, headless: bool = True):
        self.times = times or self.DEFAULT_TIMES
        self.headless = headless
        self.bot = None
        self.log_file = Path(__file__).parent / "data" / "scheduler_log.txt"
        self.log_file.parent.mkdir(exist_ok=True)
    
    def log(self, message: str):
        """Log mesajı yaz."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = f"[{timestamp}] {message}"
        print(log_line)
        
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(log_line + "\n")
    
    def post_tweet_job(self, tweet_type: str = None):
        """Zamanlanmış tweet görevi - Gemini AI ile."""
        self.log("Tweet görevi başlatılıyor...")
        
        try:
            # Gemini AI kullan
            from gemini_manager import GeminiManager
            
            gemini = GeminiManager()
            
            # Saate göre tweet türü belirle
            hour = datetime.now().hour
            if tweet_type is None:
                if 8 <= hour < 11:
                    tweet_type = 'morning'
                elif 18 <= hour < 21:
                    tweet_type = 'evening'
                elif 13 <= hour < 16:
                    tweet_type = 'afternoon'
                else:
                    tweet_type = random.choice(['tip', 'question', 'fact'])
            
            # Gemini ile tweet üret
            result = gemini.generate_full_tweet(tweet_type)
            full_tweet = result['full_tweet']
            
            self.log(f"Tweet türü: {result['type']}")
            self.log(f"Tweet: {full_tweet[:50]}...")
            
            # Twitter botunu çalıştır
            bot = TwitterBot()
            bot.setup_driver(headless=self.headless)
            bot.load_cookies()  # Cookie'leri yükle
            
            if bot.check_login():
                success = bot.post_tweet(full_tweet)
                if success:
                    self.log("Tweet başarıyla gönderildi")
                else:
                    self.log("Tweet gönderilemedi")
            else:
                self.log("HATA: Twitter'a giriş yapılmamış!")
            
            bot.close()
            
        except Exception as e:
            self.log(f"Tweet görevi hatası: {e}")
    
    def setup_schedule(self):
        """Zamanlamayı ayarla."""
        for tweet_time in self.times:
            schedule.every().day.at(tweet_time).do(self.post_tweet_job)
            self.log(f"Zamanlama eklendi: Her gün saat {tweet_time}")
    
    def run(self):
        """Zamanlayıcıyı çalıştır."""
        self.log("Tweet Zamanlayıcı başlatılıyor...")
        self.log(f"Tweet saatleri: {', '.join(self.times)}")
        
        self.setup_schedule()
        
        self.log("Zamanlayıcı aktif. Durdurmak için Ctrl+C")
        
        try:
            while True:
                schedule.run_pending()
                time.sleep(60)  # Her dakika kontrol et
        except KeyboardInterrupt:
            self.log("Zamanlayıcı durduruldu.")
    
    def run_once(self):
        """Tek sefer tweet at (test için)."""
        self.log("Tek seferlik tweet atılıyor...")
        self.post_tweet_job()


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Tweet Zamanlayıcı')
    parser.add_argument('--start', action='store_true', help='Zamanlayıcıyı başlat')
    parser.add_argument('--once', action='store_true', help='Tek sefer tweet at')
    parser.add_argument('--times', nargs='+', default=None, help='Tweet saatleri (ör: 09:00 14:00 19:00)')
    parser.add_argument('--visible', action='store_true', help='Tarayıcıyı görünür yap')
    
    args = parser.parse_args()
    
    scheduler = TweetScheduler(
        times=args.times,
        headless=not args.visible
    )
    
    if args.once:
        scheduler.run_once()
    elif args.start:
        scheduler.run()
    else:
        parser.print_help()
        print("\nÖrnek kullanım:")
        print("  python scheduler.py --start")
        print("  python scheduler.py --once --visible")
        print("  python scheduler.py --start --times 08:00 12:00 18:00")


if __name__ == '__main__':
    main()
