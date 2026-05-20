"""用户认证 — 注册/登录/登出，密码PBKDF2哈希 · 登录限流"""
import hashlib
import os
import time
import threading
import streamlit as st
from core.database import get_db
from core.membership import init_membership_db
from utils.logger import log_warning

# --- Login rate limiting ---
_MAX_ATTEMPTS = 5
_LOCKOUT_MINUTES = 15
_failed_logins: dict = {}

# Rate limiting for registration and password reset
_MAX_REGISTER_ATTEMPTS = 5
_MAX_RESET_ATTEMPTS = 3
_REGISTER_LOCKOUT_MINUTES = 30
_RESET_LOCKOUT_MINUTES = 60
_failed_registrations: dict = {}
_failed_resets: dict = {}

_lock = threading.Lock()


def _hash_password(password: str, salt: str = None) -> tuple:
    """PBKDF2-HMAC-SHA256 哈希密码。返回 (hash_hex, salt_hex)"""
    if salt is None:
        salt = os.urandom(32)
    elif isinstance(salt, str):
        salt = bytes.fromhex(salt)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100000)
    return dk.hex(), salt.hex()


def register_user(username: str, password: str) -> tuple:
    """注册新用户。返回 (success: bool, message: str, user_id: int|None)"""
    username = username.strip()
    if not username or len(username) < 2:
        return False, "用户名至少2个字符", None
    if len(username) > 30:
        return False, "用户名最多30个字符", None
    if not password or len(password) < 4:
        return False, "密码至少4位", None

    # Rate limiting check for registration
    now = time.time()
    with _lock:
        if username in _failed_registrations:
            attempts, first_fail_time = _failed_registrations[username]
            if attempts >= _MAX_REGISTER_ATTEMPTS:
                lockout_remaining = int(_REGISTER_LOCKOUT_MINUTES * 60 - (now - first_fail_time))
                if lockout_remaining > 0:
                    minutes = max(1, lockout_remaining // 60)
                    return False, f"注册尝试过多，请{minutes}分钟后再试", None
                else:
                    del _failed_registrations[username]

    pwd_hash, salt = _hash_password(password)
    store = f"{salt}:{pwd_hash}"

    conn = get_db()
    try:
        existing = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        if existing:
            conn.close()
            with _lock:
                prev = _failed_registrations.get(username, (0, 0))
                _failed_registrations[username] = (prev[0] + 1, now)
            return False, "用户名已存在", None
        conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, store),
        )
        conn.commit()
        user_id = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()["id"]
        user_id_str = str(user_id)

        # Initialize free membership for this user
        init_membership_db()
        existing_mem = conn.execute("SELECT id FROM membership WHERE user_id = ?", (user_id_str,)).fetchone()
        if not existing_mem:
            conn.execute(
                "INSERT INTO membership (user_id, tier, plan) VALUES (?, 'free', NULL)",
                (user_id_str,),
            )
            conn.commit()
        conn.close()
        return True, "注册成功", user_id
    except Exception as e:
        conn.close()
        return False, f"注册失败: {e}", None


