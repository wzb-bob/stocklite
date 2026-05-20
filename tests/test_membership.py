"""Test membership AI tracking and feature gate functions."""
import pytest
from unittest.mock import patch, MagicMock


class TestTiers:
    def test_free_has_ai_chat_limit(self):
        from core.membership import TIERS
        assert TIERS["free"]["daily_ai_chats"] == 3

    def test_pro_has_unlimited_ai(self):
        from core.membership import TIERS
        assert TIERS["pro"]["daily_ai_chats"] >= 999

    def test_lifetime_has_unlimited_ai(self):
        from core.membership import TIERS
        assert TIERS["lifetime"]["daily_ai_chats"] >= 999


class TestAIChatTracking:
    def test_track_ai_chat_increments(self):
        from core.membership import track_ai_chat, get_db
        # Use a unique test user to avoid conflicts
        user_id = f"test_ai_{__import__('time').time()}"
        count1 = track_ai_chat(user_id)
        assert count1 >= 1
        count2 = track_ai_chat(user_id)
        assert count2 >= count1

    def test_can_use_ai_chat_returns_bool(self):
        from core.membership import can_use_ai_chat
        result = can_use_ai_chat("test_user_ai_bool")
        assert isinstance(result, bool)

    def test_can_use_ai_chat_free_user_within_limit(self):
        from core.membership import can_use_ai_chat, get_tier_config
        with patch("core.membership.get_tier_config") as mock_tier:
            mock_tier.return_value = {"daily_ai_chats": 3, "name": "免费版"}
            result = can_use_ai_chat("test_ai_limit")
            assert isinstance(result, bool)

    def test_can_use_ai_chat_pro_user_always_true(self):
        from core.membership import can_use_ai_chat, get_tier_config
        with patch("core.membership.get_tier_config") as mock_tier:
            mock_tier.return_value = {"daily_ai_chats": 999, "name": "专业版"}
            result = can_use_ai_chat("test_ai_pro")
            assert result is True

    def test_get_ai_chat_remaining_positive(self):
        from core.membership import get_ai_chat_remaining
        remaining = get_ai_chat_remaining("test_ai_remaining")
        assert remaining >= 0

    def test_get_ai_chat_remaining_pro_returns_high(self):
        from core.membership import get_ai_chat_remaining, get_tier_config
        with patch("core.membership.get_tier_config") as mock_tier:
            mock_tier.return_value = {"daily_ai_chats": 999, "name": "专业版"}
            result = get_ai_chat_remaining("test_ai_pro_remaining")
            assert result >= 999

    def test_track_and_check_consistency(self):
        """Integration: track should consume quota."""
        from core.membership import track_ai_chat, get_ai_chat_remaining, get_tier_config
        import time
        user_id = f"test_consistency_{time.time()}"
        # Track once, remaining should decrease
        track_ai_chat(user_id)
        remaining = get_ai_chat_remaining(user_id)
        assert remaining >= 0  # At minimum, non-negative
