import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "stocklite.db")

# Load .env file if present (for standalone deployment outside Claude Code)
try:
    from dotenv import load_dotenv
    _env_path = os.path.join(BASE_DIR, ".env")
    if os.path.exists(_env_path):
        load_dotenv(_env_path, override=False)
except ImportError:
    pass


def _get_secret(key: str, default: str = "") -> str:
    """Get config value from env or Streamlit secrets."""
    val = os.getenv(key, "")
    if val:
        return val
    try:
        import streamlit as st
        val = st.secrets.get(key, "")
        if val:
            return val
    except Exception:
        pass
    return default

# Security: admin password from environment variable, with dev-only fallback
ADMIN_PASSWORD = _get_secret("STOCKLITE_ADMIN_PASSWORD", "stocklite888")

# Security: secret key for session/token (auto-generated if not set)
SECRET_KEY = _get_secret("STOCKLITE_SECRET_KEY", os.urandom(32).hex())

# AI: Anthropic Claude API key (optional - enables real AI features)
# Reads from ANTHROPIC_API_KEY, or ANTHROPIC_AUTH_TOKEN as fallback (for Claude Code envs)
_apk = _get_secret("ANTHROPIC_API_KEY") or _get_secret("ANTHROPIC_AUTH_TOKEN")
ANTHROPIC_API_KEY = _apk
ANTHROPIC_BASE_URL = _get_secret("ANTHROPIC_BASE_URL")
AI_MODEL = _get_secret("STOCKLITE_AI_MODEL") or _get_secret("ANTHROPIC_MODEL", "claude-sonnet-4-6")
AI_ENABLED = bool(ANTHROPIC_API_KEY)

# Deployment
BASE_URL = _get_secret("STOCKLITE_BASE_URL", "http://localhost:8501")
DEBUG = _get_secret("STOCKLITE_DEBUG", "false").lower() == "true"

CACHE_TTL_REALTIME = 60
CACHE_TTL_KLINE_DAILY = 86400
CACHE_TTL_KLINE_WEEKLY = 86400
CACHE_TTL_FINANCIAL = 604800
CACHE_TTL_STOCK_LIST = 86400
CACHE_TTL_NEWS = 0

RISK_PROFILES = {
    "conservative": {
        "stop_loss_pct": 0.03,
        "take_profit_pct": 0.08,
        "signal_threshold": 4,
        "avoid_st": True,
        "prefer_large_cap": True,
    },
    "balanced": {
        "stop_loss_pct": 0.05,
        "take_profit_pct": 0.15,
        "signal_threshold": 3,
        "avoid_st": True,
        "prefer_large_cap": False,
    },
    "aggressive": {
        "stop_loss_pct": 0.08,
        "take_profit_pct": 0.25,
        "signal_threshold": 2,
        "avoid_st": False,
        "prefer_large_cap": False,
    },
}

BROKER_SCHEMES = {
    "ths": {
        "name": "同花顺",
        "deep_link": "ths://stock/{code}",
        "web_link": "https://trade.10jqka.com.cn/",
    },
    "eastmoney": {
        "name": "东方财富",
        "deep_link": "emstock://",
        "web_link": "https://wap.eastmoney.com/",
    },
    "futunn": {
        "name": "富途牛牛",
        "deep_link": "futunn://stock?code={code}",
        "web_link": "https://www.futunn.com/",
    },
    "huatai": {
        "name": "华泰涨乐",
        "deep_link": "zszq://",
        "web_link": "https://www.htsc.com.cn/",
    },
    "tiger": {
        "name": "老虎证券",
        "deep_link": "tigerbrokers://",
        "web_link": "https://www.itiger.com/",
    },
}

def update_admin_password(new_password: str) -> bool:
    """Update STOCKLITE_ADMIN_PASSWORD in .env file and in-memory config.
    Returns True on success."""
    import re
    global ADMIN_PASSWORD
    env_path = os.path.join(BASE_DIR, ".env")
    try:
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                content = f.read()
            if "STOCKLITE_ADMIN_PASSWORD=" in content:
                content = re.sub(
                    r'^STOCKLITE_ADMIN_PASSWORD=.*$',
                    f'STOCKLITE_ADMIN_PASSWORD={new_password}',
                    content, flags=re.MULTILINE
                )
            else:
                content += f"\nSTOCKLITE_ADMIN_PASSWORD={new_password}\n"
            with open(env_path, "w", encoding="utf-8") as f:
                f.write(content)
        # Update in-memory config
        ADMIN_PASSWORD = new_password
        os.environ["STOCKLITE_ADMIN_PASSWORD"] = new_password
        return True
    except Exception:
        return False


MARKETS = ["A股", "港股", "美股"]
EXPERIENCE_LEVELS = ["刚入门", "1-3年", "3年以上"]
TIME_BUDGETS = ["<30分钟", "30分-2小时", "全天候"]
STYLES = ["定投长持", "波段操作", "短线快进快出"]
