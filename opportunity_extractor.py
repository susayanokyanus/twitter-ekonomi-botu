"""Raporlardan yatırım fırsatlarını (darboğaz, tez, kazananlar, risk) çıkarır ve havuza ekler."""

import re
import unicodedata
from typing import List

import llm
import store
from report_reader import find_report_files, read_report

MAX_REPORT_CHARS = 80_000

SYSTEM = """Sen deneyimli bir buy-side analistisin. Sana bir yatırım araştırma raporu verilecek.
Görevin, rapordaki somut yatırım fırsatlarını yapılandırılmış veri olarak çıkarmak.

KESİN KURALLAR:
- Yalnızca raporda yazanları kullan. Rapor dışı bilgi, tahmin ya da rakam EKLEME.
- key_facts içindeki her rakam ve ifade rapordan aynen alınmalı.
- Raporun kendi tavrını koru: rapor "acele yok", "takip et", "pahalı" diyorsa bunu stance alanına yaz,
  daha iyimser hale getirme.
- Belirsiz, tek cümlelik değini ya da yalnızca tarihsel bilgi olan maddeleri fırsat sayma.
- Aynı fırsatı iki kez yazma.
"""

PROMPT = """Aşağıdaki rapordan yatırım fırsatlarını çıkar. En fazla 8 fırsat; somut ve savunulabilir olanları seç.

Yalnızca şu biçimde JSON döndür:
{{
  "opportunities": [
    {{
      "key": "tek bir şirkete dayanıyorsa borsa:ticker (ör. KRX:103590, NASDAQ:NVDA), yoksa kısa İngilizce tema adı (ör. transformer-shortage)",
      "title": "kısa Türkçe başlık",
      "theme": "üst tema (ör. Şebeke ve trafo darboğazı)",
      "bottleneck": "arzı kısıtlı olan şey / darboğaz; yoksa boş string",
      "thesis": "2-3 cümlelik yatırım tezi",
      "why_now": "neden şimdi; rapordan",
      "winners": [{{"name": "şirket/ETF", "ticker": "varsa", "role": "neden kazanır"}}],
      "key_facts": ["rapordan aynen alınmış rakamlı bulgular, en fazla 6"],
      "catalysts": ["yakın vadeli katalizörler"],
      "risks": ["en önemli riskler, en az 1"],
      "stance": "raporun bu fırsata bakışı (ör. 'izlemeye değer, bu fiyattan acele yok')",
      "conviction": 1-5 arası tam sayı (raporun ne kadar güçlü savunduğu),
      "thread_worthy": true/false (anlatacak yeterli derinlik ve veri varsa true)
    }}
  ]
}}

{existing}
RAPOR ADI: {name}
RAPOR:
<<<
{text}
>>>"""


def _slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9:]+", "-", text.lower()).strip("-")


def normalize(opp: dict) -> dict:
    opp = dict(opp)
    opp["key"] = _slug(opp.get("key") or opp.get("title") or "")
    opp["title"] = (opp.get("title") or "").strip()
    for k in ("winners", "key_facts", "catalysts", "risks"):
        if not isinstance(opp.get(k), list):
            opp[k] = []
    try:
        opp["conviction"] = min(5, max(1, int(opp.get("conviction") or 3)))
    except (TypeError, ValueError):
        opp["conviction"] = 3
    opp["thread_worthy"] = bool(opp.get("thread_worthy"))
    return opp


def _existing_block(existing: List[dict]) -> str:
    if not existing:
        return ""
    lines = "\n".join(f"- {o['key']} — {o['title']}" for o in existing)
    return ("HAVUZDA ZATEN OLAN FIRSATLAR (rapordaki bir fırsat bunlardan biriyle aynı şirket/tez ise "
            "onu ATLA; yalnızca gerçekten yeni fırsatları yaz):\n" + lines + "\n")


def extract_from_text(name: str, text: str, existing: List[dict] = ()) -> List[dict]:
    prompt = PROMPT.format(name=name, text=text[:MAX_REPORT_CHARS], existing=_existing_block(existing))
    data = llm.generate_json(prompt, system=SYSTEM)
    raw = data.get("opportunities", []) if isinstance(data, dict) else data
    opps = [normalize(o) for o in raw if isinstance(o, dict)]
    return [o for o in opps if o["key"] and o["title"] and o.get("thesis")]


