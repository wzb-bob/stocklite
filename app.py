"""StockLite 首页 — AI 驱动的智能股票仪表盘"""
import streamlit as st

from core.database import get_db
from core.profile import get_profile
from core.onboarding import show_onboarding
from core.signals import compute_signal_stars
from data_sources.a_share import get_a_share_realtime, get_a_share_kline, get_a_share_stock_list
from data_sources.hk_share import get_hk_realtime, get_hk_kline
from data_sources.us_share import get_us_realtime, get_us_kline
from utils.formatters import fmt_price, fmt_pct, pct_color, up_down_emoji, get_currency_symbol
from utils.validators import detect_market, is_valid_stock_code, normalize_code

st.set_page_config(page_title="StockLite · 轻舟", page_icon="⛵", layout="wide")

from data_sources.demo import DEMO_STOCKS
_demo_mode = len(DEMO_STOCKS) > 0

profile = get_profile()
risk_style = profile["risk_style"]
risk_emoji = {"conservative": "🛡️", "balanced": "⚖️", "aggressive": "🔥"}
risk_labels = {"conservative": "保守", "balanced": "均衡", "aggressive": "积极"}

# ============================================================
# Design System — Professional Dark Theme
# ============================================================
st.markdown("""
<style>
    * { font-family: 'Inter', 'Microsoft YaHei', 'PingFang SC', sans-serif; }

    .stApp { background: linear-gradient(135deg, #0a0a0f 0%, #111119 50%, #0d0d14 100%); }

    .stTextInput > div > div > input {
        background: rgba(255,255,255,0.04) !important;
        border: 1px solid rgba(255,255,255,0.08) !important;
        border-radius: 12px !important;
        color: #fff !important;
        height: 48px !important;
        font-size: 1rem !important;
    }
    .stTextInput > div > div > input:focus {
        border-color: rgba(38, 166, 154, 0.4) !important;
        box-shadow: 0 0 0 2px rgba(38, 166, 154, 0.1) !important;
    }

    .stButton > button {
        border-radius: 10px !important;
        font-weight: 600 !important;
        transition: all 0.15s ease !important;
        border: 1px solid rgba(255,255,255,0.1) !important;
        background: rgba(255,255,255,0.05) !important;
        color: #ccc !important;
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
        background: rgba(255,255,255,0.03);
        border: 1px solid rgba(255,255,255,0.06);
        border-radius: 12px;
        padding: 16px;
    }

    hr { border-color: rgba(255,255,255,0.06) !important; margin: 24px 0 !important; }

    .badge-buy { background: rgba(38,166,154,0.15); color: #26A69A; padding: 4px 14px; border-radius: 20px; font-weight: 600; font-size: 0.8rem; }
    .badge-sell { background: rgba(239,83,80,0.15); color: #EF5350; padding: 4px 14px; border-radius: 20px; font-weight: 600; font-size: 0.8rem; }
    .badge-hold { background: rgba(255,167,38,0.12); color: #FFA726; padding: 4px 14px; border-radius: 20px; font-weight: 600; font-size: 0.8rem; }

    .disclaimer { color: #555; font-size: 0.72rem; text-align: center; margin-top: 48px; padding: 24px; border-top: 1px solid rgba(255,255,255,0.05); }

    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    header[data-testid="stHeader"] { background: transparent; }
</style>
""", unsafe_allow_html=True)

# ============================================================
# Header
# ============================================================
st.markdown("""
<div style="display:flex;align-items:center;gap:10px;margin-bottom:8px;">
    <span style="font-size:1.6rem;">⛵</span>
    <span style="font-size:1.5rem;font-weight:700;color:#fff;">StockLite</span>
    <span style="font-size:0.72rem;color:#666;background:rgba(255,255,255,0.04);padding:2px 10px;border-radius:10px;">轻舟</span>
</div>
""", unsafe_allow_html=True)

if _demo_mode:
    st.info("💡 使用 Sina 财经实时数据。输入真实股票代码查看完整分析流程。")

# ============================================================
# Onboarding Wizard (first-time users only)
# ============================================================
show_onboarding()

# ============================================================
# Market Indices Bar
# ============================================================
@st.cache_data(ttl=60)
def load_indices():
    from data_sources.sina_finance import get_sina_realtime_indices
    return get_sina_realtime_indices()

