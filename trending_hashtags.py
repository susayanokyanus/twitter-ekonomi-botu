#!/usr/bin/env python3
"""
Trending Hashtag Modülü
=======================
Twitter'daki güncel trending hashtag'leri alır.
"""

import os
import sys
import time
from datetime import datetime

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
except ImportError:
    os.system(f"{sys.executable} -m pip install selenium")
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC


class TrendingHashtags:
    """Twitter trending hashtag'lerini alır."""
    
    EXPLORE_URL = "https://twitter.com/explore/tabs/trending"
    EXPLORE_URL_ALT = "https://x.com/explore/tabs/trending"
    
    # Ekonomi ile ilgili olabilecek hashtag anahtar kelimeleri
    ECONOMY_KEYWORDS = [
        'dolar', 'euro', 'tl', 'borsa', 'bist', 'altın', 'faiz', 
        'enflasyon', 'ekonomi', 'kur', 'zam', 'asgari', 'maaş',
        'vergi', 'kredi', 'banka', 'market', 'fiyat', 'pahalı'
    ]
    
    def __init__(self, chrome_profile_dir: str = None):
        self.chrome_profile_dir = chrome_profile_dir or str(
            Path(__file__).parent.parent / ".chrome_profile_twitter"
        )
        self.driver = None
    
    def setup_driver(self, headless: bool = False):
        """Chrome driver'ı ayarla."""
        options = Options()
        
        # Profil dizini
        os.makedirs(self.chrome_profile_dir, exist_ok=True)
        options.add_argument(f"--user-data-dir={self.chrome_profile_dir}")
        
        if headless:
            options.add_argument("--headless=new")
        
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        
        # User agent
        options.add_argument("--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        
        self.driver = webdriver.Chrome(options=options)
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    
    def get_trending(self, count: int = 5) -> list:
        """Trending hashtag'leri al."""
        if not self.driver:
            self.setup_driver(headless=True)
        
        hashtags = []
        
        try:
            self.driver.get(self.EXPLORE_URL_ALT)
            time.sleep(3)
            
            # Trending konuları bul
            wait = WebDriverWait(self.driver, 10)
            
            # Trend elementi bul
            trends = self.driver.find_elements(By.CSS_SELECTOR, '[data-testid="trend"]')
            
            for trend in trends[:count * 2]:
                try:
                    text = trend.text
                    lines = text.split('\n')
                    
                    for line in lines:
                        if line.startswith('#'):
                            hashtags.append(line)
                            break
                        elif 'Trending' not in line and 'posts' not in line.lower():
                            # Hashtag olmayan trend konusu
                            if len(line) > 2 and not line[0].isdigit():
                                hashtags.append(f"#{line.replace(' ', '')}")
                                break
                except:
                    continue
                
                if len(hashtags) >= count:
                    break
            
        except Exception as e:
            print(f"Trending alınamadı: {e}")
            # Varsayılan ekonomi hashtag'leri
            hashtags = ['#ekonomi', '#türkiye', '#gündem']
        
        return hashtags[:count]
    
    def get_economy_trending(self, count: int = 3) -> list:
        """Ekonomi ile ilgili trending hashtag'leri al."""
        all_trends = self.get_trending(count=20)
        
        economy_trends = []
        for hashtag in all_trends:
            hashtag_lower = hashtag.lower()
            if any(kw in hashtag_lower for kw in self.ECONOMY_KEYWORDS):
                economy_trends.append(hashtag)
        
        # Ekonomi trendi bulunamazsa genel trendleri kullan
        if len(economy_trends) < count:
            remaining = count - len(economy_trends)
            for hashtag in all_trends:
                if hashtag not in economy_trends:
                    economy_trends.append(hashtag)
                    if len(economy_trends) >= count:
                        break
        
        return economy_trends[:count]
    
    def close(self):
        """Driver'ı kapat."""
        if self.driver:
            self.driver.quit()
            self.driver = None


# Fallback: Genel ekonomi hashtag'leri
DEFAULT_HASHTAGS = [
    '#ekonomi', '#türkiye', '#gündem', '#haber', '#piyasa',
    '#dolar', '#borsa', '#finans', '#yatırım'
]


def get_hashtags_for_tweet(count: int = 3) -> list:
    """Tweet için hashtag'leri al (trending veya varsayılan)."""
    try:
        trending = TrendingHashtags()
        hashtags = trending.get_economy_trending(count)
        trending.close()
        return hashtags
    except Exception as e:
        print(f"Trending alınamadı, varsayılan kullanılıyor: {e}")
        import random
        return random.sample(DEFAULT_HASHTAGS, min(count, len(DEFAULT_HASHTAGS)))


if __name__ == '__main__':
    from pathlib import Path
    
    print("🔥 Trending Hashtag'ler alınıyor...\n")
    
    trending = TrendingHashtags()
    trending.setup_driver(headless=False)  # Görünür modda test
    
    hashtags = trending.get_trending(count=10)
    
    print("Trending Hashtag'ler:")
    for i, tag in enumerate(hashtags, 1):
        print(f"  {i}. {tag}")
    
    print("\nEkonomi İlişkili:")
    econ = trending.get_economy_trending(count=5)
    for tag in econ:
        print(f"  - {tag}")
    
    trending.close()
