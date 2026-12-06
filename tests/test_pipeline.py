"""Gemini ve ağ çağrıları sahte (mock) — testler API anahtarı gerektirmez."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import llm  # noqa: E402
import opportunity_extractor  # noqa: E402
import report_reader  # noqa: E402
import store  # noqa: E402
import tweet_writer  # noqa: E402

OPP = {
    "key": "KRX:103590",
    "title": "Iljin Electric: trafo darboğazı",
    "theme": "Şebeke ve trafo darboğazı",
    "bottleneck": "Güç trafosu",
    "thesis": "Ağır elektrik birimi kârın %70'ini üretiyor.",
    "why_now": "Bekleme süresi ~128 hafta.",
    "winners": [{"name": "Iljin Electric", "ticker": "103590", "role": "trafo üreticisi"}],
    "key_facts": ["Güç trafosunda bekleme süresi ~128 hafta", "Trafo marjı %27-28"],
    "catalysts": ["ABD uygulama kuralları 24 Aralık 2026"],
    "risks": ["ABD'de yüksek gerilim fabrikası yok"],
    "stance": "takip edilmeye değer, bu fiyattan acele gerektirmiyor",
    "conviction": 4,
    "thread_worthy": True,
}


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "DISCLAIMER", "YTD")
    monkeypatch.setattr(config, "HASHTAG_COUNT", 0)


# ---------- uzunluk / doğrulama ----------

def test_x_length_turkish_and_emoji():
    assert tweet_writer.x_length("ğüşıöç") == 6
    assert tweet_writer.x_length("a🚀") == 3
    assert tweet_writer.x_length("bak https://example.com/uzun/bir/yol") == 4 + 23


def test_unsupported_numbers():
    src = "bekleme süresi ~128 hafta, marj %27-28"
    assert tweet_writer.unsupported_numbers(["Bekleme 128 hafta, marj %27"], src) == []
    assert tweet_writer.unsupported_numbers(["Hisse %45 yükseldi"], src) == ["45"]
    # thread numarası ve tek haneli sayılar rakam sayılmaz
    assert tweet_writer.unsupported_numbers(["2/5 Üç neden var: 3 madde"], src) == []


def test_problems_flags_advice_and_disclaimer():
    issues = tweet_writer.problems(["Bu hisseyi hemen al"], "", need_disclaimer=True)
    assert any("tavsiye" in i for i in issues)
    assert any("YTD" in i for i in issues)
    assert tweet_writer.problems(["x" * 281], "", need_disclaimer=False)


# ---------- yazıcı ----------

def test_write_opportunity_retries_on_invented_numbers(monkeypatch):
    calls = []

    def fake_json(prompt, system=None, temperature=0.4):
        calls.append(prompt)
        if len(calls) == 1:
            return {"tweets": ["Iljin %45 yükselecek.", "Risk var."]}
        return {"tweets": ["Trafoda bekleme ~128 hafta.", "Marj %27-28.", "Acele yok.\n\nYTD"]}

    monkeypatch.setattr(llm, "generate_json", fake_json)
    tweets = tweet_writer.write_opportunity(OPP, as_thread=True)
    assert len(calls) == 2
    assert "45" in calls[1]  # ikinci denemeye sorun geri bildirildi
    assert tweets[-1].endswith("YTD")


def test_write_opportunity_adds_disclaimer(monkeypatch):
    monkeypatch.setattr(llm, "generate_json", lambda *a, **k: {"tweets": ["Trafo darboğazı sürüyor."]})
    assert tweet_writer.write_opportunity(OPP, as_thread=False) == ["Trafo darboğazı sürüyor.\n\nYTD"]


def test_no_disclaimer_when_disabled(monkeypatch):
    monkeypatch.setattr(config, "DISCLAIMER", "")
    prompts = []

    def fake_json(prompt, system=None, temperature=0.4):
        prompts.append(prompt)
        return {"tweets": ["Trafo darboğazı sürüyor."]}

    monkeypatch.setattr(llm, "generate_json", fake_json)
    assert tweet_writer.write_opportunity(OPP, as_thread=False) == ["Trafo darboğazı sürüyor."]
    assert "YTD" not in prompts[0]


def test_hashtags_required(monkeypatch):
    monkeypatch.setattr(config, "HASHTAG_COUNT", 2)
    monkeypatch.setattr(config, "DISCLAIMER", "")
    outs = iter([{"tweets": ["Trafo darboğazı sürüyor."]},
                 {"tweets": ["Trafo darboğazı sürüyor, bekleme ~128 hafta.\n\n#enerji #borsa100"]}])
    prompts = []

    def fake_json(prompt, system=None, temperature=0.4):
        prompts.append((prompt, system))
        return next(outs)

    monkeypatch.setattr(llm, "generate_json", fake_json)
    tweets = tweet_writer.write_opportunity(OPP)  # THREAD_RATIO varsayılanı: tek gönderi
    assert tweets == ["Trafo darboğazı sürüyor, bekleme ~128 hafta.\n\n#enerji #borsa100"]
    assert "2 hashtag" in prompts[1][0] and "TAM 2" in prompts[0][1]


def test_write_opportunity_gives_up(monkeypatch):
    monkeypatch.setattr(llm, "generate_json", lambda *a, **k: {"tweets": ["Kaçırmayın, uçacak!"]})
    with pytest.raises(llm.LLMError):
        tweet_writer.write_opportunity(OPP, as_thread=False)


# ---------- depo ----------

def test_store_dedup_pick_and_claim():
    with store.connect() as conn:
        assert store.add_opportunity(conn, "r1", OPP)
        assert not store.add_opportunity(conn, "r2", OPP)  # aynı anahtar
        opp = store.pick_opportunity(conn)
        assert opp["key"] == "KRX:103590" and opp["report"] == "r1"
        d = store.create_draft(conn, "opportunity", ["a", "b"], opp["id"])
        assert store.claim_draft(conn, d, "posting")
        assert not store.claim_draft(conn, d, "posting")  # ikinci onay gönderim yapmaz
        store.finish_draft(conn, d, "posted", ["1", "2"])
        store.set_opportunity_status(conn, opp["id"], "posted")
        assert store.pick_opportunity(conn) is None
        assert store.recent_posted_tweets(conn) == ["a"]


# ---------- rapor okuma / tarama ----------

def test_md_preferred_over_pdf(tmp_path):
    (tmp_path / "rapor.md").write_text("x")
    (tmp_path / "rapor.pdf").write_bytes(b"%PDF")
    (tmp_path / "sadece.pdf").write_bytes(b"%PDF")
    names = [p.name for p in report_reader.find_report_files([tmp_path])]
    assert names == ["rapor.md", "sadece.pdf"]


def test_scan_reports_only_processes_changed(tmp_path, monkeypatch):
    rep = tmp_path / "r.md"
    rep.write_text("rapor " * 200)
    monkeypatch.setattr(config, "REPORT_DIRS", [tmp_path])
    n = {"calls": 0}

    def fake_extract(name, text, existing=()):
        n["calls"] += 1
        return [opportunity_extractor.normalize(dict(OPP, key=f"k{n['calls']}"))]

    monkeypatch.setattr(opportunity_extractor, "extract_from_text", fake_extract)
    assert opportunity_extractor.scan_reports()["added"] == 1
    assert opportunity_extractor.scan_reports()["processed"] == []  # değişmedi
    rep.write_text("güncel rapor " * 200)
    assert opportunity_extractor.scan_reports()["added"] == 1
    assert n["calls"] == 2


def test_normalize_key_ascii():
    o = opportunity_extractor.normalize({"key": "Şebeke Trafo", "title": "t", "thesis": "x", "conviction": "9"})
    assert o["key"] == "sebeke-trafo" and o["conviction"] == 5 and o["risks"] == []


# ---------- telegram taslak akışı ----------

def test_make_draft_from_pool(monkeypatch):
    import telegram_bot

    with store.connect() as conn:
        store.add_opportunity(conn, "Iljin raporu", OPP)
    monkeypatch.setattr(tweet_writer, "write_opportunity",
                        lambda opp, recent=(): ["Trafo darboğazı.\n\nYTD"])
    d = telegram_bot.make_draft("opportunity")
    assert d["kind"] == "opportunity" and d["opportunity"]["title"] == OPP["title"]
    html_text = telegram_bot.render(d)
    assert "Iljin raporu" in html_text and "[1/1]" in html_text


def test_make_draft_empty_pool_errors():
    import telegram_bot

    with pytest.raises(llm.LLMError):
        telegram_bot.make_draft("opportunity")


def test_dedupe_rules():
    def o(*tickers):
        return {"winners": [{"name": t, "ticker": t} for t in tickers]}
    dup = opportunity_extractor.is_duplicate
    assert dup(o("NYSE:LMT", "LHX", "BIST:ASELS"), o("LMT", "RTX", "LHX", "ASELS"))  # aynı tema
    assert dup(o("NASDAQ:ADI"), o("ADI"))                                            # aynı şirket
    assert not dup(o("PRU", "JPM", "BAC"), o("PRU"))      # geniş tema ≠ tek hisse
    assert not dup(o("VMC", "MLM"), o("CRH"))             # aynı sektör, farklı şirket


def test_manual_post_flow(monkeypatch):
    import asyncio
    import telegram_bot

    monkeypatch.setattr(config, "POST_MODE", "manual")
    monkeypatch.setattr(config, "TELEGRAM_ALLOWED_USERS", {1})
    with store.connect() as conn:
        store.add_opportunity(conn, "r", OPP)
        opp = store.pick_opportunity(conn)
        d = store.create_draft(conn, "opportunity", ["Bir\nsatır", "İki\n\nYTD"], opp["id"])

    sent = []

    class Msg:
        async def reply_text(self, text, **kw):
            sent.append((text, kw.get("reply_markup")))

    class Q:
        def __init__(self, data):
            self.data, self.message = data, Msg()

        async def answer(self, *a, **k): pass
        async def edit_message_reply_markup(self, *a, **k): pass
        async def edit_message_text(self, text, **k): sent.append((text, None))

    class U:
        def __init__(self, data):
            self.callback_query = Q(data)
            self.effective_user = type("U", (), {"id": 1})()
            self.message = None

    asyncio.run(telegram_bot.on_button(U(f"ok:{d}"), None))
    texts = [t for t, _ in sent]
    assert any("<pre>Bir\nsatır</pre>" in t for t in texts)
    urls = [b.url for _, m in sent if m for row in m.inline_keyboard for b in row if b.url]
    assert urls == [telegram_bot.intent_url("Bir\nsatır")]  # yalnızca ilk tweet
    with store.connect() as conn:
        assert store.get_draft(conn, d)["status"] == "ready"
        assert store.get_opportunity(conn, opp["id"])["status"] == "new"

    # İlk tweetin linki yapıştırılınca ikinci tweet ona yanıt olarak açılır
    sent.clear()
    asyncio.run(telegram_bot.continue_thread(Msg(), 1, "https://x.com/a/status/123".rsplit("/", 1)[1]))
    urls = [b.url for _, m in sent if m for row in m.inline_keyboard for b in row if b.url]
    assert urls[0] == telegram_bot.intent_url("İki\n\nYTD", "123") and urls[0].endswith("in_reply_to=123")
    assert 1 not in telegram_bot.THREADS  # son tweet verildi
    assert telegram_bot.STATUS_LINK.search("bak https://x.com/SusayanOkyanus/status/987?s=20").group(1) == "987"

    asyncio.run(telegram_bot.on_button(U(f"dn:{d}"), None))
    asyncio.run(telegram_bot.on_button(U(f"dn:{d}"), None))  # ikinci basış etkisiz
    with store.connect() as conn:
        assert store.get_draft(conn, d)["status"] == "posted"
        assert store.get_opportunity(conn, opp["id"])["status"] == "posted"
    assert any("zaten işlenmiş" in t for t, _ in sent)
