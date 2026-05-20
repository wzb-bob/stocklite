"""Test LLM module — graceful degradation, caching, and API key detection."""
import pytest
import time
from unittest.mock import patch, MagicMock

import config


class TestAIAvailability:
    def test_is_ai_available_false_without_key(self):
        from core.llm import is_ai_available
        # Without ANTHROPIC_API_KEY set, should be False
        if not config.ANTHROPIC_API_KEY:
            assert is_ai_available() is False

    def test_is_ai_available_true_with_key(self):
        with patch.object(config, "ANTHROPIC_API_KEY", "sk-fake-key-for-test"), \
             patch.object(config, "AI_ENABLED", True), \
             patch("core.llm.AI_ENABLED", True):
            from core.llm import is_ai_available
            assert is_ai_available() is True


class TestCacheKey:
    def test_cache_key_deterministic(self):
        from core.llm import _cache_key
        a = _cache_key("hello", "system")
        b = _cache_key("hello", "system")
        assert a == b

    def test_cache_key_different_for_different_input(self):
        from core.llm import _cache_key
        a = _cache_key("hello", "sys1")
        b = _cache_key("hello", "sys2")
        assert a != b

    def test_cache_key_different_for_different_prompt(self):
        from core.llm import _cache_key
        a = _cache_key("prompt A")
        b = _cache_key("prompt B")
        assert a != b


class TestCallClaudeNoAPI:
    def test_call_claude_returns_none_without_key(self):
        with patch("core.llm.AI_ENABLED", False):
            from core.llm import _call_claude
            result = _call_claude("You are helpful", "Hello")
            assert result is None


class TestPublicFunctionsNoAPI:
    def test_stock_analysis_returns_none(self):
        with patch("core.llm.AI_ENABLED", False):
            from core.llm import stock_analysis
            data = {"name": "茅台", "code": "600519", "price": 1800, "stars": 4}
            result = stock_analysis(data)
            assert result is None

    def test_news_analysis_returns_none(self):
        with patch("core.llm.AI_ENABLED", False):
            from core.llm import news_analysis
            result = news_analysis("test news text", {"sentiment": {"label": "利好"}})
            assert result is None

    def test_market_scan_analysis_returns_none(self):
        with patch("core.llm.AI_ENABLED", False):
            from core.llm import market_scan_analysis
            result = market_scan_analysis([{"code": "600519", "name": "茅台", "stars": 4}])
            assert result is None

    def test_general_chat_returns_none(self):
        with patch("core.llm.AI_ENABLED", False):
            from core.llm import general_chat
            result = general_chat("今天市场怎么样")
            assert result is None


class TestWarmupCheck:
    def test_warmup_returns_unavailable_without_key(self):
        with patch("core.llm.AI_ENABLED", False):
            from core.llm import warmup_check
            result = warmup_check()
            assert result["available"] is False
            assert "error" in result

    def test_warmup_structure(self):
        from core.llm import warmup_check
        result = warmup_check()
        assert "available" in result
        assert "model" in result
        assert "latency_ms" in result
        assert "error" in result


class TestCacheTTL:
    def test_cache_expires_after_ttl(self):
        import sys
        import core.llm as llm_mod
        from core.llm import _cache_key, CACHE_TTL

        with llm_mod._cache_lock:
            llm_mod._cache.clear()
            key = _cache_key("expired_cache_test", "test_system")
            llm_mod._cache[key] = ("old_result", time.time() - CACHE_TTL - 1)

        with patch.object(llm_mod, "AI_ENABLED", True), \
             patch.object(llm_mod, "ANTHROPIC_API_KEY", "sk-test"):
            # Mock the anthropic module inside core.llm's namespace
            mock_anthropic = MagicMock()
            mock_response = MagicMock()
            mock_response.content = [MagicMock()]
            mock_response.content[0].text = "fresh response"
            mock_client = MagicMock()
            mock_client.messages.create.return_value = mock_response
            mock_anthropic.Anthropic.return_value = mock_client
            with patch.dict(sys.modules, {"anthropic": mock_anthropic}):
                result = llm_mod._call_claude("system", "expired_cache_test")
                assert result == "fresh response"


class TestClearCache:
    def test_clear_cache_empties_all(self):
        from core.llm import _cache, _cache_lock, clear_cache
        with _cache_lock:
            _cache["key1"] = ("val1", time.time())
            _cache["key2"] = ("val2", time.time())
            assert len(_cache) >= 2

        clear_cache()

        with _cache_lock:
            assert len(_cache) == 0


class TestModuleImport:
    def test_all_exports_importable(self):
        from core.llm import (
            is_ai_available, stock_analysis, news_analysis,
            market_scan_analysis, general_chat, warmup_check,
            clear_cache, _call_claude, _cache_key, _cache, _cache_lock
        )
        assert callable(is_ai_available)
        assert callable(stock_analysis)
        assert callable(news_analysis)
        assert callable(market_scan_analysis)
        assert callable(general_chat)
        assert callable(warmup_check)
        assert callable(clear_cache)
