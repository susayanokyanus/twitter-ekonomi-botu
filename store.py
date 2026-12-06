"""SQLite deposu: işlenmiş raporlar, fırsat havuzu ve tweet taslakları."""

import json
import random
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import List, Optional

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    path TEXT PRIMARY KEY,
    content_hash TEXT NOT NULL,
    processed_at TEXT NOT NULL,
    opportunity_count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL UNIQUE,
    report TEXT NOT NULL,
    title TEXT NOT NULL,
    theme TEXT,
    data TEXT NOT NULL,              -- çıkarılan fırsatın tam JSON'u
    conviction INTEGER NOT NULL DEFAULT 3,
    thread_worthy INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'new',   -- new | posted | skipped
    created_at TEXT NOT NULL,
    posted_at TEXT
);
CREATE TABLE IF NOT EXISTS drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,                   -- opportunity | news
    opportunity_id INTEGER REFERENCES opportunities(id),
    tweets TEXT NOT NULL,                 -- JSON list[str]
    status TEXT NOT NULL DEFAULT 'pending', -- pending | posting | ready | posted | rejected | superseded | failed
    created_at TEXT NOT NULL,
    decided_at TEXT,
    tweet_ids TEXT,
    error TEXT
);
"""


def _now() -> str:
    return datetime.now(config.TIMEZONE).isoformat(timespec="seconds")


@contextmanager
def connect(db_path=None):
    conn = sqlite3.connect(str(db_path or config.DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


# ---------- raporlar ----------

def report_hash(conn, path: str) -> Optional[str]:
    row = conn.execute("SELECT content_hash FROM reports WHERE path=?", (path,)).fetchone()
    return row["content_hash"] if row else None


def mark_report(conn, path: str, content_hash: str, count: int) -> None:
    conn.execute(
        "INSERT INTO reports(path, content_hash, processed_at, opportunity_count) VALUES (?,?,?,?) "
        "ON CONFLICT(path) DO UPDATE SET content_hash=excluded.content_hash, "
        "processed_at=excluded.processed_at, opportunity_count=excluded.opportunity_count",
        (path, content_hash, _now(), count),
    )


# ---------- fırsatlar ----------

def add_opportunity(conn, report: str, opp: dict) -> bool:
    """Fırsatı ekler; aynı anahtar (ör. aynı hisse) zaten varsa False döner."""
    cur = conn.execute(
        "INSERT OR IGNORE INTO opportunities(key, report, title, theme, data, conviction, thread_worthy, created_at) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (
            opp["key"],
            report,
            opp["title"],
            opp.get("theme"),
            json.dumps(opp, ensure_ascii=False),
            int(opp.get("conviction") or 3),
            1 if opp.get("thread_worthy") else 0,
            _now(),
        ),
    )
    return cur.rowcount == 1


def get_opportunity(conn, opp_id: int) -> Optional[dict]:
    row = conn.execute("SELECT * FROM opportunities WHERE id=?", (opp_id,)).fetchone()
    return _opp(row) if row else None


def pick_opportunity(conn, exclude_ids=()) -> Optional[dict]:
    """Paylaşılmamış bir fırsat seçer: yüksek inançlı olanlar ağır basar,
    son paylaşılan temayla aynı temadan kaçınılır."""
    rows = conn.execute("SELECT * FROM opportunities WHERE status='new'").fetchall()
    rows = [r for r in rows if r["id"] not in set(exclude_ids)]
    if not rows:
        return None
    last = conn.execute(
        "SELECT theme FROM opportunities WHERE status='posted' ORDER BY posted_at DESC LIMIT 1"
    ).fetchone()
    last_theme = last["theme"] if last else None
    candidates = [r for r in rows if not last_theme or r["theme"] != last_theme] or rows
    weights = [max(1, r["conviction"]) ** 2 for r in candidates]
    return _opp(random.choices(candidates, weights=weights, k=1)[0])


def set_opportunity_status(conn, opp_id: int, status: str) -> None:
    posted_at = _now() if status == "posted" else None
    conn.execute(
        "UPDATE opportunities SET status=?, posted_at=COALESCE(?, posted_at) WHERE id=?",
        (status, posted_at, opp_id),
    )


def list_opportunities(conn, statuses=("new", "posted")) -> List[dict]:
    q = f"SELECT * FROM opportunities WHERE status IN ({','.join('?' * len(statuses))}) ORDER BY id"
    return [_opp(r) for r in conn.execute(q, tuple(statuses)).fetchall()]


def pool_stats(conn) -> dict:
    rows = conn.execute("SELECT status, COUNT(*) c FROM opportunities GROUP BY status").fetchall()
    stats = {r["status"]: r["c"] for r in rows}
    stats["reports"] = conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0]
    return stats


def _opp(row) -> dict:
    d = json.loads(row["data"])
    d.update(id=row["id"], report=row["report"], status=row["status"])
    return d


# ---------- taslaklar ----------

def create_draft(conn, kind: str, tweets: List[str], opportunity_id: int = None) -> int:
    cur = conn.execute(
        "INSERT INTO drafts(kind, opportunity_id, tweets, created_at) VALUES (?,?,?,?)",
        (kind, opportunity_id, json.dumps(tweets, ensure_ascii=False), _now()),
    )
    return cur.lastrowid


def get_draft(conn, draft_id: int) -> Optional[dict]:
    row = conn.execute("SELECT * FROM drafts WHERE id=?", (draft_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["tweets"] = json.loads(d["tweets"])
    return d


def claim_draft(conn, draft_id: int, new_status: str, from_status: str = "pending") -> bool:
    """Taslağı yalnızca from_status durumundaysa atomik olarak yeni duruma geçirir (çift işlemi önler)."""
    cur = conn.execute(
        "UPDATE drafts SET status=?, decided_at=? WHERE id=? AND status=?",
        (new_status, _now(), draft_id, from_status),
    )
    return cur.rowcount == 1


def finish_draft(conn, draft_id: int, status: str, tweet_ids=None, error: str = None) -> None:
    conn.execute(
        "UPDATE drafts SET status=?, decided_at=?, tweet_ids=?, error=? WHERE id=?",
        (status, _now(), json.dumps(tweet_ids) if tweet_ids else None, error, draft_id),
    )


def recent_posted_tweets(conn, limit: int = 8) -> List[str]:
    rows = conn.execute(
        "SELECT tweets FROM drafts WHERE status='posted' ORDER BY decided_at DESC LIMIT ?", (limit,)
    ).fetchall()
    return [json.loads(r["tweets"])[0] for r in rows]
