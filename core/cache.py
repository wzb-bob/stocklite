import json
import time
from core.database import get_db


def get_or_fetch(key: str, fetcher, ttl: int):
    """Get data from SQLite cache or fetch and cache it.

    Args:
        key: Unique cache key string
        fetcher: Callable returning a JSON-serializable value
        ttl: Seconds before cache expires. 0 = always fetch fresh.
    """
    if ttl <= 0:
        return fetcher()

    conn = get_db()
    row = conn.execute(
        "SELECT value, strftime('%s', created_at) as ts FROM cache WHERE key = ?", (key,)
    ).fetchone()

    if row:
        age = time.time() - float(row["ts"])
        if age < ttl:
            conn.close()
            return json.loads(row["value"])

    data = fetcher()
    conn.execute(
        "INSERT OR REPLACE INTO cache (key, value, created_at, ttl_seconds) VALUES (?, ?, datetime('now'), ?)",
        (key, json.dumps(data, default=str), ttl),
    )
    conn.commit()
    conn.close()
    return data


def invalidate_cache(key: str = None):
    """Remove a specific cache entry, or all entries if key is None."""
    conn = get_db()
    if key:
        conn.execute("DELETE FROM cache WHERE key = ?", (key,))
    else:
        conn.execute("DELETE FROM cache")
    conn.commit()
    conn.close()
