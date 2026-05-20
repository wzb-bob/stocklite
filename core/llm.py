"""Claude API client for StockLite AI features.

Provides real LLM-powered stock analysis and news interpretation.
Gracefully degrades to rule-engine when API key is not configured.
"""
import json
import hashlib
import time
import threading
from typing import Optional, Dict, Any

from config import ANTHROPIC_API_KEY, ANTHROPIC_BASE_URL, AI_MODEL, AI_ENABLED
from utils.logger import log_error, log_info, log_warning

# In-memory cache for identical queries (save API costs)
_cache: Dict[str, tuple] = {}
_cache_lock = threading.Lock()
CACHE_TTL = 300  # 5 minutes


def _cache_key(prompt: str, system: str = "") -> str:
    raw = f"{system}|||{prompt}"
    return hashlib.sha256(raw.encode()).hexdigest()


def _fmt_pct(val) -> str:
    """Safely format a percentage value."""
    if val is None:
        return "N/A"
    try:
        return f"{float(val):+.2f}%"
    except (ValueError, TypeError):
        return str(val)


def is_ai_available() -> bool:
    return AI_ENABLED


def _call_claude(system_prompt: str, user_message: str, max_tokens: int = 1024) -> Optional[str]:
    """Low-level Claude API call with caching and error handling."""
    if not AI_ENABLED:
        return None

    key = _cache_key(user_message, system_prompt)
    with _cache_lock:
        entry = _cache.get(key)
        if entry:
            result, ts = entry
            if time.time() - ts < CACHE_TTL:
                return result

    try:
        import anthropic

        kwargs = {"api_key": ANTHROPIC_API_KEY}
        if ANTHROPIC_BASE_URL:
            kwargs["base_url"] = ANTHROPIC_BASE_URL
        client = anthropic.Anthropic(**kwargs)
        response = client.messages.create(
            model=AI_MODEL,
            max_tokens=max_tokens,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
        )

        # Extract text from response — skip thinking blocks (DeepSeek V4 etc.)
        text_parts = []
        for block in response.content:
            if hasattr(block, "text") and block.text:
                text_parts.append(block.text)
        text = "".join(text_parts)
        if text:
            with _cache_lock:
                _cache[key] = (text, time.time())
            return text
        return None
    except anthropic.APIStatusError as e:
        log_warning("llm", f"Claude API error (status={e.status_code}): {e.message}")
        return None
    except Exception as e:
        log_error("llm", "Claude API call failed", e)
        return None


def stock_analysis(stock_data: dict) -> Optional[str]:
    """Get Claude's analysis of a stock given real-time data and indicators.

    Args:
        stock_data: dict with keys: name, code, market, price, pct_chg, stars,
                    rsi, macd, macd_signal, macd_prev, macd_sig_prev,
                    ma5, ma20, trend_5d

    Returns:
        Markdown-formatted analysis string, or None if API unavailable.
    """
    if not AI_ENABLED:
        return None

    system_prompt = """你是 StockLite AI 智能投顾，一位专业的股票技术分析师。你的分析基于提供的实时技术指标数据。

风格要求：
- 使用中文，专业但不晦涩
- 用具体数据支撑观点，不要泛泛而谈
- 给出明确的操作建议（买入/持有/卖出/观望），附带理由
- 提醒风险，不过度承诺
- 格式：Markdown，包含小标题、关键数据高亮
- 长度：200-350字"""

    user_message = f"""请分析以下股票的技术面数据，给出操作建议：

**基本信息**
- 名称：{stock_data.get('name', 'N/A')}
- 代码：{stock_data.get('code', 'N/A')} · {stock_data.get('market', 'N/A')}
- 当前价格：{stock_data.get('price', 'N/A')}
- 涨跌幅：{_fmt_pct(stock_data.get('pct_chg'))}

**技术指标**
- 综合信号：{stock_data.get('stars', 0)}/5 星
- RSI(14)：{stock_data.get('rsi', 'N/A')}
- MACD：{stock_data.get('macd', 'N/A')}（信号线：{stock_data.get('macd_signal', 'N/A')}）
- MA5：{stock_data.get('ma5', 'N/A')} · MA20：{stock_data.get('ma20', 'N/A')}
- 5日趋势：{stock_data.get('trend_5d', 'N/A')}

**请给出：**
1. 技术面综合评估（看多/看空/震荡，及原因）
2. 关键支撑/压力位分析
3. 具体操作建议（附止损参考位）
4. 需要关注的风险点"""

    return _call_claude(system_prompt, user_message, max_tokens=800)


