"""Payment processing — orders, receipts, security."""
import hashlib
import secrets
import time
from datetime import datetime
from core.database import get_db

# ============================================================
# Database init
# ============================================================

def init_payment_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_no TEXT NOT NULL UNIQUE,
            user_id TEXT NOT NULL DEFAULT 'default',
            plan_id TEXT NOT NULL,
            plan_name TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            payment_method TEXT,
            paid_at TEXT,
            activation_code TEXT,
            receipt_no TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS payment_receipts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_no TEXT NOT NULL UNIQUE,
            user_id TEXT NOT NULL,
            amount REAL NOT NULL,
            plan_name TEXT NOT NULL,
            receipt_no TEXT NOT NULL UNIQUE,
            paid_at TEXT NOT NULL,
            generated_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    conn.commit()
    conn.close()


# ============================================================
# Order management
# ============================================================

def create_order(plan_id: str, plan_name: str, amount: float,
                 user_id: str = "default") -> dict:
    """Create a new payment order."""
    order_no = f"SL{int(time.time())}{secrets.token_hex(4).upper()}"
    conn = get_db()
    conn.execute(
        """INSERT INTO orders (order_no, user_id, plan_id, plan_name, amount)
           VALUES (?, ?, ?, ?, ?)""",
        (order_no, user_id, plan_id, plan_name, amount)
    )
    conn.commit()
    conn.close()
    return {"order_no": order_no, "amount": amount, "plan_name": plan_name}


def get_order(order_no: str) -> dict:
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM orders WHERE order_no = ?", (order_no,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_orders(user_id: str = "default") -> list:
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_order_paid(order_no: str, payment_method: str = "wechat",
                    activation_code: str = None) -> dict:
    """Mark an order as paid and generate receipt."""
    receipt_no = f"RCP-{int(time.time())}-{secrets.token_hex(3).upper()}"
    paid_at = datetime.now().isoformat()

    conn = get_db()
    conn.execute(
        """UPDATE orders SET status = 'paid', payment_method = ?,
           activation_code = ?, receipt_no = ?, paid_at = ?
           WHERE order_no = ?""",
        (payment_method, activation_code, receipt_no, paid_at, order_no)
    )

    order = conn.execute(
        "SELECT * FROM orders WHERE order_no = ?", (order_no,)
    ).fetchone()
    if order:
        order = dict(order)
        conn.execute(
            """INSERT OR IGNORE INTO payment_receipts
               (order_no, user_id, amount, plan_name, receipt_no, paid_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (order_no, order["user_id"], order["amount"],
             order["plan_name"], receipt_no, paid_at)
        )
    conn.commit()
    conn.close()
    return {"receipt_no": receipt_no, "paid_at": paid_at}


def get_receipt(receipt_no: str) -> dict:
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM payment_receipts WHERE receipt_no = ?", (receipt_no,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


# ============================================================
# Payment security
# ============================================================

def generate_payment_signature(order_no: str, amount: float,
                               timestamp: int, secret: str = "stocklite") -> str:
    """HMAC-like signature for payment verification."""
    raw = f"{order_no}|{amount}|{timestamp}|{secret}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def verify_payment_signature(order_no: str, amount: float,
                             timestamp: int, signature: str,
                             secret: str = "stocklite") -> bool:
    expected = generate_payment_signature(order_no, amount, timestamp, secret)
    return hashlib.compare_digest(expected, signature)


# ============================================================
# Guarantee info
# ============================================================

GUARANTEE_INFO = {
    "refund_days": 7,
    "refund_policy": "7天无理由全额退款",
    "security_badges": [
        {"name": "SSL/TLS 加密", "icon": "🔒", "desc": "数据传输全程加密"},
        {"name": "数据隐私", "icon": "🛡️", "desc": "不收集个人信息"},
        {"name": "开源性", "icon": "📂", "desc": "代码可审计"},
        {"name": "自动发货", "icon": "⚡", "desc": "支付后即时激活"},
    ],
    "contact": {
        "wechat": "stocklite客服",
        "work_hours": "工作日 9:00-18:00",
        "response_time": "5分钟内响应",
    }
}


# Auto-init on import
try:
    init_payment_db()
except Exception:
    pass
