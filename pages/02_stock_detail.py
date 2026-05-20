"""StockLite 个股详情 — K线图、技术指标、交易决策面板"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from core.database import get_db
from core.profile import get_profile
from core.signals import interpret_signal
from core.membership import is_pro, can_view_stock, track_stock_view, get_tier_config
from core.auth import get_current_user_id_str, is_logged_in
from core.deep_link import generate_trade_clipboard, generate_broker_links, get_preferred_broker_links, copy_to_clipboard, TRADE_GUIDANCE
from config import RISK_PROFILES
from data_sources.a_share import get_a_share_realtime, get_a_share_kline, get_a_share_financial
from data_sources.hk_share import get_hk_realtime, get_hk_kline
from data_sources.us_share import get_us_realtime, get_us_kline
from utils.indicators import compute_all_indicators
from utils.formatters import fmt_price, fmt_amount, get_currency_symbol
from utils.validators import detect_market, normalize_code
from utils.ui_components import render_mobile_nav, render_mobile_nav_bar, render_freshness_badge
from utils.logger import log_error, log_warning
from utils.health import render_health_indicator

from data_sources.demo import is_demo_stock
_demo_mode = is_demo_stock(st.session_state.get("selected_stock", ""))

if not is_logged_in():
    st.warning("请先登录")
    st.stop()

profile = get_profile()
risk_style = profile["risk_style"]
capital = profile.get("capital", 0)
risk_config = RISK_PROFILES.get(risk_style, RISK_PROFILES["balanced"])

# ============================================================
# Design System
# ============================================================
st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #0a0a0f 0%, #111119 50%, #0d0d14 100%); }

    .stTextInput > div > div > input {
        background: rgba(255,255,255,0.04) !important;
        border: 1px solid rgba(255,255,255,0.08) !important;
        border-radius: 12px !important;
        color: #fff !important;
        height: 44px !important;
    }

    .stButton > button {
        border-radius: 10px !important;
        font-weight: 600 !important;
        border: 1px solid rgba(255,255,255,0.1) !important;
        background: rgba(255,255,255,0.05) !important;
        color: #ccc !important;
        transition: all 0.15s ease !important;
    }
    .stButton > button:hover {
        background: rgba(255,255,255,0.1) !important;
        border-color: rgba(255,255,255,0.2) !important;
        color: #fff !important;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #26A69A, #1a8a7f) !important;
        border: none !important;
        color: #fff !important;
    }

    [data-testid="stMetric"] {
        background: rgba(255,255,255,0.02);
        border: 1px solid rgba(255,255,255,0.06);
        border-radius: 10px;
        padding: 12px;
    }

    .indicator-card {
        background: rgba(255,255,255,0.02);
        border: 1px solid rgba(255,255,255,0.05);
        border-radius: 10px;
        padding: 14px 16px;
        margin-bottom: 8px;
    }

    .signal-strong-buy { color: #26A69A; font-weight: 700; font-size: 1.1rem; }
    .signal-buy { color: #26A69A; }
    .signal-sell { color: #EF5350; }
    .signal-hold { color: #FFA726; }

    .price-tag {
        font-size: 2rem; font-weight: 700; color: #fff;
        letter-spacing: -0.02em;
    }
    .price-change-up { color: #EF5350; font-size: 0.95rem; font-weight: 500; }
    .price-change-down { color: #26A69A; font-size: 0.95rem; font-weight: 500; }

    .section-title {
        font-size: 0.72rem; color: #666; text-transform: uppercase;
        letter-spacing: 0.12em; margin-bottom: 8px; font-weight: 600;
    }

    .trade-row { display: flex; align-items: center; justify-content: space-between; padding: 6px 0; }
    .trade-label { color: #888; font-size: 0.85rem; }
    .trade-value { color: #ddd; font-weight: 600; font-size: 0.9rem; }

    hr { border-color: rgba(255,255,255,0.06) !important; margin: 16px 0 !important; }

    .disclaimer { color: #555; font-size: 0.72rem; text-align: center; margin-top: 40px; padding: 20px; border-top: 1px solid rgba(255,255,255,0.05); }

    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    header[data-testid="stHeader"] { background: transparent; }
</style>
""", unsafe_allow_html=True)

