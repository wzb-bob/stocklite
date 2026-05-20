"""管理员面板 — 激活码管理 · 订单审核 · 错误日志"""
import streamlit as st
from core.membership import generate_activation_codes, PLANS, get_membership
from core.database import get_db
from utils.logger import read_recent_errors, read_recent_logs, get_log_stats, clear_logs
from utils.health import check_data_sources
from core.llm import is_ai_available, warmup_check as llm_warmup
from core.persistent_cache import get_persistent_stats

st.set_page_config(page_title="StockLite · 管理", page_icon="🔐", layout="wide")

st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #0a0a0f 0%, #111119 50%, #0d0d14 100%); }
    #MainMenu { visibility: hidden; } footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

# Simple password gate
from config import ADMIN_PASSWORD
pwd = st.text_input("管理密码", type="password", key="admin_pwd")
if pwd != ADMIN_PASSWORD:
    if pwd:
        st.error("密码错误")
    st.stop()

st.markdown("### 🔐 管理员面板")

# Quick status badges
conn_status = get_db()
pending_orders = conn_status.execute("SELECT COUNT(*) as n FROM payment_orders WHERE status = 'pending'").fetchone()["n"]
# Ensure password_resets table exists for the count query
try:
    conn_status.execute("""
        CREATE TABLE IF NOT EXISTS password_resets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            reset_code TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolved_at TEXT
        )
    """)
    pending_resets = conn_status.execute("SELECT COUNT(*) as n FROM password_resets WHERE status = 'pending'").fetchone()["n"]
except Exception:
    pending_resets = 0
conn_status.close()

badge_html = ""
if pending_orders > 0:
    badge_html += f"<span style='background:#EF5350;color:#fff;padding:4px 12px;border-radius:12px;font-size:0.82rem;font-weight:600;margin-right:8px;'>📦 {pending_orders} 笔待处理订单</span>"
if pending_resets > 0:
    badge_html += f"<span style='background:#FFA726;color:#000;padding:4px 12px;border-radius:12px;font-size:0.82rem;font-weight:600;margin-right:8px;'>🔐 {pending_resets} 个密码重置请求</span>"
if not badge_html:
    badge_html = "<span style='color:#26A69A;font-size:0.82rem;'>✅ 暂无待处理事项</span>"

st.markdown(f"<div style='margin-bottom:12px;'>{badge_html}</div>", unsafe_allow_html=True)

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["生成激活码", "已有激活码", "数据库概览", "错误日志", "订单管理", "系统状态"])

with tab1:
    st.subheader("生成新激活码")
    plan_options = {p["name"]: p["id"] for p in PLANS}
    plan_name = st.selectbox("选择套餐", list(plan_options.keys()))
    count = st.slider("生成数量", 1, 50, 10)

    if st.button("生成激活码", type="primary"):
        plan_id = plan_options[plan_name]
        codes = generate_activation_codes(plan_id, count=count)
        plan_price = next((p["price"] for p in PLANS if p["id"] == plan_id), 0)
        st.success(f"已生成 {len(codes)} 个 {plan_name} 激活码（每个 ¥{plan_price}）")

        for code in codes:
            st.code(code, language=None)
        st.caption("复制这些激活码，发送给已付款的用户")

    st.divider()
    st.info("💡 操作指南：生成激活码 → 复制 → 发送给付款用户 → 用户在升级页面输入 → 即时激活")

with tab2:
    st.subheader("库存激活码")
    if st.button("刷新列表"):
        st.rerun()

    with get_db() as conn:
        rows = conn.execute(
            "SELECT code, plan, tier, duration_days, used_by, used_at, is_active FROM activation_codes ORDER BY is_active DESC, created_at DESC LIMIT 100"
        ).fetchall()

    plan_names = {p["id"]: p["name"] for p in PLANS}

    active = [r for r in rows if r["is_active"]]
    used = [r for r in rows if not r["is_active"]]

    st.metric("可用激活码", len(active))
    st.metric("已使用", len(used))

    if active:
        st.caption(f"可用码（{len(active)}个）")
        for r in active:
            plan_label = plan_names.get(r["plan"], r["plan"])
            st.code(f"{r['code']}  |  {plan_label}  |  {r['duration_days']}天", language=None)

    if used:
        st.caption(f"已使用（{len(used)}个）")
        for r in used:
            plan_label = plan_names.get(r["plan"], r["plan"])
            st.caption(f"~~{r['code']}~~ → {r['used_by']} @ {str(r['used_at'])[:19]}")

