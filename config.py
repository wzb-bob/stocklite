import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "stocklite.db")

CACHE_TTL_REALTIME = 60
CACHE_TTL_KLINE_DAILY = 86400
CACHE_TTL_KLINE_WEEKLY = 86400
CACHE_TTL_FINANCIAL = 604800
CACHE_TTL_STOCK_LIST = 86400
CACHE_TTL_NEWS = 0

RISK_PROFILES = {
    "conservative": {
        "stop_loss_pct": 0.03,
        "take_profit_pct": 0.08,
        "signal_threshold": 4,
        "avoid_st": True,
        "prefer_large_cap": True,
    },
    "balanced": {
        "stop_loss_pct": 0.05,
        "take_profit_pct": 0.15,
        "signal_threshold": 3,
        "avoid_st": True,
        "prefer_large_cap": False,
    },
    "aggressive": {
        "stop_loss_pct": 0.08,
        "take_profit_pct": 0.25,
        "signal_threshold": 2,
        "avoid_st": False,
        "prefer_large_cap": False,
    },
}

BROKER_SCHEMES = {
    "ths": {
        "name": "同花顺",
        "deep_link": "ths://stock/{code}",
        "web_link": "https://trade.10jqka.com.cn/",
    },
    "eastmoney": {
        "name": "东方财富",
        "deep_link": "emstock://",
        "web_link": "https://wap.eastmoney.com/",
    },
    "futunn": {
        "name": "富途牛牛",
        "deep_link": "futunn://stock?code={code}",
        "web_link": "https://www.futunn.com/",
    },
    "huatai": {
        "name": "华泰涨乐",
        "deep_link": "zszq://",
        "web_link": "https://www.htsc.com.cn/",
    },
    "tiger": {
        "name": "老虎证券",
        "deep_link": "tigerbrokers://",
        "web_link": "https://www.itiger.com/",
    },
}

MARKETS = ["A股", "港股", "美股"]
EXPERIENCE_LEVELS = ["刚入门", "1-3年", "3年以上"]
TIME_BUDGETS = ["<30分钟", "30分-2小时", "全天候"]
STYLES = ["定投长持", "波段操作", "短线快进快出"]