# ============================================================
# Stock Code Input
# ============================================================
code = st.session_state.get("selected_stock", None)
search = st.text_input("输入股票代码", placeholder="600519 / 00700 / AAPL", value=code or "", label_visibility="collapsed")
if search:
    code = normalize_code(search)
    market = detect_market(code)
    st.session_state.selected_stock = code
    st.session_state.selected_market = market

market = st.session_state.get("selected_market", "A股")

if not code or market == "未知":
    st.warning("请输入有效的股票代码")
    st.stop()

# ============================================================
# Period Selector
# ============================================================
period_map = {"日K": "daily", "周K": "weekly", "月K": "monthly"}
period_label = st.radio("周期", list(period_map.keys()), horizontal=True, key="period")
period = period_map[period_label]

# ============================================================
# Fetch Data (with caching)
# ============================================================
klines = {"A股": get_a_share_kline, "港股": get_hk_kline, "美股": get_us_kline}
rts = {"A股": get_a_share_realtime, "港股": get_hk_realtime, "美股": get_us_realtime}

@st.cache_data(ttl=120)
def _cached_kline(mkt: str, code: str, period_key: str):
    period_map = {"日K": "daily", "周K": "weekly", "月K": "monthly"}
    return klines[mkt](code, period=period_map.get(period_key, "daily"), count=250)

@st.cache_data(ttl=30)
def _cached_rt(mkt: str, code: str):
    return rts[mkt](code)

try:
    kline = _cached_kline(market, code, period_label)
    rt = _cached_rt(market, code)
except Exception as e:
    log_error("stock_detail", f"获取{code}数据失败", e)
    st.error("数据获取失败，请稍后重试")
    st.stop()

if kline.empty:
    log_warning("stock_detail", f"{code} K线数据为空")
    st.error("无法获取该股票数据，请稍后重试")
    st.stop()

if not rt.empty:
    name = rt.iloc[0].get("名称", code)
else:
    name = code

# Extract current price
current_price = None
if not rt.empty:
    for col in ["最新价", "price", "close"]:
        val = rt.iloc[0].get(col)
        if val is not None and not (isinstance(val, float) and pd.isna(val)):
            current_price = float(val)
            break

if current_price is None and not kline.empty:
    for col in ["收盘", "close", "最新价"]:
        if col in kline.columns:
            val = kline[col].iloc[-1]
            if val is not None and pd.notna(val):
                current_price = float(val)
                break

if current_price is None and not kline.empty:
    for col in kline.columns:
        if "收" in str(col) or "close" in str(col).lower():
            val = kline[col].iloc[-1]
            if val is not None and pd.notna(val):
                current_price = float(val)
                break

if current_price is None:
    st.error("无法获取当前价格，请稍后刷新重试")
    st.stop()

# Extract change
pct_chg = None
if not rt.empty:
    pct_chg = rt.iloc[0].get("涨跌幅")
    if pct_chg is not None and not (isinstance(pct_chg, float) and pd.isna(pct_chg)):
        pct_chg = float(pct_chg)

# ============================================================
# Header — Stock name, price, change
# ============================================================
chg_color = "#EF5350" if (pct_chg or 0) > 0 else ("#26A69A" if (pct_chg or 0) < 0 else "#888")
chg_sign = "+" if (pct_chg or 0) > 0 else ""

sym = get_currency_symbol(market)

st.markdown(f"""
<div style="display:flex;align-items:baseline;gap:16px;margin-bottom:4px;">
    <span style="font-size:1.4rem;font-weight:700;color:#fff;">{name}</span>
    <span style="font-size:0.9rem;color:#666;">{code} · {market}</span>
</div>
<div style="display:flex;align-items:baseline;gap:12px;margin-bottom:16px;">
    <span class="price-tag">{sym}{fmt_price(current_price)}</span>
    <span class="price-change-{'up' if (pct_chg or 0) > 0 else 'down'}" style="color:{chg_color}">
        {chg_sign}{fmt_price(pct_chg) if pct_chg else '--'}%
    </span>
</div>
""", unsafe_allow_html=True)

if _demo_mode:
    st.info("💡 当前使用 Sina 财经实时数据。")

render_freshness_badge("行情", ttl_minutes=2)
render_health_indicator()

