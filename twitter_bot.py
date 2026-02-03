#!/usr/bin/env python3
"""
Twitter Bot - Selenium ile Tweet Atma
======================================
Tarayıcı otomasyonu ile Twitter'a giriş yapar ve tweet atar.
"""

import os
import sys
import time
from pathlib import Path
from datetime import datetime

try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException, NoSuchElementException
except ImportError:
    os.system(f"{sys.executable} -m pip install selenium")
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException, NoSuchElementException

from tweet_manager import TweetManager
from trending_hashtags import get_hashtags_for_tweet


class TwitterBot:
    """Selenium ile Twitter'a tweet atan bot."""
    
    TWITTER_HOME = "https://x.com/home"
    TWITTER_COMPOSE = "https://x.com/compose/tweet"
    
    def __init__(self, chrome_profile_dir: str = None):
        if chrome_profile_dir:
            self.chrome_profile_dir = chrome_profile_dir
        else:
            self.chrome_profile_dir = str(
                Path(__file__).parent.parent / ".chrome_profile_twitter"
            )
        
        self.driver = None
        self.tweet_manager = TweetManager()
        self.log_file = Path(__file__).parent / "data" / "bot_log.txt"
        self.log_file.parent.mkdir(exist_ok=True)
    
    def log(self, message: str):
        """Log mesajı yaz."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = f"[{timestamp}] {message}"
        print(log_line)
        
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(log_line + "\n")
    
    def setup_driver(self, headless: bool = False):
        """Chrome driver'ı ayarla."""
        options = Options()
        
        # Profil dizini - oturum bilgileri burada saklanır
        os.makedirs(self.chrome_profile_dir, exist_ok=True)
        options.add_argument(f"--user-data-dir={self.chrome_profile_dir}")
        
        if headless:
            options.add_argument("--headless=new")
        
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1920,1080")
        
        # Bot algılamayı atla
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        
        # User agent
        options.add_argument("--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        
        self.driver = webdriver.Chrome(options=options)
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        self.log("Chrome driver başlatıldı")
    
    def load_cookies(self) -> bool:
        """Kaydedilmiş cookie'leri yükle."""
        try:
            from cookie_manager import TwitterCookieManager
            
            cookie_manager = TwitterCookieManager()
            if not cookie_manager.has_cookies():
                self.log("Cookie dosyası bulunamadı")
                return False
            
            cookies = cookie_manager.load_cookies()
            
            # Önce twitter.com'a git (cookie ayarlamak için domain gerekli)
            self.driver.get("https://x.com")
            time.sleep(2)
            
            # Cookie'leri ekle
            for cookie in cookies:
                try:
                    # Sadece x.com domain'i için cookie ekle
                    if 'x.com' in cookie.get('domain', ''):
                        cookie_to_add = {
                            'name': cookie['name'],
                            'value': cookie['value'],
                            'domain': '.x.com',
                            'path': '/'
                        }
                        self.driver.add_cookie(cookie_to_add)
                except Exception as e:
                    self.log(f"Cookie ekleme hatası: {e}")
            
            self.log(f"{len(cookies)} cookie yüklendi")
            
            # Sayfayı yenile
            self.driver.refresh()
            time.sleep(3)
            
            return True
            
        except Exception as e:
            self.log(f"Cookie yükleme hatası: {e}")
            return False
    
    def check_login(self) -> bool:
        """Twitter'a giriş yapılmış mı kontrol et."""
        try:
            self.driver.get(self.TWITTER_HOME)
            time.sleep(3)
            
            # Login sayfasına yönlendirildiyse giriş yapılmamış
            current_url = self.driver.current_url
            if 'login' in current_url or 'i/flow' in current_url:
                self.log("Twitter'a giriş yapılmamış")
                return False
            
            # Tweet butonu var mı kontrol et
            try:
                WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="tweetButtonInline"], [data-testid="SideNav_NewTweet_Button"]'))
                )
                self.log("Twitter'a giriş yapılmış")
                return True
            except TimeoutException:
                self.log("Twitter girişi doğrulanamadı")
                return False
                
        except Exception as e:
            self.log(f"Giriş kontrolü hatası: {e}")
            return False
    
    def wait_for_manual_login(self, timeout: int = 300):
        """Kullanıcının manuel giriş yapmasını bekle."""
        self.log("Lütfen Twitter'a manuel olarak giriş yapın...")
        self.log(f"Bekleme süresi: {timeout} saniye")
        
        self.driver.get("https://x.com/login")
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            if self.check_login():
                self.log("Giriş başarılı!")
                return True
            time.sleep(5)
        
        self.log("Giriş zaman aşımına uğradı")
        return False
    
    def post_tweet(self, text: str, hashtags: list = None) -> bool:
        """Tweet gönder."""
        try:
            # Hashtag'leri ekle
            if hashtags:
                hashtag_text = ' '.join(hashtags)
                full_text = f"{text} {hashtag_text}"
            else:
                full_text = text
            
            # 280 karakter sınırı
            if len(full_text) > 280:
                # Metni kısalt
                available = 280 - len(' '.join(hashtags or []))
                text = text[:available-4] + '...'
                full_text = f"{text} {' '.join(hashtags or [])}"
            
            self.log(f"Tweet gönderiliyor: {full_text[:50]}...")
            
            # Ana sayfaya git
            self.driver.get(self.TWITTER_HOME)
            time.sleep(2)
            
            # Tweet yazma alanını bul
            try:
                # Tweet input alanı
                tweet_input = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="tweetTextarea_0"]'))
                )
                tweet_input.click()
                time.sleep(0.5)
                
                # Metni yaz
                tweet_input.send_keys(full_text)
                time.sleep(1)
                
            except TimeoutException:
                # Alternatif: Tweet butonuna tıkla
                new_tweet_btn = self.driver.find_element(By.CSS_SELECTOR, '[data-testid="SideNav_NewTweet_Button"]')
                new_tweet_btn.click()
                time.sleep(1)
                
                tweet_input = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="tweetTextarea_0"]'))
                )
                tweet_input.send_keys(full_text)
                time.sleep(1)
            
            # Gönder butonuna tıkla
            post_button = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.CSS_SELECTOR, '[data-testid="tweetButtonInline"], [data-testid="tweetButton"]'))
            )
            post_button.click()
            
            time.sleep(3)
            
            self.log(f"Tweet gönderildi: {full_text[:80]}...")
            return True
            
        except Exception as e:
            self.log(f"Tweet gönderme hatası: {e}")
            return False
    
    def post_scheduled_tweet(self) -> bool:
        """Zamanlanmış tweet gönder."""
        # Havuzdan tweet al
        tweet = self.tweet_manager.get_next_tweet()
        
        if not tweet:
            self.log("Tweet havuzu boş! Yenileniyor...")
            self.tweet_manager.refresh_pool()
            tweet = self.tweet_manager.get_next_tweet()
            
            if not tweet:
                self.log("Tweet oluşturulamadı")
                return False
        
        # Trending hashtag'leri al
        hashtags = get_hashtags_for_tweet(count=3)
        self.log(f"Hashtag'ler: {hashtags}")
        
        # Tweet gönder
        success = self.post_tweet(tweet['text'], hashtags)
        
        if success:
            self.tweet_manager.mark_as_posted(tweet['id'])
        
        return success
    
    def login_test(self):
        """Giriş testi yap."""
        self.setup_driver(headless=False)
        
        if self.check_login():
            print("✓ Twitter'a zaten giriş yapılmış!")
        else:
            print("✗ Giriş yapılmamış. Manuel giriş bekleniyor...")
            self.wait_for_manual_login()
        
        input("Devam etmek için Enter'a basın...")
        self.close()
    
    def login_with_cookies(self):
        """Cookie ile giriş yap."""
        self.setup_driver(headless=False)
        
        print("Cookie'ler yükleniyor...")
        if self.load_cookies():
            print("Cookie'ler yüklendi. Giriş kontrol ediliyor...")
            if self.check_login():
                print("✓ Cookie ile giriş başarılı!")
                input("Devam etmek için Enter'a basın...")
            else:
                print("✗ Cookie ile giriş başarısız. Token'ları kontrol edin.")
        else:
            print("✗ Cookie dosyası bulunamadı.")
            print("Önce cookie'leri ayarlayın:")
            print("  python cookie_manager.py --set-token YOUR_AUTH_TOKEN --ct0 YOUR_CT0")
        
        self.close()
    
    def test_tweet(self, text: str):
        """Test tweet'i gönder."""
        self.setup_driver(headless=False)
        
        # Önce cookie ile giriş dene
        self.load_cookies()
        
        if not self.check_login():
            print("Önce giriş yapmanız gerekiyor!")
            self.wait_for_manual_login()
        
        hashtags = get_hashtags_for_tweet(count=2)
        print(f"Hashtagler: {hashtags}")
        
        confirm = input(f"Tweet gönderilsin mi? '{text}' [e/h]: ")
        if confirm.lower() == 'e':
            self.post_tweet(text, hashtags)
        
        self.close()
    
    def close(self):
        """Driver'ı kapat."""
        if self.driver:
            self.driver.quit()
            self.driver = None


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Twitter Bot')
    parser.add_argument('--login-test', action='store_true', help='Manuel giriş testi yap')
    parser.add_argument('--cookie-login', action='store_true', help='Cookie ile giriş yap')
    parser.add_argument('--test-tweet', type=str, help='Test tweet gönder')
    parser.add_argument('--post', action='store_true', help='Zamanlanmış tweet gönder')
    parser.add_argument('--headless', action='store_true', help='Görünmez mod')
    
    args = parser.parse_args()
    
    bot = TwitterBot()
    
    if args.login_test:
        bot.login_test()
    elif args.cookie_login:
        bot.login_with_cookies()
    elif args.test_tweet:
        bot.test_tweet(args.test_tweet)
    elif args.post:
        bot.setup_driver(headless=args.headless)
        bot.load_cookies()  # Cookie'leri yükle
        if bot.check_login():
            bot.post_scheduled_tweet()
        else:
            print("Twitter'a giriş yapılmamış! Cookie ayarlayın.")
        bot.close()
    else:
        parser.print_help()
        print("\nCookie ile giriş için:")
        print("  1. python cookie_manager.py --set-token AUTH_TOKEN --ct0 CT0_TOKEN")
        print("  2. python twitter_bot.py --cookie-login")


if __name__ == '__main__':
    main()
