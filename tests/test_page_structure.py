"""Test page structure — imports, key functions, required UI elements"""
import pytest
import os
import ast


PAGES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pages")


def get_page_files():
    """List all .py files in pages/ directory."""
    files = []
    if os.path.exists(PAGES_DIR):
        for f in sorted(os.listdir(PAGES_DIR)):
            if f.endswith(".py") and not f.startswith("_"):
                files.append(f)
    return files


def parse_file_ast(filepath: str) -> ast.Module:
    with open(filepath, "r", encoding="utf-8") as f:
        return ast.parse(f.read())


class TestAllPagesParse:
    """Every page file must be valid Python without syntax errors."""

    @pytest.mark.parametrize("filename", get_page_files())
    def test_page_parses(self, filename):
        filepath = os.path.join(PAGES_DIR, filename)
        tree = parse_file_ast(filepath)
        assert isinstance(tree, ast.Module)
        assert len(tree.body) > 0

    @pytest.mark.parametrize("filename", get_page_files())
    def test_page_has_set_page_config(self, filename):
        """Each page should set page config for proper title/icon.
        Pages launched via switch_page (e.g. stock_detail) are exempt."""
        # Pages that don't need their own set_page_config
        exempt = {"02_stock_detail.py", "07_debug.py"}
        if filename in exempt:
            pytest.skip(f"{filename} is exempt from set_page_config check")

        filepath = os.path.join(PAGES_DIR, filename)
        tree = parse_file_ast(filepath)
        has_config = False
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute):
                    if node.func.attr == "set_page_config":
                        has_config = True
        assert has_config, f"{filename} missing st.set_page_config()"


class TestAppPy:
    """Verify app.py structure."""

    def test_app_py_parses(self):
        app_path = os.path.join(os.path.dirname(PAGES_DIR), "app.py")
        tree = parse_file_ast(app_path)
        assert isinstance(tree, ast.Module)

    def test_app_has_set_page_config(self):
        app_path = os.path.join(os.path.dirname(PAGES_DIR), "app.py")
        tree = parse_file_ast(app_path)
        has_config = False
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute):
                    if node.func.attr == "set_page_config":
                        has_config = True
        assert has_config, "app.py missing st.set_page_config()"


class TestCoreModulesImport:
    """All core modules must import cleanly."""

    def test_import_backtest(self):
        from core.backtest import run_ma_cross_backtest, run_rsi_mean_reversion_backtest
        assert callable(run_ma_cross_backtest)
        assert callable(run_rsi_mean_reversion_backtest)

    def test_import_cache(self):
        from core.cache import get_or_fetch, invalidate_cache
        assert callable(get_or_fetch)
        assert callable(invalidate_cache)

    def test_import_membership(self):
        from core.membership import is_pro, get_membership, PLANS
        assert callable(is_pro)
        assert callable(get_membership)
        assert isinstance(PLANS, list)
        assert len(PLANS) > 0

    def test_import_signals(self):
        from core.signals import compute_signal_stars, interpret_signal
        assert callable(compute_signal_stars)
        assert callable(interpret_signal)

    def test_import_persistent_cache(self):
        from core.persistent_cache import save_persistent, load_persistent, get_persistent_stats
        assert callable(save_persistent)
        assert callable(load_persistent)
        assert callable(get_persistent_stats)

    def test_import_deep_link(self):
        from core.deep_link import generate_broker_links, get_preferred_broker_links
        assert callable(generate_broker_links)
        assert callable(get_preferred_broker_links)


class TestUtilsModulesImport:
    """All utils modules must import cleanly."""

    def test_import_network(self):
        from utils.network import rate_limited_call, retry_on_failure, fetch_with_protection
        assert callable(rate_limited_call)
        assert callable(fetch_with_protection)

    def test_import_logger(self):
        from utils.logger import log_error, log_warning, log_info
        from utils.logger import read_recent_logs, get_log_stats, clear_logs
        assert callable(log_error)
        assert callable(read_recent_logs)

    def test_import_validators(self):
        from utils.validators import detect_market, is_valid_stock_code, normalize_code, sanitize_text_input
        assert callable(detect_market)
        assert callable(sanitize_text_input)

    def test_import_formatters(self):
        from utils.formatters import fmt_price, fmt_pct, get_currency_symbol
        assert callable(fmt_price)
        assert callable(get_currency_symbol)

    def test_import_ui_components(self):
        from utils.ui_components import (
            render_mobile_nav, render_mobile_nav_bar,
            render_auto_refresh, render_trust_strip, render_freshness_badge,
        )
        assert callable(render_mobile_nav)
        assert callable(render_freshness_badge)

    def test_import_indicators(self):
        from utils.indicators import compute_all_indicators
        assert callable(compute_all_indicators)