# ============================================================
# Paywall — Daily View Limit (free tier: 3 views/day)
# ============================================================
if not can_view_stock():
    tier_config = get_tier_config()
    st.warning(f"⚠️ 今日免费查看次数已用完（{tier_config['daily_stock_views']}次/天）")
    st.info("🚀 升级专业版解锁无限查看、AI深度分析、策略回测等功能")
    if st.button("🚀 升级专业版", type="primary", use_container_width=True):
        st.switch_page("pages/08_upgrade.py")
    if st.button("🏠 返回首页", use_container_width=True):
        st.switch_page("app.py")
    st.stop()

# Compute signals
stars, signal_reasons, action = interpret_signal(kline, risk_style)

# Normalize columns
df = kline.copy()
col_map = {}
for c in df.columns:
    cl = c.lower()
    if "date" in cl or "日期" in cl: col_map[c] = "date"
    elif "open" in cl or "开盘" in cl: col_map[c] = "open"
    elif "high" in cl or "最高" in cl: col_map[c] = "high"
    elif "low" in cl or "最低" in cl: col_map[c] = "low"
    elif "close" in cl or "收盘" in cl: col_map[c] = "close"
    elif "volume" in cl or "成交" in cl: col_map[c] = "volume"
df = df.rename(columns=col_map)

ind = compute_all_indicators(df)

# ============================================================
# Main Layout — Chart + Sidebar
# ============================================================
left, right = st.columns([7, 3])

# ============================================================
# LEFT — K-line Chart
# ============================================================
with left:
    fig = make_subplots(
        rows=3, cols=1, shared_xaxes=True,
        vertical_spacing=0.04, row_heights=[0.5, 0.25, 0.25],
    )

    x_vals = list(range(len(df)))

    fig.add_trace(go.Candlestick(
        x=x_vals, open=df["open"], high=df["high"], low=df["low"], close=df["close"],
        name="",
        increasing_line_color="#26A69A", increasing_fillcolor="#26A69A",
        decreasing_line_color="#EF5350", decreasing_fillcolor="#EF5350",
        showlegend=False,
    ), row=1, col=1)

    if "ma5" in ind:
        fig.add_trace(go.Scatter(x=x_vals, y=ind["ma5"], name="MA5",
            line=dict(color="#FFA726", width=1.2)), row=1, col=1)
    if "ma20" in ind:
        fig.add_trace(go.Scatter(x=x_vals, y=ind["ma20"], name="MA20",
            line=dict(color="#42A5F5", width=1.2)), row=1, col=1)

    # Bollinger Bands overlay
    if "bb_upper" in ind:
        fig.add_trace(go.Scatter(x=x_vals, y=ind["bb_upper"], name="BB上轨",
            line=dict(color="rgba(255,255,255,0.25)", width=0.8, dash="dash"),
            showlegend=True), row=1, col=1)
    if "bb_middle" in ind:
        fig.add_trace(go.Scatter(x=x_vals, y=ind["bb_middle"], name="BB中轨",
            line=dict(color="rgba(255,255,255,0.18)", width=0.8),
            showlegend=True), row=1, col=1)
    if "bb_lower" in ind:
        fig.add_trace(go.Scatter(x=x_vals, y=ind["bb_lower"], name="BB下轨",
            line=dict(color="rgba(255,255,255,0.25)", width=0.8, dash="dash"),
            showlegend=True), row=1, col=1)

    close_vals = df["close"]
    open_vals = df["open"]
    vol_colors = [
        "#26A69A" if close_vals.iloc[i] >= open_vals.iloc[i] else "#EF5350"
        for i in range(len(df))
    ]
    fig.add_trace(go.Bar(x=x_vals, y=df.get("volume", [0]*len(df)),
        name="", marker_color=vol_colors, showlegend=False), row=2, col=1)

    if "macd" in ind and "macd_signal" in ind and "macd_hist" in ind:
        macd_hist = ind["macd_hist"].values
        hist_colors = ["#26A69A" if v >= 0 else "#EF5350" for v in macd_hist]
        fig.add_trace(go.Bar(x=x_vals, y=macd_hist, name="",
            marker_color=hist_colors, showlegend=False), row=3, col=1)
        fig.add_trace(go.Scatter(x=x_vals, y=ind["macd"].values, name="MACD",
            line=dict(color="#FFA726", width=1)), row=3, col=1)
        fig.add_trace(go.Scatter(x=x_vals, y=ind["macd_signal"].values, name="Signal",
            line=dict(color="#42A5F5", width=1)), row=3, col=1)

    fig.update_layout(
        template="plotly_dark", height=560,
        margin=dict(l=0, r=0, t=10, b=0),
        xaxis_rangeslider_visible=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="top", y=1.12, xanchor="left", x=0,
            font=dict(size=11, color="#888")),
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(showgrid=False, zeroline=False)
    st.plotly_chart(fig, width="stretch")

