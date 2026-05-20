"""StockLite 推广分析仪表盘 — 实时监控转化效果"""
import streamlit as st
from core.database import get_db
from core.membership import PLANS
from datetime import datetime, timedelta
import json

st.set_page_config(page_title="StockLite · 推广分析", page_icon="📊", layout="wide")

st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #0a0a0f 0%, #111119 50%, #0d0d14 100%); }
    #MainMenu { visibility: hidden; } footer { visibility: hidden; }
    .metric-big { font-size: 2.5rem; font-weight: 700; color: #26A69A; }
    .metric-label { color: #888; font-size: 0.8rem; }
</style>
""", unsafe_allow_html=True)

# Simple password gate (same as admin)
from config import ADMIN_PASSWORD
pwd = st.text_input("管理密码", type="password", key="analytics_pwd")
if pwd != ADMIN_PASSWORD:
    if pwd:
        st.error("密码错误")
    st.stop()

st.markdown("### 📊 推广效果分析仪表盘")
st.caption("实时监控用户增长、激活转化、收入数据")

# --- Collect all DB data in one safe block ---
today = datetime.now().strftime("%Y-%m-%d")
yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
plan_prices = {p["id"]: p["price"] for p in PLANS}

with get_db() as conn:
    # Key metrics
    total_members = conn.execute("SELECT COUNT(*) as n FROM membership").fetchone()["n"]
    pro_members = conn.execute("SELECT COUNT(*) as n FROM membership WHERE tier != 'free'").fetchone()["n"]
    free_members = total_members - pro_members

    today_views = conn.execute(
        "SELECT SUM(count) as n FROM usage_log WHERE date = ? AND action = 'stock_view'", (today,)
    ).fetchone()["n"] or 0

    codes_used = conn.execute("SELECT COUNT(*) as n FROM activation_codes WHERE is_active = 0").fetchone()["n"]
    codes_total = conn.execute("SELECT COUNT(*) as n FROM activation_codes").fetchone()["n"]

    revenue_rows = conn.execute(
        "SELECT plan, COUNT(*) as cnt FROM activation_codes WHERE is_active = 0 GROUP BY plan"
    ).fetchall()

    # Daily member growth
    daily_members = conn.execute("""
        SELECT date(activated_at) as d, COUNT(*) as cnt
        FROM membership
        WHERE activated_at IS NOT NULL
        GROUP BY date(activated_at)
        ORDER BY d DESC LIMIT 30
    """).fetchall()

    # Last 7 days usage
    last_7_days = [(datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)]
    daily_usage = []
    for d in last_7_days:
        views = conn.execute(
            "SELECT SUM(count) as n FROM usage_log WHERE date = ? AND action = 'stock_view'", (d,)
        ).fetchone()["n"] or 0
        daily_usage.append({"date": d, "views": views})

    # Pro growth (last 30 days)
    last_30_days = [(datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(30)]
    pro_growth = []
    for d in last_30_days:
        cnt = conn.execute(
            "SELECT COUNT(*) as n FROM activation_codes WHERE is_active = 0 AND date(used_at) = ?", (d,)
        ).fetchone()["n"] or 0
        pro_growth.append({"date": d, "new_pro": cnt})

    # Activation code inventory
    active_codes = conn.execute(
        "SELECT plan, COUNT(*) as cnt FROM activation_codes WHERE is_active = 1 GROUP BY plan"
    ).fetchall()

    # Referral stats
    ref_stats = conn.execute(
        "SELECT status, COUNT(*) as cnt FROM referrals GROUP BY status"
    ).fetchall()

# Compute revenue from collected data
total_revenue = 0
revenue_breakdown = []
for row in revenue_rows:
    price = plan_prices.get(row["plan"], 0)
    rev = row["cnt"] * price
    total_revenue += rev
    plan_name = next((p["name"] for p in PLANS if p["id"] == row["plan"]), row["plan"])
    revenue_breakdown.append({"plan": plan_name, "count": row["cnt"], "revenue": rev})

# Display key metrics
m1, m2, m3, m4, m5 = st.columns(5)
with m1:
    st.metric("总用户数", total_members)
with m2:
    st.metric("付费用户", pro_members, delta=f"转化率 {pro_members/total_members*100:.1f}%" if total_members > 0 else "0%")
with m3:
    st.metric("今日查看次数", today_views)
with m4:
    st.metric("已用激活码", f"{codes_used}/{codes_total}")
with m5:
    st.metric("预估总收入", f"¥{total_revenue}")

st.divider()

# --- Conversion funnel ---
st.subheader("📈 转化漏斗")
col1, col2 = st.columns(2)

with col1:
    st.markdown("**用户增长趋势**")
    if daily_members:
        import pandas as pd
        df = pd.DataFrame(daily_members, columns=["date", "count"])
        df = df.sort_values("date")
        st.bar_chart(df.set_index("date"), use_container_width=True)
    else:
        st.info("暂无数据")

with col2:
    st.markdown("**收入构成**")
    if revenue_breakdown:
        for rb in revenue_breakdown:
            st.markdown(f"- **{rb['plan']}**: {rb['count']}人 × ¥{plan_prices.get(rb['plan'], 0)} = ¥{rb['revenue']}")
    else:
        st.info("暂无收入数据")

    st.metric("累计总收入", f"¥{total_revenue}")

st.divider()

# --- Usage heatmap ---
st.subheader("🔥 用户活跃度")
col_a, col_b = st.columns(2)

with col_a:
    st.markdown("**最近7天访问量**")
    if daily_usage:
        import pandas as pd
        df_usage = pd.DataFrame(daily_usage)
        df_usage = df_usage.sort_values("date")
        st.bar_chart(df_usage.set_index("date"), use_container_width=True)

with col_b:
    st.markdown("**付费用户增长**")
    if pro_growth:
        import pandas as pd
        df_pro = pd.DataFrame(pro_growth)
        df_pro = df_pro.sort_values("date")
        st.line_chart(df_pro.set_index("date"), use_container_width=True)

st.divider()

# --- Channel attribution ---
st.subheader("📡 来源渠道")
st.caption("设置不同推广链接追踪各渠道转化效果")

# Channel tracking via URL params
channels = ["雪球", "贴吧", "知乎", "小红书", "微信群", "朋友圈", "直接访问"]
for ch in channels:
    st.markdown(f"- **{ch}**: 即将上线追踪")

st.divider()

# --- Activation code inventory ---
st.subheader("🎫 激活码库存预警")

low_stock = []
for row in active_codes:
    plan_name = next((p["name"] for p in PLANS if p["id"] == row["plan"]), row["plan"])
    count = row["cnt"]
    status = "🟢" if count >= 5 else ("🟡" if count >= 2 else "🔴")
    st.markdown(f"{status} **{plan_name}**: 剩余 {count} 个")
    if count < 3:
        low_stock.append(plan_name)

if low_stock:
    st.warning(f"⚠️ 库存不足：{', '.join(low_stock)} — 请尽快生成新激活码")

st.divider()

# --- Referral stats ---
st.subheader("🎁 推荐统计")
ref_total = sum(r["cnt"] for r in ref_stats)
ref_used = sum(r["cnt"] for r in ref_stats if r["status"] == "redeemed")

st.metric("推荐链接使用", f"{ref_used}/{ref_total}" if ref_total > 0 else "0/0")

st.divider()
st.caption("推广分析仪表盘 · 数据刷新需手动刷新页面 · 隐藏页面请勿分享")
