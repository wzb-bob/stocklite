"""Test core/persistent_cache.py — disk-based cache persistence"""
import pytest
from core.persistent_cache import (
    save_persistent, load_persistent, invalidate_persistent, get_persistent_stats,
)


class TestPersistentCache:
    def setup_method(self):
        invalidate_persistent()

    def teardown_method(self):
        invalidate_persistent()

    def test_save_and_load_returns_data(self):
        save_persistent("test_key", {"name": "茅台", "code": "600519"}, ttl=3600)
        data, expired = load_persistent("test_key")
        assert data == {"name": "茅台", "code": "600519"}
        assert expired is False

    def test_load_nonexistent_returns_none(self):
        data, expired = load_persistent("nonexistent_key")
        assert data is None
        assert expired is True

    def test_save_and_load_list(self):
        data = [{"a": 1}, {"b": 2}, {"c": 3}]
        save_persistent("list_key", data, ttl=3600)
        loaded, expired = load_persistent("list_key")
        assert loaded == data
        assert not expired

    def test_expired_ttl_marks_expired(self):
        save_persistent("expire_key", "value", ttl=0)  # Immediate expiry
        import time
        time.sleep(0.01)
        data, expired = load_persistent("expire_key")
        assert expired is True
        assert data is not None  # Still returns data, but marks expired

    def test_invalidate_single_key(self):
        save_persistent("k1", "v1", ttl=600)
        save_persistent("k2", "v2", ttl=600)
        invalidate_persistent("k1")
        d1, _ = load_persistent("k1")
        d2, _ = load_persistent("k2")
        assert d1 is None
        assert d2 == "v2"

    def test_invalidate_all_keys(self):
        save_persistent("k1", "v1", ttl=600)
        save_persistent("k2", "v2", ttl=600)
        invalidate_persistent()
        assert load_persistent("k1")[0] is None
        assert load_persistent("k2")[0] is None

    def test_get_stats(self):
        save_persistent("s1", "x" * 100, ttl=600)
        save_persistent("s2", "y" * 200, ttl=600)
        stats = get_persistent_stats()
        assert stats["files"] == 2
        assert stats["size_mb"] >= 0  # Small files may round to 0

    def test_save_bad_data_does_not_crash(self):
        """Save should handle unserializable data gracefully."""
        try:
            save_persistent("bad", object(), ttl=600)
        except Exception:
            pytest.fail("save_persistent raised unexpectedly")
