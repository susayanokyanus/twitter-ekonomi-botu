# 🤖 Yatırım Tweet Botu

Yatırım araştırma raporlarındaki fırsatları (darboğazlar, yatırım tezleri, kazanan şirketler) ve güncel haberleri doğal bir Türkçeyle tweet'e çeviren, Gemini destekli bir bot. Taslaklar Telegram'dan onayına gelir; sen onaylamadan hiçbir şey paylaşılmaz.

## Nasıl çalışır?

```
Rapor klasörü (.md / .pdf)
   │  Telegram'dan /tara
   ▼
Fırsat çıkarıcı (Gemini) ──► SQLite fırsat havuzu
                                │  günde 3 slot, her gün rastgele dakika (ya da /firsat)
                                ▼
             Tweet yazıcı: tek gönderi + 2 konu hashtag'i
                                │  doğrulama: 280 karakter, tavsiye dili, uydurma rakam, hashtag
                                ▼
          Telegram onayı ──► elle paylaşım (varsayılan) ya da X API
```

### Raporlar ve fırsat havuzu
- `REPORT_DIRS` klasöründeki raporlar okunur. Aynı adlı `.md` ve `.pdf` varsa `.md` kullanılır.
- Tarama yalnızca elle yapılır: klasöre rapor ekleyince Telegram'dan `/tara` yazarsın. Yalnızca yeni ya da değişmiş raporlar Gemini'ye gönderilir.
- Her rapordan en fazla 8 fırsat çıkarılır: tema, darboğaz, tez, neden şimdi, kazananlar, rakamlı bulgular, katalizörler, riskler ve raporun tavrı.
- Aynı şirket ya da tema farklı raporlarda geçse de havuza bir kez girer.

### Tweet yazımı
- Güçlü bulunan fırsatlar daha sık seçilir; art arda aynı tema gelmez.
- Her fırsat **tek gönderi** olarak yazılır.
- Sona **2 Türkçe hashtag** eklenir; en az biri konunun sektörüne özgüdür (ör. `#yarıiletken #borsa`).
- ABD hisseleri için en fazla 2 cashtag (`$NVDA`) kullanılabilir.

### Güvenlik kontrolleri
Bir taslak aşağıdakilerden birine takılırsa nedeniyle birlikte yeniden yazdırılır (en fazla 3 deneme):
- Raporda geçmeyen bir rakam kullanılmışsa,
- "Alın", "kaçırmayın", "uçacak" gibi tavsiye ya da pompalama dili varsa,
- 280 karakteri aşıyorsa,
- Hashtag sayısı yanlışsa ya da iki hashtag de çok genelse.

### Telegram'da onay ve paylaşım
Taslak şu düğmelerle gelir: **📋 Paylaşıma hazırla**, **🔄 Yeniden yaz**, **⏭ Başka fırsat**, **❌ İptal**.

Paylaşım modu `.env`'deki `POST_MODE` ile seçilir:
- **`manual` (varsayılan, ücretsiz):** Onaylanan taslak kopyalanabilir bir mesaj olarak gelir. "✍️ X'te aç" düğmesi metni X'te hazır açar. Paylaştıktan sonra "✅ Paylaştım"a basarsın; fırsat paylaşıldı sayılır ve bir daha önerilmez. "↩️ Vazgeç" taslağı onaya geri getirir.
- **`api`:** Taslak X API ile otomatik gönderilir. X'in ücretsiz API planı kaldırıldığı için console.x.com'da kullandıkça öde (Pay Per Use) planı gerekir. Linksiz bir gönderi 0,015 $ tutar.

## Kurulum

```bash
git clone https://github.com/susayanokyanus/twitter-ekonomi-botu.git
cd twitter-ekonomi-botu
python3 -m venv venv            # Python 3.10+
venv/bin/pip install -r requirements.txt
cp .env.example .env            # anahtarları ve TELEGRAM_ALLOWED_USERS'ı doldur
```

`TELEGRAM_ALLOWED_USERS` zorunludur; boş bırakılırsa bot başlamaz. Kendi Telegram kullanıcı kimliğini öğrenmek için @userinfobot'a yaz.

