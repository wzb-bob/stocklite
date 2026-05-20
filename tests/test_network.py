"""Test utils/network.py — rate limiter + retry logic"""
import pytest
import time
from unittest.mock import patch, MagicMock
from utils.network import (
    rate_limited_call, retry_on_failure, fetch_with_protection, clear_rate_limit_cache,
)


class TestRateLimiter:
    def setup_method(self):
        clear_rate_limit_cache()

    def test_first_call_returns_result(self):
        def fn(x):
            return x * 2

        result = rate_limited_call("test1", fn, 30, 5)
        assert result == 10

    def test_second_call_within_window_returns_cached(self):
        call_count = [0]

        def fn(x):
            call_count[0] += 1
            return x * 3

        r1 = rate_limited_call("test2", fn, 60, 4)
        r2 = rate_limited_call("test2", fn, 60, 4)

        assert r1 == 12
        assert r2 == 12
        assert call_count[0] == 1

    def test_different_keys_not_cached(self):
        call_count = [0]

        def fn(x):
            call_count[0] += 1
            return x

        rate_limited_call("key_a", fn, 60, 1)
        rate_limited_call("key_b", fn, 60, 2)

        assert call_count[0] == 2

    def test_expired_cache_re_fetches(self):
        call_count = [0]

        def fn(x):
            call_count[0] += 1
            return x

        rate_limited_call("test3", fn, 0, 10)
        rate_limited_call("test3", fn, 0, 10)

        assert call_count[0] == 2

    def test_clear_cache_allows_re_fetch(self):
        call_count = [0]

        def fn():
            call_count[0] += 1
            return "data"

        rate_limited_call("test4", fn, 600)
        clear_rate_limit_cache()
        rate_limited_call("test4", fn, 600)

        assert call_count[0] == 2


class TestRetryOnFailure:
    def test_retries_on_failure(self):
        call_count = [0]

        @retry_on_failure(max_retries=2, delay=0.01)
        def flaky():
            call_count[0] += 1
            if call_count[0] < 3:
                raise ValueError("temporary error")
            return "success"

        result = flaky()
        assert result == "success"
        assert call_count[0] == 3

    def test_raises_after_max_retries(self):
        call_count = [0]

        @retry_on_failure(max_retries=2, delay=0.01)
        def always_fails():
            call_count[0] += 1
            raise RuntimeError("permanent error")

        with pytest.raises(RuntimeError):
            always_fails()

        assert call_count[0] == 3

    def test_success_on_first_try_no_retry(self):
        call_count = [0]

        @retry_on_failure(max_retries=2, delay=0.01)
        def works():
            call_count[0] += 1
            return "ok"

        result = works()
        assert result == "ok"
        assert call_count[0] == 1


class TestFetchWithProtection:
    def setup_method(self):
        clear_rate_limit_cache()

    def test_combined_rate_limit_and_retry(self):
        call_count = [0]

        def fn(x):
            call_count[0] += 1
            return x * 10

        r1 = fetch_with_protection("combo1", fn, 60, 1, 0.01, 3)
        r2 = fetch_with_protection("combo1", fn, 60, 1, 0.01, 3)

        assert r1 == 30
        assert r2 == 30
        assert call_count[0] == 1

    def test_retry_within_protection(self):
        call_count = [0]

        def flaky_fn(x):
            call_count[0] += 1
            if call_count[0] < 3:
                raise ValueError("fail")
            return x

        result = fetch_with_protection("combo2", flaky_fn, 0, 3, 0.01, 7)
        assert result == 7
        assert call_count[0] == 3
