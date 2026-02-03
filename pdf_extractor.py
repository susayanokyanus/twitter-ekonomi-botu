#!/usr/bin/env python3
"""
PDF Metin Çıkarma Modülü
========================
Oksijen gazetelerinin PDF dosyalarından ekonomi ile ilgili içerikleri çıkarır.
"""

import os
import re
import sys
from pathlib import Path

try:
    import pdfplumber
except ImportError:
    os.system(f"{sys.executable} -m pip install pdfplumber")
    import pdfplumber


class PDFExtractor:
    """PDF dosyalarından ekonomi içeriklerini çıkarır."""
    
    # Ekonomi ile ilgili anahtar kelimeler - güçlendirilmiş
    EKONOMI_KEYWORDS = [
        # Güçlü ekonomi terimleri
        'ekonomi', 'enflasyon', 'dolar', 'euro', 'faiz', 'borsa', 
        'tcmb', 'merkez bankası', 'bütçe', 'ihracat', 'ithalat',
        'işsizlik', 'gsyh', 'döviz', 'piyasa', 'bist',
        # Para/finans
        'tl', 'lira', 'kur', 'kredi', 'banka', 'yatırım',
        # Fiyat/maliyet
        'zam', 'enflasyon', 'fiyat', 'maaş', 'ücret',
        # Ticaret
        'ticaret', 'ihracatçı', 'sanayi', 'üretim',
        # Enerji
        'petrol', 'altın', 'enerji',
        # Vergi/hazine
        'vergi', 'hazine', 'bono', 'tahvil',
        # Hayat pahalılığı
        'pahalılık', 'kira', 'konut', 'emekli'
    ]
    
    # ÇOK ÖNEMLİ: En az 2 anahtar kelime bulunmalı
    MIN_KEYWORD_MATCH = 2
    
    def __init__(self, base_dir: str = None):
        if base_dir:
            self.base_dir = Path(base_dir)
        else:
            self.base_dir = Path(__file__).parent.parent
        
    def get_pdf_files(self, year: int = None) -> list:
        """Belirtilen yıla ait PDF dosyalarını döndürür."""
        pdf_files = []
        
        if year:
            year_dir = self.base_dir / str(year)
            if year_dir.exists():
                pdf_files = list(year_dir.glob("*.pdf"))
        else:
            # Tüm yılları tara
            for year_dir in self.base_dir.iterdir():
                if year_dir.is_dir() and year_dir.name.isdigit():
                    pdf_files.extend(year_dir.glob("*.pdf"))
        
        return sorted(pdf_files)
    
    def extract_text_from_pdf(self, pdf_path: Path) -> str:
        """PDF dosyasından tüm metni çıkarır."""
        text = ""
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
        except Exception as e:
            print(f"PDF okuma hatası ({pdf_path.name}): {e}")
        return text
    
    def clean_text(self, text: str) -> str:
        """Metni temizler ve düzenler."""
        # Birden fazla boşluğu tek boşluğa indir
        text = re.sub(r'\s+', ' ', text)
        # Satır başı/sonu boşlukları temizle
        text = text.strip()
        return text
    
    def split_into_sentences(self, text: str) -> list:
        """Metni cümlelere ayırır."""
        # Türkçe cümle sonu işaretleri
        sentences = re.split(r'[.!?]+', text)
        # Boş cümleleri filtrele ve temizle
        sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 20]
        return sentences
    
    def is_economy_related(self, sentence: str) -> bool:
        """Cümlenin ekonomi ile ilgili olup olmadığını kontrol eder."""
        sentence_lower = sentence.lower()
        
        # En az bir ekonomi anahtar kelimesi içermeli
        matches = sum(1 for keyword in self.EKONOMI_KEYWORDS if keyword in sentence_lower)
        
        if matches < self.MIN_KEYWORD_MATCH:
            return False
        
        # Parçalanmış cümleleri filtrele
        # Çok fazla büyük harf varsa (başlık olabilir)
        upper_ratio = sum(1 for c in sentence if c.isupper()) / len(sentence)
        if upper_ratio > 0.4:
            return False
        
        # Anlamlı cümle olmalı - en az 5 kelime
        words = sentence.split()
        if len(words) < 5:
            return False
        
        # Virgülle çok parçalanmış cümleleri filtrele
        if sentence.count(',') > 5:
            return False
        
        return True
    
    def extract_economy_content(self, pdf_path: Path) -> list:
        """PDF'den ekonomi ile ilgili cümleleri çıkarır."""
        text = self.extract_text_from_pdf(pdf_path)
        text = self.clean_text(text)
        sentences = self.split_into_sentences(text)
        
        economy_sentences = []
        for sentence in sentences:
            if self.is_economy_related(sentence):
                # Tweet için uygun uzunlukta olanları al (50-250 karakter)
                if 50 <= len(sentence) <= 250:
                    economy_sentences.append(sentence)
        
        return economy_sentences
    
    def extract_all_economy_content(self, year: int = None, limit: int = None) -> list:
        """Tüm PDF'lerden ekonomi içeriklerini çıkarır."""
        pdf_files = self.get_pdf_files(year)
        all_content = []
        
        for pdf_path in pdf_files:
            print(f"İşleniyor: {pdf_path.name}")
            sentences = self.extract_economy_content(pdf_path)
            
            for sentence in sentences:
                all_content.append({
                    'text': sentence,
                    'source_file': pdf_path.name,
                    'year': pdf_path.parent.name
                })
            
            if limit and len(all_content) >= limit:
                break
        
        return all_content[:limit] if limit else all_content


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='PDF Ekonomi İçerik Çıkarıcı')
    parser.add_argument('--test', action='store_true', help='Test modu - birkaç örnek göster')
    parser.add_argument('--year', type=int, help='Belirli bir yıl için çıkar')
    parser.add_argument('--limit', type=int, default=20, help='Maksimum içerik sayısı')
    
    args = parser.parse_args()
    
    extractor = PDFExtractor()
    
    if args.test:
        print("\n📰 PDF Ekonomi İçerik Çıkarıcı - Test Modu\n")
        print("=" * 60)
        
        contents = extractor.extract_all_economy_content(year=args.year, limit=5)
        
        for i, content in enumerate(contents, 1):
            print(f"\n[{i}] {content['text']}")
            print(f"    Kaynak: {content['source_file']}")
        
        print(f"\n{'=' * 60}")
        print(f"Toplam {len(contents)} ekonomi içeriği bulundu.")
    else:
        contents = extractor.extract_all_economy_content(year=args.year, limit=args.limit)
        print(f"Toplam {len(contents)} ekonomi içeriği çıkarıldı.")
        for content in contents:
            print(f"- {content['text'][:80]}...")


if __name__ == '__main__':
    main()
