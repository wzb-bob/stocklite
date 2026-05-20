"""Real-time financial news + AI impact analysis engine.

Fetches real news from 同花顺 (10jqka) and runs NLP-based AI analysis
on each article to predict market impact, affected stocks, and trading direction.
"""
import re
import json
import requests
import pandas as pd
from datetime import datetime

from utils.logger import log_warning

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://news.10jqka.com.cn",
}

NEWS_API = "http://news.10jqka.com.cn/tapp/news/push/stock/"
ANNOUNCE_API = "http://np-anotice-stock.eastmoney.com/api/security/ann"

# ============================================================
# News Fetching
# ============================================================

# Financial market tags from 10jqka
FINANCIAL_TAGS = {"A股", "港股", "美股", "基金", "债券", "期货", "外汇", "宏观", "行业",
                  "概念", "公司", "公告", "研报", "策略", "自选", "涨停", "跌停"}
NON_FINANCIAL_TAGS = {"娱乐", "体育", "游戏", "彩票", "社会", "天气", "旅游", "美食",
                      "健康", "教育", "星座", "历史", "宠物", "搞笑", "奇闻"}

# Financial relevance keywords for content-based filtering
FINANCIAL_KEYWORDS = [
    "股", "涨", "跌", "市", "板块", "行情", "指数", "A股", "港股", "美股",
    "资金", "主力", "北向", "机构", "基金", "券商", "银行", "保险",
    "政策", "监管", "央行", "降息", "加息", "利率", "汇率",
    "业绩", "营收", "利润", "净利", "毛利", "年报", "季报", "财报",
    "上市", "IPO", "融资", "定增", "配股", "回购", "分红",
    "科技", "新能源", "芯片", "半导体", "AI", "人工智能", "医药",
    "房地产", "汽车", "消费", "制造", "军工", "基建", "能源",
    "涨停", "跌停", "封板", "炸板", "连板", "龙头", "妖股",
    "技术分析", "K线", "MACD", "均线", "量价", "突破", "支撑",
    "并购", "重组", "资产", "收购", "出售", "转型", "布局",
    "进出口", "贸易", "关税", "制裁", "供应链", "原材料",
]

# Strong non-financial signals — skip if any of these dominate
NON_FINANCIAL_SIGNALS = [
    "比赛", "球员", "足球", "篮球", "联赛", "冠军", "奥运", "世界杯",
    "警方", "逮捕", "涉嫌", "刑事", "犯罪", "检察院", "法院判决",
    "婚礼", "结婚", "离婚", "恋情", "出轨", "绯闻",
    "去世", "逝世", "追悼", "葬礼",
    "综艺", "真人秀", "选秀", "票房", "上映", "专辑", "演唱会",
    "地震", "台风", "暴雨", "洪水", "火灾", "救援",
    "星座", "运势", "风水", "算命",
]


def fetch_realtime_news(count: int = 30) -> list:
    """Fetch real-time financial news from 10jqka, filtered for market relevance."""
    try:
        s = requests.Session()
        s.trust_env = False
        r = s.get(NEWS_API, headers=HEADERS, timeout=10)
        data = r.json()
        if isinstance(data, list):
            items = data
        else:
            inner = data.get("data", data)
            items = inner.get("list", inner if isinstance(inner, list) else [])

        results = []
        for item in items:
            tag = item.get("tag", "")
            tags = set(tag.replace("，", ",").split(",")) if tag else set()
            nature = item.get("nature", "0")

            # Filter: skip non-financial content by tags
            if tags & NON_FINANCIAL_TAGS:
                continue

            title = item.get("title", "")
            content = item.get("digest", item.get("short", ""))
            text = f"{title} {content}"

            # Filter: strong non-financial signals
            non_fin_hits = sum(1 for kw in NON_FINANCIAL_SIGNALS if kw in text)
            if non_fin_hits >= 1:
                continue

            # Check if it's financial news: tags OR keyword density
            is_financial = bool(tags & FINANCIAL_TAGS)
            if not is_financial:
                kw_hits = sum(1 for kw in FINANCIAL_KEYWORDS if kw in text)
                is_financial = kw_hits >= 2

            if not is_financial:
                continue

            ts = item.get("ctime", "")
            try:
                ts_str = datetime.fromtimestamp(int(ts)).strftime("%H:%M") if ts else ""
            except Exception as e:
                log_warning("news", f"fetch_realtime_news timestamp parse: {e}")
                ts_str = str(ts) if ts else ""

            # Extract linked stocks from API
            linked_stocks = []
            for stock_info in item.get("stock", [])[:5]:
                linked_stocks.append({
                    "code": stock_info.get("code", stock_info.get("stockCode", "")),
                    "name": stock_info.get("name", stock_info.get("stockName", "")),
                    "change": stock_info.get("change", stock_info.get("pct", 0)),
                })

            results.append({
                "title": title,
                "content": content,
                "source": item.get("source", "") or "同花顺",
                "time": ts_str,
                "url": item.get("url", item.get("link", "")),
                "type": tag,
                "linked_stocks": linked_stocks,
            })
            if len(results) >= count:
                break

        return results
    except Exception as e:
        log_warning("news", f"fetch_realtime_news: {e}")
        return []