with tab3:
    st.subheader("数据库概览")
    conn = get_db()

    members = conn.execute("SELECT COUNT(*) as n FROM membership").fetchone()
    st.metric("会员记录", members["n"])

    orders = conn.execute("SELECT COUNT(*) as n FROM orders").fetchone()
    st.metric("订单数", orders["n"])

    trades = conn.execute("SELECT COUNT(*) as n FROM sim_trades").fetchone()
    st.metric("模拟交易", trades["n"])

    st.divider()

    st.caption("会员列表")
    mem_rows = conn.execute("SELECT * FROM membership ORDER BY id DESC LIMIT 20").fetchall()
    for r in mem_rows:
        tier_name = {"free": "免费", "pro": "专业", "lifetime": "终身"}.get(r["tier"], r["tier"])
        st.caption(f"{tier_name} · 激活: {str(r.get('activated_at', ''))[:19]} · 到期: {str(r.get('expires_at', ''))[:19]}")

    conn.close()

with tab4:
    st.subheader("系统错误日志")

    stats = get_log_stats()
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("总日志行数", stats["total_lines"])
    with c2:
        st.metric("错误数", stats["errors"], delta="需关注" if stats["errors"] > 10 else "正常")
    with c3:
        st.metric("警告数", stats["warnings"])
    with c4:
        st.metric("日志文件", f"{stats['size_mb']} MB")

    st.divider()

    if st.button("刷新日志", key="refresh_logs"):
        st.rerun()

    errors = read_recent_errors(100)
    if errors:
        st.caption(f"最近 {len(errors)} 条错误：")
        for line in reversed(errors):
            line = line.strip()
            # Color ERROR lines red
            st.markdown(f"<span style='color:#EF5350;font-size:0.78rem;font-family:monospace;'>{line}</span>", unsafe_allow_html=True)
    else:
        st.success("暂无错误记录")

    st.divider()

    # Recent all logs
    with st.expander("查看完整日志（最近50行）"):
        all_logs = read_recent_logs(50)
        if all_logs:
            for line in reversed(all_logs):
                line = line.strip()
                color = "#EF5350" if "| ERROR |" in line else ("#FFA726" if "| WARNING |" in line else "#888")
                st.markdown(f"<span style='color:{color};font-size:0.72rem;font-family:monospace;'>{line}</span>", unsafe_allow_html=True)
        else:
            st.caption("暂无日志")

    if stats["total_lines"] > 0:
        st.divider()
        if st.button("清空日志", type="secondary", key="clear_logs"):
            if clear_logs():
                st.success("日志已清空")
                st.rerun()
            else:
                st.error("清空失败")

