"""网络请求工具 — 频率限制 + 自动重试"""
import time
import threading
import functools
from typing import Any, Callable, Dict, Tuple


# ============================================================
# In-memory rate limiter
# ============================================================

_lock = threading.Lock()
_call_times: Dict[str, float] = {}
_result_cache: Dict[str, Tuple[float, Any]] = {}


def _clean_old_entries(now: float):
    """Remove expired entries to prevent memory leak."""
    expired = [k for k, (ts, _) in _result_cache.items() if now - ts > 600]
    for k in expired:
        _result_cache.pop(k, None)
        _call_times.pop(k, None)


def rate_limited_call(key: str, fn: Callable, min_interval: float = 30.0, *args, **kwargs) -> Any:
    """
    对同一 key 在 min_interval 秒内复用缓存结果。
    用于防止同一股票/接口在短时间内被重复请求。
    """
    now = time.time()

    with _lock:
        _clean_old_entries(now)

        if key in _call_times and key in _result_cache:
            last_time = _call_times[key]
            if now - last_time < min_interval:
                return _result_cache[key][1]

        _call_times.pop(key, None)
        _result_cache.pop(key, None)

    # Execute outside lock to avoid blocking other threads
    try:
        result = fn(*args, **kwargs)
    except Exception:
        raise

    with _lock:
        _call_times[key] = now
        _result_cache[key] = (now, result)

    return result


def clear_rate_limit_cache():
    """Clear all rate limit state."""
    with _lock:
        _call_times.clear()
        _result_cache.clear()


# ============================================================
# Auto-retry
# ============================================================

def retry_on_failure(max_retries: int = 2, delay: float = 1.0):
    """
    装饰器：自动重试失败的函数调用。
    适用于 akshare/sina 等偶尔超时的外部 API。
    """
    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            last_exc = None
            for attempt in range(max_retries + 1):
                try:
                    return fn(*args, **kwargs)
                except Exception as e:
                    last_exc = e
                    if attempt < max_retries:
                        time.sleep(delay * (attempt + 1))
            raise last_exc
        return wrapper
    return decorator


# ============================================================
# Combo: rate-limit + retry for data-fetching functions
# ============================================================

def fetch_with_protection(
    key: str,
    fn: Callable,
    min_interval: float = 30.0,
    max_retries: int = 2,
    retry_delay: float = 1.0,
    *args,
    **kwargs,
) -> Any:
    """
    组合调用：先检查频率限制，执行时自动重试。
    适用于 all data source 数据获取函数。
    """
    def _call():
        last_exc = None
        for attempt in range(max_retries + 1):
            try:
                return fn(*args, **kwargs)
            except Exception as e:
                last_exc = e
                if attempt < max_retries:
                    time.sleep(retry_delay * (attempt + 1))
        raise last_exc

    return rate_limited_call(key, _call, min_interval)