def get_stock_announcements(code: str, count: int = 10) -> list:
    """Fetch recent announcements for a stock from Eastmoney."""
    url = f"{ANNOUNCE_API}?page_index=1&page_size={count}&stock_code={code}"
    try:
        s = requests.Session()
        s.trust_env = False
        r = s.get(url, headers=HEADERS, timeout=10)
        data = r.json()
        items = data.get("data", {}).get("list", [])
        results = []
        for item in items:
            results.append({
                "title": item.get("title", ""),
                "date": item.get("notice_date", ""),
                "code": item.get("art_code", ""),
                "type": item.get("type_name", "公告"),
            })
        return results
    except Exception as e:
        log_warning("news", f"get_stock_announcements: {e}")
        return []


# ============================================================
# AI Analysis Engine — Chinese Financial NLP
# ============================================================

# Bullish keyword patterns: (pattern, weight)
BULLISH_PATTERNS = [
    (r"利好|重磅利好|重大利好", 4.0),
    (r"暴涨|大涨|飙升|猛涨|涨停|涨停板", 3.5),
    (r"突破|创.*新高|新高|历史新高|阶段新高", 3.0),
    (r"利好.*政策|政策.*利好|政策.*支持|扶持|鼓励", 3.0),
    (r"业绩.*增|净利.*增|营收.*增|利润.*增|扭亏|盈利.*增", 3.0),
    (r"资金.*流入|北向.*流入|主力.*流入|净买入|大单.*流入", 2.5),
    (r"回购|增持|举牌|大股东.*增", 2.5),
    (r"订单.*增|合同.*签|中标|签约|达成.*合作", 2.5),
    (r"超预期|好于预期|优于预期|亮眼|强劲|靓丽", 2.5),
    (r"反弹|回升|回暖|复苏|企稳|止跌", 2.0),
    (r"技术突破|研发.*成功|获批|通过.*认证|注册.*批", 2.0),
    (r"分红|送转|高送转|派息|高股息", 2.0),
    (r"估值.*低|低估|价值.*洼地|性价比", 1.5),
    (r"纳入.*指数|调入|MSCI|富时|标普.*纳入", 1.5),
    (r"涨价|提价|供不应求|紧缺|产能.*满", 1.5),
    (r"赛道.*好|风口|热点|主线|领涨", 1.5),
    (r"放量.*上涨|量价.*齐升|放量.*突破", 2.0),
]

BEARISH_PATTERNS = [
    (r"利空|重大利空|黑天鹅", 4.0),
    (r"暴跌|大跌|重挫|闪崩|跌停|跌停板", 3.5),
    (r"跌破|创.*新低|新低|历史新低|阶段新低", 3.0),
    (r"监管.*严|打压|整顿|整治|调查|处罚|问询|警示", 3.0),
    (r"业绩.*降|净利.*降|营收.*降|亏损|巨亏|业绩.*雷", 3.0),
    (r"资金.*流出|北向.*流出|主力.*流出|净卖出|减持|套现", 2.5),
    (r"减持|清仓|抛售|大股东.*减|股东.*减", 2.5),
    (r"订单.*降|合同.*取消|违约|诉讼|仲裁|纠纷", 2.5),
    (r"低于预期|不及预期|逊于预期|放缓|下滑|疲软", 2.5),
    (r"退市|ST|\\*ST|风险.*警示|暂停.*上市", 3.0),
    (r"债务.*违约|暴雷|资金.*链|流动性.*危机|偿债.*困难", 3.5),
    (r"限售.*解禁|解禁.*潮|大面积.*解禁", 2.0),
    (r"涨价.*压力|成本.*上升|原材料.*涨|通胀.*压力", 2.0),
    (r"制裁|关税|贸易.*战|脱钩|封锁|出口.*限制", 2.5),
    (r"产能.*过剩|供过于求|价格.*战|内卷", 2.0),
    (r"放量.*下跌|量价.*背离|破位|破发", 2.5),
]

