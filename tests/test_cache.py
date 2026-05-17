import json
import time
import os
from core.database import init_db, DB_PATH
from core.cache import get_or_fetch, invalidate_cache


def setup_module():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    init_db()


def test_get_or_fetch_calls_fetcher_on_miss():
    called = []
    def fetcher():
        called.append(1)
        return {"price": 100.5}
    result = get_or_fetch("test:miss", fetcher, ttl=60)
    assert result == {"price": 100.5}
    assert len(called) == 1


def test_get_or_fetch_returns_cache_on_hit():
    called = []
    def fetcher():
        called.append(1)
        return {"price": 999}
    result1 = get_or_fetch("test:hit", fetcher, ttl=60)
    result2 = get_or_fetch("test:hit", fetcher, ttl=60)
    assert result1 == {"price": 999}
    assert result2 == {"price": 999}
    assert len(called) == 1


def test_get_or_fetch_refresh_expired():
    called = []
    def fetcher():
        called.append(1)
        return {"price": len(called) * 100}
    result1 = get_or_fetch("test:expire", fetcher, ttl=0)  # ttl=0 means always fetch fresh
    result2 = get_or_fetch("test:expire", fetcher, ttl=0)
    assert result1 == {"price": 100}
    assert result2 == {"price": 200}
    assert len(called) == 2


def test_invalidate_cache_removes_entry():
    get_or_fetch("test:inval", lambda: {"x": 1}, ttl=999)
    invalidate_cache("test:inval")
    called = []
    def fetcher():
        called.append(1)
        return {"x": 2}
    result = get_or_fetch("test:inval", fetcher, ttl=999)
    assert result == {"x": 2}
    assert len(called) == 1
