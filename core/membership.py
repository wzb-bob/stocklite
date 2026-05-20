"""Membership system — tier management, activation codes, feature gates."""
import hashlib
import secrets
import time
import threading
from datetime import datetime, timedelta
from core.database import get_db

# --- Rate limiting for activation/referral redemption ---
_MAX_REDEEM_ATTEMPTS = 10
_REDEEM_LOCKOUT_MINUTES = 15
_failed_redemptions: dict = {}
_redeem_lock = threading.Lock()

# ============================================================
# Tier definitions
# ============================================================

TIERS = {
    "free": {
        "name": "免费版",
        "daily_stock_views": 3,
        "daily_ai_chats": 3,
        "screener_mode": "popular",       # only popular stocks
        "ai_news": False,                  # no AI analysis
        "backtest": False,
        "watchlist_limit": 10,
        "price_alerts": False,
    },
    "pro": {
        "name": "专业版",
        "daily_stock_views": 999,
        "daily_ai_chats": 999,
        "screener_mode": "full",           # full 5000+ stocks
        "ai_news": True,
        "backtest": True,
        "watchlist_limit": 999,
        "price_alerts": True,
    },
    "lifetime": {
        "name": "终身版",
        "daily_stock_views": 999,
        "daily_ai_chats": 999,
        "screener_mode": "full",
        "ai_news": True,
        "backtest": True,
        "watchlist_limit": 999,
        "price_alerts": True,
    },
}

PLANS = [
    {"id": "pro_monthly", "name": "专业版 · 月付", "price": 29, "period": "month", "tier": "pro"},
    {"id": "pro_quarterly", "name": "专业版 · 季付", "price": 69, "period": "quarter", "tier": "pro"},
    {"id": "lifetime", "name": "终身版", "price": 199, "period": "forever", "tier": "lifetime"},
]


# ============================================================
# Database init
# ============================================================

def init_membership_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS membership (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT DEFAULT 'default',
            tier TEXT NOT NULL DEFAULT 'free',
            plan TEXT,
            activated_at TEXT NOT NULL DEFAULT (datetime('now')),
            expires_at TEXT,
            activation_code TEXT,
            payment_tx TEXT,
            payment_amount REAL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS activation_codes (
            code TEXT PRIMARY KEY,
            plan TEXT NOT NULL,
            tier TEXT NOT NULL,
            duration_days INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            used_by TEXT,
            used_at TEXT,
            is_active INTEGER DEFAULT 1
        )
    """)
    # Ensure default free membership exists
    row = conn.execute("SELECT id FROM membership WHERE user_id = 'default'").fetchone()
    if not row:
        conn.execute(
            "INSERT INTO membership (user_id, tier, plan) VALUES ('default', 'free', NULL)"
        )
    conn.commit()
    conn.close()


# ============================================================
# Membership CRUD
# ============================================================

def get_membership(user_id: str = "default") -> dict:
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM membership WHERE user_id = ? ORDER BY id DESC LIMIT 1",
        (user_id,)
    ).fetchone()
    conn.close()
    if not row:
        return {"tier": "free", "plan": None, "expires_at": None}
    result = dict(row)
    # Check expiration
    if result.get("expires_at"):
        try:
            exp = datetime.fromisoformat(result["expires_at"])
            if exp < datetime.now():
                return {"tier": "free", "plan": None, "expires_at": None}
        except (ValueError, TypeError):
            pass
    return result


def get_tier_config(user_id: str = "default") -> dict:
    mem = get_membership(user_id)
    return TIERS.get(mem["tier"], TIERS["free"])


def activate_membership(user_id: str, plan: str, tier: str, duration_days: int,
                        activation_code: str = None, payment_tx: str = None,
                        payment_amount: float = None) -> bool:
    """Activate or extend membership."""
    conn = get_db()
    now = datetime.now()
    expires = now + timedelta(days=duration_days)

    # Check if user has existing active membership, extend it
    existing = conn.execute(
        "SELECT * FROM membership WHERE user_id = ? AND tier != 'free' ORDER BY id DESC LIMIT 1",
        (user_id,)
    ).fetchone()

    if existing:
        existing_expires = existing["expires_at"]
        if existing_expires:
            try:
                exp = datetime.fromisoformat(existing_expires)
                if exp > now:
                    expires = exp + timedelta(days=duration_days)
            except (ValueError, TypeError):
                pass

    conn.execute(
        """INSERT INTO membership (user_id, tier, plan, expires_at, activation_code, payment_tx, payment_amount)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (user_id, tier, plan, expires.isoformat(), activation_code, payment_tx, payment_amount)
    )

    # Mark activation code as used
    if activation_code:
        conn.execute(
            "UPDATE activation_codes SET used_by = ?, used_at = ?, is_active = 0 WHERE code = ?",
            (user_id, now.isoformat(), activation_code)
        )

    conn.commit()
    conn.close()
    return True