# Sector/industry keyword mapping
SECTOR_KEYWORDS = {
    "新能源": ["新能源", "光伏", "风电", "储能", "锂电", "锂电池", "钠电池", "固态电池", "氢能",
              "充电桩", "特高压", "智能电网", "电力设备", "逆变器", "组件"],
    "半导体芯片": ["半导体", "芯片", "集成电路", "光刻机", "光刻胶", "晶圆", "封测", "EDA", "IP",
                 "AI芯片", "GPU", "CPU", "存储芯片", "HBM", "先进封装", "第三代半导体"],
    "人工智能": ["人工智能", "AI", "大模型", "ChatGPT", "GPT", "AIGC", "机器学习", "深度学习",
                "神经网络", "NLP", "计算机视觉", "自动驾驶", "智能驾驶", "机器人", "具身智能"],
    "消费电子": ["消费电子", "手机", "智能手机", "可穿戴", "TWS", "VR", "AR", "MR", "Vision Pro",
                "苹果", "华为.*手机", "小米.*手机", "折叠屏"],
    "医药生物": ["医药", "生物医药", "创新药", "仿制药", "CXO", "CRO", "CDMO", "医疗器械",
                "疫苗", "中药", "化学制药", "生物制品", "基因", "细胞治疗", "减肥药"],
    "白酒消费": ["白酒", "茅台", "五粮液", "泸州老窖", "消费", "食品饮料", "乳业", "调味品",
                "预制菜", "餐饮", "旅游", "免税", "医美"],
    "银行金融": ["银行", "券商", "保险", "信托", "金融科技", "数字货币", "数字人民币",
                "移动支付", "征信", "消费金融"],
    "房地产": ["房地产", "地产", "楼市", "房价", "购房", "按揭", "房贷", "开发商",
              "物业", "保障房", "城中村", "城市更新"],
    "汽车": ["汽车", "整车", "乘用车", "商用车", "新能源汽车", "电动车", "智能汽车",
            "零部件", "轮胎", "汽车电子", "车联网"],
    "军工": ["军工", "国防", "航天", "航空", "船舶", "兵器", "军事", "导弹", "卫星",
            "无人机", "战斗机", "航母"],
    "基建建材": ["基建", "建材", "水泥", "玻璃", "钢铁", "有色", "煤炭", "化工",
               "工程机械", "挖掘机", "起重机", "建筑", "铁路", "公路", "水利"],
    "通信5G": ["5G", "6G", "通信", "光通信", "光模块", "光纤", "基站", "卫星通信",
              "物联网", "工业互联网", "算力", "数据中心", "云计算"],
    "传媒游戏": ["传媒", "游戏", "影视", "短视频", "直播", "广告", "出版", "教育",
               "元宇宙", "虚拟现实", "数字人"],
    "农业": ["农业", "种业", "粮食", "生猪", "猪肉", "养殖", "饲料", "化肥", "农药"],
    "交通运输": ["交通", "运输", "物流", "快递", "航运", "港口", "航空.*运输", "铁路.*运输",
               "高速公路", "集装箱"],
}

# Stock name/code extraction patterns
STOCK_CODE_PATTERN = re.compile(r'\b(00\d{4}|30\d{4}|60\d{4}|68\d{4})\b')
STOCK_NAME_PATTERNS = [
    (r'龙头(?:股|企业|公司)?\s*[:：]?\s*[一-鿿]{2,6}(?:\((\d{6})\))?', 0.7),
    (r'个股\s*[:：]?\s*[一-鿿]{2,6}(?:\((\d{6})\))?', 0.6),
    (r'[一-鿿]{2,4}(?:科技|股份|集团|控股|实业|医药|银行|证券|保险|地产|汽车|能源|电气|通信|电子|软件)', 0.5),
]


