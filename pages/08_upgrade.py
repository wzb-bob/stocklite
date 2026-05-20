"""StockLite 升级 — 付费方案 · 解锁专业功能"""
import streamlit as st
from core.membership import (
    PLANS, TIERS, get_membership, get_tier_config,
    redeem_activation_code, generate_activation_codes,
    create_payment, is_pro, init_membership_db,
)
from utils.ui_components import render_mobile_nav, render_mobile_nav_bar, render_trust_strip
from core.membership import get_referral_code, redeem_referral

st.set_page_config(page_title="StockLite · 升级", page_icon="🚀", layout="wide")

st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #0a0a0f 0%, #111119 50%, #0d0d14 100%); }
    #MainMenu { visibility: hidden; } footer { visibility: hidden; }
    header[data-testid="stHeader"] { background: transparent; }
    .plan-card {
        background: rgba(255,255,255,0.03);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 16px;
        padding: 28px 24px;
        text-align: center;
    }
    .plan-card.featured {
        border-color: #26A69A;
        background: rgba(38,166,154,0.08);
    }
    .price { font-size: 2.5rem; font-weight: 700; color: #fff; }
    .price-unit { font-size: 0.9rem; color: #888; }
</style>
""", unsafe_allow_html=True)

st.markdown("### 🚀 升级 StockLite 专业版")
st.caption("解锁全部功能，让 AI 帮你挖掘更多机会")

# Trust strip
render_trust_strip()

# --- Current status ---
mem = get_membership()
tier = TIERS.get(mem["tier"], TIERS["free"])
is_current_pro = is_pro()

if is_current_pro:
    exp_str = "永久有效" if mem["tier"] == "lifetime" else f"到期 {mem.get('expires_at', '')[:10]}"
    st.success(f"✅ 当前：**{tier['name']}** · {exp_str}")
else:
    st.info(f"📋 当前：**免费版** — 每日限看3只股票，仅热门选股")

st.divider()

# --- Feature comparison ---
st.subheader("方案对比")

features = [
    ("个股详情查看", "每日3次", "无限制", "无限制"),
    ("选股器", "精选热门50只", "全市场扫描500只", "全市场扫描500只"),
    ("AI智能投顾", "体验3次", "无限对话", "无限对话"),
    ("AI新闻分析", "基础标题", "逐条深度解读", "逐条深度解读"),
    ("策略回测", "❌", "✅", "✅"),
    ("自选股上限", "10只", "无限制", "无限制"),
    ("价格预警通知", "❌", "✅", "✅"),
    ("每日机会扫描", "2条", "每日30条", "每日30条"),
]

cols = st.columns([3, 2, 2, 2])
with cols[0]:
    st.caption("")
with cols[1]:
    st.markdown("**免费版**")
with cols[2]:
    st.markdown("**专业版**")
with cols[3]:
    st.markdown("**终身版**")

for feat in features:
    c = st.columns([3, 2, 2, 2])
    with c[0]:
        st.markdown(f"{feat[0]}")
    with c[1]:
        st.caption(feat[1])
    with c[2]:
        st.markdown(feat[2])
    with c[3]:
        st.markdown(feat[3])

st.divider()

# --- Flash sale banner with real data ---
from core.database import get_db
with get_db() as conn:
    total_used = conn.execute("SELECT COUNT(*) as n FROM activation_codes WHERE is_active = 0").fetchone()["n"]
    total_users = conn.execute("SELECT COUNT(*) as n FROM users").fetchone()["n"]

st.markdown(f"""
<div style="background:linear-gradient(135deg,rgba(38,166,154,0.12),rgba(38,166,154,0.04));border:1px solid rgba(38,166,154,0.25);border-radius:16px;padding:20px;margin:16px 0;text-align:center;">
    <div style="display:flex;align-items:center;justify-content:center;gap:20px;flex-wrap:wrap;">
        <div>
            <span style="font-size:1.8rem;">🚀</span>
            <span style="font-size:1.2rem;font-weight:700;color:#26A69A;">首发特惠进行中</span>
            <span style="font-size:1.8rem;">🚀</span>
        </div>
        <div>
            <span style="color:#aaa;font-size:0.85rem;">已有 <span style="color:#26A69A;font-weight:700;font-size:1.1rem;">{total_users}</span> 位用户加入</span>
        </div>
    </div>
    <div style="margin-top:12px;">
        <span style="color:#aaa;text-decoration:line-through;">原价 ¥29/月</span>
        <span style="color:#26A69A;font-size:1.3rem;font-weight:700;margin:0 8px;">首周特惠 ¥19/月</span>
        <span style="color:#FFA726;">终身版 ¥149（原价¥199）</span>
    </div>
    <p style="color:#888;font-size:0.75rem;margin-top:8px;">已售出 {total_used} 个激活码 · 即时激活 · 7天无理由退款</p>
</div>
""", unsafe_allow_html=True)

# --- Trust badges ---
st.markdown(f"""
<div style="display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin:12px 0;">
    <span style="color:#888;font-size:0.78rem;">🔒 加密传输</span>
    <span style="color:#888;font-size:0.78rem;">🛡️ 7天无理由退款</span>
    <span style="color:#888;font-size:0.78rem;">⚡ 即时激活</span>
    <span style="color:#888;font-size:0.78rem;">💬 5分钟客服响应</span>
</div>
""", unsafe_allow_html=True)

# --- Pricing cards ---
st.subheader("选择方案")

pc1, pc2, pc3 = st.columns(3)

with pc1:
    st.markdown("""
    <div class="plan-card">
        <h4>📋 免费版</h4>
        <div class="price">0<span class="price-unit"> 元</span></div>
        <p style="color:#888;font-size:0.85rem;">永久免费</p>
        <hr style="border-color:rgba(255,255,255,0.06);margin:16px 0;">
        <p style="color:#aaa;font-size:0.8rem;text-align:left;">
        ✅ 实时行情<br>✅ 基础K线图<br>✅ 技术指标<br>✅ 精选选股器<br>⚠️ 每日3次查看<br>⚠️ 10只自选股<br>⚠️ AI投顾体验3次
        </p>
    </div>
    """, unsafe_allow_html=True)

with pc2:
    st.markdown("""
    <div class="plan-card featured">
        <div style="background:#26A69A;color:#000;padding:2px 12px;border-radius:10px;display:inline-block;font-size:0.75rem;font-weight:600;margin-bottom:8px;">推荐</div>
        <h4>🚀 专业版</h4>
        <div class="price">29<span class="price-unit"> 元/月</span></div>
        <p style="color:#888;font-size:0.85rem;">季付69元（省18元）</p>
        <hr style="border-color:rgba(255,255,255,0.06);margin:16px 0;">
        <p style="color:#aaa;font-size:0.8rem;text-align:left;">
        ✅ 免费版全部功能<br>✅ 全市场扫描500只<br>✅ AI智能投顾无限用<br>✅ AI新闻深度分析<br>✅ 策略回测引擎<br>✅ 无限自选股<br>✅ 价格预警通知<br>✅ 优先客服支持
        </p>
    </div>
    """, unsafe_allow_html=True)

with pc3:
    st.markdown("""
    <div class="plan-card">
        <h4>💎 终身版</h4>
        <div class="price">199<span class="price-unit"> 元</span></div>
        <p style="color:#888;font-size:0.85rem;">一次付费，永久有效</p>
        <hr style="border-color:rgba(255,255,255,0.06);margin:16px 0;">
        <p style="color:#aaa;font-size:0.8rem;text-align:left;">
        ✅ 专业版全部功能<br>✅ 永久有效<br>✅ 无需续费<br>✅ 未来新功能免费<br>✅ 专属客服通道
        </p>
    </div>
    """, unsafe_allow_html=True)

# --- Activation ---
st.divider()
st.subheader("📱 两步解锁专业版")

tab1, tab2 = st.tabs(["🔑 输入激活码直接解锁", "💬 购买激活码"])

with tab1:
    st.markdown("### 已有激活码？直接解锁")
    act_code = st.text_input("输入激活码", placeholder="SL-XXXXXXXX", key="activate_code")
    if act_code.strip() and st.button("🔓 立即激活", type="primary", use_container_width=True, key="do_activate"):
        success, msg = redeem_activation_code(act_code.strip().upper())
        if success:
            st.success(msg)
            st.balloons()
            st.info("刷新页面即可使用全部专业版功能")
        else:
            st.error(msg)

with tab2:
    st.markdown("### 还没有激活码？提交订单")

    from core.database import get_db as _gdb_up
    from core.auth import get_current_user as _gcu_up, get_current_user_id_str as _guid_up

    user_up = _gcu_up()
    username_up = user_up["username"] if user_up else "游客"

    plan_names_up = {p["id"]: p["name"] for p in PLANS}
    plan_prices_up = {p["id"]: p["price"] for p in PLANS}
    plan_id_up = list(plan_names_up.keys())
    plan_dis_up = [f"{plan_names_up[pid]} - {plan_prices_up[pid]}元" for pid in plan_id_up]

    selected_up = st.selectbox("选择套餐", plan_dis_up, key="order_plan")
    selected_id_up = plan_id_up[plan_dis_up.index(selected_up)]
    selected_price_up = plan_prices_up[selected_id_up]

    st.markdown(f"**应付：{selected_price_up}元**")

    c_up1, c_up2 = st.columns(2)
    with c_up1:
        contact_up = st.text_input("联系方式（微信/手机号）", placeholder="方便客服联系你", key="order_contact")
    with c_up2:
        pay_method_up = st.selectbox("支付方式", ["微信转账", "支付宝转账"], key="order_payment")

    if st.button("提交订单", type="primary", use_container_width=True, key="submit_order"):
        if not contact_up.strip():
            st.error("请填写联系方式")
        else:
            try:
                conn = _gdb_up()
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
                        resolved_at TEXT
                    )
                """)
                conn.execute(
                    "INSERT INTO payment_orders (username, user_id, plan_id, plan_name, amount, contact, payment_method) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (username_up, _guid_up(), selected_id_up, plan_names_up[selected_id_up], selected_price_up, contact_up.strip(), pay_method_up),
                )
                conn.commit()
                conn.close()
                st.success("订单已提交！客服将在30分钟内联系你确认付款并发放激活码。")
                st.info("也可直接添加客服微信 stocklite客服 加速处理。")
            except Exception as e:
                st.error(f"提交失败: {e}")

    st.divider()
    st.caption("提交订单后，客服联系你确认付款，付款完成即发放激活码。")
    st.info("激活码一次性使用，绑定账号。未使用的激活码支持7天退款。")

    with st.expander("原来的购买方式（扫码加微信）"):
        st.markdown("""
        **客服微信：** stocklite客服
        **工作时间：** 工作日 9:00-18:00
        **响应时间：** 5分钟内
        """)

# --- Referral Program ---
st.divider()
st.subheader("🎁 推荐有礼 · 赚免费天数")
st.caption("每推荐一位朋友使用 StockLite，双方各得3天专业版体验")

ref_code = get_referral_code()
st.markdown(f"""
<div style="background:rgba(255,167,38,0.08);border:1px solid rgba(255,167,38,0.2);border-radius:12px;padding:16px;text-align:center;">
    <span style="color:#888;font-size:0.8rem;">你的推荐码</span><br>
    <span style="font-size:1.6rem;font-weight:700;color:#FFA726;letter-spacing:0.1em;">{ref_code}</span>
</div>
""", unsafe_allow_html=True)

cref1, cref2 = st.columns([3, 1])
with cref1:
    friend_code = st.text_input("输入朋友的推荐码", placeholder="RF-XXXXXXXX", key="redeem_ref")
with cref2:
    if st.button("🎁 兑换奖励", type="primary", use_container_width=True, key="do_redeem_ref"):
        if friend_code.strip():
            success, msg, days = redeem_referral(friend_code.strip().upper())
            if success:
                st.success(f"🎉 {msg}")
                st.balloons()
            else:
                st.error(msg)

st.caption("把推荐码发给朋友，朋友在升级页面输入后，双方都获得3天专业版体验")

render_trust_strip()
st.divider()
st.caption("StockLite 轻舟 · 微信支付/支付宝 · 即时激活 · 7天无理由退款 · 数据加密传输")

render_mobile_nav()
render_mobile_nav_bar(current="upgrade")