# ============================================================
# RIGHT — Indicators + Decision
# ============================================================
with right:
    # Signal badge
    signal_labels = {
        0: "强烈回避", 1: "建议回避", 2: "观望偏空",
        3: "可关注", 4: "建议买入", 5: "强烈推荐",
    }
    signal_colors = {
        0: "#EF5350", 1: "#EF5350", 2: "#FFA726",
        3: "#42A5F5", 4: "#26A69A", 5: "#26A69A",
    }
    sc = signal_colors.get(stars, "#888")

    st.markdown(f"""
    <div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.06);
        border-radius:14px;padding:20px;text-align:center;margin-bottom:16px;">
        <div style="font-size:1.6rem;margin-bottom:4px;">{'⭐'*stars}{'☆'*(5-stars)}</div>
        <div style="color:{sc};font-weight:700;font-size:1.05rem;">{signal_labels.get(stars, '观望')}</div>
    </div>
    """, unsafe_allow_html=True)

    # Signal reasons
    st.markdown('<div class="section-title">信号依据</div>', unsafe_allow_html=True)
    if signal_reasons:
        for reason in signal_reasons:
            if reason:
                st.markdown(f'<div style="color:#aaa;font-size:0.82rem;padding:3px 0;">• {reason}</div>', unsafe_allow_html=True)
    else:
        st.caption("暂无信号数据")

    st.divider()

    # Technical Indicators
    st.markdown('<div class="section-title">技术指标</div>', unsafe_allow_html=True)

    rsi_series = ind.get("rsi", pd.Series())
    rsi_val = rsi_series.iloc[-1] if len(rsi_series) > 0 and pd.notna(rsi_series.iloc[-1]) else None
    rsi_status = "超买" if (rsi_val or 0) > 70 else ("超卖" if (rsi_val or 0) < 30 else "正常")

    macd_series = ind.get("macd", pd.Series())
    macd_val = macd_series.iloc[-1] if len(macd_series) > 0 and pd.notna(macd_series.iloc[-1]) else None

    k_series = ind.get("k", pd.Series())
    d_series = ind.get("d", pd.Series())
    k_val = k_series.iloc[-1] if len(k_series) > 0 and pd.notna(k_series.iloc[-1]) else None
    d_val = d_series.iloc[-1] if len(d_series) > 0 and pd.notna(d_series.iloc[-1]) else None

    ind_c1, ind_c2 = st.columns(2)
    with ind_c1:
        st.metric("RSI(14)", f"{rsi_val:.0f}" if rsi_val is not None else "--")
        st.caption(rsi_status if rsi_val is not None else "")
    with ind_c2:
        st.metric("MACD", f"{macd_val:.3f}" if macd_val is not None else "--")
        st.caption("多头" if (macd_val or 0) > 0 else "空头" if macd_val is not None else "")

    ind_c3, ind_c4 = st.columns(2)
    with ind_c3:
        st.metric("KDJ-K", f"{k_val:.0f}" if k_val is not None else "--")
    with ind_c4:
        st.metric("KDJ-D", f"{d_val:.0f}" if d_val is not None else "--")

    # Bollinger
    bb_upper_s = ind.get("bb_upper", pd.Series())
    bb_lower_s = ind.get("bb_lower", pd.Series())
    if len(bb_upper_s) > 0 and len(bb_lower_s) > 0:
        bb_u = bb_upper_s.iloc[-1]
        bb_l = bb_lower_s.iloc[-1]
        if pd.notna(bb_u) and pd.notna(bb_l) and current_price is not None:
            if current_price >= bb_u:
                st.caption("布林带：突破上轨 ↑")
            elif current_price <= bb_l:
                st.caption("布林带：跌破下轨 ↓")
            else:
                st.caption("布林带：轨道内运行")

    # Price statistics
    st.divider()
    st.markdown('<div class="section-title">价格统计</div>', unsafe_allow_html=True)
    period_high = df["high"].max()
    period_low = df["low"].min()
    avg_vol = df["volume"].mean() if "volume" in df.columns else 0
    returns = df["close"].pct_change().dropna()
    volatility = returns.std() * (252 ** 0.5) * 100 if len(returns) > 0 else 0
    ps1, ps2 = st.columns(2)
    with ps1:
        st.metric("周期最高", f"{sym}{fmt_price(period_high)}")
    with ps2:
        st.metric("周期最低", f"{sym}{fmt_price(period_low)}")
    ps3, ps4 = st.columns(2)
    with ps3:
        st.metric("日均成交", f"{avg_vol/10000:.0f}万手" if avg_vol > 0 else "--")
    with ps4:
        st.metric("年化波动", f"{volatility:.1f}%")

    # Financial
    if market == "A股":
        fin = get_a_share_financial(code)
        if fin:
            st.divider()
            st.markdown('<div class="section-title">基本面</div>', unsafe_allow_html=True)
            pe = fin.get("pe")
            pb = fin.get("pb")
            roe = fin.get("roe")
            fc1, fc2 = st.columns(2)
            with fc1:
                st.metric("PE(TTM)", f"{float(pe):.1f}" if pe is not None and pd.notna(pe) else "--")
            with fc2:
                st.metric("PB", f"{float(pb):.1f}" if pb is not None and pd.notna(pb) else "--")
            if roe is not None and pd.notna(roe):
                st.metric("ROE", str(roe))

    st.divider()

    # Trading Decision
    st.markdown('<div class="section-title">交易建议</div>', unsafe_allow_html=True)

    stop_pct = risk_config["stop_loss_pct"]
    take_pct = risk_config["take_profit_pct"]
    suggested_stop = current_price * (1 - stop_pct)
    suggested_profit = current_price * (1 + take_pct)
    suggested_qty = max(100, int(capital * 0.3 / current_price / 100) * 100) if capital > 0 else 100

    sym = get_currency_symbol(market)
    st.markdown(f"""
    <div class="indicator-card">
        <div class="trade-row"><span class="trade-label">建议买入价</span><span class="trade-value">{sym}{fmt_price(current_price)}</span></div>
        <div class="trade-row"><span class="trade-label">建议数量</span><span class="trade-value">{suggested_qty} 股</span></div>
        <div class="trade-row"><span class="trade-label">预估金额</span><span class="trade-value">{sym}{fmt_amount(current_price * suggested_qty)}</span></div>
        <div class="trade-row"><span class="trade-label">止损价</span><span class="trade-value" style="color:#EF5350;">{sym}{fmt_price(suggested_stop)} ({-stop_pct*100:.0f}%)</span></div>
        <div class="trade-row"><span class="trade-label">止盈价</span><span class="trade-value" style="color:#26A69A;">{sym}{fmt_price(suggested_profit)} (+{take_pct*100:.0f}%)</span></div>
    </div>
    """, unsafe_allow_html=True)

    # Trade buttons
    sim_col1, sim_col2 = st.columns(2)
    with sim_col1:
        if st.button("📝 模拟买入", width="stretch"):
            conn = get_db()
            try:
                conn.execute(
                    "INSERT INTO sim_trades (code, name, market, trade_type, price, quantity, amount, stop_loss, take_profit, signal_stars) VALUES (?, ?, ?, 'buy', ?, ?, ?, ?, ?, ?)",
                    (code, name, market, current_price, suggested_qty, current_price * suggested_qty, suggested_stop, suggested_profit, stars),
                )
                conn.commit()
            finally:
                conn.close()
            st.success("模拟买入已记录")
            st.rerun()

    with sim_col2:
        if st.button("📤 模拟卖出", width="stretch"):
            conn = get_db()
            try:
                conn.execute(
                    "INSERT INTO sim_trades (code, name, market, trade_type, price, quantity, amount, signal_stars) VALUES (?, ?, ?, 'sell', ?, ?, ?, ?)",
                    (code, name, market, current_price, suggested_qty, current_price * suggested_qty, stars),
                )
                conn.commit()
            finally:
                conn.close()
            st.success("模拟卖出已记录")
            st.rerun()

    if st.button("🚀 去真实交易", type="primary", width="stretch"):
        st.session_state.show_trade_modal = True

    # Price alert setting
    st.divider()
    with st.expander("🔔 价格预警设置", expanded=False):
        if not is_pro():
            st.info("价格预警为**专业版功能**，升级后解锁")
        else:
            from core.price_alerts import create_alert, get_user_alerts, delete_alert, reactivate_alert

            user_id = get_current_user_id_str()
            stock_alerts = [a for a in get_user_alerts(user_id) if a["code"] == code]

            # Show existing alerts
            active_alerts = [a for a in stock_alerts if a["status"] == "active"]
            triggered_alerts = [a for a in stock_alerts if a["status"] == "triggered"]

            if active_alerts:
                st.caption("当前生效的预警：")
                for a in active_alerts:
                    dir_label = "突破" if a["direction"] == "above" else "跌破"
                    a_col1, a_col2 = st.columns([6, 1])
                    with a_col1:
                        st.caption(f"🔔 {dir_label} **{a['target_price']}** 元时提醒")
                    with a_col2:
                        if st.button("删除", key=f"del_alert_{a['id']}"):
                            delete_alert(a["id"], user_id)
                            st.rerun()

            if triggered_alerts:
                st.warning(f"⚠️ {len(triggered_alerts)} 个预警已触发！")
                for a in triggered_alerts:
                    dir_label = "突破" if a["direction"] == "above" else "跌破"
                    t_col1, t_col2 = st.columns([6, 1])
                    with t_col1:
                        st.caption(f"✅ 已触发：{dir_label} {a['target_price']} 元（当前 {a.get('current_price', '?')}）")
                    with t_col2:
                        if st.button("重新启用", key=f"reactivate_{a['id']}"):
                            reactivate_alert(a["id"], user_id)
                            st.rerun()

            # Create new alert
            st.markdown("**新建预警：**")
            c_a1, c_a2, c_a3 = st.columns([3, 2, 2])
            with c_a1:
                alert_price = st.number_input(
                    "目标价格", value=float(current_price) if current_price else 0.0,
                    step=0.01, format="%.2f", key="alert_price_input"
                )
            with c_a2:
                alert_dir = st.selectbox(
                    "触发条件",
                    ["above", "below"],
                    format_func=lambda x: "突破（上涨到）" if x == "above" else "跌破（下跌到）",
                    key="alert_dir_input"
                )
            with c_a3:
                st.markdown("<br>", unsafe_allow_html=True)
                if st.button("创建预警", key="create_alert_btn", use_container_width=True):
                    success, msg, _ = create_alert(
                        user_id, code, name, market,
                        alert_price, alert_dir
                    )
                    if success:
                        st.success(msg)
                    else:
                        st.error(msg)

