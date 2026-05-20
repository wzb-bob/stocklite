"""Smoke test: verify all core modules and page files import without error."""
import sys
import ast


def test_import_core_modules():
    modules = [
        "core.database",
        "core.profile",
        "core.signals",
        "core.deep_link",
        "core.backtest",
        "core.cache",
        "core.membership",
        "core.payment",
        "core.onboarding",
    ]
    for mod in modules:
        try:
            __import__(mod)
        except ImportError as e:
            assert False, f"Failed to import {mod}: {e}"


def test_import_utils_modules():
    modules = [
        "utils.indicators",
        "utils.formatters",
        "utils.validators",
        "utils.ui_components",
    ]
    for mod in modules:
        try:
            __import__(mod)
        except ImportError as e:
            assert False, f"Failed to import {mod}: {e}"


def test_import_data_sources():
    modules = [
        "data_sources.a_share",
        "data_sources.hk_share",
        "data_sources.us_share",
        "data_sources.news",
        "data_sources.stock_lists",
    ]
    for mod in modules:
        try:
            __import__(mod)
        except ImportError as e:
            assert False, f"Failed to import {mod}: {e}"


def test_page_files_parse_without_syntax_error():
    import os
    pages_dir = os.path.join(os.path.dirname(__file__), "..", "pages")
    if not os.path.isdir(pages_dir):
        return
    for fname in os.listdir(pages_dir):
        if fname.endswith(".py") and fname != "__init__.py":
            path = os.path.join(pages_dir, fname)
            with open(path, encoding="utf-8") as f:
                try:
                    ast.parse(f.read())
                except SyntaxError as e:
                    assert False, f"Syntax error in {fname}: {e}"


def test_app_py_parses():
    import os
    app_path = os.path.join(os.path.dirname(__file__), "..", "app.py")
    if os.path.exists(app_path):
        with open(app_path, encoding="utf-8") as f:
            try:
                ast.parse(f.read())
            except SyntaxError as e:
                assert False, f"Syntax error in app.py: {e}"
