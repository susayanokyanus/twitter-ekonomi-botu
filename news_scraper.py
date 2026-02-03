#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Çoklu Haber Kaynağı Çekici
Bloomberg HT + ABD finans sitelerinden haber çeker.
"""

import requests
from bs4 import BeautifulSoup
from datetime import datetime
from typing import List, Dict
import re
import random


class MultiNewsSource:
    """ABD haber ve yatırım fırsatları sitelerinden bilgi çeker."""
    
    # Haber + Yatırım Kaynakları
    SOURCES = {
        # Yatırım Fırsatları - Öncelikli
        'zacks': {
            'url': 'https://www.zacks.com/stock/news',
            'name': 'Zacks',
            'lang': 'en',
            'type': 'stock_picks',
            'priority': 1
        },
        'tipranks': {
            'url': 'https://www.tipranks.com/news',
            'name': 'TipRanks',
            'lang': 'en',
            'type': 'analyst_picks',
            'priority': 1
        },
        'finviz': {
            'url': 'https://finviz.com/news.ashx',
            'name': 'Finviz',
            'lang': 'en',
            'type': 'stock_screener',
            'priority': 1
        },
        'barrons': {
            'url': 'https://www.barrons.com/market-data',
            'name': "Barron's",
            'lang': 'en',
            'type': 'investment',
            'priority': 1
        },
        'thestreet': {
            'url': 'https://www.thestreet.com/investing',
            'name': 'The Street',
            'lang': 'en',
            'type': 'stock_tips',
            'priority': 1
        },
        # Mevcut Kaynaklar
        'seeking_alpha': {
            'url': 'https://seekingalpha.com/market-news',
            'name': 'Seeking Alpha',
            'lang': 'en',
            'type': 'analysis',
            'priority': 2
        },
        'motley_fool': {
            'url': 'https://www.fool.com/investing-news/',
            'name': 'Motley Fool',
            'lang': 'en',
            'type': 'tips',
            'priority': 2
        },
        'investopedia': {
            'url': 'https://www.investopedia.com/markets-news-4427704',
            'name': 'Investopedia',
            'lang': 'en',
            'type': 'education',
            'priority': 2
        },
        'benzinga': {
            'url': 'https://www.benzinga.com/',
            'name': 'Benzinga',
            'lang': 'en',
            'type': 'tips',
            'priority': 3
        },
        'cnbc': {
            'url': 'https://www.cnbc.com/investing/',
            'name': 'CNBC Investing',
            'lang': 'en',
            'type': 'news',
            'priority': 3
        },
        'marketwatch': {
            'url': 'https://www.marketwatch.com/investing',
            'name': 'MarketWatch',
            'lang': 'en',
            'type': 'news',
            'priority': 3
        }
    }
    
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9,tr;q=0.8',
    }
    
    # Genişletilmiş anahtar kelimeler (İngilizce)
    KEYWORDS_EN = [
        # Piyasa
        'dollar', 'euro', 'gold', 'stock', 'market', 'fed', 'rate', 
        'inflation', 'economy', 'gdp', 'oil', 'bitcoin', 'crypto',
        'bank', 'treasury', 'bond', 'trade', 'tariff', 'trump',
        # Yatırım
        'invest', 'dividend', 'portfolio', 'etf', 'fund', 'return',
        'bullish', 'bearish', 'buy', 'sell', 'profit', 'loss',
        'earnings', 'revenue', 'growth', 'value', 'tech', 'ai',
        'nvidia', 'apple', 'microsoft', 'amazon', 'tesla', 's&p'
    ]
    
    # Ekonomi anahtar kelimeleri (Türkçe)
    KEYWORDS_TR = ['dolar', 'euro', 'altın', 'borsa', 'faiz', 'enflasyon',
                   'merkez bankası', 'piyasa', 'ekonomi', 'tcmb', 'bist', 'kur']
    
    def __init__(self):
        self.headlines = []
        self.current_source = None
        self.source_rotation = list(self.SOURCES.keys())
        random.shuffle(self.source_rotation)
        self.rotation_index = 0
    
    def get_next_source(self) -> str:
        """Döngüsel olarak sıradaki kaynağı döner."""
        source = self.source_rotation[self.rotation_index]
        self.rotation_index = (self.rotation_index + 1) % len(self.source_rotation)
        return source
    
    def fetch_from_source(self, source_key: str, limit: int = 5) -> List[Dict]:
        """Belirli bir kaynaktan haber çeker."""
        source = self.SOURCES.get(source_key)
        if not source:
            return []
        
        headlines = []
        keywords = self.KEYWORDS_EN if source['lang'] == 'en' else self.KEYWORDS_TR
        
        try:
            response = requests.get(source['url'], headers=self.HEADERS, timeout=10)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Başlık etiketlerini tara
                for tag in ['h1', 'h2', 'h3', 'a']:
                    for item in soup.find_all(tag):
                        text = item.get_text(strip=True)
                        
                        # Uzunluk kontrolü
                        if not text or len(text) < 20 or len(text) > 200:
                            continue
                        
                        # Anahtar kelime kontrolü
                        text_lower = text.lower()
                        if any(kw in text_lower for kw in keywords):
                            # Tekrar kontrolü
                            if text not in [h['title'] for h in headlines]:
                                headlines.append({
                                    'title': text,
                                    'source': source['name'],
                                    'lang': source['lang'],
                                    'time': datetime.now().strftime('%H:%M')
                                })
                                
                                if len(headlines) >= limit:
                                    break
                    
                    if len(headlines) >= limit:
                        break
                
                self.current_source = source['name']
                print(f"📰 {source['name']}: {len(headlines)} haber bulundu")
                
        except Exception as e:
            print(f"⚠️ {source['name']} hatası: {e}")
        
        return headlines
    
    def fetch_headlines(self, limit: int = 5, rotate: bool = True) -> List[Dict]:
        """Haberler çeker (döngüsel kaynak)."""
        self.headlines = []
        
        if rotate:
            # Sıradaki kaynağı kullan
            source_key = self.get_next_source()
            self.headlines = self.fetch_from_source(source_key, limit)
            
            # Yeterli haber yoksa bir sonraki kaynağı dene
            if len(self.headlines) < 2:
                source_key = self.get_next_source()
                self.headlines.extend(self.fetch_from_source(source_key, limit))
        else:
            # Tüm kaynaklardan çek
            for source_key in self.SOURCES:
                self.headlines.extend(self.fetch_from_source(source_key, 2))
                if len(self.headlines) >= limit:
                    break
        
        return self.headlines[:limit]
    
    def get_summary(self) -> str:
        """Haberlerin özetini döner (Gemini için)."""
        if not self.headlines:
            self.fetch_headlines()
        
        if not self.headlines:
            return "Güncel haber bulunamadı."
        
        # Kaynak bilgisiyle özet
        summary = f"Kaynak: {self.current_source or 'Çoklu'}\n"
        summary += "Güncel haberler:\n"
        
        for i, news in enumerate(self.headlines[:5], 1):
            lang_note = " (EN)" if news.get('lang') == 'en' else ""
            summary += f"{i}. {news['title']}{lang_note}\n"
        
        return summary


# Eski sınıf uyumluluğu için
class BloombergNews(MultiNewsSource):
    """Geriye uyumluluk için."""
    
    def fetch_headlines(self, limit: int = 5) -> List[Dict]:
        """Bloomberg HT'den haber çeker."""
        return self.fetch_from_source('bloomberg_ht', limit)


def main():
    """Test fonksiyonu."""
    print("=" * 50)
    print("Çoklu Haber Kaynağı Testi")
    print("=" * 50)
    
    news = MultiNewsSource()
    
    # Her kaynağı test et
    for source_key in news.SOURCES:
        print(f"\n--- {news.SOURCES[source_key]['name']} ---")
        headlines = news.fetch_from_source(source_key, 3)
        for h in headlines:
            print(f"  • {h['title'][:60]}...")
    
    print("\n" + "=" * 50)
    print("Döngüsel Kaynak Testi (3 çağrı)")
    print("=" * 50)
    
    for i in range(3):
        print(f"\nÇağrı {i+1}:")
        news.fetch_headlines(3, rotate=True)


if __name__ == "__main__":
    main()