# ============================================================
# Trade Guidance — first-time? show steps
# ============================================================
if st.session_state.get("show_trade_modal", False) and current_price is not None:
    st.divider()
    st.markdown("### 🚀 一键直达交易")

    # Show guidance for first-time traders
    if not st.session_state.get("trade_guidance_seen"):
        with st.container(border=True):
            st.markdown("**🆕 首次交易指引**")
            for i, (key, step) in enumerate(TRADE_GUIDANCE.items(), 1):
                st.markdown(f"**{i}. {step['title']}** — {step['body']}")
            if st.button("知道了，开始交易", key="dismiss_trade_guide", type="primary"):
                st.session_state.trade_guidance_seen = True
                st.rerun()
        st.stop()

    # Trade clipboard
    clipboard_text = generate_trade_clipboard(
        code, name, current_price, suggested_qty,
        current_price * suggested_qty, suggested_stop, suggested_profit,
    )
    copy_to_clipboard(clipboard_text)

    with st.container(border=True):
        st.markdown("**📋 交易信息**（已复制到剪贴板）")
        st.code(clipboard_text, language=None)

    # Broker quick-launch
    st.caption("选择券商跳转交易")
    broker_key = profile.get("broker", "")
    broker_links = get_preferred_broker_links(code, broker_key)
    broker_items = list(broker_links.items())

    broker_cols = st.columns(min(3, len(broker_items)))
    for i, (key, info) in enumerate(broker_items):
        with broker_cols[i % 3]:
            is_preferred = key == broker_key
            label = f"⭐ {info['name']}" if is_preferred else info["name"]
            col_a, col_b = st.columns([3, 1])
            with col_a:
                st.link_button(f"📱 {label}", info["web_link"], use_container_width=True)
            with col_b:
                st.caption(f"`{info['deep_link']}`")

    st.caption("💡 点击按钮跳转券商App。跳转失败？剪贴板已自动备份，打开券商App粘贴即可。")

    c1, c2 = st.columns(2)
    with c1:
        if st.button("🔄 重置指引", use_container_width=True):
            st.session_state.trade_guidance_seen = False
            st.rerun()
    with c2:
        if st.button("✕ 关闭", use_container_width=True):
            st.session_state.show_trade_modal = False
            st.rerun()

