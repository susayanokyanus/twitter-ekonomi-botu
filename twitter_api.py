#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Twitter API Manager
Twitter API v2 kullanarak tweet gönderir.
"""

import os
from datetime import datetime

try:
    import tweepy
    TWEEPY_AVAILABLE = True
except ImportError:
    TWEEPY_AVAILABLE = False
    print("⚠️ tweepy paketi yüklü değil. Yüklemek için: pip install tweepy")

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class TwitterAPI:
    """Twitter API v2 ile tweet gönderimi."""
    
    def __init__(self):
        """Twitter API client'ı başlatır."""
        self.api_key = os.getenv('TWITTER_API_KEY')
        self.api_secret = os.getenv('TWITTER_API_SECRET')
        self.access_token = os.getenv('TWITTER_ACCESS_TOKEN')
        self.access_token_secret = os.getenv('TWITTER_ACCESS_TOKEN_SECRET')
        
        self.client = None
        self.api = None
        
        if all([self.api_key, self.api_secret, self.access_token, self.access_token_secret]):
            self._setup_client()
        else:
            print("⚠️ Twitter API anahtarları eksik!")
    
    def _setup_client(self):
        """Tweepy client'ı yapılandırır."""
        if not TWEEPY_AVAILABLE:
            print("❌ Tweepy yüklü değil")
            return
        
        try:
            # API v2 Client (tweet göndermek için)
            self.client = tweepy.Client(
                consumer_key=self.api_key,
                consumer_secret=self.api_secret,
                access_token=self.access_token,
                access_token_secret=self.access_token_secret
            )
            print("✅ Twitter API bağlantısı başarılı")
        except Exception as e:
            print(f"❌ Twitter API hatası: {e}")
    
    def post_tweet(self, text: str) -> dict:
        """
        Tweet gönderir.
        
        Args:
            text: Tweet metni (max 280 karakter)
        
        Returns:
            {'success': bool, 'tweet_id': str, 'error': str}
        """
        if not self.client:
            return {'success': False, 'error': 'Client yok'}
        
        # Karakter limiti kontrolü
        if len(text) > 280:
            text = text[:277] + "..."
        
        try:
            response = self.client.create_tweet(text=text)
            tweet_id = response.data['id']
            print(f"✅ Tweet gönderildi! ID: {tweet_id}")
            print(f"🔗 https://x.com/SusayanOkyanus/status/{tweet_id}")
            return {
                'success': True,
                'tweet_id': tweet_id,
                'url': f"https://x.com/SusayanOkyanus/status/{tweet_id}"
            }
        except tweepy.errors.Forbidden as e:
            print(f"❌ Yetki hatası: {e}")
            return {'success': False, 'error': str(e)}
        except tweepy.errors.TweepyException as e:
            print(f"❌ Tweet gönderilemedi: {e}")
            return {'success': False, 'error': str(e)}
        except Exception as e:
            print(f"❌ Beklenmeyen hata: {e}")
            return {'success': False, 'error': str(e)}
    
    def test_connection(self) -> bool:
        """API bağlantısını test eder."""
        if not self.client:
            print("❌ Client yok")
            return False
        
        try:
            # Kullanıcı bilgilerini al
            me = self.client.get_me()
            if me and me.data:
                print(f"✅ Bağlantı başarılı: @{me.data.username}")
                return True
        except Exception as e:
            print(f"❌ Bağlantı hatası: {e}")
        
        return False


def post_with_gemini(tweet_type: str = None):
    """Gemini ile tweet üret ve Twitter API ile gönder."""
    from gemini_manager import GeminiManager
    
    # Gemini ile tweet üret
    print("🤖 Gemini ile tweet üretiliyor...")
    gemini = GeminiManager()
    result = gemini.generate_full_tweet(tweet_type)
    tweet_text = result['full_tweet']
    
    print(f"📝 Tweet ({result['type']}): {tweet_text}")
    print(f"📊 Karakter: {len(tweet_text)}/280")
    print()
    
    # Twitter API ile gönder
    print("📤 Twitter API ile gönderiliyor...")
    twitter = TwitterAPI()
    response = twitter.post_tweet(tweet_text)
    
    return response


def main():
    """Test fonksiyonu."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Twitter API Manager')
    parser.add_argument('--test', action='store_true', help='Bağlantı testi')
    parser.add_argument('--post', type=str, help='Tweet metni gönder')
    parser.add_argument('--gemini', type=str, nargs='?', const='auto', 
                        help='Gemini ile tweet üret ve gönder [morning|afternoon|evening|tip|question|fact]')
    
    args = parser.parse_args()
    
    if args.test:
        print("=" * 50)
        print("Twitter API Bağlantı Testi")
        print("=" * 50)
        api = TwitterAPI()
        api.test_connection()
    
    elif args.post:
        api = TwitterAPI()
        api.post_tweet(args.post)
    
    elif args.gemini:
        tweet_type = args.gemini if args.gemini != 'auto' else None
        post_with_gemini(tweet_type)
    
    else:
        parser.print_help()
        print("\nÖrnekler:")
        print("  python twitter_api.py --test")
        print("  python twitter_api.py --post 'Merhaba dünya!'")
        print("  python twitter_api.py --gemini morning")


if __name__ == "__main__":
    main()
