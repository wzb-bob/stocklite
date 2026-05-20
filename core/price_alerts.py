"""Price alert system — set target prices, trigger on real-time check.

Pro/Lifetime users can create alerts for watched stocks.
Alerts are checked on homepage and stock detail page loads.
"""
from datetime import datetime
from core.database import get_db
from core.membership import is_pro, get_tier_config
from utils.logger import log_info
from typing import Optional


def init_alerts_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS price_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            code TEXT NOT NULL,
            name TEXT NOT NULL,
            market TEXT NOT NULL,
            target_price REAL NOT NULL,
            direction TEXT NOT NULL DEFAULT 'above',
            current_price REAL,
            status TEXT DEFAULT 'active',
            triggered_at TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def create_alert(user_id: str, code: str, name: str, market: str,
                 target_price: float, direction: str = "above") -> tuple:
    """Create a new price alert. Returns (success, message, alert_id)."""
    if not is_pro(user_id):
        return False, "价格预警为专业版功能，请先升级", None

    if target_price <= 0:
        return False, "目标价格必须大于0", None

    if direction not in ("above", "below"):
        return False, "方向必须是 above 或 below", None

    init_alerts_db()
    conn = get_db()

    # Limit to 20 active alerts per user
    count = conn.execute(
        "SELECT COUNT(*) as n FROM price_alerts WHERE user_id = ? AND status = 'active'",
        (user_id,)
    ).fetchone()["n"]
    if count >= 20:
        conn.close()
        return False, "最多同时设置20个预警", None

    # Don't allow duplicates for same stock+direction
    existing = conn.execute(
        "SELECT id FROM price_alerts WHERE user_id = ? AND code = ? AND direction = ? AND status = 'active'",
        (user_id, code, direction)
    ).fetchone()
    if existing:
        conn.close()
        return False, "该股票已存在相同方向的预警", None

    conn.execute(
        """INSERT INTO price_alerts (user_id, code, name, market, target_price, direction, current_price)
           VALUES (?, ?, ?, ?, ?, ?, NULL)""",
        (user_id, code, name, market, target_price, direction)
    )
    conn.commit()
    alert_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.close()

    dir_label = "突破" if direction == "above" else "跌破"
    log_info("alert", f"用户 {user_id} 创建预警: {name}({code}) {dir_label} {target_price}")
    return True, f"预警已创建：{name} {dir_label} {target_price}元时通知", alert_id


def get_user_alerts(user_id: str) -> list:
    """Get all alerts for a user, sorted by status and creation time."""
    init_alerts_db()
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM price_alerts WHERE user_id = ? ORDER BY status ASC, created_at DESC",
        (user_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_alert(alert_id: int, user_id: str) -> bool:
    """Delete an alert (owner check)."""
    conn = get_db()
    conn.execute(
        "DELETE FROM price_alerts WHERE id = ? AND user_id = ?",
        (alert_id, user_id)
    )
    conn.commit()
    affected = conn.total_changes
    conn.close()
    return affected > 0


def reactivate_alert(alert_id: int, user_id: str) -> bool:
    """Reactivate a triggered alert with the same target."""
    conn = get_db()
    conn.execute(
        "UPDATE price_alerts SET status = 'active', triggered_at = NULL WHERE id = ? AND user_id = ?",
        (alert_id, user_id)
    )
    conn.commit()
    affected = conn.total_changes
    conn.close()
    return affected > 0


def check_alerts(user_id: str, code: str = None, current_price_map: dict = None) -> list:
    """Check active alerts against current prices. Returns list of triggered alerts.

    Args:
        user_id: User to check alerts for
        code: Optional single stock code to check
        current_price_map: Dict of {code: {"price": float, "name": str}}

    Returns:
        List of triggered alert dicts
    """
    if not is_pro(user_id):
        return []

    if current_price_map is None:
        current_price_map = {}

    init_alerts_db()
    conn = get_db()

    if code:
        rows = conn.execute(
            "SELECT * FROM price_alerts WHERE user_id = ? AND code = ? AND status = 'active'",
            (user_id, code)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM price_alerts WHERE user_id = ? AND status = 'active'",
            (user_id,)
        ).fetchall()

    triggered = []
    for row in rows:
        r = dict(row)
        stock_code = r["code"]
        price_info = current_price_map.get(stock_code, {})
        price = price_info.get("price")

        if price is None:
            continue

        # Update current price
        conn.execute(
            "UPDATE price_alerts SET current_price = ? WHERE id = ?",
            (price, r["id"])
        )

        # Check trigger condition
        hit = False
        if r["direction"] == "above" and price >= r["target_price"]:
            hit = True
        elif r["direction"] == "below" and price <= r["target_price"]:
            hit = True

        if hit:
            conn.execute(
                "UPDATE price_alerts SET status = 'triggered', triggered_at = datetime('now') WHERE id = ?",
                (r["id"],)
            )
            r["status"] = "triggered"
            r["current_price"] = price
            triggered.append(r)

    conn.commit()
    conn.close()
    return triggered


def check_all_user_alerts(user_id: str, watchlist_prices: dict) -> list:
    """Batch check all alerts for a user against watchlist prices.

    Args:
        user_id: User ID
        watchlist_prices: {code: {"price": float, "name": str, "market": str}}

    Returns:
        List of newly triggered alert dicts
    """
    return check_alerts(user_id, current_price_map=watchlist_prices)


# Auto-init on import
try:
    init_alerts_db()
except Exception:
    pass
