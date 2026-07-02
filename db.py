"""
db.py — SQLite persistence for TokenSage

Stores:
  - every routing decision (query, score, route, tokens, latency, cost)
  - feedback signals used to adapt the routing threshold
  - the current adaptive threshold itself

Kept as plain sqlite3 (stdlib only) so the whole project runs with zero
extra services — good fit for a hackathon container.
"""

import sqlite3
import time
import os

DATA_DIR = os.getenv("DATA_DIR", os.path.dirname(__file__))
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "tokensage.db")

DEFAULT_THRESHOLD = 0.5


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL NOT NULL,
            query TEXT NOT NULL,
            score REAL NOT NULL,
            route TEXT NOT NULL,
            tokens_used INTEGER NOT NULL,
            tokens_saved INTEGER NOT NULL,
            latency_ms INTEGER NOT NULL,
            estimated_cost_usd REAL NOT NULL,
            feedback TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value REAL NOT NULL
        )
    """)
    cur = conn.execute("SELECT value FROM settings WHERE key = 'threshold'")
    if cur.fetchone() is None:
        conn.execute("INSERT INTO settings (key, value) VALUES ('threshold', ?)", (DEFAULT_THRESHOLD,))
    conn.commit()
    conn.close()


def get_threshold() -> float:
    conn = get_conn()
    row = conn.execute("SELECT value FROM settings WHERE key = 'threshold'").fetchone()
    conn.close()
    return row["value"] if row else DEFAULT_THRESHOLD


def set_threshold(value: float):
    conn = get_conn()
    conn.execute("UPDATE settings SET value = ? WHERE key = 'threshold'", (value,))
    conn.commit()
    conn.close()


def log_decision(query, score, route, tokens_used, tokens_saved, latency_ms, estimated_cost_usd):
    conn = get_conn()
    conn.execute("""
        INSERT INTO logs (ts, query, score, route, tokens_used, tokens_saved, latency_ms, estimated_cost_usd, feedback)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)
    """, (time.time(), query, score, route, tokens_used, tokens_saved, latency_ms, estimated_cost_usd))
    conn.commit()
    log_id = conn.execute("SELECT last_insert_rowid() as id").fetchone()["id"]
    conn.close()
    return log_id


def record_feedback(log_id: int, feedback: str):
    """feedback: 'good' or 'bad' — bad feedback on a local answer nudges threshold down (route more to cloud)."""
    conn = get_conn()
    conn.execute("UPDATE logs SET feedback = ? WHERE id = ?", (feedback, log_id))
    conn.commit()

    row = conn.execute("SELECT route FROM logs WHERE id = ?", (log_id,)).fetchone()
    conn.close()

    if row is None:
        return

    threshold = get_threshold()
    if feedback == "bad" and row["route"] == "local":
        # Local model got it wrong -> be pickier about what counts as "simple"
        threshold = max(0.15, threshold - 0.03)
    elif feedback == "good" and row["route"] == "cloud":
        # Cloud handled something fine that maybe local could've — nudge threshold up slowly
        threshold = min(0.85, threshold + 0.01)
    set_threshold(round(threshold, 3))


def get_stats():
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) as c FROM logs").fetchone()["c"]
    local = conn.execute("SELECT COUNT(*) as c FROM logs WHERE route = 'local'").fetchone()["c"]
    cloud = conn.execute("SELECT COUNT(*) as c FROM logs WHERE route = 'cloud'").fetchone()["c"]
    tokens_saved = conn.execute("SELECT COALESCE(SUM(tokens_saved),0) as s FROM logs").fetchone()["s"]
    cost_all_cloud = conn.execute("SELECT COALESCE(SUM(tokens_used + tokens_saved),0) as s FROM logs").fetchone()["s"]
    cost_actual = conn.execute("SELECT COALESCE(SUM(estimated_cost_usd),0) as s FROM logs").fetchone()["s"]
    recent = conn.execute("SELECT * FROM logs ORDER BY id DESC LIMIT 20").fetchall()
    conn.close()

    return {
        "total_queries": total,
        "local_count": local,
        "cloud_count": cloud,
        "local_pct": round(100 * local / total, 1) if total else 0,
        "tokens_saved": tokens_saved,
        "estimated_cost_usd": round(cost_actual, 4),
        "current_threshold": get_threshold(),
        "recent": [dict(r) for r in recent],
    }
