"""选股器 — 多市场信号扫描 · A股/港股/美股 · 精选+全市场"""
import streamlit as st
from core.profile import get_profile
from core.signals import compute_signal_stars
from data_sources.a_share import get_a_share_kline
from data_sources.hk_share import get_hk_kline
from data_sources.us_share import get_us_kline
from data_sources.stock_lists import get_popular_stock_list, get_full_stock_pool
from core.membership import is_pro, get_tier_config
from utils.ui_components import render_mobile_nav, render_mobile_nav_bar, render_freshness_badge
from core.auth import is_logged_in
from utils.logger import log_error

st.set_page_config(page_title="StockLite · 选股", page_icon="🔍", layout="wide")

if not is_logged_in():
    st.warning("请先登录")
    st.stop()

profile = get_profile()
risk_style = profile["risk_style"]

st.title("🔍 选股器")

# --- Market + Scan Mode ---
c_mkt, c_mode = st.columns([2, 2])
with c_mkt:
    market = st.radio("选择市场", ["A股", "港股", "美股"], horizontal=True, key="screener_market")
with c_mode:
    scan_mode = st.radio(
        "扫描范围",
        ["精选热门", "全市场"],
        horizontal=True,
        key="scan_mode",
        help="精选热门：约100-150只龙头股，速度快。全市场：A股5000+只（港股/美股约150只），覆盖面广但较慢。"
    )

klines = {"A股": get_a_share_kline, "港股": get_hk_kline, "美股": get_us_kline}
f_kline = klines.get(market, get_a_share_kline)

# --- Paywall: full-market locked for free users ---
if scan_mode == "全市场" and not is_pro():
    st.warning("🔒 全市场扫描为**专业版功能**，免费版仅支持精选热门选股")
    st.info("🚀 升级专业版解锁全市场5000+股票扫描、AI深度分析、策略回测")
    if st.button("🚀 升级专业版", type="primary", use_container_width=True, key="upgrade_screener"):
        st.switch_page("pages/08_upgrade.py")
    st.stop()

# Track selected template
if "screener_template" not in st.session_state:
    st.session_state.screener_template = None

tab1, tab2 = st.tabs(["一键模板", "自定义筛选"])

with tab1:
    st.subheader("按你的经验推荐模板")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### 📊 价值型")
        if st.button("低估值价值股", help="低PE/PB, 高ROE", use_container_width=True, key="graham"):
            st.session_state.screener_template = "graham"
        if st.button("高股息分红股", help="股息率>3%, 连续分红", use_container_width=True, key="dividend"):
            st.session_state.screener_template = "dividend"
        if st.button("蓝筹龙头股", help="大市值行业龙头", use_container_width=True, key="bluechip"):
            st.session_state.screener_template = "bluechip"
    with col2:
        st.markdown("### 📈 技术型")
        if st.button("MACD金叉突破", help="MACD刚金叉, 站上MA20", use_container_width=True, key="macd_cross"):
            st.session_state.screener_template = "macd_cross"
        if st.button("底部放量反转", help="RSI超卖回升, 放量", use_container_width=True, key="bottom_rev"):
            st.session_state.screener_template = "bottom_rev"
        if st.button("RSI超卖反弹", help="RSI<30, 止跌企稳", use_container_width=True, key="rsi_over"):
            st.session_state.screener_template = "rsi_over"

with tab2:
    st.subheader("快速过滤")
    min_stars = st.slider("最低信号强度", 0, 5, 3, help="只显示 >= 该星级的股票")
    st.caption(f"将在扫描结果中自动过滤低于 {min_stars} 星的股票")
    if "screener_min_stars" not in st.session_state:
        st.session_state.screener_min_stars = 3
    st.session_state.screener_min_stars = min_stars

run_scan = st.session_state.screener_template is not None

st.divider()

template_labels = {
    "graham": "价值股信号扫描",
    "dividend": "稳健股信号扫描",
    "bluechip": "龙头股信号扫描",
    "macd_cross": "MACD金叉突破",
    "bottom_rev": "底部放量反转",
    "rsi_over": "RSI超卖反弹",
    "quick_scan": "快速扫描",
}

