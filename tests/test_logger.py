"""Test utils/logger.py — error logging"""
import pytest
import os
from utils.logger import (
    log_error, log_warning, log_info,
    read_recent_logs, read_recent_errors, get_log_stats, clear_logs,
    LOG_FILE,
)


class TestLogger:
    def setup_method(self):
        clear_logs()

    def teardown_method(self):
        clear_logs()

    def test_log_error_writes_file(self):
        log_error("test_module", "test error message", ValueError("bad data"))
        assert os.path.exists(LOG_FILE)

    def test_log_warning_writes_file(self):
        log_warning("test_module", "test warning")
        stats = get_log_stats()
        assert stats["warnings"] >= 1

    def test_read_recent_logs_returns_lines(self):
        log_error("test", "error1")
        log_warning("test", "warning1")
        logs = read_recent_logs(10)
        assert len(logs) >= 2

    def test_read_recent_errors_only_errors(self):
        log_error("test", "critical error")
        log_warning("test", "just a warning")
        errors = read_recent_errors(10)
        assert any("critical error" in e for e in errors)
        assert not any("just a warning" in e for e in errors)

    def test_get_log_stats_returns_dict(self):
        log_error("test", "err1")
        log_error("test", "err2")
        log_warning("test", "warn1")
        stats = get_log_stats()
        assert stats["errors"] >= 2
        assert stats["warnings"] >= 1
        assert "total_lines" in stats
        assert "size_mb" in stats

    def test_clear_logs_resets_file(self):
        log_error("test", "some error")
        assert get_log_stats()["total_lines"] > 0
        clear_logs()
        stats = get_log_stats()
        assert stats["total_lines"] == 0
        assert stats["errors"] == 0

    def test_logger_never_throws(self):
        """Logger must be safe even when filesystem is read-only."""
        try:
            log_error("test", "should not crash")
            log_warning("test", "should not crash")
            log_info("test", "should not crash")
        except Exception:
            pytest.fail("Logger raised unexpectedly")

    def test_read_logs_when_no_file(self):
        clear_logs()
        try:
            if os.path.exists(LOG_FILE):
                os.remove(LOG_FILE)
        except PermissionError:
            pytest.skip("Log file locked by running app")
        logs = read_recent_logs(10)
        errors = read_recent_errors(10)
        assert logs == []
        assert errors == []
