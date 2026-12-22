"""SQLite state: projects, stage runs, approvals, questions, settings."""
import sqlite3
import threading
import time
from contextlib import contextmanager

from .config import DATA_DIR, DEFAULT_SETTINGS

_DB = DATA_DIR / "platform.db"
_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at REAL, mendix_version TEXT,
  source_file TEXT, design_system TEXT DEFAULT 'ksb-mdc',
  security_profiles TEXT DEFAULT 'owasp-asvs-5.0-L2,gdpr,ksb-internal', closed INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT, stage INTEGER, scope TEXT DEFAULT 'project',
  round INTEGER DEFAULT 1, status TEXT, started_at REAL, finished_at REAL, log_path TEXT,
  summary TEXT, error TEXT, revision_comment TEXT, session_id TEXT, cost_usd REAL, provider TEXT
);
CREATE TABLE IF NOT EXISTS approvals (
  id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER, decision TEXT, comment TEXT,
  approver TEXT, at REAL, content_hash TEXT
);
CREATE TABLE IF NOT EXISTS questions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT, run_id INTEGER, text TEXT,
  status TEXT DEFAULT 'open', answer TEXT, created_at REAL, answered_at REAL
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
"""


def _connect():
    con = sqlite3.connect(_DB, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


_con = _connect()
with _lock:
    _con.executescript(SCHEMA)
    _cols = {r[1] for r in _con.execute("PRAGMA table_info(runs)")}
    for _c in ("tokens_in", "tokens_out", "tokens_cached"):
        if _c not in _cols:  # upgrade databases from earlier versions
            _con.execute(f"ALTER TABLE runs ADD COLUMN {_c} INTEGER")
    if "attention" not in _cols:
        _con.execute("ALTER TABLE runs ADD COLUMN attention TEXT")
    _con.execute("""CREATE TABLE IF NOT EXISTS usage (
        id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT, run_id INTEGER, stage INTEGER, scope TEXT,
        agent TEXT, model TEXT, tokens_in INTEGER, tokens_cached INTEGER, tokens_out INTEGER,
        cost_usd REAL, at TEXT, backfilled INTEGER DEFAULT 0)""")
    _qcols = {r[1] for r in _con.execute("PRAGMA table_info(questions)")}
    for _c in ("recommendation", "options", "rationale"):
        if _c not in _qcols:
            _con.execute(f"ALTER TABLE questions ADD COLUMN {_c} TEXT")
    _con.commit()


@contextmanager
def tx():
    with _lock:
        try:
            yield _con
            _con.commit()
        except Exception:
            _con.rollback()
            raise


def q(sql, *args):
    with _lock:
        return [dict(r) for r in _con.execute(sql, args).fetchall()]


def one(sql, *args):
    rows = q(sql, *args)
    return rows[0] if rows else None


def exec_(sql, *args):
    with tx() as c:
        cur = c.execute(sql, args)
        return cur.lastrowid


def get_settings():
    s = dict(DEFAULT_SETTINGS)
    for r in q("SELECT key, value FROM settings"):
        s[r["key"]] = r["value"]
    return s


def set_setting(key, value):
    exec_("INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", key, str(value))


def now():
    return time.time()