template_descriptions = {
    "graham": "基于技术信号强度筛选潜在价值股（未使用PE/PB/ROE财务数据）。",
    "dividend": "基于技术信号强度筛选走势稳健股（未使用股息率数据）。",
    "bluechip": "基于技术信号强度筛选强势龙头股（未使用市值数据）。",
    "macd_cross": "筛选MACD刚刚形成金叉、股价站上20日均线的股票。",
    "bottom_rev": "筛选RSI从超卖区回升、成交量放大的底部反转信号股。",
    "rsi_over": "筛选RSI低于30、出现止跌企稳迹象的超卖反弹机会股。",
    "quick_scan": "按风险偏好和最低星级快速扫描当前市场信号。",
}

# Cached stock pool loader
@st.cache_data(ttl=600)
def load_stock_pool(market: str, full: bool):
    if full:
        return get_full_stock_pool(market)
    df_pop = get_popular_stock_list(market)
    return list(zip(df_pop["代码"], df_pop["名称"])) if not df_pop.empty else []

if run_scan:
    tpl = st.session_state.screener_template
    st.subheader(f"📋 {template_labels.get(tpl, tpl)} · {market} · {scan_mode}")
    st.caption(template_descriptions.get(tpl, ""))

    if st.button("🔄 重新扫描", use_container_width=True):
        st.session_state.scan_version = st.session_state.get("scan_version", 0) + 1
        st.session_state.screener_template = tpl
        st.rerun()

    with st.spinner(f"正在加载{market}股票列表..."):
        stock_pool = load_stock_pool(market, scan_mode == "全市场")

    if not stock_pool:
        st.warning("无法加载股票列表，请稍后重试")
        st.stop()

    st.caption(f"扫描池: {len(stock_pool)} 只股票")

    min_stars = st.session_state.get("screener_min_stars", 3)

    @st.cache_data(ttl=300)
    def cached_scan_results(market: str, scan_mode_key: str, template_key: str, risk: str, threshold: int, _version: int):
        from core.persistent_cache import load_persistent, save_persistent

        cache_key = f"scan:{market}:{scan_mode_key}:{template_key}:{risk}:{threshold}"
        cached, expired = load_persistent(cache_key)
        if cached is not None and not expired:
            return cached

        pool = load_stock_pool(market, scan_mode_key == "全市场")
        max_show = 500 if scan_mode_key == "全市场" and market == "A股" else len(pool)
        scan_limit = min(len(pool), max_show)
        results = []
        for i in range(scan_limit):
            code, name = pool[i]
            try:
                kline = f_kline(code, count=120)
                if kline.empty:
                    continue
                stars = compute_signal_stars(kline, risk)
                if stars >= threshold:
                    results.append({"code": code, "name": name, "stars": stars})
            except Exception:
                pass
        results.sort(key=lambda x: x["stars"], reverse=True)
        save_persistent(cache_key, results, ttl=600)
        return results

    with st.spinner(f"正在扫描{market}（{len(stock_pool)}只），请稍候..."):
        results = cached_scan_results(market, scan_mode, tpl, risk_style, min_stars, st.session_state.get("scan_version", 0))

    render_freshness_badge("扫描结果", ttl_minutes=5)

    if results:
        results.sort(key=lambda x: x["stars"], reverse=True)
        shown = results[:20]
        suffix = "（全市场仅扫描前500只，未覆盖全部）" if scan_mode == "全市场" and market == "A股" and len(stock_pool) > 500 else ""
        st.success(f"找到 {len(results)} 只符合条件的{market}股票（显示前 {len(shown)} 只）{suffix}")
        for r in shown:
            c1, c2, c3 = st.columns([3, 2, 1])
            with c1:
                st.write(f"**{r['name']}** ({r['code']})")
            with c2:
                st.write("⭐" * r["stars"] + "☆" * (5 - r["stars"]))
            with c3:
                if st.button("查看", key=f"tpl_{tpl}_{r['code']}", use_container_width=True):
                    st.session_state.selected_stock = r["code"]
                    st.session_state.selected_market = market
                    st.session_state.screener_template = None
                    st.switch_page("pages/02_stock_detail.py")
    else:
        st.info("当前未找到符合条件的股票，请尝试其他模板或市场。")

    if st.button("✕ 清除筛选", use_container_width=True):
        st.session_state.screener_template = None
        st.rerun()

else:
    st.subheader(f"🔍 快速扫描（{market}信号扫描）")
    if st.button("开始扫描", type="primary", use_container_width=True):
        st.session_state.screener_template = "quick_scan"
        st.rerun()

render_mobile_nav()
render_mobile_nav_bar(current="screener")
