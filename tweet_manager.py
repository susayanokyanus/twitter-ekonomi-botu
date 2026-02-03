#!/usr/bin/env python3
"""
Tweet Yönetim Modülü
====================
Ekonomi içeriklerini tweet formatına dönüştürür ve havuz yönetimi yapar.
"""

import json
import os
import random
import hashlib
from pathlib import Path
from datetime import datetime

from pdf_extractor import PDFExtractor


class TweetManager:
    """Tweet havuzu ve içerik yönetimi."""
    
    MAX_TWEET_LENGTH = 280
    HASHTAG_RESERVE = 50  # Hashtag'ler için ayrılan karakter sayısı
    
    def __init__(self, data_dir: str = None):
        if data_dir:
            self.data_dir = Path(data_dir)
        else:
            self.data_dir = Path(__file__).parent / "data"
        
        self.data_dir.mkdir(exist_ok=True)
        
        self.pool_file = self.data_dir / "tweet_pool.json"
        self.posted_file = self.data_dir / "posted_tweets.json"
        
        self.pool = self._load_json(self.pool_file, [])
        self.posted = self._load_json(self.posted_file, [])
    
    def _load_json(self, path: Path, default) -> any:
        """JSON dosyası yükle."""
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return default
        return default
    
    def _save_json(self, path: Path, data) -> None:
        """JSON dosyasına kaydet."""
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def _get_content_hash(self, text: str) -> str:
        """İçerik için benzersiz hash oluştur."""
        return hashlib.md5(text.encode()).hexdigest()[:12]
    
    def format_tweet(self, text: str) -> str:
        """Metni samimi ve kısa tweet formatına dönüştür."""
        # Metni temizle
        text = text.strip()
        
        # İlk harfi büyük yap
        if text:
            text = text[0].upper() + text[1:]
        
        # Cümle sonunda nokta yoksa ekle
        if text and text[-1] not in '.!?':
            text += '.'
        
        # Maksimum uzunluğu kontrol et (hashtag'ler için yer bırak)
        max_len = self.MAX_TWEET_LENGTH - self.HASHTAG_RESERVE
        if len(text) > max_len:
            # Son kelimeyi kesmeden kısalt
            text = text[:max_len-3].rsplit(' ', 1)[0] + '...'
        
        return text
    
    def refresh_pool(self, year: int = None, force: bool = False) -> int:
        """Tweet havuzunu yenile."""
        if self.pool and not force:
            print(f"Havuzda {len(self.pool)} tweet var. Yenilemek için --force kullanın.")
            return len(self.pool)
        
        extractor = PDFExtractor()
        contents = extractor.extract_all_economy_content(year=year, limit=500)
        
        new_pool = []
        for content in contents:
            content_hash = self._get_content_hash(content['text'])
            
            # Daha önce atılmış mı kontrol et
            if content_hash in self.posted:
                continue
            
            formatted = self.format_tweet(content['text'])
            
            new_pool.append({
                'id': content_hash,
                'text': formatted,
                'original': content['text'],
                'source': content['source_file'],
                'year': content['year'],
                'added_at': datetime.now().isoformat()
            })
        
        self.pool = new_pool
        self._save_json(self.pool_file, self.pool)
        
        print(f"Havuza {len(new_pool)} yeni tweet eklendi.")
        return len(new_pool)
    
    def get_next_tweet(self) -> dict:
        """Sıradaki tweet'i al (rastgele)."""
        if not self.pool:
            return None
        
        tweet = random.choice(self.pool)
        return tweet
    
    def mark_as_posted(self, tweet_id: str) -> None:
        """Tweet'i gönderilmiş olarak işaretle."""
        # Havuzdan çıkar
        self.pool = [t for t in self.pool if t['id'] != tweet_id]
        self._save_json(self.pool_file, self.pool)
        
        # Gönderilmişler listesine ekle
        self.posted.append({
            'id': tweet_id,
            'posted_at': datetime.now().isoformat()
        })
        self._save_json(self.posted_file, self.posted)
    
    def preview_tweets(self, count: int = 5) -> list:
        """Örnek tweet'leri göster."""
        if not self.pool:
            self.refresh_pool()
        
        previews = []
        sample = random.sample(self.pool, min(count, len(self.pool)))
        
        for tweet in sample:
            previews.append(tweet['text'])
        
        return previews
    
    def get_pool_stats(self) -> dict:
        """Havuz istatistiklerini döndür."""
        return {
            'pool_size': len(self.pool),
            'posted_count': len(self.posted),
            'days_remaining': len(self.pool) // 3  # Günde 3 tweet
        }


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Tweet Yönetici')
    parser.add_argument('--refresh', action='store_true', help='Havuzu yenile')
    parser.add_argument('--force', action='store_true', help='Zorla yenile')
    parser.add_argument('--preview', type=int, default=5, help='Önizleme göster')
    parser.add_argument('--stats', action='store_true', help='İstatistikleri göster')
    parser.add_argument('--year', type=int, help='Belirli yıl için')
    
    args = parser.parse_args()
    
    manager = TweetManager()
    
    if args.refresh:
        manager.refresh_pool(year=args.year, force=args.force)
    
    if args.stats:
        stats = manager.get_pool_stats()
        print(f"\n📊 Tweet Havuzu İstatistikleri")
        print(f"   Havuzdaki tweet: {stats['pool_size']}")
        print(f"   Gönderilen tweet: {stats['posted_count']}")
        print(f"   Kalan gün sayısı: ~{stats['days_remaining']}")
    
    if args.preview:
        print(f"\n📝 Örnek Tweet'ler ({args.preview} adet):\n")
        print("-" * 60)
        
        previews = manager.preview_tweets(args.preview)
        for i, tweet in enumerate(previews, 1):
            print(f"\n[{i}] {tweet}")
            print(f"    ({len(tweet)} karakter)")
        
        print("\n" + "-" * 60)


if __name__ == '__main__':
    main()
