"""User onboarding — risk profile setup + feature tour wizard."""
import streamlit as st
from core.profile import is_onboarded, get_profile, save_profile


# ============================================================
# Phase 1: Risk Profile Setup (mandatory for first-time users)
# ============================================================

RISK_STYLES = {
    "conservative": {
        "icon": "🛡️", "label": "稳健型",
        "desc": "只推大盘股/蓝筹，止损线 3%，规避 ST、高波动",
        "stop_loss": 0.03, "signal_sensitivity": "low",
    },
    "balanced": {
        "icon": "⚖️", "label": "平衡型",
        "desc": "大盘 + 中盘，止损 5%，允许适度追趋势",
        "stop_loss": 0.05, "signal_sensitivity": "medium",
    },
    "aggressive": {
        "icon": "🔥", "label": "激进型",
        "desc": "放开中小盘，追涨信号敏感，止损 8%，允许参与题材股",
        "stop_loss": 0.08, "signal_sensitivity": "high",
    },
}

EXPERIENCE_LEVELS = {
    "beginner": {"label": "刚入门", "desc": "接触股市不到 1 年，还在学习基础"},
    "intermediate": {"label": "有经验", "desc": "1-3 年经验，熟悉基本指标和分析方法"},
    "advanced": {"label": "老手", "desc": "3 年以上，有自己的交易体系"},
}

TRADE_STYLES = {
    "long_term": {"label": "定投长持", "desc": "看准基本面，长期持有，不在意短期波动"},
    "swing": {"label": "波段操作", "desc": "几周到几个月一个周期，抓趋势波段"},
    "short_term": {"label": "短线快进快出", "desc": "几天甚至日内，追求快速获利"},
}

TIME_BUDGETS = {
    "low": {"label": "<30 分钟/天", "desc": "早晚看一眼，不盯盘"},
    "medium": {"label": "1-2 小时/天", "desc": "盘中偶尔看，晚上复盘"},
    "high": {"label": "全天盯盘", "desc": "盘中实时跟踪，高频操作"},
}


def show_profile_setup():
    """Show the risk profile setup wizard. Called before feature tour."""
    if is_onboarded():
        return True  # already done

    if "profile_setup_step" not in st.session_state:
        st.session_state.profile_setup_step = 0

    step = st.session_state.profile_setup_step

    st.markdown("""
    <div style="text-align:center;margin:16px 0 24px;">
        <span style="font-size:2rem;">⛵</span>
        <h2 style="margin:0;color:#fff;">欢迎使用 StockLite 轻舟</h2>
        <p style="color:#888;font-size:0.9rem;">先了解你的投资习惯，再为你定制方案</p>
    </div>
    """, unsafe_allow_html=True)

    # ---- Step 0: Risk Style ----
    if step == 0:
        st.markdown("### 🎯 你更倾向于哪种持股方式？")
        st.caption("后续所有信号、选股、止损建议都会据此自动调整")

        cols = st.columns(3)
        for i, (key, info) in enumerate(RISK_STYLES.items()):
            with cols[i]:
                with st.container(border=True):
                    st.markdown(f"<div style='text-align:center;font-size:2.5rem;'>{info['icon']}</div>", unsafe_allow_html=True)
                    st.markdown(f"**{info['label']}**")
                    st.caption(info["desc"])
                    if st.button("选这个", key=f"risk_{key}", use_container_width=True, type="primary"):
                        save_profile(risk_style=key)
                        st.session_state.profile_setup_step = 1
                        st.rerun()

    # ---- Step 1: Experience ----
    elif step == 1:
        st.markdown("### 📈 你的投资经验？")
        st.caption("经验会影响推荐信号的复杂度和解释深度")

        cols = st.columns(3)
        for i, (key, info) in enumerate(EXPERIENCE_LEVELS.items()):
            with cols[i]:
                with st.container(border=True):
                    st.markdown(f"**{info['label']}**")
                    st.caption(info["desc"])
                    if st.button("选这个", key=f"exp_{key}", use_container_width=True, type="primary"):
                        save_profile(experience=info["label"])
                        st.session_state.profile_setup_step = 2
                        st.rerun()

    # ---- Step 2: Capital ----
    elif step == 2:
        st.markdown("### 💰 你准备投入多少资金？")
        st.caption("用于风险敞口计算和仓位建议")

        capital = st.number_input(
            "初始资金（元）", min_value=0, value=200, step=1000,
            help="包括已持仓和准备入场的资金总额"
        )
        if st.button("确认并继续 ➡", type="primary", use_container_width=True):
            save_profile(capital=float(capital))
            st.session_state.profile_setup_step = 3
            st.rerun()

    # ---- Step 3: Markets ----
    elif step == 3:
        st.markdown("### 🌍 你想关注哪些市场？")
        st.caption("选中的市场会优先展示在首页和选股器中")

        markets = st.multiselect(
            "选择市场", ["A股", "港股", "美股"],
            default=["A股"],
            help="可多选，前后台都会按你选的市场过滤"
        )
        with st.container():
            lcol, rcol = st.columns(2)
            with rcol:
                if st.button("确认并继续 ➡", type="primary", use_container_width=True):
                    save_profile(markets=",".join(markets) if markets else "A股")
                    st.session_state.profile_setup_step = 4
                    st.rerun()
            with lcol:
                if st.button("⬅ 上一步", use_container_width=True):
                    st.session_state.profile_setup_step = 2
                    st.rerun()

    # ---- Step 4: Trade Style + Time ----
    elif step == 4:
        st.markdown("### ⏱ 你的操作习惯？")

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**交易风格**")
            trade_style = st.radio(
                "交易风格", list(TRADE_STYLES.keys()),
                format_func=lambda k: f"{TRADE_STYLES[k]['label']} — {TRADE_STYLES[k]['desc']}",
                index=1, label_visibility="collapsed"
            )
        with c2:
            st.markdown("**每日投入时间**")
            time_budget = st.radio(
                "每日时间", list(TIME_BUDGETS.keys()),
                format_func=lambda k: f"{TIME_BUDGETS[k]['label']} — {TIME_BUDGETS[k]['desc']}",
                index=0, label_visibility="collapsed"
            )

        lcol, rcol = st.columns(2)
        with rcol:
            if st.button("✅ 完成设置", type="primary", use_container_width=True):
                save_profile(
                    trade_style=TRADE_STYLES[trade_style]["label"],
                    time_budget=TIME_BUDGETS[time_budget]["label"],
                )
                _complete_profile_setup()
                st.rerun()
        with lcol:
            if st.button("⬅ 上一步", use_container_width=True):
                st.session_state.profile_setup_step = 3
                st.rerun()

    st.divider()
    return False  # profile setup not yet complete


