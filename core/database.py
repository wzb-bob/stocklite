import sqlite3
import os
from contextlib import contextmanager
from config import DB_PATH


class _DBWrapper:
    """Wrapper that makes get_db() usable as both regular connection and context manager."""

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def __enter__(self):
        return self._conn

    def __exit__(self, *args):
        self._conn.close()

    def __getattr__(self, name):
        return getattr(self._conn, name)

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    experience TEXT NOT NULL DEFAULT '刚入门',
    time_budget TEXT NOT NULL DEFAULT '<30分钟',
    markets TEXT NOT NULL DEFAULT 'A股',
    risk_style TEXT NOT NULL DEFAULT 'balanced',
    capital REAL NOT NULL DEFAULT 0,
    trade_style TEXT NOT NULL DEFAULT '波段操作',
    broker TEXT DEFAULT '',
    onboarded INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS watchlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    market TEXT NOT NULL,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(code)
);

CREATE TABLE IF NOT EXISTS cache (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ttl_seconds INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS daily_views (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    view_date TEXT NOT NULL,
    view_count INTEGER DEFAULT 1,
    UNIQUE(user_id, view_date),
    FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS sim_trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    market TEXT NOT NULL,
    trade_type TEXT NOT NULL CHECK(trade_type IN ('buy', 'sell')),
    price REAL NOT NULL,
    quantity INTEGER NOT NULL,
    amount REAL NOT NULL,
    stop_loss REAL,
    take_profit REAL,
    signal_stars INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


def _get_db_raw() -> sqlite3.Connection:
    """Internal: return a raw sqlite3 connection (used by init_db)."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def get_db() -> _DBWrapper:
    """Return a database connection wrapper.

    Use as context manager for automatic close:
        with get_db() as conn:
            rows = conn.execute("SELECT ...").fetchall()

    Or manually with .close():
        conn = get_db()
        rows = conn.execute("SELECT ...").fetchall()
        conn.close()
    """
    return _DBWrapper(_get_db_raw())


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = get_db()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
