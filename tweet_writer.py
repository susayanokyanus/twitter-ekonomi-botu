"""Fırsat havuzundan ve haberlerden doğal dilde tweet / thread taslağı üretir.

Üretilen her metin doğrulanır: X karakter sınırı, tavsiye dili ve kaynakta
geçmeyen rakamlar. Doğrulamadan geçemeyen taslak, nedeniyle birlikte yeniden yazdırılır.
"""

import json
import random
import re
from typing import List, Optional

import requests

import config
import llm

MAX_LEN = 280
MAX_ATTEMPTS = 3

# Yatırım tavsiyesi / pompalama dili. Bunlar geçerse taslak reddedilir.
BANNED = re.compile(
    r"\b(hemen al|alın\b|alınmalı|kaçırma|kesin kazan|garanti|al sinyali|uçacak|roket|"
    r"zengin ol|fırsatı kaçır|tavsiye ederim|pozisyon alın)",
    re.I,
)


# ---------- uzunluk ----------

def x_length(text: str) -> int:
    """X'in ağırlıklı karakter sayımı: Latin/Türkçe harfler 1, emoji ve CJK 2, link 23."""
    text = re.sub(r"https?://\S+", "x" * 23, text)
    n = 0
    for ch in text:
        cp = ord(ch)
        light = cp <= 0x10FF or 0x2000 <= cp <= 0x200D or 0x2010 <= cp <= 0x201F or 0x2032 <= cp <= 0x2037
        n += 1 if light else 2
    return n


# ---------- doğrulama ----------

_NUM = re.compile(r"\d+(?:[.,]\d+)*")


def _digits(s: str) -> str:
    return re.sub(r"[.,]", "", s)


HASHTAG = re.compile(r"(?<![\w&])#\w+")
# Konudan bağımsız genel etiketler: en fazla biri kullanılabilir, diğeri konuya özgü olmalı.
GENERIC_TAGS = {"#borsa", "#yatırım", "#yatirim", "#ekonomi", "#piyasa", "#piyasalar", "#hisse",
                "#finans", "#bist", "#bist100", "#borsaistanbul", "#hisseler"}


def unsupported_numbers(tweets: List[str], source: str) -> List[str]:
    """Tweetlerde geçen ama kaynakta bulunmayan çok haneli rakamlar."""
    src = _digits(source)
    bad = []
    for t in tweets:
        t = re.sub(r"^\s*\d+/\d*\s*", "", t)  # thread numarası (1/, 2/5)
        t = re.sub(r"[#$]\w+", "", t)  # hashtag ve cashtag (#bist100, $NVDA)
        for num in _NUM.findall(t):
            d = _digits(num)
            if len(d) >= 2 and d not in src:
                bad.append(num)
    return bad


def problems(tweets: List[str], source: str, need_disclaimer: bool) -> List[str]:
    out = []
    if not tweets or any(not t.strip() for t in tweets):
        out.append("Boş tweet var.")
    for i, t in enumerate(tweets, 1):
        if x_length(t) > MAX_LEN:
            out.append(f"{i}. tweet {x_length(t)} karakter; en fazla {MAX_LEN} olmalı.")
        if BANNED.search(t):
            out.append(f"{i}. tweet yatırım tavsiyesi/pompalama dili içeriyor: '{BANNED.search(t).group(0)}'.")
    if config.HASHTAG_COUNT and tweets:
        tags = HASHTAG.findall(tweets[-1])
        if len(tags) != config.HASHTAG_COUNT:
            out.append(f"Son tweette tam {config.HASHTAG_COUNT} hashtag olmalı; {len(tags)} var.")
        elif sum(t.lower() in GENERIC_TAGS for t in tags) > 1:
            out.append(f"Hashtag'ler çok genel ({' '.join(tags)}). En az biri konunun sektörüne/temasına "
                       "özgü olsun (ör. #biyoteknoloji, #yarıiletken, #enerji).")
    if not config.HASHTAG_COUNT and any(HASHTAG.search(t) for t in tweets):
        out.append("Hashtag kullanma.")
    if need_disclaimer and tweets and config.DISCLAIMER not in tweets[-1]:
        out.append(f"Son tweet '{config.DISCLAIMER}' içermiyor.")
    bad = unsupported_numbers(tweets, source)
    if bad:
        out.append(f"Kaynakta olmayan rakamlar kullanıldı: {', '.join(sorted(set(bad)))}. Bunları çıkar.")
    return out


