#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gemini AI Twitter Bot Yöneticisi
Google Gemini API kullanarak akıllı tweet içeriği üretir.
"""

import os
import json
import requests
from datetime import datetime
from typing import Optional, Dict, List

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    print("⚠️ google-generativeai paketi yüklü değil. Yüklemek için: pip install google-generativeai")

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class GeminiManager:
    """Gemini AI ile tweet yönetimi."""
    
    def __init__(self, api_key: str = None):
        """
        Gemini Manager başlatır.
        
        Args:
            api_key: Gemini API anahtarı. Verilmezse .env'den alınır.
        """
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        self.model = None
        self.market_data = {}
        self.news_headlines = []
        
        if self.api_key and GEMINI_AVAILABLE:
            self._setup_gemini()
        elif not GEMINI_AVAILABLE:
            print("⚠️ Gemini kullanılamıyor - paket yüklü değil")
        else:
            print("⚠️ GEMINI_API_KEY bulunamadı")
    
    def _setup_gemini(self):
        """Gemini API'yi yapılandırır."""
        try:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-2.0-flash')
            print("✅ Gemini API bağlantısı başarılı")
        except Exception as e:
            print(f"❌ Gemini API hatası: {e}")
            self.model = None
    
    def fetch_news(self) -> List[str]:
        """Çoklu kaynaklardan (ABD + TR) güncel haberleri çeker."""
        try:
            from news_scraper import MultiNewsSource
            news = MultiNewsSource()
            headlines = news.fetch_headlines(5, rotate=True)
            
            # Haber listesi (kaynak + dil bilgisiyle)
            self.news_headlines = []
            self.news_source = news.current_source
            
            for h in headlines:
                if h.get('lang') == 'en':
                    # İngilizce haberleri işaretle
                    self.news_headlines.append(f"[EN] {h['title']}")
                else:
                    self.news_headlines.append(h['title'])
            
            print(f"📰 {news.current_source}: {len(self.news_headlines)} haber yüklendi")
        except Exception as e:
            print(f"⚠️ Haberler alınamadı: {e}")
            self.news_headlines = []
            self.news_source = None
        return self.news_headlines
    
    def fetch_market_data(self) -> Dict:
        """Güncel piyasa verilerini çeker."""
        try:
            # USD/TRY kuru
            response = requests.get(
                "https://api.exchangerate-api.com/v4/latest/USD",
                timeout=10
            )
            if response.status_code == 200:
                data = response.json()
                usd_try = data['rates'].get('TRY', 0)
                
                # EUR/TRY için ayrı istek
                eur_response = requests.get(
                    "https://api.exchangerate-api.com/v4/latest/EUR",
                    timeout=10
                )
                eur_try = 0
                if eur_response.status_code == 200:
                    eur_data = eur_response.json()
                    eur_try = eur_data['rates'].get('TRY', 0)
                
                self.market_data = {
                    'dolar': round(usd_try, 2),
                    'euro': round(eur_try, 2),
                    'timestamp': datetime.now().strftime('%H:%M')
                }
                print(f"📊 Piyasa: Dolar {self.market_data['dolar']} TL, Euro {self.market_data['euro']} TL")
        except Exception as e:
            print(f"⚠️ Piyasa verisi alınamadı: {e}")
            self.market_data = {'dolar': 35.50, 'euro': 38.20, 'timestamp': 'N/A'}
        
        return self.market_data
    
    def generate_tweet(self, tweet_type: str = 'general') -> str:
        """
        Gemini AI ile tweet üretir.
        
        Args:
            tweet_type: Tweet türü (morning, afternoon, evening, tip, question, fact, news)
        
        Returns:
            Üretilen tweet metni
        """
        if not self.model:
            return self._fallback_tweet(tweet_type)
        
        # Piyasa verilerini ve haberleri güncelle
        self.fetch_market_data()
        self.fetch_news()
        
        # Haber özeti oluştur
        news_source = getattr(self, 'news_source', 'Bloomberg HT') or 'Çoklu Kaynak'
        news_context = ""
        if self.news_headlines:
            news_context = f"Kaynak: {news_source}\nGüncel haberler:\n"
            for i, h in enumerate(self.news_headlines[:3], 1):
                news_context += f"- {h}\n"
        
        # İNSANSI KİŞİLİK SİSTEMİ
        import random
        
        # Rastgele kişilik özellikleri
        moods = ['pozitif', 'analitik', 'samimi', 'meraklı', 'tecrübeli']
        current_mood = random.choice(moods)
        
        # Günlük Türkçe ifadeler
        casual_intros = [
            "Bakın arkadaşlar,", "Dikkat edin,", "Şunu söyleyeyim,",
            "Bence", "Gördüğüm kadarıyla", "Açıkçası", "Şu an",
            "", "", ""  # Bazen intro yok
        ]
        intro = random.choice(casual_intros)
        
        # Ses tonu varyasyonları
        voice_styles = [
            "kısa ve öz yaz, maksimum 2 cümle",
            "biraz daha detaylı anlat ama 3 cümleyi geçme", 
            "tek güçlü bir cümle yaz",
            "arkadaşına anlatır gibi samimi yaz"
        ]
        style = random.choice(voice_styles)
        
        # Emoji kullanımı (nadiren)
        use_emoji = random.random() < 0.2  # %20 şans
        emoji_note = "Uygunsa 1 emoji kullanabilirsin." if use_emoji else "Emoji KULLANMA."
        
        personality = f"""
KİŞİLİK: Sen @SusayanOkyanus, Türkiye ekonomisini takip eden, 
tecrübeli ama samimi bir yatırımcısın. Robot gibi değil, 
gerçek bir insan gibi yazıyorsun.

SES TONU: {current_mood}
YAZI STİLİ: {style}

KURALLAR:
- Günlük Türkçe kullan, resmi dil değil
- {emoji_note}
- Soru SORMA (takipçi az olduğu için)
- Hashtag EKLEME (sonra eklenecek)
- Maksimum 200 karakter
- [EN] haberler İngilizce, TÜRKÇEYE ÇEVİR
- Her tweet farklı olsun, aynı kalıpları tekrarlama
- Bazen kesik cümle, bazen düşünce akışı gibi yaz

BAŞLANGIÇ (opsiyonel): {intro}
"""
        
        # Tweet türüne göre prompt oluştur
        prompts = {
            'morning': f"""
{personality}

SABAH PİYASA TWEETİ YAZ.

Güncel veriler:
- Dolar: {self.market_data.get('dolar', 'N/A')} TL
- Euro: {self.market_data.get('euro', 'N/A')} TL

{news_context}

ÖRNEKLER (bunları kopyalama, ilham al):
- "Sabah sabah dolar yine hareketlendi. {self.market_data.get('dolar', '43')} TL'den açtık, takipte kal."
- "Güne pozitif başlıyoruz. Piyasalar yukarı açabilir bugün."
- "Dolar yatay başladı. Bekle gör modundayız."
""",
            'afternoon': f"""
{personality}

ÖĞLEN YATIRIM TÜYOSU TWEET'İ YAZ.

{news_context}

ÖRNEKLER (bunları kopyalama, ilham al):
- "Altın son 1 ayda %8 yükseldi. Hala geç değil, pozisyon almayı düşünebilirsin."
- "Tech hisseleri düzeltme yaşıyor. Uzun vadeli düşünenler için fırsat olabilir."
- "Dolar bazlı yatırım isteyenler için ETF'ler mantıklı seçenek."
""",
            'evening': f"""
{personality}

AKŞAM GÜN SONU ÖZETİ YAZ.

Güncel veriler:
- Dolar: {self.market_data.get('dolar', 'N/A')} TL
- Euro: {self.market_data.get('euro', 'N/A')} TL

{news_context}

ÖRNEKLER (bunları kopyalama, ilham al):
- "Gün bitti. Dolar {self.market_data.get('dolar', '43')} TL'de kaldı. Yarın Fed açıklaması var, dikkat."
- "Bugün piyasalar durgundu. Yarın için veri takvimine bakın."
- "Altın yine yükseldi. Trend devam ediyor."
""",
            'tip': f"""
{personality}

YATIRIM TÜYOSU VEYA FİNANSAL BİLGİ PAYLAŞ.

{news_context}

ÖRNEKLER (bunları kopyalama, ilham al):
- "Portföy çeşitlendirmesi şart. Tek sepete tüm yumurtaları koymayın."
- "Düzenli küçük yatırımlar, büyük tek seferlik yatırımdan daha güvenli."
- "Enflasyonu yenmek için paranızı yatırıma dönüştürün."
- "Risk almadan getiri olmaz ama kontrollü risk alın."
""",
            'question': f"""
{personality}

PİYASA HAKKINDA YORUM YAP.

Dolar: {self.market_data.get('dolar', 'N/A')} TL

{news_context}

Kısa bir piyasa yorumu yaz. Soru SORMA.
""",
            'fact': f"""
{personality}

İLGİNÇ BİR EKONOMİ GERÇEĞİ PAYLAŞ.

{news_context}

ÖRNEKLER (bunları kopyalama, ilham al):
- "Bileşik faiz 10 yılda paranızı ikiye katlar. Erken başla."
- "Türkiye'de halkın sadece küçük bir kısmı yatırım yapıyor. Sen hangi taraftasın?"
- "Warren Buffett bile 50 yaşından sonra zengin oldu. Sabır."
"""
        }
        
        prompt = prompts.get(tweet_type, prompts['tip'])
        
        try:
            response = self.model.generate_content(prompt)
            tweet = response.text.strip()
            
            # Temizlik: tırnak işaretlerini ve fazla boşlukları kaldır
            tweet = tweet.strip('"\'')
            tweet = ' '.join(tweet.split())
            
            # Hashtag'leri kaldır (ayrıca eklenecek)
            import re
            tweet = re.sub(r'#\w+', '', tweet).strip()
            tweet = ' '.join(tweet.split())  # Fazla boşlukları temizle
            
            # Karakter limiti kontrolü
            if len(tweet) > 240:
                tweet = tweet[:237] + "..."
            
            print(f"🤖 Gemini tweet üretti ({tweet_type}): {tweet[:50]}...")
            return tweet
            
        except Exception as e:
            print(f"❌ Gemini tweet üretemedi: {e}")
            return self._fallback_tweet(tweet_type)
    
    def _fallback_tweet(self, tweet_type: str) -> str:
        """Gemini çalışmazsa yedek tweetler."""
        self.fetch_market_data()
        
        fallbacks = {
            'morning': f"Günaydın! Piyasalar açıldı. Dolar {self.market_data.get('dolar', 'N/A')} TL seviyesinde. Bugün nasıl bir gün olacak sizce?",
            'afternoon': "Tasarruf ipucu: Aylık gelirinizin en az yüzde 10'unu biriktirmeyi hedefleyin. Siz ne kadar biriktiriyorsunuz?",
            'evening': f"Günün özeti: Dolar {self.market_data.get('dolar', 'N/A')} TL ile kapandı. Yarın için beklentiniz ne?",
            'tip': "Finansal okuryazarlık: Gelir-gider dengenizi takip etmek, birikimin ilk adımıdır.",
            'question': "Altın mı dolar mı? Hangisi daha güvenli sizce?",
            'fact': "Türkiye ekonomisi hakkında: GSYİH açısından dünyanın en büyük 20 ekonomisinden biri."
        }
        
        return fallbacks.get(tweet_type, fallbacks['tip'])
    
    def get_hashtags(self, tweet_type: str = 'general') -> List[str]:
        """Tweet türüne göre hashtag önerileri."""
        base_tags = ['#ekonomi', '#türkiye']
        
        type_tags = {
            'morning': ['#piyasa', '#dolar'],
            'afternoon': ['#tasarruf', '#yatırım'],
            'evening': ['#günlük', '#finans'],
            'tip': ['#finansalokuryazarlık', '#para'],
            'question': ['#anket', '#siznesiniz'],
            'fact': ['#bilgi', '#istatistik']
        }
        
        # Maksimum 2 hashtag kullan (algoritma optimizasyonu)
        tags = type_tags.get(tweet_type, [])[:1]
        return base_tags[:1] + tags
    
    def generate_full_tweet(self, tweet_type: str = None) -> Dict:
        """
        Tam tweet paketi üretir (metin + hashtag).
        
        Args:
            tweet_type: Tweet türü. None ise saate göre belirlenir.
        
        Returns:
            {'text': str, 'hashtags': List[str], 'full_tweet': str}
        """
        # Saate göre tür belirle
        if tweet_type is None:
            hour = datetime.now().hour
            if 8 <= hour < 11:
                tweet_type = 'morning'
            elif 13 <= hour < 16:
                tweet_type = 'afternoon'
            elif 18 <= hour < 21:
                tweet_type = 'evening'
            else:
                import random
                tweet_type = random.choice(['tip', 'question', 'fact'])
        
        text = self.generate_tweet(tweet_type)
        hashtags = self.get_hashtags(tweet_type)
        
        # Hashtag'leri tweete ekle
        hashtag_str = ' '.join(hashtags)
        full_tweet = f"{text}\n\n{hashtag_str}"
        
        # 280 karakter limiti
        if len(full_tweet) > 280:
            # Hashtag'leri kısalt
            full_tweet = f"{text}\n\n{hashtags[0]}"
            if len(full_tweet) > 280:
                full_tweet = text[:277] + "..."
        
        return {
            'text': text,
            'hashtags': hashtags,
            'full_tweet': full_tweet,
            'type': tweet_type
        }
    
    def test_connection(self) -> bool:
        """Gemini API bağlantısını test eder."""
        if not self.model:
            print("❌ Gemini modeli yüklenmemiş")
            return False
        
        try:
            response = self.model.generate_content("Merhaba, test mesajı. 'OK' yaz.")
            if response and response.text:
                print(f"✅ Gemini API çalışıyor: {response.text[:50]}")
                return True
        except Exception as e:
            print(f"❌ Gemini API test hatası: {e}")
        
        return False


def main():
    """Test fonksiyonu."""
    print("=" * 50)
    print("Gemini Twitter Bot Manager - Test")
    print("=" * 50)
    
    manager = GeminiManager()
    
    # Bağlantı testi
    print("\n1. API Bağlantı Testi:")
    manager.test_connection()
    
    # Tweet üretim testi
    print("\n2. Tweet Üretim Testi:")
    for tweet_type in ['morning', 'afternoon', 'evening', 'tip', 'question']:
        print(f"\n--- {tweet_type.upper()} ---")
        result = manager.generate_full_tweet(tweet_type)
        print(f"Tweet: {result['full_tweet']}")
        print(f"Karakter: {len(result['full_tweet'])}/280")


if __name__ == "__main__":
    main()
