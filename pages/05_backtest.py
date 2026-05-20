"""策略回测 — MA金叉/死叉 · RSI均值回归 · 收益曲线 · 性能指标"""
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from core.profile import get_profile
from core.backtest import run_ma_cross_backtest, run_rsi_mean_reversion_backtest
from data_sources.a_share import get_a_share_kline, get_a_share_realtime
from data_sources.hk_share import get_hk_kline, get_hk_realtime
from data_sources.us_share import get_us_kline, get_us_realtime
from utils.validators import detect_market, normalize_code
from utils.formatters import fmt_price, fmt_amount, get_currency_symbol
from utils.ui_components import render_mobile_nav, render_mobile_nav_bar
from utils.logger import log_error
from core.auth import is_logged_in
from core.membership import is_pro

st.set_page_config(page_title="StockLite · 策略回测", page_icon="📋", layout="wide")

if not is_logged_in():
    st.warning("请先登录")
    st.stop()

if not is_pro():
    st.warning("策略回测为专业版功能，请先升级")
    st.markdown("[前往升级](/pages/08_upgrade)")
    st.stop()

st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #0a0a0f 0%, #111119 50%, #0d0d14 100%); }
    .stTextInput > div > div > input { background: rgba(255,255,255,0.04) !important; border: 1px solid rgba(255,255,255,0.08) !important; border-radius: 12px !important; color: #fff !important; }
    .stButton > button { border-radius: 10px !important; font-weight: 600 !important; }
    .stButton > button[kind="primary"] { background: linear-gradient(135deg, #26A69A, #1a8a7f) !important; border: none !important; color: #fff !important; }
    [data-testid="stMetric"] { background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.06); border-radius: 12px; padding: 16px; }
    hr { border-color: rgba(255,255,255,0.06) !important; }
    #MainMenu { visibility: hidden; } footer { visibility: hidden; }
    header[data-testid="stHeader"] { background: transparent; }
</style>
""", unsafe_allow_html=True)

profile = get_profile()

st.markdown("### 📋 策略回测")
st.caption("基于历史数据验证交易策略的有效性 · 模拟初始资金10万元")

# ============================================================
# Input — Stock code + strategy
# ============================================================
c1, c2, c3 = st.columns([3, 2, 1])
with c1:
    code_input = st.text_input("股票代码", placeholder="600519 / 00700 / AAPL", label_visibility="collapsed")
with c2:
    strategy = st.selectbox("策略", ["MA金叉/死叉", "RSI均值回归"], label_visibility="collapsed")
with c3:
    run_btn = st.button("开始回测", type="primary", use_container_width=True)

if not code_input.strip():
    st.info("输入股票代码，选择策略，点击「开始回测」查看历史表现。")
    st.markdown("""
    **支持策略：**
    - **MA金叉/死叉** — MA5上穿MA20买入，下穿卖出。适合趋势行情。
    - **RSI均值回归** — RSI从超卖区(<30)反弹买入，进入超买区(>70)卖出。适合震荡行情。
    """)
    st.stop()

code = normalize_code(code_input.strip())
market = detect_market(code)
if market == "未知":
    st.warning("无法识别股票代码")
    st.stop()

# ============================================================
# Fetch data
# ============================================================
klines = {"A股": get_a_share_kline, "港股": get_hk_kline, "美股": get_us_kline}
rts = {"A股": get_a_share_realtime, "港股": get_hk_realtime, "美股": get_us_realtime}

try:
    kline = klines[market](code, count=500)
    rt = rts[market](code)
except Exception as e:
    log_error("backtest", f"获取{code}数据失败", e)
    st.error("数据获取失败，请稍后重试")
    st.stop()

if kline.empty:
    log_error("backtest", f"{code} K线数据为空")
    st.error("无法获取K线数据")
    st.stop()

name = rt.iloc[0].get("名称", code) if not rt.empty else code
sym = get_currency_symbol(market)

st.markdown(f"**{name}** ({code}) · {market} · K线数据 {len(kline)} 条")

if not run_btn:
    st.stop()

# ============================================================
# Run backtest
# ============================================================
with st.spinner("回测运行中..."):
    try:
        if strategy == "MA金叉/死叉":
            result = run_ma_cross_backtest(kline, ma_fast=5, ma_slow=20)
        else:
            result = run_rsi_mean_reversion_backtest(kline, rsi_low=30, rsi_high=70)
    except Exception as e:
        log_error("backtest", f"回测{code}失败", e)
        st.error("回测运行出错，请检查数据后重试")
        st.stop()

if "error" in result:
    st.error(result["error"])
    st.stop()

# ============================================================
# Performance Metrics
# ============================================================
st.divider()
st.subheader(f"📊 {result['strategy']} · 回测结果")

m1, m2, m3, m4, m5 = st.columns(5)
with m1:
    ret_color = "normal" if result["total_return"] >= 0 else "inverse"
    st.metric("累计收益率", f"{result['total_return']:+.2f}%", delta_color=ret_color)
with m2:
    st.metric("最大回撤", f"{result['max_drawdown']:.2f}%")
with m3:
    sharpe = result["sharpe"]
    st.metric("夏普比率", f"{sharpe:.2f}", delta="优秀" if sharpe > 1 else ("一般" if sharpe > 0 else "较差"))
with m4:
    st.metric("总交易次数", result["total_trades"])
with m5:
    st.metric("胜率", f"{result['win_rate']:.0f}%" if result["sell_count"] > 0 else "--")

# Final value
st.metric("最终资金", f"{sym}{result['final_value']:,.0f}", delta=f"{result['total_return']:+.2f}%")

# ============================================================
# Equity Curve Chart
# ============================================================
st.divider()
st.subheader("📈 权益曲线")

equity = result["equity_curve"]
fig = make_subplots(rows=1, cols=1)

# Equity line
fig.add_trace(go.Scatter(
    y=equity, mode="lines", name="权益",
    line=dict(color="#26A69A", width=1.5),
    fill="tozeroy", fillcolor="rgba(38,166,154,0.08)",
))

# Baseline
fig.add_trace(go.Scatter(
    y=[result["initial_capital"]] * len(equity), mode="lines",
    name="初始资金", line=dict(color="rgba(255,255,255,0.15)", width=1, dash="dash"),
))

fig.update_layout(
    template="plotly_dark", height=380,
    margin=dict(l=0, r=0, t=10, b=0),
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    legend=dict(orientation="h", yanchor="top", y=1.12, x=0, font=dict(color="#888")),
    hovermode="x unified",
)
fig.update_xaxes(showgrid=False, zeroline=False)
fig.update_yaxes(showgrid=False, zeroline=False, tickformat=",.0f")

st.plotly_chart(fig, width="stretch")

# ============================================================
# Trade Log
# ============================================================
st.divider()
st.subheader(f"📜 交易明细（{result['total_trades']}笔）")

if result["trades"]:
    trades_df = pd.DataFrame(result["trades"])
    rows = []
    for _, t in trades_df.iterrows():
        action = t["action"]
        emoji = "🔴 买入" if action == "buy" else "🟢 卖出"
        color = "#EF5350" if action == "buy" else "#26A69A"
        pnl_str = f" · 盈亏 {t.get('pnl_pct', 0):+.2f}%" if action == "sell" and t.get("pnl_pct") is not None else ""
        rows.append(
            f"<span style='color:{color};font-weight:600;'>{emoji}</span> "
            f"**{sym}{fmt_price(t['price'])}** × {t['shares']}股 = "
            f"{sym}{fmt_amount(t['price'] * t['shares'])}"
            f"{pnl_str}"
            f"<span style='color:#555;font-size:0.72rem;margin-left:8px;'>{t.get('date', '')}</span>"
        )

    for row in rows:
        st.markdown(row, unsafe_allow_html=True)
else:
    st.caption("该策略在回测期间未产生交易信号")

st.divider()
st.caption("⚠️ 回测基于历史数据，不代表未来表现。策略仅供参考，不构成投资建议。")

render_mobile_nav()
render_mobile_nav_bar(current="screener")