def _match_patterns(text: str, patterns: list) -> float:
    """Calculate weighted match score from pattern list."""
    score = 0.0
    for pattern, weight in patterns:
        if re.search(pattern, text):
            score += weight
    return score


def _detect_sectors(text: str) -> list:
    """Identify affected sectors from news text. Returns list of (sector, confidence)."""
    results = []
    for sector, keywords in SECTOR_KEYWORDS.items():
        hits = sum(1 for kw in keywords if re.search(kw, text))
        if hits >= 2:
            confidence = min(0.95, 0.5 + hits * 0.15)
            results.append((sector, round(confidence, 2)))
        elif hits == 1:
            results.append((sector, 0.55))
    results.sort(key=lambda x: x[1], reverse=True)
    return results[:5]


def _extract_stock_codes(text: str) -> list:
    """Extract explicit stock codes from text."""
    return list(set(STOCK_CODE_PATTERN.findall(text)))


def _extract_mentioned_stocks(text: str) -> list:
    """Extract company/stock names from text."""
    names = []
    for pattern, confidence in STOCK_NAME_PATTERNS:
        for m in re.finditer(pattern, text):
            name = m.group(0).strip()
            code = m.group(1) if m.lastindex and m.lastindex >= 1 else None
            if len(name) >= 3:
                names.append({"name": name, "code": code, "confidence": confidence})
    return names[:5]


def _classify_sentiment(text: str) -> dict:
    """Classify sentiment and compute impact direction from text."""
    bull_score = _match_patterns(text, BULLISH_PATTERNS)
    bear_score = _match_patterns(text, BEARISH_PATTERNS)

    total = bull_score + bear_score
    if total == 0:
        return {"direction": "neutral", "strength": 0.0, "label": "中性"}

    net = bull_score - bear_score
    raw = net / (total + 1)

    if raw > 0.25:
        direction = "bullish"
        label = "利好"
    elif raw < -0.25:
        direction = "bearish"
        label = "利空"
    else:
        direction = "neutral"
        label = "中性"

    strength = min(1.0, abs(raw) * 1.2)
    return {"direction": direction, "strength": round(strength, 2), "label": label,
            "bull_score": round(bull_score, 1), "bear_score": round(bear_score, 1)}


def _predict_impact(sentiment: dict, sectors: list, stocks: list) -> dict:
    """Predict overall market impact level."""
    if sentiment["direction"] == "neutral":
        return {"level": "low", "label": "低", "score": 0.0, "description": "对市场整体影响有限，关注后续发展"}

    score = sentiment["strength"]
    if sectors:
        score += len(sectors) * 0.15
    if stocks:
        score += len(stocks) * 0.1

    if score > 0.7:
        level = "high"
        label = "高"
    elif score > 0.4:
        level = "medium"
        label = "中"
    else:
        level = "low"
        label = "低"

    descriptions = {
        "high": {"bullish": "预计将显著提振相关板块，短线资金关注度高",
                "bearish": "预计将明显拖累相关板块，建议短期回避"},
        "medium": {"bullish": "对相关板块有正面推动，可适度关注",
                  "bearish": "对相关板块有负面影响，注意风险控制"},
        "low": {"bullish": "温和利好，关注后续催化",
               "bearish": "温和利空，影响可控"},
    }
    desc = descriptions.get(level, descriptions["low"])
    direction_desc = desc.get(sentiment["direction"], "影响待观察")

    return {"level": level, "label": label, "score": round(score, 2), "description": direction_desc}


def _generate_key_signals(text: str, sentiment: dict) -> list:
    """Generate key signal phrases explaining the analysis."""
    signals = []
    all_patterns = BULLISH_PATTERNS + BEARISH_PATTERNS
    for pattern, weight in all_patterns:
        if weight < 2.0:
            continue
        m = re.search(pattern, text)
        if m:
            signals.append(m.group(0))
    return list(dict.fromkeys(signals))[:5]


