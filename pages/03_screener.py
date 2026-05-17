"""选股器 — 多市场信号扫描 · A股/港股/美股 · 精选+全市场"""
import streamlit as st
from core.profile import get_profile
from core.signals import compute_signal_stars
from data_sources.a_share import get_a_share_kline
from data_sources.hk_share import get_hk_kline
from data_sources.us_share import get_us_kline
from data_sources.stock_lists import get_popular_stock_list, get_full_stock_pool

st.set_page_config(page_title="StockLite · 选股", page_icon="🔍", layout="wide")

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
    st.subheader("自然语言筛选")
    nl = st.text_input("描述你想找的股票", placeholder="例：PE<15 ROE>15% 消费行业")
    if nl:
        st.info("V2 将接入AI解析自然语言，当前请使用一键模板。")

run_scan = st.session_state.screener_template is not None

st.divider()

template_labels = {
    "graham": "低估值价值股",
    "dividend": "高股息分红股",
    "bluechip": "蓝筹龙头股",
    "macd_cross": "MACD金叉突破",
    "bottom_rev": "底部放量反转",
    "rsi_over": "RSI超卖反弹",
}

template_descriptions = {
    "graham": "筛选低估值蓝筹。V1 使用技术信号强度近似筛选，V2 将接入真实财务数据。",
    "dividend": "筛选高股息分红股。V1 使用信号强度近似筛选，V2 将接入真实分红数据。",
    "bluechip": "筛选大市值行业龙头。V1 使用信号强度近似筛选。",
    "macd_cross": "筛选MACD刚刚形成金叉、股价站上20日均线的股票。",
    "bottom_rev": "筛选RSI从超卖区回升、成交量放大的底部反转信号股。",
    "rsi_over": "筛选RSI低于30、出现止跌企稳迹象的超卖反弹机会股。",
}

if run_scan:
    tpl = st.session_state.screener_template
    st.subheader(f"📋 {template_labels.get(tpl, tpl)} · {market} · {scan_mode}")
    st.caption(template_descriptions.get(tpl, ""))

    if st.button("🔄 重新扫描", use_container_width=True):
        st.session_state.screener_template = tpl
        st.rerun()

    with st.spinner(f"正在加载{market}股票列表..."):
        if scan_mode == "全市场":
            stock_pool = get_full_stock_pool(market)
        else:
            df_pop = get_popular_stock_list(market)
            stock_pool = list(zip(df_pop["代码"], df_pop["名称"])) if not df_pop.empty else []

    if not stock_pool:
        st.warning("无法加载股票列表，请稍后重试")
        st.stop()

    st.caption(f"扫描池: {len(stock_pool)} 只股票")

    with st.spinner(f"正在扫描{market}（{len(stock_pool)}只），请稍候..."):
        results = []
        progress = st.progress(0)
        total = len(stock_pool)
        max_show = 200 if scan_mode == "全市场" and market == "A股" else total
        # A-share full market is huge; only show progress for first max_show
        scan_limit = min(total, max_show)

        for i in range(scan_limit):
            code, name = stock_pool[i]
            try:
                kline = f_kline(code, count=120)
                if kline.empty:
                    progress.progress((i + 1) / scan_limit)
                    continue
                stars = compute_signal_stars(kline, risk_style)
                if stars >= 3:
                    results.append({
                        "code": code,
                        "name": name,
                        "stars": stars,
                    })
            except Exception:
                pass
            progress.progress(min((i + 1) / scan_limit, 1.0))
        progress.empty()

    if results:
        results.sort(key=lambda x: x["stars"], reverse=True)
        shown = results[:20]
        suffix = "（全市场仅扫描前200只，未覆盖全部）" if scan_mode == "全市场" and market == "A股" and total > 200 else ""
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
