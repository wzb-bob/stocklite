# tests/test_profile.py
import os
from core.database import init_db, DB_PATH
from core.profile import get_profile, save_profile, is_onboarded


def setup_module():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    init_db()


def test_get_profile_returns_defaults():
    p = get_profile()
    assert p["experience"] == "刚入门"
    assert p["risk_style"] == "balanced"
    assert p["onboarded"] == 0


def test_save_and_get_profile():
    save_profile(experience="3年以上", risk_style="aggressive", capital=50000)
    p = get_profile()
    assert p["experience"] == "3年以上"
    assert p["risk_style"] == "aggressive"
    assert p["capital"] == 50000
    assert p["onboarded"] == 1


def test_is_onboarded():
    assert is_onboarded() is True


def test_save_profile_partial_update():
    save_profile(experience="1-3年")
    p = get_profile()
    assert p["experience"] == "1-3年"
    assert p["capital"] == 50000  # unchanged from previous save
