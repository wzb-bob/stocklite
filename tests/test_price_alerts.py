"""Test price alert system — create, check, trigger, manage."""
import pytest
from unittest.mock import patch, MagicMock


class TestAlertInit:
    def test_init_db_runs(self):
        from core.price_alerts import init_alerts_db
        init_alerts_db()  # Should not raise

    def test_get_alerts_returns_list(self):
        from core.price_alerts import get_user_alerts
        alerts = get_user_alerts("test_user_alerts_list")
        assert isinstance(alerts, list)


class TestCreateAlert:
    def test_create_requires_pro(self):
        from core.price_alerts import create_alert
        with patch("core.price_alerts.is_pro", return_value=False):
            success, msg, aid = create_alert("user1", "600519", "茅台", "A股", 2000, "above")
            assert success is False
            assert "专业版" in msg

    def test_create_rejects_zero_price(self):
        from core.price_alerts import create_alert
        with patch("core.price_alerts.is_pro", return_value=True):
            success, msg, aid = create_alert("user1", "600519", "茅台", "A股", 0, "above")
            assert success is False

    def test_create_rejects_bad_direction(self):
        from core.price_alerts import create_alert
        with patch("core.price_alerts.is_pro", return_value=True):
            success, msg, aid = create_alert("user1", "600519", "茅台", "A股", 2000, "sideways")
            assert success is False

    def test_create_alert_success(self):
        from core.price_alerts import create_alert, delete_alert, get_user_alerts
        import time
        uid = f"test_alert_{time.time()}"
        with patch("core.price_alerts.is_pro", return_value=True):
            success, msg, aid = create_alert(uid, "600519", "茅台", "A股", 2000, "above")
            assert success is True
            assert aid is not None
            # Cleanup
            delete_alert(aid, uid)


class TestCheckAlerts:
    def test_check_returns_empty_for_free_user(self):
        from core.price_alerts import check_alerts
        with patch("core.price_alerts.is_pro", return_value=False):
            result = check_alerts("user1")
            assert result == []

    def test_check_with_price_triggers_above(self):
        from core.price_alerts import check_alerts, delete_alert, create_alert
        import time
        uid = f"test_check_{time.time()}"
        with patch("core.price_alerts.is_pro", return_value=True):
            success, msg, aid = create_alert(uid, "600519", "茅台", "A股", 100, "above")
            assert success
            price_map = {"600519": {"price": 150, "name": "茅台"}}
            triggered = check_alerts(uid, current_price_map=price_map)
            # Price 150 >= target 100 should trigger
            triggered_codes = [t["code"] for t in triggered]
            assert "600519" in triggered_codes
            # Cleanup
            delete_alert(aid, uid)

    def test_check_below_trigger(self):
        from core.price_alerts import check_alerts, delete_alert, create_alert
        import time
        uid = f"test_check_below_{time.time()}"
        with patch("core.price_alerts.is_pro", return_value=True):
            success, msg, aid = create_alert(uid, "000001", "平安", "A股", 50, "below")
            assert success
            price_map = {"000001": {"price": 45, "name": "平安"}}
            triggered = check_alerts(uid, current_price_map=price_map)
            triggered_codes = [t["code"] for t in triggered]
            assert "000001" in triggered_codes
            delete_alert(aid, uid)

    def test_check_no_trigger_when_price_not_hit(self):
        from core.price_alerts import check_alerts, delete_alert, create_alert
        import time
        uid = f"test_no_trig_{time.time()}"
        with patch("core.price_alerts.is_pro", return_value=True):
            success, msg, aid = create_alert(uid, "600519", "茅台", "A股", 2000, "above")
            assert success
            price_map = {"600519": {"price": 1500, "name": "茅台"}}
            triggered = check_alerts(uid, current_price_map=price_map)
            assert len(triggered) == 0
            delete_alert(aid, uid)


class TestDeleteAlert:
    def test_delete_removes_alert(self):
        from core.price_alerts import create_alert, delete_alert, get_user_alerts
        import time
        uid = f"test_del_{time.time()}"
        with patch("core.price_alerts.is_pro", return_value=True):
            success, msg, aid = create_alert(uid, "600519", "茅台", "A股", 2000, "above")
            assert success
            deleted = delete_alert(aid, uid)
            assert deleted is True
            # Verify gone
            alerts = get_user_alerts(uid)
            alert_ids = [a["id"] for a in alerts]
            assert aid not in alert_ids


class TestReactivate:
    def test_reactivate_triggered_alert(self):
        from core.price_alerts import check_alerts, delete_alert, create_alert, reactivate_alert, get_user_alerts
        import time
        uid = f"test_reactive_{time.time()}"
        with patch("core.price_alerts.is_pro", return_value=True):
            success, msg, aid = create_alert(uid, "600519", "茅台", "A股", 100, "above")
            price_map = {"600519": {"price": 150, "name": "茅台"}}
            check_alerts(uid, current_price_map=price_map)
            # Now it should be triggered
            result = reactivate_alert(aid, uid)
            assert result is True
            # Verify active again
            alerts = get_user_alerts(uid)
            for a in alerts:
                if a["id"] == aid:
                    assert a["status"] == "active"
            delete_alert(aid, uid)