idx_labels = {"sh000001": "上证", "sz399001": "深证", "hsi": "恒生", "ndx": "纳斯达克", "spx": "标普500"}
try:
    indices = load_indices()
    ic = st.columns(5)
    for i, (key, label) in enumerate(idx_labels.items()):
        d = indices.get(key, {})
        price = d.get("最新价")
        chg = d.get("涨跌幅")
        with ic[i]:
            if price:
                st.metric(label, f"{price:,.2f}", delta=f"{chg:+.2%}" if chg else None)
            else:
                st.metric(label, "--")
except Exception:
    pass

# ============================================================
# Search Bar
# ============================================================
sc1, sc2, sc3 = st.columns([6, 1, 1])
with sc1:
    search_code = st.text_input(
        "搜索股票", placeholder="输入代码或名称 · 600519 / 00700 / AAPL / 茅台",
        key="main_search", label_visibility="collapsed"
    )
with sc2:
    search_clicked = st.button("🔍 查询", key="search_btn", width="stretch")
with sc3:
    if st.button("⛵ 选股器", width="stretch"):
        st.switch_page("pages/03_screener.py")

if search_clicked and search_code.strip():
    raw = search_code.strip()
    if is_valid_stock_code(raw):
        code = normalize_code(raw)
        market = detect_market(code)
    else:
        name_map = {
            "茅台": ("600519", "A股"), "腾讯": ("00700", "港股"),
            "苹果": ("AAPL", "美股"), "比亚迪": ("002594", "A股"),
            "宁德时代": ("300750", "A股"), "中芯国际": ("688981", "A股"),
            "阿里巴巴": ("BABA", "美股"), "特斯拉": ("TSLA", "美股"),
            "平安": ("601318", "A股"), "五粮液": ("000858", "A股"),
        }
        if raw in name_map:
            code, market = name_map[raw]
        else:
            st.warning("未识别该股票，请直接输入代码（如 600519）")
            st.stop()
    st.session_state.selected_stock = code
    st.session_state.selected_market = market
    st.switch_page("pages/02_stock_detail.py")

# Quick-access chips — dynamic from stock lists
st.caption("快速浏览")
from data_sources.stock_lists import get_all_popular_stocks
all_stocks = get_all_popular_stocks()
chips = []
for mkt in ["A股", "港股", "美股"]:
    for code, name in all_stocks.get(mkt, [])[:5]:
        chips.append((name, code, mkt))
chips = chips[:10]

chip_cols = st.columns(10)
for i, (label, pcode, pmarket) in enumerate(chips):
    with chip_cols[i]:
        if st.button(label, key=f"chip_{pcode}", width="stretch"):
            st.session_state.selected_stock = pcode
            st.session_state.selected_market = pmarket
            st.switch_page("pages/02_stock_detail.py")

st.divider()

# ============================================================
# Load watchlist
# ============================================================
conn = get_db()
watchlist_rows = conn.execute("SELECT * FROM watchlist ORDER BY added_at DESC").fetchall()
conn.close()

buy_count = 0
sell_count = 0
watchlist_data = []

for item in watchlist_rows:
    code, name, market = item["code"], item["name"], item["market"]

    if market == "A股":
        rt = get_a_share_realtime(code)
    elif market == "港股":
        rt = get_hk_realtime(code)
    else:
        rt = get_us_realtime(code)

    price = rt.iloc[0].get("最新价") if not rt.empty else None
    pct_chg = rt.iloc[0].get("涨跌幅") if not rt.empty else None

    if market == "A股":
        kline = get_a_share_kline(code, count=120)
    elif market == "港股":
        kline = get_hk_kline(code, count=120)
    else:
        kline = get_us_kline(code, count=120)

    stars = compute_signal_stars(kline, risk_style) if not kline.empty else 0
    signal = "buy" if stars >= 3 else ("sell" if stars <= 1 else "hold")
    if signal == "buy":
        buy_count += 1
    elif signal == "sell":
        sell_count += 1

    watchlist_data.append({
        "code": code, "name": name, "market": market,
        "price": price, "pct_chg": pct_chg, "stars": stars, "signal": signal,
    })

# Sim P&L
conn = get_db()
trades = conn.execute("SELECT * FROM sim_trades ORDER BY created_at DESC").fetchall()
conn.close()
total_buy = sum(t["amount"] for t in trades if t["trade_type"] == "buy")
total_sell = sum(t["amount"] for t in trades if t["trade_type"] == "sell")
total_pnl = total_sell - total_buy
total_pnl_pct = (total_pnl / total_buy * 100) if total_buy > 0 else 0