def news_analysis(news_text: str, regex_analysis: dict) -> Optional[str]:
    """Get Claude's enhanced analysis of financial news.

    Args:
        news_text: Raw news title + content
        regex_analysis: Dict from data_sources/news.py analyze_news()

    Returns:
        Enhanced analysis string, or None if API unavailable.
    """
    if not AI_ENABLED:
        return None

    system_prompt = """你是 StockLite 金融情报分析师。你的任务是基于财经新闻内容，给出对二级市场投资者的实用解读。

风格要求：
- 中文，简洁有力，直击要点
- 不受限于表面利好/利空，挖掘深层逻辑
- 指出可能被市场忽视的细节
- 给出可操作的关注方向
- 不超过150字"""

    sentiment = regex_analysis.get("sentiment", {})
    sectors = regex_analysis.get("sectors", [])
    impact = regex_analysis.get("impact", {})

    user_message = f"""请解读以下财经新闻对投资者的实际意义：

**新闻内容：**
{news_text[:1000]}

**规则引擎初步分析：**
- 情感方向：{sentiment.get('label', 'N/A')}（强度 {sentiment.get('strength', 0)}）
- 影响板块：{', '.join(s[0] for s in sectors[:5]) if sectors else '未识别'}
- 影响程度：{impact.get('label', 'N/A')}（评分 {impact.get('score', 0)}）

**请回答：**
1. 这条新闻的真正含义是什么？（不要重复标题）
2. 对哪些板块/个股最相关？
3. 投资者接下来应该关注什么信号？"""

    return _call_claude(system_prompt, user_message, max_tokens=500)


def market_scan_analysis(opportunities: list) -> Optional[str]:
    """Get Claude's market scan synthesis for multiple opportunities.

    Args:
        opportunities: list of dicts with code, name, market, stars, price, pct_chg, rsi

    Returns:
        Markdown-formatted synthesis, or None if API unavailable.
    """
    if not AI_ENABLED:
        return None

    system_prompt = """你是 StockLite 选股顾问。你会收到一组技术面筛选出的高信号股票，请横向比较，给出最优选择建议。

风格：
- 中文，表格或对比式呈现
- 横向比较优劣
- 给出明确的优先级排序
- 不超过250字"""

    items = []
    for i, o in enumerate(opportunities[:5], 1):
        items.append(
            f"{i}. {o['name']}({o['code']}) · {o.get('market','')} · "
            f"价格{o.get('price','?')} · 信号{'⭐'*o.get('stars',3)} · "
            f"RSI {o.get('rsi','?')}"
        )

    user_message = "请横向比较以下高信号机会，排序并给出选择建议：\n\n" + "\n".join(items)

    return _call_claude(system_prompt, user_message, max_tokens=600)


def general_chat(user_query: str, context: str = "") -> Optional[str]:
    """General financial Q&A with Claude.

    Args:
        user_query: User's question
        context: Optional additional context (e.g. portfolio, market state)

    Returns:
        Response string, or None if API unavailable.
    """
    if not AI_ENABLED:
        return None

    system_prompt = """你是 StockLite AI 投顾助手。你帮助普通投资者理解股票市场、技术分析和投资策略。

风格：
- 中文，通俗易懂
- 有数据说数据，没数据说逻辑
- 永远提醒风险，不说"稳赚""必涨"
- 鼓励长期理性投资
- 回答简洁，不超过200字"""

    msg = user_query
    if context:
        msg = f"上下文信息：\n{context}\n\n用户问题：{user_query}"

    return _call_claude(system_prompt, msg, max_tokens=500)


def warmup_check() -> dict:
    """Quick check to verify API key is valid. Called on app startup.

    Returns:
        dict with keys: available (bool), model (str), latency_ms (int), error (str|None)
    """
    if not AI_ENABLED:
        return {"available": False, "model": "", "latency_ms": 0, "error": "未配置 ANTHROPIC_API_KEY"}

    try:
        t0 = time.time()
        result = _call_claude(
            "Reply with just the single word: OK",
            "Connectivity test",
            max_tokens=50,
        )
        latency = int((time.time() - t0) * 1000)
        if result:
            log_info("llm", f"API warmup OK ({latency}ms, model={AI_MODEL})")
            return {"available": True, "model": AI_MODEL, "latency_ms": latency, "error": None}
        else:
            return {"available": False, "model": AI_MODEL, "latency_ms": latency, "error": "响应验证失败（空响应）"}
    except Exception as e:
        return {"available": False, "model": AI_MODEL, "latency_ms": 0, "error": str(e)}


def clear_cache():
    """Clear the LLM response cache."""
    with _cache_lock:
        _cache.clear()
