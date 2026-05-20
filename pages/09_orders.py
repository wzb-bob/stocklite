"""订单记录 · 支付收据 · 安全保障"""
import streamlit as st
from core.payment import get_user_orders, get_receipt, GUARANTEE_INFO
from core.membership import get_membership, TIERS
from core.auth import is_logged_in
from utils.ui_components import render_mobile_nav, render_mobile_nav_bar

st.set_page_config(page_title="StockLite · 我的订单", page_icon="📋", layout="wide")

if not is_logged_in():
    st.warning("请先登录")
    st.stop()

st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #0a0a0f 0%, #111119 50%, #0d0d14 100%); }
    #MainMenu { visibility: hidden; } footer { visibility: hidden; }
    header[data-testid="stHeader"] { background: transparent; }

    .receipt-box {
        background: rgba(255,255,255,0.03);
        border: 1px solid rgba(38,166,154,0.3);
        border-radius: 12px;
        padding: 24px;
        margin: 16px 0;
    }
    .guarantee-badge {
        background: rgba(38,166,154,0.08);
        border: 1px solid rgba(38,166,154,0.15);
        border-radius: 10px;
        padding: 12px;
        text-align: center;
        font-size: 0.8rem;
    }
    .order-row {
        background: rgba(255,255,255,0.02);
        border: 1px solid rgba(255,255,255,0.05);
        border-radius: 10px;
        padding: 16px;
        margin-bottom: 8px;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("### 📋 我的订单")
st.caption("订单记录 · 支付收据 · 安全保障")

# --- Current membership status ---
mem = get_membership()
tier = TIERS.get(mem["tier"], TIERS["free"])
exp_str = "永久有效" if mem["tier"] == "lifetime" else (
    f"到期 {mem.get('expires_at', '')[:10]}" if mem.get("expires_at") else "免费版"
)

c1, c2 = st.columns(2)
with c1:
    st.markdown(f"""
    <div class="order-row">
        <span style="color:#888;">当前方案</span><br>
        <span style="font-size:1.2rem;font-weight:700;color:#fff;">{tier['name']}</span>
        <span style="color:#666;font-size:0.8rem;"> · {exp_str}</span>
    </div>
    """, unsafe_allow_html=True)
with c2:
    if mem["tier"] == "free":
        st.markdown("""
        <div class="order-row">
            <span style="color:#888;">功能受限</span><br>
            <span style="color:#FFA726;">每日限看3只 · 仅热门选股 · 无AI分析</span>
        </div>
        """, unsafe_allow_html=True)
        if st.button("🚀 升级专业版", type="primary", use_container_width=True):
            st.switch_page("pages/08_upgrade.py")
    else:
        st.markdown(f"""
        <div class="order-row">
            <span style="color:#888;">已解锁功能</span><br>
            <span style="color:#26A69A;">无限查看 · 全市场选股 · AI分析 · 回测 · 预警</span>
        </div>
        """, unsafe_allow_html=True)

st.divider()

# --- Orders ---
st.subheader("📜 订单记录")
orders = get_user_orders()

if not orders:
    st.info("暂无订单记录。升级专业版将在此显示订单详情和收据。")
else:
    for o in orders:
        status_emoji = {"paid": "✅", "pending": "⏳", "cancelled": "❌"}
        st.markdown(f"""
        <div class="order-row">
            <div style="display:flex;justify-content:space-between;align-items:center;">
                <div>
                    <span style="color:#fff;font-weight:600;">{o['plan_name']}</span>
                    <span style="color:#666;font-size:0.8rem;margin-left:8px;">{o['order_no']}</span>
                </div>
                <div style="text-align:right;">
                    <span style="font-size:1.1rem;font-weight:700;color:#fff;">¥{o['amount']:.0f}</span>
                    <span style="color:#666;margin-left:6px;">{status_emoji.get(o['status'], '')} {o['status']}</span>
                </div>
            </div>
            <div style="color:#555;font-size:0.72rem;margin-top:4px;">
                {o.get('created_at', '')[:19]}
                {f" · 支付时间: {o.get('paid_at', '')[:19]}" if o.get('paid_at') else ""}
                {f" · 收据: {o.get('receipt_no', '')}" if o.get('receipt_no') else ""}
            </div>
        </div>
        """, unsafe_allow_html=True)

        if o.get("receipt_no"):
            with st.expander(f"🧾 查看收据 — {o['receipt_no']}", expanded=False):
                receipt = get_receipt(o["receipt_no"])
                if receipt:
                    st.markdown(f"""
                    <div class="receipt-box">
                        <h4 style="color:#26A69A;margin-top:0;">🧾 支付收据</h4>
                        <div style="display:flex;justify-content:space-between;margin:8px 0;">
                            <span style="color:#888;">收据编号</span>
                            <span style="color:#fff;">{receipt['receipt_no']}</span>
                        </div>
                        <div style="display:flex;justify-content:space-between;margin:8px 0;">
                            <span style="color:#888;">订单编号</span>
                            <span style="color:#fff;">{receipt['order_no']}</span>
                        </div>
                        <div style="display:flex;justify-content:space-between;margin:8px 0;">
                            <span style="color:#888;">套餐</span>
                            <span style="color:#fff;">{receipt['plan_name']}</span>
                        </div>
                        <div style="display:flex;justify-content:space-between;margin:8px 0;">
                            <span style="color:#888;">金额</span>
                            <span style="color:#fff;font-weight:700;">¥{receipt['amount']:.0f}</span>
                        </div>
                        <div style="display:flex;justify-content:space-between;margin:8px 0;">
                            <span style="color:#888;">支付时间</span>
                            <span style="color:#fff;">{receipt.get('paid_at', '')[:19]}</span>
                        </div>
                        <hr style="border-color:rgba(255,255,255,0.06);margin:12px 0;">
                        <p style="color:#26A69A;font-size:0.8rem;text-align:center;margin:0;">
                            ✅ 已激活 · 感谢支持
                        </p>
                    </div>
                    """, unsafe_allow_html=True)

st.divider()

# --- Security Guarantees ---
st.subheader("🛡️ 安全保障")

gc = st.columns(4)
for i, badge in enumerate(GUARANTEE_INFO["security_badges"]):
    with gc[i]:
        st.markdown(f"""
        <div class="guarantee-badge">
            <div style="font-size:1.5rem;">{badge['icon']}</div>
            <div style="color:#fff;font-weight:600;margin:4px 0;">{badge['name']}</div>
            <div style="color:#888;font-size:0.72rem;">{badge['desc']}</div>
        </div>
        """, unsafe_allow_html=True)

st.divider()

# --- Refund Policy ---
with st.expander("📜 退款政策", expanded=False):
    st.markdown(f"""
    ### {GUARANTEE_INFO['refund_policy']}

    我们对自己的产品充满信心。如果您在**{GUARANTEE_INFO['refund_days']}天内**未使用过任何付费功能，可申请全额退款。

    **退款流程：**
    1. 联系客服微信：`{GUARANTEE_INFO['contact']['wechat']}`
    2. 提供订单编号和收据编号
    3. 客服在{GUARANTEE_INFO['contact']['response_time']}处理
    4. 原路退款到您的支付账户

    **客服信息：**
    - 微信：`{GUARANTEE_INFO['contact']['wechat']}`
    - 工作时间：{GUARANTEE_INFO['contact']['work_hours']}
    - 响应时间：{GUARANTEE_INFO['contact']['response_time']}

    **不适用退款的情况：**
    - 超过{GUARANTEE_INFO['refund_days']}天
    - 已大量使用付费功能（超过50次AI分析或100次股票查看）
    - 恶意退款行为
    """)

st.divider()
st.caption("StockLite 轻舟 · 用户至上 · 数据安全 · 透明交易")

render_mobile_nav()
render_mobile_nav_bar(current="orders")
