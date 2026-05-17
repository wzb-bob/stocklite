"""User onboarding wizard — shown to first-time users to guide through key features."""
import streamlit as st
from core.profile import is_onboarded


WIZARD_STEPS = [
    {
        "icon": "⛵",
        "title": "欢迎使用 StockLite 轻舟",
        "subtitle": "AI 驱动的智能股票分析平台",
        "body": """
StockLite 帮助你快速掌握市场动态，做出更明智的投资决策。

**核心能力：**
- 📊 实时行情监控（A股 / 港股 / 美股）
- 📈 技术指标分析（MACD / RSI / KDJ / 布林带）
- 🔍 多市场智能选股
- 📡 AI 财经新闻解读
- 💰 模拟交易记录

让我们花 1 分钟了解如何使用 ⬇️
""",
    },
    {
        "icon": "🔍",
        "title": "搜索与快速浏览",
        "subtitle": "在顶部搜索栏输入代码或名称",
        "body": """
**支持三种搜索方式：**
- 输入股票代码：`600519`（茅台）、`00700`（腾讯）、`AAPL`（苹果）
- 输入中文名称：茅台、比亚迪、宁德时代
- 点击下方快速芯片一键跳转

搜索后自动进入个股详情页，查看 K 线图、技术指标和交易建议。
""",
    },
    {
        "icon": "📊",
        "title": "实时市场指数",
        "subtitle": "搜索栏上方的 5 大指数实时监控",
        "body": """
首页顶部展示全球核心指数实时数据：

| 市场 | 指数 |
|------|------|
| A股 | 上证指数、深证成指 |
| 港股 | 恒生指数 |
| 美股 | 纳斯达克、标普500 |

数据每 60 秒自动刷新，颜色指示涨跌趋势。
""",
    },
    {
        "icon": "📈",
        "title": "个股详情页",
        "subtitle": "K线图 · 技术指标 · 交易决策",
        "body": """
个股详情页分为三个区域：

**左侧 — K线图**
- 蜡烛图 + 均线（MA5/MA20/MA60）
- 成交量柱状图
- MACD 指标图
- 支持日线/周线/月线切换

**右侧 — 信号面板**
- ⭐ 0-5 星综合信号评分
- RSI / MACD / KDJ / 布林带状态
- 买卖方向明确提示

**底部 — 交易决策**
- 模拟买入 / 卖出
- 一键跳转券商 App
""",
    },
    {
        "icon": "🔍",
        "title": "多市场选股器",
        "subtitle": "一键扫描优质标的",
        "body": """
选股器支持 **A股 / 港股 / 美股** 三个市场独立扫描。

**一键模板：**
- 低估值价值股
- 高股息分红股
- MACD 金叉突破
- 底部放量反转
- RSI 超卖反弹

选择市场 → 选择模板 → 自动扫描并排序展示结果。
""",
    },
    {
        "icon": "📡",
        "title": "AI 金融情报",
        "subtitle": "实时新闻 · AI 逐条分析",
        "body": """
金融情报页提供：

- 📰 **实时财经新闻**（同花顺源，自动过滤非财经内容）
- 🤖 **AI 逐条解读** — 利好/利空判断、影响板块、关联个股
- 📊 **市场情绪研判** — 综合新闻面多空统计
- 🔎 **筛选搜索** — 按方向、影响程度、关键词筛选

AI 分析基于中文财经 NLP 规则引擎，识别 15+ 行业板块和 30+ 情感模式。
""",
    },
    {
        "icon": "⚙️",
        "title": "个性化设置",
        "subtitle": "定制你的投资画像",
        "body": """
设置页可配置：

- **风险偏好**：稳健型 / 平衡型 / 激进型（影响信号评分规则）
- **关注市场**：A股 / 港股 / 美股 多选
- **投资金额**：影响交易建议数量
- **操作风格**：定投长持 / 波段操作 / 短线快进快出
- **常用券商**：支持一键跳转同花顺、东方财富等

设置随时可改，所有页面实时生效。
""",
    },
]


def show_onboarding():
    """Show the onboarding wizard if user hasn't completed it. Returns True while active."""
    if is_onboarded():
        return

    if "onboarding_step" not in st.session_state:
        st.session_state.onboarding_step = 0

    step = st.session_state.onboarding_step
    total = len(WIZARD_STEPS)

    # Progress
    progress_pct = step / max(total - 1, 1)
    st.markdown(
        f"<div style='height:3px;background:rgba(255,255,255,0.06);border-radius:2px;margin-bottom:16px;'>"
        f"<div style='width:{progress_pct*100}%;height:100%;background:linear-gradient(90deg,#26A69A,#42A5F5);border-radius:2px;transition:width 0.3s;'></div>"
        f"</div>",
        unsafe_allow_html=True,
    )

    s = WIZARD_STEPS[step]

    with st.container(border=True):
        c_icon, c_title = st.columns([0.5, 9.5])
        with c_icon:
            st.markdown(f"<span style='font-size:2.5rem;'>{s['icon']}</span>", unsafe_allow_html=True)
        with c_title:
            st.markdown(f"### {s['title']}")
            st.caption(s["subtitle"])

        st.markdown(s["body"])

        # Navigation
        nav1, nav2, nav3, nav4 = st.columns([1, 1, 1, 2])
        with nav1:
            if st.button("⬅ 上一步", disabled=step == 0, width="stretch", key="onb_prev"):
                st.session_state.onboarding_step = max(0, step - 1)
                st.rerun()
        with nav2:
            if step < total - 1:
                if st.button("下一步 ➡", width="stretch", key="onb_next", type="primary"):
                    st.session_state.onboarding_step = min(total - 1, step + 1)
                    st.rerun()
        with nav3:
            if step == total - 1:
                if st.button("✅ 开始使用", width="stretch", key="onb_done", type="primary"):
                    _complete_onboarding()
                    st.rerun()
        with nav4:
            if st.button("跳过引导", width="stretch", key="onb_skip"):
                _complete_onboarding()
                st.rerun()

        st.caption(f"步骤 {step + 1} / {total}")

    st.divider()


def _complete_onboarding():
    """Mark onboarding as complete."""
    from core.profile import save_profile
    save_profile()
    st.session_state.pop("onboarding_step", None)