### Ayarlar (`.env`)

| Ayar | Varsayılan | Açıklama |
|---|---|---|
| `GEMINI_API_KEY` | — | Google AI Studio anahtarı |
| `GEMINI_MODEL` | `gemini-flash-latest` | Ücretsiz katman için ör. `gemini-2.5-flash` |
| `TELEGRAM_BOT_TOKEN` | — | @BotFather'dan alınan token |
| `TELEGRAM_ALLOWED_USERS` | — | Botu kullanabilecek kullanıcı kimlikleri (virgülle) |
| `POST_MODE` | `manual` | `manual` ya da `api` |
| `TWITTER_*` | — | Yalnızca `api` modunda gerekli |
| `X_USERNAME` | `SusayanOkyanus` | Tweet linkleri için |
| `REPORT_DIRS` | EBSCO rapor klasörü | Birden fazlaysa `:` ile ayır |
| `TWEET_HOURS` | `9,14,19` | Günlük taslak saatleri |
| `MAX_RANDOM_MINUTE` | `40` | Saate eklenecek rastgele dakika üst sınırı |
| `OPPORTUNITY_RATIO` | `0.7` | Taslağın rapor fırsatı olma olasılığı (kalanı haber yorumu) |
| `HASHTAG_COUNT` | `2` | Tweet sonundaki hashtag sayısı (0 = yok) |
| `THREAD_RATIO` | `0` | Thread olasılığı (0 = hep tek gönderi) |
| `DISCLAIMER` | boş | Doluysa son satıra eklenir (ör. `YTD`) |

## Kullanım

```bash
./run_twitter_bot.sh start        # Telegram botu + zamanlayıcı (ön planda)
./run_twitter_bot.sh background   # arka planda çalıştır
./run_twitter_bot.sh stop         # arka plandaki botu durdur
./run_twitter_bot.sh log          # son log satırlarını göster
./run_twitter_bot.sh scan         # raporları terminalden tara
./run_twitter_bot.sh reports      # bulunan rapor dosyalarını listele
./run_twitter_bot.sh test         # X API bağlantı testi (yalnızca api modu)
```

### Telegram komutları

| Komut | Ne yapar |
|---|---|
| `/firsat` | Rapor havuzundan taslak hazırlar |
| `/haber` | Haber yorumu taslağı hazırlar |
| `/tara` | Rapor klasörünü tarar, yeni fırsatları havuza ekler |
| `/havuz` | Havuz durumunu gösterir |
| `/saatler` | Bugün kalan taslak saatleri |
| `/piyasa` | Dolar / euro |

Düz mesaj yazarsan Gemini ile sohbet edersin.

## Dosyalar

| Dosya | Görev |
|---|---|
| `telegram_bot.py` | Zamanlayıcı, onay ve paylaşım akışı, komutlar |
| `report_reader.py` | Rapor klasörünü bulur, .md/.pdf okur |
| `opportunity_extractor.py` | Raporlardan fırsat çıkarır, tekrarları birleştirir |
| `tweet_writer.py` | Tweet yazımı ve doğrulama |
| `store.py` | SQLite: raporlar, fırsatlar, taslaklar (`data/bot.db`) |
| `twitter_api.py` | X API v2 ile gönderim (`api` modu) |
| `news_scraper.py` | Haber başlıkları |
| `llm.py` / `config.py` | Gemini istemcisi / ayarlar |

## Testler

Gemini ve ağ çağrıları sahte (mock) olduğu için API anahtarı gerekmez:

```bash
venv/bin/pip install pytest && venv/bin/python -m pytest -q
```

## Kurallar ve sorumluluk

- **Yatırım tavsiyesi değildir:** Paylaşımlar araştırma notudur. Türkiye'de izinsiz yatırım danışmanlığı yasaktır; bu yüzden bot tavsiye dili kullanmaz.
- **X otomasyon kuralları:** `api` modunda hesap profilinde "Otomatik" (Automated) etiketi açık olmalı (Ayarlar → Hesap → Otomasyon). Elle paylaşımda gerekmez.

## Lisans

MIT
