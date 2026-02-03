#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Otomatik Tweet Zamanlayıcı
İçerik takvimine göre günde 3 tweet atar.
Bloomberg haberlerini takip eder.
"""

import os
import sys
import time
import random
from datetime import datetime
from pathlib import Path

try:
    import schedule
except ImportError:
    os.system(f"{sys.executable} -m pip install schedule")
    import schedule

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class ContentCalendarScheduler:
    """
    Haftalık içerik takvimine göre tweet zamanlayıcı.
    
    İçerik Takvimi:
    - Pzt: Hafta Başı Analiz
    - Sal: Eğitici İçerik
    - Çar: Veri/İstatistik
    - Per: Soru-Cevap
    - Cum: Hafta Özeti
    - Cmt: Kitap/Kaynak
    - Paz: Motivasyon
    
    Günlük Tweet Saatleri:
    - 09:00: Sabah piyasa açılış
    - 14:00: Öğlen eğitici içerik
    - 19:00: Akşam özet/tartışma
    """
    
    # Haftalık içerik takvimi (0=Pazartesi, 6=Pazar)
    CONTENT_CALENDAR = {
        0: {'theme': 'hafta_baslangic', 'focus': 'Hafta başı piyasa analizi'},
        1: {'theme': 'egitici', 'focus': 'Finansal okuryazarlık'},
        2: {'theme': 'veri', 'focus': 'Ekonomi verileri ve istatistikler'},
        3: {'theme': 'soru_cevap', 'focus': 'Takipçi etkileşimi'},
        4: {'theme': 'hafta_sonu', 'focus': 'Haftalık özet'},
        5: {'theme': 'kaynak', 'focus': 'Kitap ve kaynak önerileri'},
        6: {'theme': 'motivasyon', 'focus': 'Hafta sonu motivasyonu'},
    }
    
    # Günlük tweet zamanları (baz saatler - rastgele dakika eklenir)
    DAILY_SCHEDULE = {
        '09': 'morning',   # 09:00-09:15 arası
        '14': 'afternoon', # 14:00-14:15 arası
        '19': 'evening'    # 19:00-19:15 arası
    }
    
    @staticmethod
    def get_random_minute() -> int:
        """Rastgele dakika döner (1-15 arası)."""
        return random.randint(1, 15)
    
    def __init__(self):
        self.log_file = Path(__file__).parent / "data" / "scheduler_log.txt"
        self.log_file.parent.mkdir(exist_ok=True)
    
    def log(self, message: str):
        """Log mesajı yaz."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = f"[{timestamp}] {message}"
        print(log_line)
        
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(log_line + "\n")
    
    def get_today_theme(self) -> dict:
        """Bugünün temasını döner."""
        weekday = datetime.now().weekday()
        return self.CONTENT_CALENDAR.get(weekday, self.CONTENT_CALENDAR[0])
    
    def get_tweet_type_for_time(self, hour: int) -> str:
        """Saate göre tweet türünü belirler."""
        if 8 <= hour < 11:
            return 'morning'
        elif 13 <= hour < 16:
            return 'afternoon'
        elif 18 <= hour < 21:
            return 'evening'
        else:
            return random.choice(['tip', 'question', 'fact'])
    
    def post_scheduled_tweet(self, tweet_time: str = None):
        """Zamanlanmış tweet gönderir."""
        self.log(f"Tweet görevi başlatılıyor... ({tweet_time or 'manuel'})")
        
        try:
            from gemini_manager import GeminiManager
            from twitter_api import TwitterAPI
            
            # Bugünün temasını al
            theme = self.get_today_theme()
            self.log(f"Günün teması: {theme['focus']}")
            
            # Tweet türünü belirle
            hour = datetime.now().hour
            tweet_type = self.get_tweet_type_for_time(hour)
            self.log(f"Tweet türü: {tweet_type}")
            
            # Gemini ile tweet üret
            gemini = GeminiManager()
            result = gemini.generate_full_tweet(tweet_type)
            tweet_text = result['full_tweet']
            
            self.log(f"Tweet: {tweet_text[:60]}...")
            self.log(f"Karakter: {len(tweet_text)}/280")
            
            # Twitter API ile gönder
            twitter = TwitterAPI()
            response = twitter.post_tweet(tweet_text)
            
            if response['success']:
                self.log(f"✅ Tweet gönderildi: {response.get('url', '')}")
            else:
                self.log(f"❌ Tweet gönderilemedi: {response.get('error', 'Bilinmeyen hata')}")
            
            return response
            
        except Exception as e:
            self.log(f"❌ Tweet hatası: {e}")
            return {'success': False, 'error': str(e)}
    
    def setup_schedule(self):
        """Günlük zamanlamayı rastgele dakikalarla ayarlar."""
        for base_hour, tweet_type in self.DAILY_SCHEDULE.items():
            # Rastgele dakika ekle (insansı zamanlama)
            random_minute = self.get_random_minute()
            tweet_time = f"{base_hour}:{random_minute:02d}"
            
            schedule.every().day.at(tweet_time).do(
                self.post_scheduled_tweet, 
                tweet_time=tweet_time
            )
            self.log(f"Zamanlama eklendi: {tweet_time} ({tweet_type})")
    
    def run(self):
        """Zamanlayıcıyı başlatır."""
        self.log("=" * 50)
        self.log("Tweet Zamanlayıcı Başlatıldı")
        self.log("=" * 50)
        
        # Bugünün bilgilerini göster
        theme = self.get_today_theme()
        day_name = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar'][datetime.now().weekday()]
        self.log(f"Bugün: {day_name}")
        self.log(f"Tema: {theme['focus']}")
        self.log(f"Tweet saatleri: {', '.join(self.DAILY_SCHEDULE.keys())}")
        self.log("-" * 50)
        
        self.setup_schedule()
        
        self.log("Zamanlayıcı aktif. Durdurmak için Ctrl+C")
        
        try:
            while True:
                schedule.run_pending()
                time.sleep(60)  # Her dakika kontrol et
        except KeyboardInterrupt:
            self.log("Zamanlayıcı durduruldu.")
    
    def run_now(self, tweet_type: str = None):
        """Hemen tweet at."""
        self.log("Manuel tweet atılıyor...")
        return self.post_scheduled_tweet(tweet_type)
    
    def show_calendar(self):
        """Haftalık içerik takvimini gösterir."""
        days = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar']
        
        print("\n📅 Haftalık İçerik Takvimi")
        print("=" * 50)
        
        today = datetime.now().weekday()
        
        for i, day in enumerate(days):
            theme = self.CONTENT_CALENDAR[i]
            marker = "👉" if i == today else "  "
            print(f"{marker} {day}: {theme['focus']}")
        
        print("\n⏰ Günlük Tweet Saatleri")
        print("-" * 50)
        for time, type in self.DAILY_SCHEDULE.items():
            print(f"   {time}: {type}")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='İçerik Takvimi Tweet Zamanlayıcı')
    parser.add_argument('--start', action='store_true', help='Zamanlayıcıyı başlat')
    parser.add_argument('--now', action='store_true', help='Hemen tweet at')
    parser.add_argument('--type', type=str, help='Tweet türü (morning/afternoon/evening)')
    parser.add_argument('--calendar', action='store_true', help='İçerik takvimini göster')
    
    args = parser.parse_args()
    
    scheduler = ContentCalendarScheduler()
    
    if args.calendar:
        scheduler.show_calendar()
    elif args.now:
        scheduler.run_now(args.type)
    elif args.start:
        scheduler.run()
    else:
        parser.print_help()
        print("\nÖrnekler:")
        print("  python auto_scheduler.py --start      # Zamanlayıcıyı başlat")
        print("  python auto_scheduler.py --now        # Hemen tweet at")
        print("  python auto_scheduler.py --calendar   # Takvimi göster")


if __name__ == "__main__":
    main()
