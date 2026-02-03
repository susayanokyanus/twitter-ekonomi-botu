#!/usr/bin/env python3
"""
Akıllı Tweet İçerik Üretici
===========================
Güncel ekonomi verilerini çekerek özgün tweet'ler oluşturur.
"""

import os
import sys
import json
import random
from datetime import datetime
from pathlib import Path

try:
    import requests
except ImportError:
    os.system(f"{sys.executable} -m pip install requests")
    import requests


class SmartTweetGenerator:
    """Akıllı tweet içerik üreticisi."""
    
    # Tweet şablonları (For You algoritması için optimize edilmiş)
    # Her template: Hook + Değer + Soru (yanıt almak için - 13.5x değer)
    TEMPLATES = {
        'market_morning': [
            "Dolar {dolar} TL ile güne başladı.\n\nBu kur seviyesinde nasıl bir strateji izliyorsunuz?",
            "Piyasa açılışı:\n\n• Dolar: {dolar} TL\n• Euro: {euro} TL\n\nBugün yükseliş mi düşüş mü bekliyorsunuz?",
            "Günaydın! Dolar {dolar}, Euro {euro} seviyesinde.\n\nSizce hafta sonu nasıl kapanır?",
            "Yeni haftaya dolar {dolar} TL ile başladık.\n\nPeki siz tasarruflarınızı nerede tutuyorsunuz?",
        ],
        'market_evening': [
            "Piyasalar kapandı:\n\n• Dolar: {dolar} TL\n• Euro: {euro} TL\n\nBugün kazanan mı kaybeden mi oldunuz?",
            "Günün özeti: Dolar {dolar} TL.\n\nYarın için beklentiniz ne yönde?",
            "Dolar {dolar} TL ile günü kapattı.\n\nBu seviyeler sizce sürdürülebilir mi?",
        ],
        'economy_tip': [
            "50/30/20 kuralını biliyor musunuz?\n\n• %50 zorunlu giderler\n• %30 istekler\n• %20 tasarruf\n\nSiz hangi oranda tasarruf edebiliyorsunuz?",
            "Bileşik faizin gücü:\n\nAylık 1000 TL tasarruf, %20 yıllık getiriyle 10 yılda 300.000 TL'yi aşar.\n\nYatırıma başlamak için beklemeyin. Siz ne zaman başladınız?",
            "Tek sepete tüm yumurtaları koymayın.\n\nDöviz, altın, borsa, mevduat... Risk dağılımı şart.\n\nSizin portföyünüzde en ağırlıklı yatırım aracı hangisi?",
            "Finansal okuryazarlık dersi:\n\nEnflasyon paranızın değerini eritir. Sadece tasarruf yetmez, getiri de şart.\n\nEnflasyonun üzerinde getiri sağlayan hangi araçları tercih ediyorsunuz?",
            "Acil durum fonu oluşturdunuz mu?\n\nUzmanlar en az 6 aylık gideri karşılayacak bir fon öneriyor.\n\nSizin acil durum fonunuz kaç aylık gideri karşılıyor?",
            "Kredi kartı kullanımında altın kural:\n\nFaizsiz dönemde ödeyemeyeceğiniz harcama yapmayın.\n\nKredi kartı borcunuz var mı?",
        ],
        'economy_question': [
            "Dolar 50 TL'yi geçer mi?\n\nYorumlarınızı bekliyorum!",
            "Altın mı dolar mı?\n\n2025'te hangisi daha çok kazandırır sizce?",
            "Tasarruf için en büyük engel nedir?\n\nGelir yetersizliği mi, alışkanlıklar mı?",
            "Borsa mı, gayrimenkul mü?\n\nUzun vadeli yatırım için hangisini tercih edersiniz?",
            "Merkez Bankası faiz indirir mi?\n\nSonraki toplantıda ne bekliyorsunuz?",
            "Enflasyon düşer mi?\n\nYıl sonunda tek haneli enflasyon görür müyüz sizce?",
            "Asgari ücret yeterli mi?\n\nGeçim sıkıntısı çeken var mı aramızda?",
        ],
        'economy_fact': [
            "Az bilinen bir gerçek:\n\nTürkiye, GSYİH açısından dünyanın en büyük 20 ekonomisinden biri.\n\nPeki neden hala bu kadar zorlanıyoruz sizce?",
            "Merkez Bankası'nın tek görevi:\n\nFiyat istikrarını sağlamak.\n\nSizce bu görevi yerine getirebiliyor mu?",
            "BIST100 nedir?\n\nBorsa İstanbul'daki en büyük 100 şirketin performansını ölçer.\n\nBorsada yatırımınız var mı?",
            "Cari açık nedir?\n\nİthalatımız ihracatımızdan fazla olduğunda oluşur.\n\nBu neden önemli biliyor musunuz?",
            "Döviz rezervi neden önemli?\n\nMerkez Bankası'nın döviz rezervi, ekonomik güvenin göstergesidir.\n\nRezerv seviyesini takip ediyor musunuz?",
        ],
    }
    
    # Ekonomi ile ilgili güncel konular
    TRENDING_TOPICS = [
        "enflasyon", "faiz kararı", "dolar kuru", "asgari ücret",
        "konut fiyatları", "kira artışı", "akaryakıt fiyatları",
        "elektrik zamları", "dış ticaret", "ihracat rakamları"
    ]
    
    def __init__(self):
        self.data_dir = Path(__file__).parent / "data"
        self.data_dir.mkdir(exist_ok=True)
        self.cache_file = self.data_dir / "market_cache.json"
    
    def get_exchange_rates(self) -> dict:
        """Döviz kurlarını al (basit API)."""
        try:
            # Ücretsiz API kullan
            response = requests.get(
                "https://api.exchangerate-api.com/v4/latest/USD",
                timeout=10
            )
            data = response.json()
            
            usd_try = data['rates'].get('TRY', 0)
            eur_usd = 1 / data['rates'].get('EUR', 1)
            eur_try = usd_try * eur_usd
            
            rates = {
                'dolar': f"{usd_try:.2f}",
                'euro': f"{eur_try:.2f}",
                'timestamp': datetime.now().isoformat()
            }
            
            # Cache'e kaydet
            self._save_cache(rates)
            return rates
            
        except Exception as e:
            print(f"Kur verisi alınamadı: {e}")
            return self._get_cached_rates()
    
    def _save_cache(self, data: dict):
        """Veriyi cache'e kaydet."""
        with open(self.cache_file, 'w') as f:
            json.dump(data, f)
    
    def _get_cached_rates(self) -> dict:
        """Cache'den kur verisi al."""
        if self.cache_file.exists():
            with open(self.cache_file, 'r') as f:
                return json.load(f)
        return {'dolar': 'güncelleniyor', 'euro': 'güncelleniyor', 'altin': 'güncelleniyor'}
    
    def generate_market_tweet(self, time_of_day: str = 'morning') -> str:
        """Piyasa tweeti oluştur."""
        rates = self.get_exchange_rates()
        
        if time_of_day == 'morning':
            template = random.choice(self.TEMPLATES['market_morning'])
        else:
            template = random.choice(self.TEMPLATES['market_evening'])
        
        # Altın için tahmini değer (gerçek API olmadığı için)
        rates['altin'] = 'güncelleniyor'
        
        tweet = template.format(**rates)
        return tweet
    
    def generate_tip_tweet(self) -> str:
        """Ekonomi ipucu tweeti oluştur."""
        return random.choice(self.TEMPLATES['economy_tip'])
    
    def generate_question_tweet(self) -> str:
        """Soru tweeti oluştur (etkileşim için)."""
        return random.choice(self.TEMPLATES['economy_question'])
    
    def generate_fact_tweet(self) -> str:
        """Ekonomi bilgisi tweeti oluştur."""
        return random.choice(self.TEMPLATES['economy_fact'])
    
    def generate_smart_tweet(self, tweet_type: str = None) -> str:
        """Akıllı tweet oluştur."""
        if tweet_type is None:
            # Rastgele tür seç
            hour = datetime.now().hour
            
            if 8 <= hour < 10:
                tweet_type = 'market_morning'
            elif 18 <= hour < 20:
                tweet_type = 'market_evening'
            else:
                tweet_type = random.choice(['tip', 'question', 'fact'])
        
        if tweet_type == 'market_morning':
            return self.generate_market_tweet('morning')
        elif tweet_type == 'market_evening':
            return self.generate_market_tweet('evening')
        elif tweet_type == 'tip':
            return self.generate_tip_tweet()
        elif tweet_type == 'question':
            return self.generate_question_tweet()
        elif tweet_type == 'fact':
            return self.generate_fact_tweet()
        else:
            return self.generate_tip_tweet()
    
    def get_suggested_hashtags(self) -> list:
        """Önerilen hashtag'leri al. (Max 2 - algoritma için optimal)"""
        base_hashtags = ['#ekonomi']
        
        # Rastgele ekonomi hashtag'i ekle
        economy_hashtags = ['#dolar', '#euro', '#altın', '#borsa', '#yatırım', '#tasarruf', '#türkiye']
        base_hashtags.append(random.choice(economy_hashtags))
        
        return base_hashtags[:2]  # Max 2 hashtag (algoritma için optimal)


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Akıllı Tweet Üretici')
    parser.add_argument('--type', choices=['market_morning', 'market_evening', 'tip', 'question', 'fact'], 
                       help='Tweet türü')
    parser.add_argument('--preview', type=int, default=1, help='Önizleme sayısı')
    parser.add_argument('--with-hashtags', action='store_true', help='Hashtag ekle')
    
    args = parser.parse_args()
    
    generator = SmartTweetGenerator()
    
    print("🤖 Akıllı Tweet Üretici\n")
    
    for i in range(args.preview):
        tweet = generator.generate_smart_tweet(args.type)
        
        if args.with_hashtags:
            hashtags = generator.get_suggested_hashtags()
            tweet = f"{tweet} {' '.join(hashtags)}"
        
        print(f"[{i+1}] {tweet}")
        print(f"    ({len(tweet)} karakter)\n")


if __name__ == '__main__':
    main()
