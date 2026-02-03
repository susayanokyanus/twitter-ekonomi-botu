#!/usr/bin/env python3
"""
Twitter Cookie Yöneticisi
=========================
Tarayıcıdan alınan cookie'leri kullanarak Twitter'a giriş yapar.
"""

import json
import os
from pathlib import Path
from datetime import datetime


class TwitterCookieManager:
    """Twitter cookie yönetimi."""
    
    def __init__(self, data_dir: str = None):
        if data_dir:
            self.data_dir = Path(data_dir)
        else:
            self.data_dir = Path(__file__).parent / "data"
        
        self.data_dir.mkdir(exist_ok=True)
        self.cookie_file = self.data_dir / "twitter_cookies.json"
    
    def save_cookies(self, cookies: list) -> None:
        """Cookie'leri dosyaya kaydet."""
        with open(self.cookie_file, 'w', encoding='utf-8') as f:
            json.dump(cookies, f, indent=2)
        print(f"Cookie'ler kaydedildi: {self.cookie_file}")
    
    def load_cookies(self) -> list:
        """Cookie'leri dosyadan yükle."""
        if self.cookie_file.exists():
            with open(self.cookie_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return []
    
    def has_cookies(self) -> bool:
        """Cookie dosyası var mı kontrol et."""
        return self.cookie_file.exists()
    
    def create_cookies_from_auth_token(self, auth_token: str, ct0: str = None) -> list:
        """Auth token'dan cookie listesi oluştur."""
        cookies = [
            {
                "name": "auth_token",
                "value": auth_token,
                "domain": ".twitter.com",
                "path": "/",
                "secure": True,
                "httpOnly": True
            },
            {
                "name": "auth_token",
                "value": auth_token,
                "domain": ".x.com",
                "path": "/",
                "secure": True,
                "httpOnly": True
            }
        ]
        
        if ct0:
            cookies.extend([
                {
                    "name": "ct0",
                    "value": ct0,
                    "domain": ".twitter.com",
                    "path": "/",
                    "secure": True,
                    "httpOnly": False
                },
                {
                    "name": "ct0",
                    "value": ct0,
                    "domain": ".x.com",
                    "path": "/",
                    "secure": True,
                    "httpOnly": False
                }
            ])
        
        return cookies
    
    def setup_from_token(self, auth_token: str, ct0: str = None) -> None:
        """Auth token ile cookie ayarla ve kaydet."""
        cookies = self.create_cookies_from_auth_token(auth_token, ct0)
        self.save_cookies(cookies)
        print("Auth token ile cookie'ler oluşturuldu ve kaydedildi.")


def get_auth_token_instructions():
    """Auth token alma talimatları."""
    return """
╔══════════════════════════════════════════════════════════════════╗
║                  TWITTER AUTH TOKEN ALMA TALİMATI                ║
╠══════════════════════════════════════════════════════════════════╣
║                                                                  ║
║  1. Chrome/Firefox ile twitter.com veya x.com'a giriş yapın     ║
║                                                                  ║
║  2. F12 tuşuna basın (Geliştirici Araçları)                     ║
║                                                                  ║
║  3. "Application" (Chrome) veya "Storage" (Firefox) sekmesine   ║
║     tıklayın                                                     ║
║                                                                  ║
║  4. Sol menüden "Cookies" > "https://x.com" seçin               ║
║                                                                  ║
║  5. Aşağıdaki cookie değerlerini kopyalayın:                    ║
║     - auth_token (zorunlu)                                       ║
║     - ct0 (opsiyonel ama önerilir)                              ║
║                                                                  ║
╚══════════════════════════════════════════════════════════════════╝
"""


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Twitter Cookie Yöneticisi')
    parser.add_argument('--set-token', type=str, help='Auth token ayarla')
    parser.add_argument('--ct0', type=str, help='ct0 token (opsiyonel)')
    parser.add_argument('--show', action='store_true', help='Mevcut cookie durumunu göster')
    parser.add_argument('--instructions', action='store_true', help='Token alma talimatlarını göster')
    
    args = parser.parse_args()
    
    manager = TwitterCookieManager()
    
    if args.instructions:
        print(get_auth_token_instructions())
    elif args.set_token:
        manager.setup_from_token(args.set_token, args.ct0)
    elif args.show:
        if manager.has_cookies():
            cookies = manager.load_cookies()
            print(f"Kayıtlı cookie sayısı: {len(cookies)}")
            for c in cookies:
                print(f"  - {c['name']} @ {c['domain']}")
        else:
            print("Henüz cookie kaydedilmemiş.")
            print("Kaydetmek için: python cookie_manager.py --set-token YOUR_AUTH_TOKEN")
    else:
        parser.print_help()
        print("\n" + get_auth_token_instructions())


if __name__ == '__main__':
    main()
