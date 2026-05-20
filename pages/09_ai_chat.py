"""AI 智能投顾 — 股票分析问答 · 实时数据驱动 · 前沿交互"""
import streamlit as st
import random
from data_sources.a_share import get_a_share_realtime, get_a_share_kline
from data_sources.hk_share import get_hk_realtime, get_hk_kline
from data_sources.us_share import get_us_realtime, get_us_kline
from data_sources.stock_lists import get_all_popular_stocks
from utils.indicators import compute_all_indicators
from utils.validators import detect_market, is_valid_stock_code, normalize_code
from utils.formatters import fmt_price, get_currency_symbol
from core.signals import compute_signal_stars
from core.profile import get_profile
from utils.ui_components import render_mobile_nav, render_mobile_nav_bar
from core.membership import is_pro, can_use_ai_chat, track_ai_chat, get_ai_chat_remaining
from core.llm import is_ai_available, stock_analysis as llm_stock_analysis
from core.llm import general_chat as llm_general_chat
from core.llm import market_scan_analysis as llm_market_scan
from core.auth import is_logged_in

st.set_page_config(page_title="StockLite · AI投顾", page_icon="🤖", layout="wide")

if not is_logged_in():
    st.warning("请先登录")
    st.stop()

profile = get_profile()
risk_style = profile["risk_style"]