# ============================================================
# Watchlist Toggle
# ============================================================
st.divider()
conn = get_db()
try:
    existing = conn.execute("SELECT id FROM watchlist WHERE code = ?", (code,)).fetchone()
finally:
    conn.close()

if existing:
    if st.button("⭐ 已加入自选（点击移除）", width="stretch"):
        conn = get_db()
        try:
            conn.execute("DELETE FROM watchlist WHERE code = ?", (code,))
            conn.commit()
        finally:
            conn.close()
        st.session_state.watchlist_version = st.session_state.get("watchlist_version", 0) + 1
        st.rerun()
else:
    if st.button("☆ 加入自选", width="stretch"):
        conn = get_db()
        try:
            # Enforce watchlist limit for free users
            cfg = get_tier_config()
            limit = cfg.get("watchlist_limit", 10)
            if not is_pro():
                count_row = conn.execute("SELECT COUNT(*) as n FROM watchlist").fetchone()
                if count_row["n"] >= limit:
                    st.warning(f"免费版最多添加{limit}只自选股，请升级专业版后继续")
                    st.stop()
            conn.execute("INSERT OR IGNORE INTO watchlist (code, name, market) VALUES (?, ?, ?)", (code, name, market))
            conn.commit()
        finally:
            conn.close()
        st.session_state.watchlist_version = st.session_state.get("watchlist_version", 0) + 1
        st.rerun()