with tab5:
    st.subheader("订单管理")

    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS payment_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            user_id TEXT NOT NULL,
            plan_id TEXT NOT NULL,
            plan_name TEXT NOT NULL,
            amount REAL NOT NULL,
            contact TEXT NOT NULL,
            payment_method TEXT,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolved_at TEXT,
            refund_reason TEXT
        )
    """)
    # Ensure refund_reason column exists (migration for older DB)
    try:
        conn.execute("ALTER TABLE payment_orders ADD COLUMN refund_reason TEXT")
    except Exception:
        pass
    conn.commit()

    if st.button("刷新订单", key="refresh_orders"):
        st.rerun()

    pending = conn.execute(
        "SELECT * FROM payment_orders WHERE status = 'pending' ORDER BY created_at DESC"
    ).fetchall()
    resolved = conn.execute(
        "SELECT * FROM payment_orders WHERE status = 'resolved' ORDER BY resolved_at DESC LIMIT 20"
    ).fetchall()
    refunded = conn.execute(
        "SELECT * FROM payment_orders WHERE status = 'refunded' ORDER BY resolved_at DESC LIMIT 20"
    ).fetchall()

    if pending:
        st.subheader(f"待处理订单（{len(pending)}）")
        for order in pending:
            with st.container():
                c_o1, c_o2, c_o3 = st.columns([5, 1, 1])
                with c_o1:
                    st.markdown(
                        f"**{order['plan_name']}** - {order['amount']}元 | "
                        f"用户: {order['username']} | 联系方式: {order['contact']} | "
                        f"支付: {order['payment_method']} | "
                        f"{order['created_at'][:19]}"
                    )
                with c_o2:
                    if st.button("✅ 已付款", key=f"resolve_{order['id']}"):
                        plan_id = order["plan_id"]
                        codes = generate_activation_codes(plan_id, count=1)
                        if codes:
                            conn.execute(
                                "UPDATE payment_orders SET status = 'resolved', resolved_at = datetime('now') WHERE id = ?",
                                (order["id"],),
                            )
                            conn.commit()
                            st.success(f"已生成激活码")
                            st.code(codes[0])
                            st.rerun()
                        else:
                            st.error("生成失败")
                with c_o3:
                    if st.button("❌ 退款", key=f"reject_{order['id']}"):
                        conn.execute(
                            "UPDATE payment_orders SET status = 'refunded', resolved_at = datetime('now'), refund_reason = '管理员拒绝/退款' WHERE id = ?",
                            (order["id"],),
                        )
                        conn.commit()
                        st.warning("已标记为退款")
                        st.rerun()
    else:
        st.success("暂无待处理订单")

    if resolved:
        st.subheader(f"已处理订单（最近{len(resolved)}条）")
        for order in resolved:
            c_or1, c_or2 = st.columns([6, 1])
            with c_or1:
                st.caption(
                    f"✅ {order['plan_name']} - {order['amount']}元 | "
                    f"用户: {order['username']} | "
                    f"{order['resolved_at'][:19] if order['resolved_at'] else ''}"
                )
            with c_or2:
                if st.button("退款", key=f"refund_{order['id']}"):
                    conn.execute(
                        "UPDATE payment_orders SET status = 'refunded', refund_reason = '已处理后退款' WHERE id = ?",
                        (order["id"],),
                    )
                    conn.commit()
                    st.warning("已退款")
                    st.rerun()

    if refunded:
        with st.expander(f"已退款订单（{len(refunded)}条）"):
            for order in refunded:
                reason = order.get("refund_reason", "") or "未记录原因"
                st.caption(
                    f"💰 {order['plan_name']} - {order['amount']}元 | "
                    f"用户: {order['username']} | 原因: {reason} | "
                    f"{order['resolved_at'][:19] if order['resolved_at'] else ''}"
                )

    conn.close()

with tab6:
    st.subheader("系统运行状态")

    # AI Status
    st.markdown("#### 🤖 AI 服务")
    ai_ok = is_ai_available()
    c_ai1, c_ai2 = st.columns(2)
    with c_ai1:
        if ai_ok:
            from config import AI_MODEL
            st.success(f"Claude API 已连接（{AI_MODEL}）")
        else:
            st.warning("未配置 API Key — AI 功能使用规则引擎降级")
    with c_ai2:
        if st.button("测试 AI 连接", key="test_ai"):
            if ai_ok:
                with st.spinner("正在测试..."):
                    result = llm_warmup()
                    if result["available"]:
                        st.success(f"连接正常 · 延迟 {result['latency_ms']}ms")
                    else:
                        st.error(f"连接失败: {result.get('error', '未知错误')}")
            else:
                st.error("请先设置 ANTHROPIC_API_KEY 环境变量")

    st.divider()

    # Data source health
    st.markdown("#### 📡 数据源状态")
    health = check_data_sources()
    hc1, hc2, hc3 = st.columns(3)
    with hc1:
        status = health.get("sina", {}).get("status", "unknown")
        emoji = {"healthy": "✅", "degraded": "⚠️", "down": "❌"}.get(status, "❓")
        st.metric(f"{emoji} 新浪财经", status)
    with hc2:
        status = health.get("eastmoney", {}).get("status", "unknown")
        emoji = {"healthy": "✅", "degraded": "⚠️", "down": "❌"}.get(status, "❓")
        st.metric(f"{emoji} 东方财富", status)
    with hc3:
        status = health.get("yahoo", {}).get("status", "unknown")
        emoji = {"healthy": "✅", "degraded": "⚠️", "down": "❌"}.get(status, "❓")
        st.metric(f"{emoji} Yahoo Finance", status)

    st.divider()

    # Configuration status
    st.markdown("#### ⚙️ 配置检查")
    from config import ADMIN_PASSWORD as _ADMIN_PWD, SECRET_KEY as _SK, ANTHROPIC_API_KEY as _AIK

    checks = []
    # Admin password
    if _ADMIN_PWD == "stocklite888":
        checks.append(("🔴 管理密码", "使用默认值，请修改 STOCKLITE_ADMIN_PASSWORD"))
    else:
        checks.append(("🟢 管理密码", "已自定义"))
    # Secret key
    if not _SK:
        checks.append(("🔴 应用密钥", "未设置 STOCKLITE_SECRET_KEY（每次重启会变）"))
    else:
        checks.append(("🟢 应用密钥", "已配置"))
    # AI key
    if _AIK:
        checks.append(("🟢 AI API Key", f"已配置（{len(_AIK)}字符）"))
    else:
        checks.append(("🟡 AI API Key", "未配置 — AI 功能降级为规则引擎"))
    # .env file
    import os
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if os.path.exists(env_path):
        checks.append(("🟢 .env 文件", "存在"))
    else:
        checks.append(("🔴 .env 文件", "不存在，请从 .env.example 复制并配置"))

    for label, detail in checks:
        st.caption(f"{label}：{detail}")

    # Change admin password inline
    st.divider()
    st.markdown("#### 🔑 修改管理密码")
    with st.form("change_admin_pwd"):
        new_pwd = st.text_input("新密码", type="password", key="new_admin_pwd")
        confirm_pwd = st.text_input("确认新密码", type="password", key="confirm_admin_pwd")
        if st.form_submit_button("更新管理密码", type="primary"):
            if not new_pwd or len(new_pwd) < 6:
                st.error("密码至少6位")
            elif new_pwd != confirm_pwd:
                st.error("两次密码不一致")
            else:
                from config import update_admin_password
                if update_admin_password(new_pwd):
                    st.success("管理密码已更新，下次进入管理面板时生效")
                else:
                    st.error("密码更新失败，请检查 .env 文件权限")

    st.divider()

    # Password reset requests
    st.markdown("#### 🔐 密码重置请求")
    from core.auth import init_reset_db, resolve_password_reset
    init_reset_db()
    pending_resets = get_db().execute(
        "SELECT * FROM password_resets WHERE status = 'pending' ORDER BY created_at DESC"
    ).fetchall()

    if pending_resets:
        for req in pending_resets:
            with st.container():
                cr1, cr2 = st.columns([4, 1])
                with cr1:
                    st.caption(f"用户 **{req['username']}** · 验证码 `{req['reset_code']}` · {req['created_at'][:19]}")
                with cr2:
                    if st.button("批准重置", key=f"resolve_reset_{req['id']}"):
                        success, msg, temp_pwd = resolve_password_reset(req["id"])
                        if success:
                            st.success(f"临时密码: **{temp_pwd}**（告知用户后请其尽快修改）")
                        else:
                            st.error(msg)
    else:
        st.caption("暂无待处理的密码重置请求")

    # Direct password reset for any user
    with st.expander("直接重置用户密码（无需请求）"):
        direct_user = st.text_input("用户名", key="direct_reset_user", placeholder="输入要重置的用户名")
        if st.button("生成临时密码", key="do_direct_reset"):
            from core.auth import admin_reset_password
            success, msg, temp_pwd = admin_reset_password(direct_user)
            if success:
                st.success(f"已重置 **{direct_user}** 的密码。临时密码: **{temp_pwd}**")
                st.warning("请将此临时密码告知用户，用户登录后可自行修改密码。")
            else:
                st.error(msg)

    st.divider()

    # Cache stats
    st.markdown("#### 💾 持久缓存")
    try:
        stats = get_persistent_stats()
        if stats.get("count", 0) > 0:
            st.caption(f"缓存条目：{stats.get('count', 0)} · 大小：{stats.get('size_mb', 0):.2f} MB")
        else:
            st.caption("暂无持久缓存")
    except Exception:
        st.caption("缓存统计不可用")

    # LLM cache
    from core.llm import _cache as _llm_cache
    llm_cache_count = len(_llm_cache)
    st.caption(f"LLM 响应缓存：{llm_cache_count} 条（5分钟TTL）")

st.divider()
st.caption("隐藏页面 · 请勿分享管理密码")