def _compute_confidence(sentiment: dict, sectors: list, stocks: list, key_signals: list) -> float:
    """Compute overall confidence score for the AI analysis."""
    base = 0.3
    if sentiment["strength"] > 0.5:
        base += 0.2
    elif sentiment["strength"] > 0.2:
        base += 0.1
    if sectors:
        base += min(0.3, len(sectors) * 0.1)
    if stocks:
        base += min(0.2, len(stocks) * 0.07)
    if key_signals:
        base += min(0.2, len(key_signals) * 0.05)
    return round(min(0.95, base), 2)


def analyze_news(article: dict) -> dict:
    """Run full AI analysis on a single news article.

    Returns dict with sentiment, sectors, stocks, impact, confidence, summary.
    """
    text = f"{article.get('title', '')} {article.get('content', '')}"

    sentiment = _classify_sentiment(text)
    sectors = _detect_sectors(text)
    codes = _extract_stock_codes(text)
    mentioned = _extract_mentioned_stocks(text)

    # Merge linked stocks from API into codes list
    linked = article.get("linked_stocks", [])
    for ls in linked:
        lc = ls.get("code", "")
        if lc and lc not in codes:
            codes.append(lc)
    key_signals = _generate_key_signals(text, sentiment)
    impact = _predict_impact(sentiment, sectors, codes + [m["name"] for m in mentioned])
    confidence = _compute_confidence(sentiment, sectors, codes, key_signals)

    # Build AI summary line
    direction_map = {"bullish": "偏多", "bearish": "偏空", "neutral": "中性"}
    summary_parts = [f"AI判断：{sentiment['label']}（{direction_map[sentiment['direction']]}）"]
    if sectors:
        sector_names = [s[0] for s in sectors[:2]]
        summary_parts.append(f"影响板块：{'、'.join(sector_names)}")
    if codes:
        summary_parts.append(f"关注个股：{'、'.join(codes[:3])}")
    if key_signals:
        summary_parts.append(f"关键词：{'、'.join(key_signals[:3])}")

    return {
        "sentiment": sentiment,
        "sectors": sectors,
        "related_codes": codes,
        "mentioned_stocks": mentioned,
        "impact": impact,
        "confidence": confidence,
        "key_signals": key_signals,
        "summary": "；".join(summary_parts),
        "analyzed_at": datetime.now().strftime("%H:%M:%S"),
    }


def analyze_news_batch(articles: list) -> list:
    """Run AI analysis on a batch of news articles."""
    results = []
    for article in articles:
        analysis = analyze_news(article)
        results.append({"article": article, "analysis": analysis})
    return results


# ============================================================
# Market Summary
# ============================================================

def generate_market_summary(analyzed_news: list) -> dict:
    """Generate overall market sentiment from analyzed news."""
    if not analyzed_news:
        return {
            "bias": "数据不足", "bias_desc": "暂无新闻数据",
            "bullish_count": 0, "bearish_count": 0, "neutral_count": 0,
            "high_impact": 0, "total_news": 0,
            "generated_at": datetime.now().strftime("%H:%M"),
        }

    bullish = sum(1 for n in analyzed_news if n["analysis"]["sentiment"]["direction"] == "bullish")
    bearish = sum(1 for n in analyzed_news if n["analysis"]["sentiment"]["direction"] == "bearish")
    neutral = sum(1 for n in analyzed_news if n["analysis"]["sentiment"]["direction"] == "neutral")
    high = sum(1 for n in analyzed_news if n["analysis"]["impact"]["level"] == "high")

    if bullish > bearish * 1.5:
        bias = "偏多"
        bias_desc = "当前财经资讯偏多，市场情绪偏向积极。关注利好板块的短期机会。"
    elif bearish > bullish * 1.5:
        bias = "偏空"
        bias_desc = "当前财经资讯偏空，市场情绪偏向谨慎。注意仓位控制，等待明确信号。"
    else:
        bias = "震荡"
        bias_desc = "多空信息交织，市场方向不明确。建议精选个股，灵活应对。"

    return {
        "bias": bias, "bias_desc": bias_desc,
        "bullish_count": bullish, "bearish_count": bearish,
        "neutral_count": neutral, "high_impact": high,
        "total_news": len(analyzed_news),
        "generated_at": datetime.now().strftime("%H:%M"),
    }