# ============================================================
# Trade History for this stock
# ============================================================
st.divider()
st.markdown('<div class="section-title">模拟交易记录</div>', unsafe_allow_html=True)
conn = get_db()
try:
    stock_trades = conn.execute(
        "SELECT * FROM sim_trades WHERE code = ? ORDER BY created_at DESC LIMIT 10",
        (code,)
    ).fetchall()
finally:
    conn.close()

if stock_trades:
    for t in stock_trades:
        trade_type_label = "买入" if t["trade_type"] == "buy" else "卖出"
        trade_color = "#26A69A" if t["trade_type"] == "buy" else "#EF5350"
        trade_date = t["created_at"][:10] if t["created_at"] else ""
        st.markdown(f"""
        <div style="background:rgba(255,255,255,0.02);border:1px solid rgba(255,255,255,0.05);
            border-radius:8px;padding:10px 14px;margin-bottom:6px;display:flex;align-items:center;justify-content:space-between;">
            <span style="color:{trade_color};font-weight:600;font-size:0.85rem;">{trade_type_label}</span>
            <span style="color:#ddd;font-size:0.85rem;">{sym}{fmt_price(t['price'])} x {t['quantity']}股</span>
            <span style="color:#888;font-size:0.8rem;">{fmt_amount(t['amount'])}</span>
            <span style="color:#666;font-size:0.75rem;">{trade_date}</span>
        </div>
        """, unsafe_allow_html=True)
else:
    st.caption("暂无该股票的模拟交易记录")

# ============================================================
# Footer
# ============================================================
st.markdown(
    '<div class="disclaimer">⛵ StockLite 轻舟 · AI 信号仅供参考，不构成投资建议 · 股市有风险，投资需谨慎</div>',
    unsafe_allow_html=True,
)

render_mobile_nav()
render_mobile_nav_bar(current="home")
