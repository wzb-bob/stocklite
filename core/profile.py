# core/profile.py
from core.database import get_db

DEFAULT_PROFILE = {
    "experience": "刚入门", "time_budget": "<30分钟", "markets": "A股",
    "risk_style": "balanced", "capital": 0, "trade_style": "波段操作",
    "broker": "", "onboarded": 0,
}


def get_profile() -> dict:
    conn = get_db()
    row = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    conn.close()
    return dict(row) if row else dict(DEFAULT_PROFILE)


def save_profile(**kwargs):
    conn = get_db()
    existing = conn.execute("SELECT id FROM profile WHERE id = 1").fetchone()
    if existing is None:
        fields = {k: kwargs.get(k, DEFAULT_PROFILE[k]) for k in DEFAULT_PROFILE}
        fields["onboarded"] = 1
        cols = ", ".join(fields.keys())
        placeholders = ", ".join(f":{k}" for k in fields)
        conn.execute(f"INSERT INTO profile (id, {cols}) VALUES (1, {placeholders})", fields)
    else:
        updates = {k: v for k, v in kwargs.items() if v is not None}
        updates["onboarded"] = 1
        set_clause = ", ".join(f"{k} = :{k}" for k in updates)
        conn.execute(f"UPDATE profile SET {set_clause}, updated_at = datetime('now') WHERE id = 1", updates)
    conn.commit()
    conn.close()


def is_onboarded() -> bool:
    return get_profile().get("onboarded", 0) == 1