# ============================================================
# Activation codes
# ============================================================

def generate_activation_codes(plan_id: str, count: int = 10) -> list:
    """Generate activation codes for a plan. Returns list of codes."""
    plan = next((p for p in PLANS if p["id"] == plan_id), None)
    if not plan:
        return []

    duration_map = {"month": 30, "quarter": 90, "forever": 36500}
    duration_days = duration_map.get(plan["period"], 30)

    conn = get_db()
    codes = []
    for _ in range(count):
        code = "SL-" + secrets.token_hex(4).upper()
        conn.execute(
            "INSERT INTO activation_codes (code, plan, tier, duration_days) VALUES (?, ?, ?, ?)",
            (code, plan_id, plan["tier"], duration_days)
        )
        codes.append(code)
    conn.commit()
    conn.close()
    return codes


def redeem_activation_code(code: str, user_id: str = "default") -> tuple:
    """Redeem an activation code. Returns (success, message)."""
    # Rate limiting check
    now = time.time()
    with _redeem_lock:
        if user_id in _failed_redemptions:
            attempts, first_fail_time = _failed_redemptions[user_id]
            if attempts >= _MAX_REDEEM_ATTEMPTS:
                lockout_remaining = int(_REDEEM_LOCKOUT_MINUTES * 60 - (now - first_fail_time))
                if lockout_remaining > 0:
                    minutes = max(1, lockout_remaining // 60)
                    return False, f"激活尝试过多，请{minutes}分钟后再试"
                else:
                    del _failed_redemptions[user_id]

    conn = get_db()
    row = conn.execute(
        "SELECT * FROM activation_codes WHERE code = ? AND is_active = 1", (code,)
    ).fetchone()
    conn.close()

    if not row:
        with _redeem_lock:
            prev = _failed_redemptions.get(user_id, (0, 0))
            _failed_redemptions[user_id] = (prev[0] + 1, now)
        return (False, "激活码无效或已被使用")

    row = dict(row)
    activate_membership(
        user_id=user_id,
        plan=row["plan"],
        tier=row["tier"],
        duration_days=row["duration_days"],
        activation_code=code,
    )
    # Clear rate limit on success
    with _redeem_lock:
        _failed_redemptions.pop(user_id, None)
    return (True, f"激活成功！已开通 {TIERS[row['tier']]['name']}，有效期 {row['duration_days']} 天")


# ============================================================
# Usage tracking (free tier limits)
# ============================================================

def track_stock_view(user_id: str = None) -> int:
    """Track daily stock detail views. Returns count used today."""
    if user_id is None:
        try:
            from core.auth import get_current_user_id_str
            user_id = get_current_user_id_str()
        except Exception:
            user_id = "default"
    today = datetime.now().strftime("%Y-%m-%d")
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS usage_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            date TEXT NOT NULL,
            action TEXT NOT NULL,
            count INTEGER DEFAULT 1,
            UNIQUE(user_id, date, action)
        )
    """)
    conn.execute("""
        INSERT INTO usage_log (user_id, date, action, count)
        VALUES (?, ?, 'stock_view', 1)
        ON CONFLICT(user_id, date, action) DO UPDATE SET count = count + 1
    """, (user_id, today))
    conn.commit()
    row = conn.execute(
        "SELECT count FROM usage_log WHERE user_id = ? AND date = ? AND action = 'stock_view'",
        (user_id, today)
    ).fetchone()
    conn.close()
    return row["count"] if row else 0


def can_view_stock(user_id: str = None) -> bool:
    if user_id is None:
        try:
            from core.auth import get_current_user_id_str
            user_id = get_current_user_id_str()
        except Exception:
            user_id = "default"
    tier = get_tier_config(user_id)
    limit = tier["daily_stock_views"]
    if limit >= 999:
        return True
    used = track_stock_view(user_id)
    # track was already incremented; if over limit, return False
    return used <= limit


def track_ai_chat(user_id: str = None) -> int:
    """Track daily AI chat usage. Returns count used today."""
    if user_id is None:
        try:
            from core.auth import get_current_user_id_str
            user_id = get_current_user_id_str()
        except Exception:
            user_id = "default"
    today = datetime.now().strftime("%Y-%m-%d")
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS usage_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            date TEXT NOT NULL,
            action TEXT NOT NULL,
            count INTEGER DEFAULT 1,
            UNIQUE(user_id, date, action)
        )
    """)
    conn.execute("""
        INSERT INTO usage_log (user_id, date, action, count)
        VALUES (?, ?, 'ai_chat', 1)
        ON CONFLICT(user_id, date, action) DO UPDATE SET count = count + 1
    """, (user_id, today))
    conn.commit()
    row = conn.execute(
        "SELECT count FROM usage_log WHERE user_id = ? AND date = ? AND action = 'ai_chat'",
        (user_id, today)
    ).fetchone()
    conn.close()
    return row["count"] if row else 0


