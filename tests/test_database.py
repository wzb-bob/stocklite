import sqlite3
import os
from core.database import get_db, init_db, DB_PATH


def teardown_module():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)


def test_init_db_creates_tables():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [row[0] for row in cursor.fetchall()]
    conn.close()
    assert "profile" in tables
    assert "watchlist" in tables
    assert "cache" in tables
    assert "sim_trades" in tables


def test_get_db_returns_connection():
    conn = get_db()
    assert conn is not None
    conn.execute("SELECT 1")
    conn.close()


def test_init_db_idempotent():
    init_db()
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [row[0] for row in cursor.fetchall()]
    conn.close()
    assert "profile" in tables
    assert "watchlist" in tables
    assert "cache" in tables
    assert "sim_trades" in tables