# ---------- üslup ----------

def persona() -> str:
    if config.HASHTAG_COUNT:
        tags = (f"- Gönderinin sonuna, konuyla doğrudan ilgili ve Türkiye'deki yatırımcıların takip ettiği "
                f"TAM {config.HASHTAG_COUNT} Türkçe hashtag koy. En az biri konunun sektörüne/temasına özgü olsun "
                "(ör. #yarıiletken, #biyoteknoloji, #enerji, #yapayzeka, #savunmasanayi, #altın); #borsa ya da "
                "#yatırım gibi genel etiketlerden en fazla biri. Uydurma, çok uzun ya da İngilizce hashtag "
                "kullanma; metnin içine değil sona yaz.\n"
                "- ABD hisseleri için en fazla 2 cashtag ($NVDA gibi) kullanabilirsin.")
    else:
        tags = "- Hashtag kullanma. ABD hisseleri için en fazla 2 cashtag ($NVDA gibi) kullanabilirsin."
    return _PERSONA.replace("{TAGS}", tags)


_PERSONA = f"""Sen @{config.X_USERNAME} hesabını yazıyorsun: küresel piyasaları ve darboğaz temalarını
takip eden, okuduğu raporları kendi cümleleriyle anlatan bir Türk yatırımcı-analist.

ÜSLUP:
- Gündelik, akıcı Türkçe. Kurumsal bülten ya da reklam dili değil; bir arkadaşına anlatır gibi.
- Cümle uzunluklarını ve girişleri çeşitlendir. Klişe açılışlardan kaçın ("Dikkat!", "Bomba", "Thread 🧵").
- Emoji en fazla 1, çoğu zaman hiç.
{{TAGS}}
- İddialı değil, düşünceli ol: tezi ve riski birlikte ver.

KESİN KURALLAR:
- Yalnızca sana verilen veriyi kullan. Verilmeyen rakam, tarih ya da olay UYDURMA.
- "Alın", "kaçırmayın", "uçar" gibi yönlendirici/tavsiye dili kullanma; analiz paylaşıyorsun.
- Raporun tavrını (stance) değiştirme; rapor temkinliyse sen de temkinli ol.
"""