st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #0a0a0f 0%, #111119 50%, #0d0d14 100%); }
    #MainMenu { visibility: hidden; } footer { visibility: hidden; }
    header[data-testid="stHeader"] { background: transparent; }

    .chat-bubble-user {
        background: rgba(38,166,154,0.12);
        border: 1px solid rgba(38,166,154,0.2);
        border-radius: 16px 16px 4px 16px;
        padding: 14px 18px;
        margin: 8px 0;
        color: #ddd;
        font-size: 0.92rem;
        max-width: 85%;
        margin-left: auto;
    }
    .chat-bubble-ai {
        background: rgba(255,255,255,0.04);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 16px 16px 16px 4px;
        padding: 16px 18px;
        margin: 8px 0;
        color: #ddd;
        font-size: 0.92rem;
        max-width: 92%;
    }
    .stock-card {
        background: rgba(255,255,255,0.03);
        border: 1px solid rgba(255,255,255,0.06);
        border-radius: 12px;
        padding: 16px;
        margin: 8px 0;
    }
    .signal-badge {
        display: inline-block;
        padding: 3px 12px;
        border-radius: 12px;
        font-size: 0.78rem;
        font-weight: 600;
    }
    .quick-chip {
        display: inline-block;
        padding: 6px 14px;
        border-radius: 16px;
        font-size: 0.8rem;
        background: rgba(255,255,255,0.04);
        border: 1px solid rgba(255,255,255,0.08);
        color: #aaa;
        cursor: pointer;
        margin: 3px;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div style="display:flex;align-items:center;gap:10px;margin-bottom:8px;">
    <span style="font-size:1.6rem;">🤖</span>
    <span style="font-size:1.3rem;font-weight:700;color:#fff;">AI 智能投顾</span>
    <span style="font-size:0.72rem;color:{"#26A69A" if is_ai_available() else "#888"};background:rgba(255,255,255,0.04);padding:2px 8px;border-radius:8px;">{"Claude AI" if is_ai_available() else "规则引擎"}</span>
</div>
""", unsafe_allow_html=True)
st.caption("基于实时数据的智能股票分析 · 技术解读 · 投资参考")

# ============================================================
# Knowledge Engine
# ============================================================

TECH_KNOWLEDGE = {
    "macd": "**MACD（指数平滑异同移动平均线）** 由 DIF、DEA、柱状图三部分组成。\n\n"
            "- **金叉**（DIF上穿DEA）：买入信号，短期看涨\n"
            "- **死叉**（DIF下穿DEA）：卖出信号，短期看跌\n"
            "- **顶背离**：股价新高但MACD未新高 → 见顶信号\n"
            "- **底背离**：股价新低但MACD未新低 → 见底信号\n"
            "- MACD在零轴上方为多头市场，下方为空头市场",

    "rsi": "**RSI（相对强弱指数）** 衡量价格变动的速度和幅度，范围0-100。\n\n"
           "- **RSI > 70**：超买区，短期回调风险大\n"
           "- **RSI < 30**：超卖区，短期反弹概率高\n"
           "- **RSI 50**：多空平衡线，上为强势下为弱势\n"
           "- RSI背离比绝对数值更有参考价值",

    "kdj": "**KDJ（随机指标）** 由K线、D线、J线组成，用于判断超买超卖和转折点。\n\n"
           "- **K值 > 80**：超买区，注意回调\n"
           "- **K值 < 20**：超卖区，注意反弹\n"
           "- **K线上穿D线**：金叉买入信号\n"
           "- **J线 > 100**：极度超买，J线 < 0：极度超卖",

    "ma": "**移动平均线（MA）** 是一定周期内收盘价的平均值连线。\n\n"
           "- **MA5/MA10**：短期趋势，适合短线交易\n"
           "- **MA20/MA30**：中期趋势，波段操作参考\n"
           "- **MA60/MA120**：长期趋势，判断牛熊分界\n"
           "- **金叉**（短线上穿长线）：看涨，**死叉**（短线下穿长线）：看跌\n"
           "- **多头排列**（短期在长期上方）：上升趋势确立",

    "boll": "**布林带（BOLL）** 由中轨（MA20）、上轨、下轨组成。\n\n"
            "- 股价触及**上轨**：短期超买，可能回调\n"
            "- 股价触及**下轨**：短期超卖，可能反弹\n"
            "- **带宽收窄**：变盘前兆，波动即将加大\n"
            "- **带宽扩张**：趋势确立，顺势操作\n"
            "- 中轨方向决定趋势方向",

    "volume": "**成交量** 是市场参与度的直接体现。\n\n"
              "- **放量上涨**：资金进场，上涨有支撑\n"
              "- **放量下跌**：恐慌出逃，下跌趋势强\n"
              "- **缩量上涨**：跟风不足，注意回落\n"
              "- **缩量下跌**：抛压减轻，可能止跌\n"
              "- **天量天价**：成交量极端放大往往是见顶信号",

    "risk": "**风险管理原则：**\n\n"
            "- 单只股票仓位不超过总资金的20-30%\n"
            "- 止损线建议设在买入价的5-8%以下\n"
            "- 不要追涨杀跌，等待回调入场\n"
            "- 分散投资，不要把所有资金集中在同一行业\n"
            "- 保留至少20%现金应对突发机会",

    "strategy": "**常见投资策略：**\n\n"
               "- **价值投资**：买低估好公司，长期持有（巴菲特风格）\n"
               "- **趋势跟踪**：跟随均线方向，顺势而为\n"
               "- **波段操作**：在支撑位买入，阻力位卖出\n"
               "- **定投策略**：定期定额买入，平摊成本\n"
               "- **网格交易**：在价格区间分批买卖赚取差价",
}

MARKET_TIPS = [
    "💡 投资前先问自己：这只股票的生意你理解吗？",
    "💡 不要试图抄底——等待趋势确认后再入场更安全",
    "💡 止损不是失败，是风险控制的纪律",
    "💡 牛市赚钱靠持有，熊市保本靠空仓",
    "💡 技术指标是辅助工具，不是预测水晶球",
    "💡 关注行业趋势比关注每日涨跌更重要",
    "💡 好公司不等于好股票——买入价格决定回报率",
    "💡 市场短期是投票机，长期是称重机",
    "💡 独立思考，不盲从市场情绪",
    "💡 记录每一笔交易的原因，定期复盘",
]


def analyze_stock(code: str, market: str) -> dict:
    """Fetch and analyze a single stock comprehensively."""
    try:
        if market == "A股":
            rt = get_a_share_realtime(code)
            kline = get_a_share_kline(code, count=120)
        elif market == "港股":
            rt = get_hk_realtime(code)
            kline = get_hk_kline(code, count=120)
        else:
            rt = get_us_realtime(code)
            kline = get_us_kline(code, count=120)

        if kline.empty:
            return {"error": f"无法获取 {code} 的K线数据"}

        name = rt.iloc[0].get("名称", code) if not rt.empty else code

        price = None
        pct_chg = None
        if not rt.empty:
            for col in ["最新价", "price", "close"]:
                v = rt.iloc[0].get(col)
                if v is not None and not (isinstance(v, float) and __import__('pandas').isna(v)):
                    price = float(v)
                    break
            chg = rt.iloc[0].get("涨跌幅")
            if chg is not None:
                pct_chg = float(chg)

        if price is None:
            price = float(kline.iloc[-1].get("收盘", kline.iloc[-1].get("close", 0)))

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
        stars = compute_signal_stars(kline, risk_style)

        # RSI analysis
        rsi_series = ind.get("rsi", __import__('pandas').Series())
        rsi_val = float(rsi_series.iloc[-1]) if len(rsi_series) > 0 and not __import__('pandas').isna(rsi_series.iloc[-1]) else None

        # MACD analysis
        macd_series = ind.get("macd", __import__('pandas').Series())
        sig_series = ind.get("macd_signal", __import__('pandas').Series())
        macd_val = float(macd_series.iloc[-1]) if len(macd_series) > 0 else None
        macd_sig = float(sig_series.iloc[-1]) if len(sig_series) > 0 else None
        macd_prev = float(macd_series.iloc[-2]) if len(macd_series) > 1 else None
        macd_sig_prev = float(sig_series.iloc[-2]) if len(sig_series) > 1 else None

        # MA analysis
        ma5_s = ind.get("ma5", __import__('pandas').Series())
        ma20_s = ind.get("ma20", __import__('pandas').Series())
        ma5 = float(ma5_s.iloc[-1]) if len(ma5_s) > 0 else None
        ma20 = float(ma20_s.iloc[-1]) if len(ma20_s) > 0 else None

        # Recent price action
        closes = df["close"].values[-5:] if "close" in df.columns else []
        trend_5d = "上涨" if len(closes) >= 2 and closes[-1] > closes[0] else ("下跌" if len(closes) >= 2 and closes[-1] < closes[0] else "横盘")

        return {
            "code": code, "name": name, "market": market,
            "price": price, "pct_chg": pct_chg,
            "stars": stars, "rsi": rsi_val, "macd": macd_val,
            "macd_signal": macd_sig, "macd_prev": macd_prev,
            "macd_sig_prev": macd_sig_prev,
            "ma5": ma5, "ma20": ma20, "trend_5d": trend_5d,
        }
    except Exception as e:
        return {"error": f"分析失败: {e}"}


def scan_opportunities(limit: int = 3) -> list:
    """Quick scan for best opportunities across markets."""
    all_stocks = get_all_popular_stocks()
    candidates = []
    klines = {"A股": get_a_share_kline, "港股": get_hk_kline, "美股": get_us_kline}

    for mkt in ["A股", "港股", "美股"]:
        for code, name in all_stocks.get(mkt, [])[:20]:
            try:
                kline = klines[mkt](code, count=120)
                if kline.empty:
                    continue
                stars = compute_signal_stars(kline, risk_style)
                if stars >= 4:
                    candidates.append({"code": code, "name": name, "market": mkt, "stars": stars})
            except Exception:
                continue

    candidates.sort(key=lambda x: x["stars"], reverse=True)
    return candidates[:limit]


def _rule_engine_response(query: str) -> str:
    """Fallback: rule-engine response when Claude API is unavailable."""
    q = query.strip().lower()

    # Check for stock code or name patterns
    import re
    code_match = re.search(r'\b(\d{5,6}|[A-Za-z]{1,5})\b', query.strip())

    # Knowledge queries
    for keyword, response in TECH_KNOWLEDGE.items():
        if keyword in q:
            return response

    # Market overview
    if any(w in q for w in ["市场", "大盘", "行情", "走势", "今天"]):
        try:
            from data_sources.sina_finance import get_sina_realtime_indices
            idx = get_sina_realtime_indices()
            lines = ["**今日市场概览：**\n"]
            idx_names = {"sh000001": "上证指数", "sz399001": "深证成指", "hsi": "恒生指数", "ndx": "纳斯达克", "spx": "标普500"}
            for key, label in idx_names.items():
                d = idx.get(key, {})
                if d.get("最新价"):
                    chg = d.get("涨跌幅", 0)
                    emoji = "🔴" if chg > 0 else ("🟢" if chg < 0 else "⚪")
                    lines.append(f"{emoji} **{label}**: {d['最新价']:,.2f}  {chg:+.2f}%")
            return "\n".join(lines) + "\n\n" + random.choice(MARKET_TIPS)
        except Exception:
            return "⚠️ 暂时无法获取市场数据，请稍后重试。"

    # Risk/strategy queries
    if any(w in q for w in ["风险", "止损", "风控", "仓位"]):
        return TECH_KNOWLEDGE["risk"]
    if any(w in q for w in ["策略", "方法", "怎么买", "怎么卖", "如何投资"]):
        return TECH_KNOWLEDGE["strategy"]

    # Stock recommendation request
    if any(w in q for w in ["推荐", "机会", "牛股", "买什么", "有什么"]):
        opps = scan_opportunities(3)
        if not opps:
            return "🔍 当前未扫描到高信号机会。建议稍后再来，或使用选股器进行更全面的筛选。\n\n" + random.choice(MARKET_TIPS)

        lines = ["**🔍 当前高信号机会（" + ("⭐" * 5) + "）：**\n"]
        for i, o in enumerate(opps, 1):
            signal_name = {5: "强烈推荐", 4: "建议关注"}.get(o["stars"], "关注")
            lines.append(f"{i}. **{o['name']}** ({o['code']}) · {o['market']} · {'⭐' * o['stars']} {signal_name}")
        lines.append("\n⚠️ 以上仅基于技术信号筛选，投资需自行判断。")
        return "\n".join(lines)

    # Stock code/name specific analysis
    if code_match:
        raw_code = code_match.group(1)
        if is_valid_stock_code(raw_code):
            code = normalize_code(raw_code)
            market = detect_market(code)
        else:
            name_map = {"茅台": "600519", "腾讯": "00700", "苹果": "AAPL", "比亚迪": "002594",
                       "宁德时代": "300750", "特斯拉": "TSLA", "五粮液": "000858", "平安": "601318",
                       "阿里巴巴": "BABA", "美团": "03690", "英伟达": "NVDA", "微软": "MSFT",
                       "谷歌": "GOOGL", "亚马逊": "AMZN", "中芯国际": "688981", "阿里巴巴": "BABA"}
            for name_key, name_code in name_map.items():
                if name_key in query:
                    code = name_code
                    market = detect_market(code)
                    break
            else:
                return "👋 请在查询中包含具体的股票代码或名称（如：600519、茅台、腾讯、AAPL），我来帮你做深度分析！"

        result = analyze_stock(code, market)
        if "error" in result:
            return f"⚠️ {result['error']}"

        sym = get_currency_symbol(market)
        r = result

        lines = [
            f"## 📊 {r['name']} ({r['code']}) · {r['market']}",
            f"",
            f"**当前价格：{sym}{fmt_price(r['price'])}**  "
            f"{'🔴' if (r.get('pct_chg') or 0) > 0 else ('🟢' if (r.get('pct_chg') or 0) < 0 else '⚪')}"
            f"  {r['pct_chg']:+.2f}%" if r.get('pct_chg') is not None else "",
            f"",
            f"### 综合信号：{'⭐' * r['stars']}{'☆' * (5 - r['stars'])}",
        ]

        signal_desc = {
            5: "**强烈推荐** — 多个技术指标共振，信号强烈",
            4: "**建议关注** — 技术面偏多，适合建仓或加仓",
            3: "**观望偏多** — 有一定机会但信号不够强，可轻仓试探",
            2: "**观望偏空** — 风险大于机会，建议等待",
            1: "**建议回避** — 技术面偏弱，不建议介入",
            0: "**强烈回避** — 多个看空信号共振，远离",
        }
        lines.append(signal_desc.get(r['stars'], "信号中性"))
        lines.append("")

        # RSI
        if r.get("rsi") is not None:
            rsi = r["rsi"]
            rsi_status = "超买区 ⚠️" if rsi > 70 else ("超卖区 💡" if rsi < 30 else "正常区间")
            lines.append(f"**RSI(14):** {rsi:.0f} — {rsi_status}")

        # MACD
        if r.get("macd") is not None and r.get("macd_signal") is not None:
            macd, sig = r["macd"], r["macd_signal"]
            macd_status = "多头" if macd > 0 else "空头"
            if r.get("macd_prev") and r.get("macd_sig_prev"):
                if r["macd_prev"] <= r["macd_sig_prev"] and macd > sig:
                    macd_cross = " 🔔 刚发生金叉！"
                elif r["macd_prev"] >= r["macd_sig_prev"] and macd < sig:
                    macd_cross = " ⚠️ 刚发生死叉！"
                else:
                    macd_cross = ""
            else:
                macd_cross = ""
            lines.append(f"**MACD:** {macd:.3f} — {macd_status}市场{macd_cross}")

        # MA
        if r.get("ma5") is not None and r.get("ma20") is not None:
            ma_status = "多头排列 📈" if r["ma5"] > r["ma20"] else "空头排列 📉"
            lines.append(f"**均线:** MA5={fmt_price(r['ma5'])} MA20={fmt_price(r['ma20'])} — {ma_status}")

        lines.append(f"**5日趋势:** {r['trend_5d']}")
        lines.append("")
        lines.append(f"💡 **投顾建议：** " + _gen_advice(r['stars'], r))

        return "\n".join(lines)

    # Greeting / general
    if any(w in q for w in ["你好", "hello", "hi", "帮助", "help", "能做什么", "功能"]):
        return ("👋 **你好！我是 StockLite AI 投顾助手。**\n\n"
                "我可以帮你：\n"
                "🔍 **分析股票** — 输入代码或名称，如 `分析 600519` 或 `茅台怎么样`\n"
                "📊 **解读技术指标** — 问我 `什么是MACD` `RSI怎么看`\n"
                "💡 **推荐机会** — 问我 `有什么好股票推荐`\n"
                "📈 **市场概览** — 问我 `今天市场怎么样`\n"
                "🛡️ **风险建议** — 问我 `怎么设置止损`\n\n"
                "💬 直接输入你的问题，我会基于实时数据为你分析！")

    # Fallback
    tips = [
        "试试输入股票代码（如 600519）让我帮你分析",
        "问我「推荐几只牛股」获取当前高信号机会",
        "问我「今天市场怎么样」查看大盘概览",
        "问我「什么是MACD金叉」学习技术分析",
    ]
    return f"👋 我不太确定你的问题。{random.choice(tips)}"


def _gen_advice(stars: int, r: dict) -> str:
    """Generate contextual advice based on stars and indicators."""
    if stars >= 4:
        base = "技术面积极，多个指标共振看多。可考虑在回调至MA20附近时建仓，"
        if r.get("rsi") and r["rsi"] > 70:
            base += "但RSI处于超买区，建议等待回调再入场，避免追高。"
        elif r.get("ma5") and r.get("ma20") and r["ma5"] > r["ma20"]:
            base += "均线多头排列确认上升趋势。建议设置移动止损保护利润。"
        else:
            base += "分批建仓降低风险。止损建议设在近期低点下方5%。"
    elif stars >= 3:
        base = "信号中性偏多，可关注但需谨慎。建议轻仓试探，等待更明确的突破信号再加大仓位。"
    elif stars >= 2:
        base = "技术面偏弱，不建议新开仓位。如图已有持仓，考虑减仓或设置紧止损。耐心等待趋势明朗。"
    else:
        base = "多个指标发出看空信号，建议回避。现金也是仓位，等待更好的入场机会。"

    return base


def generate_response(query: str) -> str:
    """Generate AI response — Claude API primary, rule engine fallback."""
    q = query.strip().lower()
    import re

    # --- Quick paths: no need for LLM ---
    # Greetings / help
    if any(w in q for w in ["你好", "hello", "hi", "帮助", "help", "能做什么", "功能"]):
        return _rule_engine_response(query)

    # Knowledge base queries (MACD, RSI, etc.) — rule engine is authoritative
    for keyword in TECH_KNOWLEDGE:
        if keyword in q:
            return _rule_engine_response(query)

    # Risk / strategy from knowledge base
    if any(w in q for w in ["风险", "止损", "风控", "仓位"]):
        return TECH_KNOWLEDGE["risk"]
    if any(w in q for w in ["策略", "方法", "怎么买", "怎么卖", "如何投资"]):
        return TECH_KNOWLEDGE["strategy"]

    # Market overview — already data-driven, use as-is
    if any(w in q for w in ["市场", "大盘", "行情", "走势", "今天"]):
        return _rule_engine_response(query)

    # --- LLM paths ---
    code_match = re.search(r'\b(\d{5,6}|[A-Za-z]{1,5})\b', query.strip())

    # Stock recommendation scan
    if any(w in q for w in ["推荐", "机会", "牛股", "买什么", "有什么"]):
        opps = scan_opportunities(3)
        if not opps:
            return _rule_engine_response(query)

        # Try Claude for synthesis
        if is_ai_available():
            claude_result = llm_market_scan(opps)
            if claude_result:
                return f"🤖 **Claude AI 分析**\n\n{claude_result}"

        return _rule_engine_response(query)

    # Individual stock analysis — the most valuable AI use case
    if code_match:
        raw_code = code_match.group(1)
        if is_valid_stock_code(raw_code):
            code = normalize_code(raw_code)
            market = detect_market(code)
        else:
            # Try name lookup
            name_map = {"茅台": "600519", "腾讯": "00700", "苹果": "AAPL", "比亚迪": "002594",
                       "宁德时代": "300750", "特斯拉": "TSLA", "五粮液": "000858", "平安": "601318",
                       "阿里巴巴": "BABA", "美团": "03690", "英伟达": "NVDA", "微软": "MSFT",
                       "谷歌": "GOOGL", "亚马逊": "AMZN", "中芯国际": "688981"}
            code = None
            for name_key, name_code in name_map.items():
                if name_key in query:
                    code = name_code
                    market = detect_market(code)
                    break
            if code is None:
                return "👋 请在查询中包含具体的股票代码或名称（如：600519、茅台、腾讯、AAPL），我来帮你做深度分析！"

        result = analyze_stock(code, market)
        if "error" in result:
            return f"⚠️ {result['error']}"

        # Try Claude for deep analysis
        if is_ai_available():
            claude_analysis = llm_stock_analysis(result)
            if claude_analysis:
                sym = get_currency_symbol(market)
                header = (
                    f"## 🤖 Claude AI 深度分析\n\n"
                    f"**{result['name']} ({result['code']})** · "
                    f"{sym}{fmt_price(result['price'])}  "
                    f"{'🔴' if (result.get('pct_chg') or 0) > 0 else ('🟢' if (result.get('pct_chg') or 0) < 0 else '⚪')}"
                    f"  {result['pct_chg']:+.2f}%  |  "
                    f"信号 {'⭐' * result['stars']}\n\n"
                    f"---\n\n"
                    f"{claude_analysis}\n\n"
                    f"---\n\n"
                    f"📊 *技术数据：RSI {result.get('rsi', '?'):.0f} | "
                    f"MACD {result.get('macd', 0):.3f} | "
                    f"MA5 {fmt_price(result.get('ma5', 0))} / MA20 {fmt_price(result.get('ma20', 0))}*"
                )
                return header

        return _rule_engine_response(query)

    # General financial Q&A — try Claude
    if is_ai_available():
        claude_resp = llm_general_chat(query)
        if claude_resp:
            return f"🤖 {claude_resp}"

    # Final fallback
    return _rule_engine_response(query)


# ============================================================
# Chat Interface
# ============================================================

if "ai_chat_history" not in st.session_state:
    st.session_state.ai_chat_history = [
        {"role": "ai", "content": (
            "👋 **你好！我是 StockLite AI 智能投顾。**\n\n"
            "基于实时市场数据，我可以帮你：\n"
            "🔍 深度分析个股 — 输入 `分析 600519` 或 `茅台`\n"
            "📊 解读技术指标 — 问 `MACD金叉怎么看`\n"
            "💡 扫描投资机会 — 问 `推荐牛股`\n"
            "📈 市场行情概览 — 问 `今天大盘怎么样`\n"
            "🛡️ 风险管理建议 — 问 `如何设置止损`\n\n"
            "💬 开始提问吧！"
        )}
    ]

# Quick chips
st.caption("快捷提问")
chips_data = [
    ("📈 今天市场怎么样", "市场"),
    ("💡 推荐几只牛股", "推荐"),
    ("📊 什么是MACD金叉", "MACD"),
    ("🛡️ 如何控制风险", "风险"),
    ("🍶 分析茅台", "茅台"),
    ("🚗 比亚迪怎么样", "比亚迪"),
]

chip_cols = st.columns(len(chips_data))
for i, (label, query) in enumerate(chips_data):
    with chip_cols[i]:
        if st.button(label, key=f"chip_{i}", use_container_width=True):
            if not is_pro() and not can_use_ai_chat():
                st.warning("今日免费AI次数已用完，请升级后继续使用")
            else:
                st.session_state.ai_chat_history.append({"role": "user", "content": query})
                with st.spinner("AI 分析中..."):
                    response = generate_response(query)
                st.session_state.ai_chat_history.append({"role": "ai", "content": response})
                if not is_pro():
                    track_ai_chat()
                st.rerun()

st.divider()

# Chat history display
for msg in st.session_state.ai_chat_history:
    if msg["role"] == "user":
        st.markdown(f'<div class="chat-bubble-user">🧑 {msg["content"]}</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="chat-bubble-ai">🤖 {msg["content"]}</div>', unsafe_allow_html=True)

st.divider()

# Input
is_pro_user = is_pro()
ai_remaining = get_ai_chat_remaining()

if not is_pro_user:
    if ai_remaining > 0:
        st.info(f"🎁 免费版每天可提问 {ai_remaining} 次（共3次）。升级专业版享无限AI对话。")
    else:
        st.warning("⚠️ 今日免费AI对话次数已用完（3/3），升级专业版解锁无限次AI对话。")
    if st.button("🚀 升级解锁AI投顾", type="primary", use_container_width=True):
        st.switch_page("pages/08_upgrade.py")

cin1, cin2 = st.columns([8, 1])
with cin1:
    user_input = st.text_input(
        "向AI投顾提问",
        placeholder="输入股票代码/名称，或提出你的投资问题...",
        key="chat_input",
        label_visibility="collapsed"
    )
with cin2:
    send = st.button("发送 🚀", use_container_width=True, type="primary")

if send and user_input.strip():
    if not is_pro() and not can_use_ai_chat():
        st.warning("今日免费AI次数已用完（3/3），请升级后继续使用")
    else:
        st.session_state.ai_chat_history.append({"role": "user", "content": user_input.strip()})
        with st.spinner("🤖 AI 正在分析..."):
            response = generate_response(user_input.strip())
        st.session_state.ai_chat_history.append({"role": "ai", "content": response})
        if not is_pro():
            track_ai_chat()
        st.rerun()

# Clear chat
if st.button("🗑️ 清空对话", use_container_width=True):
    st.session_state.ai_chat_history = []
    st.rerun()

st.divider()
st.caption(f"StockLite AI 投顾 · {'Claude AI 驱动' if is_ai_available() else '规则引擎驱动（配置 API Key 解锁 AI）'} · 仅供投资参考 · 不构成投资建议")

render_mobile_nav()
render_mobile_nav_bar(current="ai")