# ============================================================
# Today's Overview
# ============================================================
st.subheader("今日概览")
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.metric("买入信号", f"{buy_count} 只")
with c2:
    st.metric("卖出信号", f"{sell_count} 只")
with c3:
    st.metric("风险模式", f"{risk_emoji.get(risk_style, '')} {risk_labels.get(risk_style, '')}")
with c4:
    st.metric("模拟盈亏", f"{total_pnl:+.0f}元", delta=f"{total_pnl_pct:+.1f}%")

st.divider()

# ============================================================
# Watchlist
# ============================================================
st.subheader("自选股")

if not watchlist_data:
    st.info("暂无自选股，去选股器添加你关注的股票吧")
else:
    for data in watchlist_data:
        c1, c2, c3, c4, c5 = st.columns([2.5, 1.5, 1.5, 1.5, 1])
        with c1:
            st.markdown(f"**{data['name']}**  `{data['code']}`")
        with c2:
            sym = get_currency_symbol(data.get('market', 'A股'))
            st.markdown(f"{sym}{fmt_price(data['price'])}")
        with c3:
            if data["pct_chg"] is not None:
                color = pct_color(data["pct_chg"])
                emoji = up_down_emoji(data["pct_chg"])
                st.markdown(f"<span style='color:{color};font-weight:500;'>{emoji} {fmt_pct(data['pct_chg'])}</span>", unsafe_allow_html=True)
            else:
                st.write("--")
        with c4:
            st.write("⭐" * data["stars"] + "☆" * (5 - data["stars"]))
        with c5:
            if data["signal"] == "buy":
                st.markdown('<span class="badge-buy">买入</span>', unsafe_allow_html=True)
            elif data["signal"] == "sell":
                st.markdown('<span class="badge-sell">卖出</span>', unsafe_allow_html=True)
            else:
                st.markdown('<span class="badge-hold">观望</span>', unsafe_allow_html=True)

st.divider()

# ============================================================
# Opportunity Scanner — Multi-Market
# ============================================================
st.subheader(f"机会扫描 · {risk_labels.get(risk_style, '')}风格")

from data_sources.stock_lists import get_all_popular_stocks, get_full_stock_pool

klines = {"A股": get_a_share_kline, "港股": get_hk_kline, "美股": get_us_kline}
rts = {"A股": get_a_share_realtime, "港股": get_hk_realtime, "美股": get_us_realtime}

try:
    import random
    scan_targets = []
    for mkt in ["A股", "港股", "美股"]:
        pool = get_full_stock_pool(mkt)
        # Sample up to 300 stocks per market for reasonable scan time
        if len(pool) > 300:
            pool = random.sample(pool, 300)
        for code, name in pool:
            scan_targets.append((code, name, mkt))

    opp_found = 0
    for code, name, mkt in scan_targets:
        if opp_found >= 5:
            break
        try:
            kline = klines[mkt](code, count=120)
            stars = compute_signal_stars(kline, risk_style) if not kline.empty else 0
            if stars >= 4:
                rt = rts[mkt](code)
                price = rt.iloc[0].get("最新价") if not rt.empty else None
                sym = get_currency_symbol(mkt)
                cc1, cc2, cc3 = st.columns([4, 1.5, 1])
                with cc1:
                    st.markdown(f"**{name}**  `{code}` ({mkt}) — 多指标共振信号")
                with cc2:
                    st.markdown(f"{'⭐' * stars}  {sym}{fmt_price(price)}")
                with cc3:
                    if st.button("查看", key=f"opp_{mkt}_{code}", width="stretch"):
                        st.session_state.selected_stock = code
                        st.session_state.selected_market = mkt
                        st.switch_page("pages/02_stock_detail.py")
                opp_found += 1
        except Exception:
            continue

    if opp_found == 0:
        st.info("当前暂无符合你风格的机会信号，稍后再来看看")
except Exception:
    st.info("机会扫描模块暂不可用")

# ============================================================
# Footer
# ============================================================
st.markdown(
    '<div class="disclaimer">⛵ StockLite 轻舟 · AI 技术分析仅供参考 · 股市有风险，投资需谨慎</div>',
    unsafe_allow_html=True,
)