def _strip_quotes(t: str) -> str:
    lines = [" ".join(line.split()) for line in t.strip().strip('"“”\'').splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _ensure_disclaimer(tweets: List[str]) -> List[str]:
    if tweets and tweets[-1].rstrip().endswith(config.DISCLAIMER):
        # Cümleye yapışık "... YTD" → ayrı satıra al
        body = tweets[-1].rstrip()[: -len(config.DISCLAIMER)].rstrip()
        candidate = f"{body}\n\n{config.DISCLAIMER}"
        if body and x_length(candidate) <= MAX_LEN:
            tweets[-1] = candidate
    elif tweets and config.DISCLAIMER not in tweets[-1]:
        candidate = tweets[-1].rstrip() + f"\n\n{config.DISCLAIMER}"
        if x_length(candidate) <= MAX_LEN:
            tweets[-1] = candidate
    return tweets


def _disclaimer_rule() -> str:
    return f' En sona ayrı satırda "{config.DISCLAIMER}" yaz. ' if config.DISCLAIMER else " "


def _run(prompt: str, source: str, need_disclaimer: bool, expect_list: bool) -> List[str]:
    feedback = ""
    last_issues = []
    for _ in range(MAX_ATTEMPTS):
        if expect_list:
            data = llm.generate_json(prompt + feedback, system=persona(), temperature=1.0)
            tweets = data.get("tweets", []) if isinstance(data, dict) else data
            tweets = [_strip_quotes(str(t)) for t in tweets]
        else:
            tweets = [_strip_quotes(llm.generate_text(prompt + feedback, system=persona(), temperature=1.0))]
        if need_disclaimer:
            tweets = _ensure_disclaimer(tweets)
        last_issues = problems(tweets, source, need_disclaimer)
        if not last_issues:
            return tweets
        feedback = "\n\nÖNCEKİ DENEMEDEKİ SORUNLAR (düzelt):\n- " + "\n- ".join(last_issues)
    raise llm.LLMError("Taslak doğrulamadan geçemedi: " + " | ".join(last_issues))


def _recent_block(recent: List[str]) -> str:
    if not recent:
        return ""
    return "\nSON PAYLAŞILANLAR (benzer giriş ve kalıpları tekrarlama):\n" + "\n".join(f"- {r[:120]}" for r in recent)


# ---------- fırsat tweetleri ----------

def write_opportunity(opp: dict, as_thread: Optional[bool] = None, recent: List[str] = ()) -> List[str]:
    if as_thread is None:
        as_thread = opp.get("thread_worthy") and random.random() < config.THREAD_RATIO
    fields = {k: opp.get(k) for k in (
        "title", "theme", "bottleneck", "thesis", "why_now", "winners",
        "key_facts", "catalysts", "risks", "stance")}
    source = json.dumps(fields, ensure_ascii=False)
    numbered = random.random() < 0.5

    if as_thread:
        n = random.choice([3, 4, 4, 5])
        prompt = f"""Aşağıdaki yatırım fırsatını {n} tweetlik bir thread olarak yaz.

Akış önerisi (birebir uygulamak zorunda değilsin):
1) Merak uyandıran bir gözlemle aç: darboğaz ya da çoğu kişinin gözden kaçırdığı nokta.
2-{n-1}) Tez, neden şimdi, kim kazanır; rakamlar yalnızca key_facts'ten.
{n}) Riskler ve raporun tavrı.{_disclaimer_rule()}
{"Tweetlerin başına 1/, 2/ ... gibi numara koy." if numbered else "Numara kullanma."}
Her tweet tek başına anlaşılır olsun ve {MAX_LEN} karakteri geçmesin.

VERİ:
{source}
{_recent_block(recent)}

Yalnızca şu biçimde JSON döndür: {{"tweets": ["...", "..."]}}"""
    else:
        prompt = f"""Aşağıdaki yatırım fırsatını TEK bir tweet olarak yaz.
Tezin özünü ve varsa bir çarpıcı rakamı (yalnızca key_facts'ten) kullan, riski bir yarım cümleyle de olsa an.
{_disclaimer_rule()}Toplam {MAX_LEN - 10} karakteri geçme.

VERİ:
{source}
{_recent_block(recent)}

Yalnızca şu biçimde JSON döndür: {{"tweets": ["..."]}}"""

    return _run(prompt, source, need_disclaimer=bool(config.DISCLAIMER), expect_list=True)


# ---------- haber / piyasa tweetleri ----------

def fetch_market_data() -> dict:
    """USD/TRY ve EUR/TRY. Ulaşılamazsa boş döner; asla sabit değer uydurmaz."""
    try:
        r = requests.get("https://api.exchangerate-api.com/v4/latest/USD", timeout=10)
        r.raise_for_status()
        rates = r.json()["rates"]
        usd = rates["TRY"]
        eur = usd / rates["EUR"]
        return {"dolar": round(usd, 2), "euro": round(eur, 2)}
    except Exception as e:
        print(f"⚠️ Kur verisi alınamadı: {e}")
        return {}


def write_news(recent: List[str] = ()) -> List[str]:
    from news_scraper import MultiNewsSource

    headlines = [h["title"] for h in MultiNewsSource().fetch_headlines(5, rotate=True)]
    market = fetch_market_data()
    if not headlines and not market:
        raise llm.LLMError("Ne haber ne piyasa verisi alınabildi")
    source = json.dumps({"headlines": headlines, "market": market}, ensure_ascii=False)
    prompt = f"""Aşağıdaki güncel başlıklardan (İngilizceyse Türkçeye çevirerek) en ilginç birini seç
ve bir yatırımcının gözünden kısa bir yorum tweeti yaz. Piyasa verisi varsa uygunsa kullanabilirsin.
Rakamları yalnızca verilen veriden al. {MAX_LEN - 20} karakteri geçme. Soru sorma.

VERİ:
{source}
{_recent_block(recent)}

Yalnızca tweet metnini döndür."""
    return _run(prompt, source, need_disclaimer=False, expect_list=False)