def login_user(username: str, password: str) -> tuple:
    """验证登录。返回 (success: bool, message: str, user_id: int|None)"""
    username = username.strip()
    if not username or not password:
        return False, "请输入用户名和密码", None

    # Rate limiting check
    now = time.time()
    with _lock:
        if username in _failed_logins:
            attempts, first_fail_time = _failed_logins[username]
            if attempts >= _MAX_ATTEMPTS:
                lockout_remaining = int(_LOCKOUT_MINUTES * 60 - (now - first_fail_time))
                if lockout_remaining > 0:
                    minutes = max(1, lockout_remaining // 60)
                    return False, f"登录尝试过多，请 {minutes} 分钟后再试", None
                else:
                    # Lockout expired, reset
                    del _failed_logins[username]

    conn = get_db()
    row = conn.execute(
        "SELECT id, password_hash FROM users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()

    if not row:
        _record_failed_attempt(username)
        return False, "用户名或密码错误", None

    try:
        salt_hex, pwd_hash = row["password_hash"].split(":", 1)
        computed, _ = _hash_password(password, salt_hex)
        if computed != pwd_hash:
            _record_failed_attempt(username)
            return False, "用户名或密码错误", None
    except (ValueError, Exception):
        return False, "账户数据异常，请联系客服", None

    # Successful login — clear rate limit
    with _lock:
        _failed_logins.pop(username, None)

    # Update last_login
    conn = get_db()
    conn.execute("UPDATE users SET last_login = datetime('now') WHERE id = ?", (row["id"],))
    conn.commit()
    conn.close()

    log_warning("auth", f"用户 {username} 登录成功")
    return True, "登录成功", row["id"]


def _record_failed_attempt(username: str):
    """Record a failed login attempt for rate limiting."""
    now = time.time()
    with _lock:
        if username in _failed_logins:
            attempts, first_time = _failed_logins[username]
            if now - first_time > _LOCKOUT_MINUTES * 60:
                _failed_logins[username] = (1, now)
            else:
                _failed_logins[username] = (attempts + 1, first_time)
        else:
            _failed_logins[username] = (1, now)
        attempts, _ = _failed_logins[username]
        if attempts >= _MAX_ATTEMPTS:
            log_warning("auth", f"用户 {username} 登录锁定（{_MAX_ATTEMPTS}次失败）")


def clear_login_rate_limit(username: str = None):
    """Clear rate limit for a username (admin use). If None, clear all."""
    with _lock:
        if username:
            _failed_logins.pop(username, None)
            _failed_registrations.pop(username, None)
            _failed_resets.pop(username, None)
        else:
            _failed_logins.clear()
            _failed_registrations.clear()
            _failed_resets.clear()


def get_current_user() -> dict | None:
    """从 session_state 获取当前登录用户。未登录返回 None"""
    if "auth_user" in st.session_state and st.session_state.auth_user:
        return st.session_state.auth_user
    return None


def get_current_user_id() -> int | None:
    """获取当前用户 ID"""
    user = get_current_user()
    return user["id"] if user else None


def get_current_user_id_str() -> str:
    """获取当前用户 ID 字符串，未登录返回 'default'"""
    user = get_current_user()
    return str(user["id"]) if user else "default"


def set_current_user(user_id: int, username: str):
    """在 session_state 中设置当前用户"""
    st.session_state.auth_user = {"id": user_id, "username": username}


def logout_user():
    """清除登录状态"""
    st.session_state.auth_user = None


def is_logged_in() -> bool:
    """检查是否已登录"""
    return get_current_user() is not None


# ============================================================
# Password reset
# ============================================================

def init_reset_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS password_resets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            reset_code TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolved_at TEXT
        )
    """)
    conn.commit()
    conn.close()


def request_password_reset(username: str) -> tuple:
    """Submit a password reset request. Returns (success, message, reset_code)."""
    username = username.strip()
    if not username:
        return False, "请输入用户名", ""

    # Rate limiting check
    now = time.time()
    with _lock:
        if username in _failed_resets:
            attempts, first_fail_time = _failed_resets[username]
            if attempts >= _MAX_RESET_ATTEMPTS:
                lockout_remaining = int(_RESET_LOCKOUT_MINUTES * 60 - (now - first_fail_time))
                if lockout_remaining > 0:
                    minutes = max(1, lockout_remaining // 60)
                    return False, f"重置请求过多，请{minutes}分钟后再试", ""
                else:
                    del _failed_resets[username]

    # Always record this as an attempt (prevents abuse)
    with _lock:
        prev = _failed_resets.get(username, (0, 0))
        _failed_resets[username] = (prev[0] + 1, now)

    conn = get_db()
    row = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if not row:
        conn.close()
        # Don't reveal whether user exists
        return False, "如果该用户存在，重置请求已提交。请联系管理员处理。", ""

    import secrets
    reset_code = secrets.token_hex(3).upper()[:8]
    init_reset_db()
    conn.execute(
        "INSERT INTO password_resets (username, reset_code) VALUES (?, ?)",
        (username, reset_code)
    )
    conn.commit()
    conn.close()

    return True, f"重置请求已提交。验证码：**{reset_code}**（请告知管理员此验证码以完成重置）", reset_code


def admin_reset_password(username: str) -> tuple:
    """Admin: generate a temporary password for a user. Returns (success, message, temp_password)."""
    username = username.strip()
    if not username:
        return False, "请输入用户名", ""

    conn = get_db()
    row = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if not row:
        conn.close()
        return False, "用户不存在", ""

    import secrets
    temp_pwd = secrets.token_hex(4)
    pwd_hash, salt = _hash_password(temp_pwd)
    store = f"{salt}:{pwd_hash}"

    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (store, row["id"]))
    conn.commit()
    conn.close()

    return True, f"密码已重置", temp_pwd


def resolve_password_reset(request_id: int) -> tuple:
    """Mark a reset request as resolved and generate temp password. Returns (success, message, temp_password)."""
    conn = get_db()
    req = conn.execute(
        "SELECT * FROM password_resets WHERE id = ? AND status = 'pending'",
        (request_id,)
    ).fetchone()
    if not req:
        conn.close()
        return False, "请求不存在或已处理", ""

    result = admin_reset_password(req["username"])
    if result[0]:
        conn.execute(
            "UPDATE password_resets SET status = 'resolved', resolved_at = datetime('now') WHERE id = ?",
            (request_id,)
        )
        conn.commit()
    conn.close()
    return result