def can_use_ai_chat(user_id: str = None) -> bool:
    """Check if user can use AI chat today (free: 3/day, pro: unlimited)."""
    if user_id is None:
        try:
            from core.auth import get_current_user_id_str
            user_id = get_current_user_id_str()
        except Exception:
            user_id = "default"
    tier = get_tier_config(user_id)
    limit = tier.get("daily_ai_chats", 3)
    if limit >= 999:
        return True
    # Check current count WITHOUT incrementing first
    today = datetime.now().strftime("%Y-%m-%d")
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS usage_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            date TEXT NOT NULL,
            action TEXT NOT NULL,
            count INTEGER DEFAULT 1,
            UNIQUE(user_id, date, action)
        )
    """)
    conn.commit()
    row = conn.execute(
        "SELECT count FROM usage_log WHERE user_id = ? AND date = ? AND action = 'ai_chat'",
        (user_id, today)
    ).fetchone()
    conn.close()
    used = row["count"] if row else 0
    return used < limit


def get_ai_chat_remaining(user_id: str = None) -> int:
    """Get remaining AI chat count for today."""
    if user_id is None:
        try:
            from core.auth import get_current_user_id_str
            user_id = get_current_user_id_str()
        except Exception:
            user_id = "default"
    tier = get_tier_config(user_id)
    limit = tier.get("daily_ai_chats", 3)
    if limit >= 999:
        return 999
    today = datetime.now().strftime("%Y-%m-%d")
    conn = get_db()
    row = conn.execute(
        "SELECT count FROM usage_log WHERE user_id = ? AND date = ? AND action = 'ai_chat'",
        (user_id, today)
    ).fetchone()
    conn.close()
    used = row["count"] if row else 0
    return max(0, limit - used)


# ============================================================
# Feature gate helpers
# ============================================================

def is_pro(user_id: str = None) -> bool:
    if user_id is None:
        try:
            from core.auth import get_current_user_id_str
            user_id = get_current_user_id_str()
        except Exception:
            user_id = "default"
    mem = get_membership(user_id)
    return mem["tier"] in ("pro", "lifetime")


def check_feature(feature: str, user_id: str = "default") -> bool:
    """Check if user has access to a specific feature."""
    tier = get_tier_config(user_id)
    return tier.get(feature, False)


# ============================================================
# PayJS integration (WeChat/Alipay — individual developer)
# ============================================================

PAYJS_CONFIG = {
    "mchid": "",      # PayJS merchant ID (get from payjs.cn)
    "key": "",         # PayJS API key
    "notify_url": "",  # Your server callback URL
}


def create_payment(plan_id: str, user_id: str = "default") -> dict:
    """Create a payment order via PayJS. Returns payment info dict."""
    plan = next((p for p in PLANS if p["id"] == plan_id), None)
    if not plan:
        return {"error": "无效的套餐"}

    if not PAYJS_CONFIG["mchid"]:
        # No PayJS config — return manual payment info
        return {
            "mode": "manual",
            "plan": plan,
            "message": f"请扫描下方付款码支付 {plan['price']} 元，备注 {user_id}，联系客服获取激活码",
            "price": plan["price"],
            "qr_note": f"StockLite-{plan_id}-{user_id}",
        }

    # PayJS native scan payment
    import requests
    try:
        s = requests.Session()
        s.trust_env = False
        r = s.post("https://payjs.cn/api/native", data={
            "mchid": PAYJS_CONFIG["mchid"],
            "total_fee": plan["price"] * 100,  # in cents
            "out_trade_no": f"SL{int(time.time())}{secrets.token_hex(3)}",
            "body": plan["name"],
            "attach": f"{plan_id}|{user_id}",
            "notify_url": PAYJS_CONFIG["notify_url"],
        })
        data = r.json()
        if data.get("return_code") == 1:
            return {
                "mode": "payjs",
                "plan": plan,
                "qr_url": data.get("code_url", ""),
                "payjs_order_id": data.get("payjs_order_id", ""),
                "price": plan["price"],
            }
        return {"error": data.get("return_msg", "支付创建失败")}
    except Exception as e:
        return {"mode": "manual", "plan": plan, "price": plan["price"],
                "message": f"在线支付暂不可用，请联系客服。错误: {e}",
                "qr_note": f"StockLite-{plan_id}-{user_id}"}


# ============================================================
# Referral system
# ============================================================

def init_referral_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS referrals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            referrer_id TEXT NOT NULL,
            referred_id TEXT,
            code TEXT NOT NULL UNIQUE,
            reward_days INTEGER DEFAULT 0,
            status TEXT DEFAULT 'pending',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            redeemed_at TEXT
        )
    """)
    conn.commit()
    conn.close()