def _complete_profile_setup():
    """Mark profile setup as complete and clean up state."""
    save_profile(onboarded=1)
    st.session_state.pop("profile_setup_step", None)


# ============================================================
# Phase 2: Feature Tour (skippable, shown after profile setup)
# ============================================================

WIZARD_STEPS = [
    {
        "icon": "⛵",
        "title": "你的 StockLite 已就绪",
        "subtitle": "AI 驱动的智能股票分析平台",
        "body": """
所有页面和信号已经按你的投资画像自动适配：

- **风险偏好**：影响信号灵敏度和止损线
- **关注市场**：首页和选股器只展示你关心的市场
- **资金规模**：仓位建议和交易数量据此调整
- **操作风格**：短线强信号优先 vs 长线趋势为主

下面快速过一下核心功能 ⬇️
""",
    },
    {
        "icon": "📊",
        "title": "实时市场指数",
        "subtitle": "5 大指数实时监控",
        "body": """
首页顶部展示全球核心指数：

| 市场 | 指数 |
|------|------|
| A股 | 上证指数、深证成指 |
| 港股 | 恒生指数 |
| 美股 | 纳斯达克、标普500 |

数据每 60 秒自动刷新，涨跌颜色一目了然。
""",
    },
    {
        "icon": "📈",
        "title": "个股详情页",
        "subtitle": "K线图 · 技术指标 · 一键交易",
        "body": """
**左侧 — K线图**
- 蜡烛图 + 均线（MA5/MA20/MA60）+ 成交量
- MACD 指标图，支持日/周/月线切换

**右侧 — 信号面板**
- ⭐ 0-5 星综合评分（综合 MACD/RSI/KDJ/布林带）
- 买卖方向明确提示

**底部 — 直达交易**
- 一键复制券商 URL Scheme 跳转下单
- 跳转失败自动降级剪贴板
""",
    },
    {
        "icon": "🔍",
        "title": "多市场选股器",
        "subtitle": "一键扫描优质标的",
        "body": """
支持 **A股 / 港股 / 美股** 独立扫描，一键模板：

- 低估值价值股 · 高股息分红股
- MACD 金叉突破 · 底部放量反转 · RSI 超卖反弹

选市场 → 选模板 → 自动排序出结果。
""",
    },
    {
        "icon": "📡",
        "title": "AI 金融情报",
        "subtitle": "实时新闻 · AI 逐条分析",
        "body": """
- 📰 实时财经新闻（自动过滤非财经内容）
- 🤖 AI 逐条解读：利好/利空、影响板块、关联个股
- 📊 市场情绪研判
- 🔎 按方向、影响程度、关键词筛选
""",
    },
]


def show_feature_tour():
    """Show the feature tour wizard. Returns False while active, True when done."""
    if "tour_step" not in st.session_state:
        st.session_state.tour_step = 0

    step = st.session_state.tour_step
    total = len(WIZARD_STEPS)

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

        nav1, nav2, nav3, nav4 = st.columns([1, 1, 1, 2])
        with nav1:
            if st.button("⬅ 上一步", disabled=step == 0, use_container_width=True, key="tour_prev"):
                st.session_state.tour_step = max(0, step - 1)
                st.rerun()
        with nav2:
            if step < total - 1:
                if st.button("下一步 ➡", use_container_width=True, key="tour_next", type="primary"):
                    st.session_state.tour_step = min(total - 1, step + 1)
                    st.rerun()
        with nav3:
            if step == total - 1:
                if st.button("🚀 开始使用", use_container_width=True, key="tour_done", type="primary"):
                    _complete_tour()
                    st.rerun()
        with nav4:
            if st.button("跳过引导", use_container_width=True, key="tour_skip"):
                _complete_tour()
                st.rerun()

        st.caption(f"步骤 {step + 1} / {total}")

    st.divider()
    return True  # tour is still showing


def _complete_tour():
    st.session_state.pop("tour_step", None)
    st.session_state.tour_done = True


def show_onboarding():
    """Main onboarding flow: profile setup → feature tour. Returns while active."""
    # Phase 1: Profile setup (mandatory, blocks until done)
    if not is_onboarded():
        show_profile_setup()
        return  # don't show tour until profile is done

    # Phase 2: Feature tour (skippable, shown once after profile setup)
    if st.session_state.get("tour_done"):
        return

    show_feature_tour()
