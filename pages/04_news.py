"""StockLite 金融情报 — AI 新闻解读 · 实时影响分析"""
import streamlit as st
import traceback

from data_sources.news import (
    fetch_realtime_news, analyze_news_batch, generate_market_summary,
    get_stock_announcements,
)
from core.membership import is_pro
from core.auth import is_logged_in
from core.llm import is_ai_available, news_analysis as llm_news_analysis
from utils.ui_components import render_mobile_nav, render_mobile_nav_bar

st.set_page_config(page_title="StockLite · 金融情报", page_icon="📡", layout="wide")

if not is_logged_in():
    st.warning("请先登录")
    st.stop()

st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #0a0a0f 0%, #111119 50%, #0d0d14 100%); }
    #MainMenu { visibility: hidden; } footer { visibility: hidden; }
    header[data-testid="stHeader"] { background: transparent; }
</style>
""", unsafe_allow_html=True)

st.markdown("### 📡 金融情报")
st.caption("实时财经新闻 · AI 逐条分析 · 市场影响预测")

# --- Load data ---
@st.cache_data(ttl=120)
def load_news_data():
    articles = fetch_realtime_news(20)
    if not articles:
        return [], {}
    analyzed = analyze_news_batch(articles)
    summary = generate_market_summary(analyzed)
    return analyzed, summary

try:
    with st.spinner("正在获取实时新闻并进行 AI 分析..."):
        analyzed_news, summary = load_news_data()
except Exception as e:
    st.error(f"数据加载失败: {e}")
    st.stop()

if not analyzed_news:
    st.warning("无法获取实时新闻数据，请检查网络连接后刷新页面")
    st.stop()

# --- Market Sentiment Overview ---
try:
    bullish = summary.get('bullish_count', 0)
    bearish = summary.get('bearish_count', 0)
    neutral_c = summary.get('neutral_count', 0)
    high_impact = summary.get('high_impact', 0)
    total_news = summary.get('total_news', 0)
    bias = summary.get('bias', '震荡')

    if bias == "偏多":
        bias_icon, bias_color = "🔴", "#EF5350"
    elif bias == "偏空":
        bias_icon, bias_color = "🟢", "#26A69A"
    else:
        bias_icon, bias_color = "🟠", "#FFA726"

    st.markdown(f"<h1 style='text-align:center;color:{bias_color};font-size:2.5rem;margin:0;'>{bias_icon} {bias}</h1>", unsafe_allow_html=True)
    st.markdown(f"<p style='text-align:center;color:#aaa;margin-bottom:20px;'>{summary.get('bias_desc', '')}</p>", unsafe_allow_html=True)

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("📈 利好", bullish)
    m2.metric("📉 利空", bearish)
    m3.metric("➖ 中性", neutral_c)
    m4.metric("⚠️ 高影响", high_impact)
    m5.metric("📰 总条数", total_news)
except Exception as e:
    st.error(f"市场概览渲染失败: {e}")

st.divider()

# --- Filters ---
st.caption("筛  选")
cf1, cf2, cf3, cf4 = st.columns(4)
with cf1:
    direction_filter = st.selectbox("方向", ["全部", "利好", "利空", "中性"], key="dir", label_visibility="collapsed")
with cf2:
    impact_filter = st.selectbox("影响程度", ["全部", "高", "中", "低"], key="impact", label_visibility="collapsed")
with cf3:
    sort_by = st.selectbox("排序", ["时间最新", "影响最大", "信心最高"], key="sort", label_visibility="collapsed")
with cf4:
    search_kw = st.text_input("搜索", placeholder="搜索标题/板块/个股...", key="search", label_visibility="collapsed")

# Apply filters
filtered = []
for item in analyzed_news:
    try:
        a = item["analysis"]
        if direction_filter != "全部":
            if direction_filter == "利好" and a["sentiment"]["direction"] != "bullish":
                continue
            if direction_filter == "利空" and a["sentiment"]["direction"] != "bearish":
                continue
            if direction_filter == "中性" and a["sentiment"]["direction"] != "neutral":
                continue
        if impact_filter != "全部" and a["impact"]["label"] != impact_filter:
            continue
        if search_kw.strip():
            kw = search_kw.strip().lower()
            text = f"{item['article']['title']} {item['article']['content']} {' '.join(s[0] for s in a['sectors'])} {' '.join(a['related_codes'])}"
            if kw not in text.lower():
                continue
        filtered.append(item)
    except Exception:
        continue

if sort_by == "影响最大":
    filtered.sort(key=lambda x: x["analysis"]["impact"].get("score", 0), reverse=True)
elif sort_by == "信心最高":
    filtered.sort(key=lambda x: x["analysis"]["confidence"], reverse=True)

# --- News Cards ---
st.caption(f"新闻列表（{len(filtered)}/{len(analyzed_news)}）")

if not filtered:
    st.info("没有匹配的新闻")
else:
    for item in filtered:
        try:
            art = item["article"]
            a = item["analysis"]
            s = a["sentiment"]
            imp = a["impact"]

            dir_color = {"bullish": "#EF5350", "bearish": "#26A69A", "neutral": "#FFA726"}
            dir_bg = {"bullish": "rgba(239,83,80,0.12)", "bearish": "rgba(38,166,154,0.12)", "neutral": "rgba(255,167,38,0.1)"}
            imp_color = {"high": "#EF5350", "medium": "#FFA726", "low": "#888"}

            with st.container(border=True):
                tc1, tc2 = st.columns([8, 2])
                with tc1:
                    st.markdown(f"**{art.get('title', '')}**")
                    st.caption(f"{art.get('source', '同花顺')} · {art.get('time', '')}")
                with tc2:
                    d = s.get('direction', 'neutral')
                    st.markdown(
                        f"<span style='background:{dir_bg.get(d, dir_bg['neutral'])};color:{dir_color.get(d, dir_color['neutral'])};"
                        f"padding:2px 12px;border-radius:8px;font-size:0.8rem;font-weight:600;'>{s.get('label', '')}</span>"
                        f"&nbsp;<span style='color:{imp_color.get(imp.get('level', 'low'), '#888')};font-size:0.8rem;font-weight:600;'>{imp.get('label', '')}影响</span>",
                        unsafe_allow_html=True,
                    )

                content = art.get('content', '')
                if content and isinstance(content, str):
                    st.caption(content[:200] + ("..." if len(content) > 200 else ""))

                with st.expander("🤖 AI 分析", expanded=False):
                    if is_pro():
                        st.markdown(f"**{a.get('summary', '')}**")
                        st.caption(imp.get('description', ''))

                        sectors = a.get("sectors", [])
                        if sectors:
                            sec_cols = st.columns(len(sectors[:5]))
                            for i, sec_tuple in enumerate(sectors[:5]):
                                if isinstance(sec_tuple, (list, tuple)) and len(sec_tuple) == 2:
                                    sec_name, sec_conf = sec_tuple
                                else:
                                    continue
                                with sec_cols[i]:
                                    st.markdown(
                                        f"<small style='color:#999;background:rgba(255,255,255,0.04);padding:2px 8px;border-radius:6px;'>{sec_name} {sec_conf:.0%}</small>",
                                        unsafe_allow_html=True,
                                    )

                        linked = art.get("linked_stocks", [])
                        codes = a.get("related_codes", [])
                        if linked:
                            st.caption("关联股票: " + " · ".join(f"{ls['name']}({ls['code']})" for ls in linked[:5]))
                        elif codes:
                            st.caption("提取代码: " + " · ".join(codes[:5]))

                        key_signals = a.get("key_signals", [])
                        if key_signals:
                            st.caption("关键信号: " + " · ".join(key_signals[:5]))

                        # Claude deep-dive button
                        if is_ai_available():
                            if st.button("🤖 Claude 深度解读", key=f"claude_deep_{art.get('title','')[:20]}"):
                                with st.spinner("Claude 正在分析..."):
                                    news_text = f"{art.get('title','')} {art.get('content','')}"
                                    claude_insight = llm_news_analysis(news_text, a)
                                    if claude_insight:
                                        st.session_state[f"claude_news_{art.get('title','')[:20]}"] = claude_insight
                                    else:
                                        st.warning("Claude API 暂时不可用")
                            cached_insight = st.session_state.get(f"claude_news_{art.get('title','')[:20]}", "")
                            if cached_insight:
                                st.markdown(
                                    f"<div style='background:rgba(38,166,154,0.06);border-left:3px solid #26A69A;"
                                    f"padding:10px 14px;border-radius:0 8px 8px 0;margin:8px 0;font-size:0.85rem;'>"
                                    f"<span style='color:#26A69A;font-weight:600;'>Claude 解读</span><br>"
                                    f"{cached_insight}</div>",
                                    unsafe_allow_html=True,
                                )

                        bar_color_hex = dir_color.get(s.get('direction', 'neutral'), "#FFA726")
                        conf_pct = a.get('confidence', 0.5)
                        st.caption(f"AI 信心: {conf_pct:.0%}")
                        st.markdown(
                            f"<div style='height:6px;border-radius:3px;background:rgba(255,255,255,0.06);'>"
                            f"<div style='width:{conf_pct*100}%;height:100%;border-radius:3px;background:{bar_color_hex};'></div>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )
                    else:
                        st.info("🔒 AI深度分析为**专业版功能**。升级后解锁每条新闻的AI解读、板块影响、关联股票分析。")
                        if st.button("🚀 升级查看AI分析", type="primary", key=f"upgrade_news_{art.get('title', '')[:15]}"):
                            st.switch_page("pages/08_upgrade.py")
        except Exception as e:
            st.error(f"渲染新闻卡片失败: {e}")

# --- Announcements Section ---
st.divider()

try:
    st.subheader("📋 个股公告查询")
    ac = st.text_input("输入股票代码查看公告", placeholder="例如：600519", key="ann_search", label_visibility="collapsed")
    if ac and ac.strip():
        try:
            anns = get_stock_announcements(ac.strip(), count=10)
            if anns:
                for a_item in anns:
                    with st.container(border=True):
                        st.markdown(f"**{a_item.get('title', '')}**")
                        st.caption(f"{a_item.get('date', '')} · {a_item.get('type', '公告')}")
            else:
                st.caption("未找到近期公告或数据源不可用")
        except Exception as e:
            st.error(f"公告查询失败: {e}")
except Exception as e:
    st.error(f"公告模块渲染失败: {e}")

st.divider()
st.caption("StockLite 金融情报 · NLP 情感分析引擎 · 仅供参考 · 不构成投资建议")

render_mobile_nav()
render_mobile_nav_bar(current="news")