def scan_reports(force: bool = False) -> dict:
    """Yeni ya da değişmiş raporları işler. Sonuç: {'processed': [...], 'added': n, 'errors': [...]}"""
    result = {"processed": [], "added": 0, "errors": []}
    for path in find_report_files():
        report = read_report(path)
        if len(report.text) < 500:
            continue
        with store.connect() as conn:
            if not force and store.report_hash(conn, str(path)) == report.content_hash:
                continue
        with store.connect() as conn:
            existing = store.list_opportunities(conn)
        try:
            opps = extract_from_text(report.name, report.text, existing)
        except Exception as e:  # tek rapor hatası taramayı durdurmasın
            result["errors"].append(f"{path.name}: {e}")
            continue
        with store.connect() as conn:
            added = sum(store.add_opportunity(conn, report.name, o) for o in opps)
            store.mark_report(conn, str(path), report.content_hash, len(opps))
        result["processed"].append((path.name, len(opps), added))
        result["added"] += added
        print(f"📄 {path.name}: {len(opps)} fırsat, {added} yeni")
    if result["added"]:
        try:
            result["merged"] = dedupe_pool()
        except Exception as e:
            result["errors"].append(f"Tekrar birleştirme: {e}")
    return result


def _tickers(opp: dict) -> set:
    out = set()
    for w in opp.get("winners", []):
        if isinstance(w, dict) and w.get("ticker"):
            out.add(str(w["ticker"]).split(":")[-1].split(".")[0].upper().strip())
    return out


def is_duplicate(a: dict, b: dict) -> bool:
    """Aynı fırsat mı? Kazanan şirketlerin büyük kısmı ortaksa evet.
    Geniş bir tema ile onun tek bir şirketini anlatan kayıt ayrı kalır."""
    ta, tb = _tickers(a), _tickers(b)
    if not ta or not tb:
        return False
    if len(ta) == 1 and len(tb) == 1:
        return ta == tb
    if min(len(ta), len(tb)) < 2:
        return False
    return len(ta & tb) / min(len(ta), len(tb)) >= 0.75


def dedupe_pool() -> int:
    """Havuzdaki tekrar eden fırsatları birleştirir: her gruptan en güçlüsü kalır,
    diğerleri 'merged' olur. Birleştirilen kayıt sayısını döner."""
    with store.connect() as conn:
        opps = store.list_opportunities(conn)
    parent = {o["id"]: o["id"] for o in opps}

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i

    for i, a in enumerate(opps):
        for b in opps[i + 1:]:
            if is_duplicate(a, b):
                parent[find(b["id"])] = find(a["id"])

    groups = {}
    for o in opps:
        groups.setdefault(find(o["id"]), []).append(o)
    merged = 0
    with store.connect() as conn:
        for members in groups.values():
            if len(members) < 2:
                continue
            # Paylaşılmış olan varsa o kalır; yoksa en yüksek inançlı / en zengin kayıt.
            keep = max(members, key=lambda o: (o["status"] == "posted", o.get("conviction", 0),
                                               len(o.get("key_facts", []))))
            for o in members:
                if o is not keep and o["status"] == "new":
                    store.set_opportunity_status(conn, o["id"], "merged")
                    merged += 1
                    print(f"🔗 #{o['id']} {o['title']}  →  #{keep['id']} {keep['title']}")
    return merged


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Raporlardan fırsat çıkar")
    ap.add_argument("--force", action="store_true", help="İşlenmiş raporları da yeniden işle")
    ap.add_argument("--dedupe", action="store_true", help="Yalnızca havuzdaki tekrarları birleştir")
    args = ap.parse_args()
    if args.dedupe:
        print(f"✅ {dedupe_pool()} tekrar birleştirildi.")
        raise SystemExit
    r = scan_reports(force=args.force)
    print(f"\n✅ {len(r['processed'])} rapor işlendi, havuza {r['added']} yeni fırsat eklendi"
          f"{', ' + str(r['merged']) + ' tekrar birleştirildi' if r.get('merged') else ''}.")
    for e in r["errors"]:
        print(f"❌ {e}")