def generate_referral_code(user_id: str = "default") -> str:
    """Generate a unique referral code for a user."""
    import secrets
    code = "RF" + secrets.token_hex(4).upper()
    conn = get_db()
    conn.execute(
        "INSERT OR IGNORE INTO referrals (referrer_id, code) VALUES (?, ?)",
        (user_id, code)
    )
    conn.commit()
    conn.close()
    return code


def get_referral_code(user_id: str = "default") -> str:
    conn = get_db()
    row = conn.execute(
        "SELECT code FROM referrals WHERE referrer_id = ? ORDER BY id DESC LIMIT 1",
        (user_id,)
    ).fetchone()
    conn.close()
    if row:
        return row["code"]
    return generate_referral_code(user_id)


def redeem_referral(code: str, new_user_id: str = None) -> tuple:
    """Redeem a referral code. Returns (success, message, reward_days).

    Both referrer AND referred user get reward_days of pro membership.
    """
    if new_user_id is None:
        try:
            from core.auth import get_current_user_id_str
            new_user_id = get_current_user_id_str()
        except Exception:
            return (False, "请先登录再兑换推荐码", 0)
    if new_user_id == "default":
        return (False, "请先登录再兑换推荐码", 0)

    # Rate limiting (shares lock with activation code redemption)
    now = time.time()
    with _redeem_lock:
        if new_user_id in _failed_redemptions:
            attempts, first_fail_time = _failed_redemptions[new_user_id]
            if attempts >= _MAX_REDEEM_ATTEMPTS:
                lockout_remaining = int(_REDEEM_LOCKOUT_MINUTES * 60 - (now - first_fail_time))
                if lockout_remaining > 0:
                    minutes = max(1, lockout_remaining // 60)
                    return (False, f"兑换尝试过多，请{minutes}分钟后再试", 0)
                else:
                    del _failed_redemptions[new_user_id]

    conn = get_db()
    row = conn.execute(
        "SELECT * FROM referrals WHERE code = ? AND status = 'pending'", (code,)
    ).fetchone()
    if not row:
        conn.close()
        with _redeem_lock:
            prev = _failed_redemptions.get(new_user_id, (0, 0))
            _failed_redemptions[new_user_id] = (prev[0] + 1, now)
        return (False, "推荐码无效或已被使用", 0)

    referrer_id = row["referrer_id"]
    # Don't allow self-referral
    if referrer_id == new_user_id:
        conn.close()
        return (False, "不能使用自己的推荐码", 0)

    reward_days = 3  # Free pro days for both parties

    # Mark as redeemed
    conn.execute(
        "UPDATE referrals SET referred_id = ?, status = 'redeemed', reward_days = ?, redeemed_at = datetime('now') WHERE code = ?",
        (new_user_id, reward_days, code)
    )
    conn.commit()
    conn.close()

    # Give referrer a bonus activation code
    referrer_code = f"RF-REF-{code[-8:]}"
    conn = get_db()
    conn.execute(
        "INSERT OR IGNORE INTO activation_codes (code, plan, tier, duration_days) VALUES (?, 'referral', 'pro', ?)",
        (referrer_code, reward_days)
    )
    conn.commit()
    conn.close()

    # Auto-activate referred user's reward immediately
    activate_membership(
        user_id=new_user_id,
        plan="referral",
        tier="pro",
        duration_days=reward_days,
    )

    # Clear rate limit on success
    with _redeem_lock:
        _failed_redemptions.pop(new_user_id, None)
    return (True, f"兑换成功！你和推荐人各获得 {reward_days} 天专业版体验，立即生效", reward_days)


# Auto-init on import
try:
    init_membership_db()
    init_referral_db()
except Exception:
    pass
