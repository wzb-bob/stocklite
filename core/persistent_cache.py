"""磁盘持久化缓存 — 让昂贵的扫描结果在 Streamlit 重启后依然可用"""
import json
import time
import os
from core.database import get_db

PERSIST_CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "cache")
os.makedirs(PERSIST_CACHE_DIR, exist_ok=True)


def _cache_path(key: str) -> str:
    safe = key.replace(":", "_").replace("/", "_").replace("\\", "_")
    return os.path.join(PERSIST_CACHE_DIR, f"{safe}.json")


def save_persistent(key: str, data, ttl: int = 3600):
    """Save data to disk cache with TTL."""
    try:
        payload = {
            "key": key,
            "data": data,
            "cached_at": time.time(),
            "ttl": ttl,
        }
        with open(_cache_path(key), "w", encoding="utf-8") as f:
            json.dump(payload, f, default=str, ensure_ascii=False)
    except Exception:
        pass


def load_persistent(key: str) -> tuple:
    """Load from disk cache. Returns (data, expired_bool). (None, True) if not found or expired."""
    try:
        path = _cache_path(key)
        if not os.path.exists(path):
            return None, True

        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)

        age = time.time() - payload["cached_at"]
        if age > payload["ttl"]:
            return payload["data"], True

        return payload["data"], False
    except Exception:
        return None, True


def invalidate_persistent(key: str = None):
    """Remove persistent cache entries. If key is None, clear all."""
    try:
        if key:
            path = _cache_path(key)
            if os.path.exists(path):
                os.remove(path)
        else:
            for f in os.listdir(PERSIST_CACHE_DIR):
                if f.endswith(".json"):
                    os.remove(os.path.join(PERSIST_CACHE_DIR, f))
    except Exception:
        pass


def get_persistent_stats() -> dict:
    """Return cache stats: file count, total size."""
    try:
        files = [f for f in os.listdir(PERSIST_CACHE_DIR) if f.endswith(".json")]
        total_size = sum(os.path.getsize(os.path.join(PERSIST_CACHE_DIR, f)) for f in files)
        return {"files": len(files), "size_mb": round(total_size / (1024 * 1024), 2)}
    except Exception:
        return {"files": 0, "size_mb": 0}
