"""Curated popular stock lists + full market API — fast scanning without slow API calls."""
import time
import pandas as pd
import requests
import threading
from utils.logger import log_warning

# ============================================================
# Popular stock lists (hardcoded, always available)
# ============================================================

POPULAR_A_SHARES = [
    ("600519", "贵州茅台"), ("000858", "五粮液"), ("601318", "中国平安"),
    ("600036", "招商银行"), ("601166", "兴业银行"), ("600900", "长江电力"),
    ("601398", "工商银行"), ("601288", "农业银行"), ("600028", "中国石化"),
    ("601857", "中国石油"), ("601668", "中国建筑"), ("600887", "伊利股份"),
    ("600276", "恒瑞医药"), ("600030", "中信证券"), ("601688", "华泰证券"),
    ("002594", "比亚迪"), ("300750", "宁德时代"), ("000002", "万科A"),
    ("002415", "海康威视"), ("002230", "科大讯飞"), ("300059", "东方财富"),
    ("000725", "京东方A"), ("002714", "牧原股份"), ("000568", "泸州老窖"),
    ("688981", "中芯国际"), ("300760", "迈瑞医疗"), ("002475", "立讯精密"),
    ("601012", "隆基绿能"), ("600809", "山西汾酒"), ("300124", "汇川技术"),
    ("600048", "保利发展"), ("000333", "美的集团"),
    ("000651", "格力电器"), ("002304", "洋河股份"), ("600585", "海螺水泥"),
    ("601899", "紫金矿业"), ("600438", "通威股份"), ("002049", "紫光国微"),
    ("300122", "智飞生物"), ("002459", "晶澳科技"), ("600760", "中航沈飞"),
    ("601939", "建设银行"), ("000538", "云南白药"), ("600893", "航发动力"),
    ("600745", "闻泰科技"), ("688111", "金山办公"), ("002916", "深南电路"),
    ("300498", "温氏股份"), ("000063", "中兴通讯"),
]

POPULAR_HK_SHARES = [
    ("00700", "腾讯控股"), ("09988", "阿里巴巴-SW"), ("03690", "美团-W"),
    ("09618", "京东集团-SW"), ("09888", "百度集团-SW"), ("01024", "快手-W"),
    ("09999", "网易-S"), ("01810", "小米集团-W"), ("09961", "携程集团-S"),
    ("00388", "香港交易所"), ("01299", "友邦保险"), ("02318", "中国平安"),
    ("01398", "工商银行"), ("03988", "中国银行"), ("00939", "建设银行"),
    ("02628", "中国人寿"), ("00005", "汇丰控股"),
    ("00001", "长和"), ("00016", "新鸿基地产"), ("00027", "银河娱乐"),
    ("01109", "华润置地"), ("02020", "安踏体育"), ("09633", "农夫山泉"),
    ("02331", "李宁"), ("06862", "海底捞"), ("00883", "中国海洋石油"),
    ("00857", "中国石油股份"), ("00728", "中国电信"), ("00762", "中国联通"),
    ("01211", "比亚迪股份"), ("00175", "吉利汽车"), ("02015", "理想汽车-W"),
    ("09866", "蔚来-SW"), ("09868", "小鹏汽车-W"),
    ("02269", "药明生物"), ("01801", "信达生物"), ("01177", "中国生物制药"),
    ("00981", "中芯国际"), ("01347", "华虹半导体"),
    ("01928", "金沙中国"), ("06060", "众安在线"), ("01833", "平安好医生"),
    ("00669", "创科实业"), ("00288", "万洲国际"), ("01038", "长江基建"),
    ("00066", "港铁公司"), ("00003", "香港中华煤气"), ("00006", "电能实业"),
    # Extended: more HK stocks (cold/unpopular coverage)
    ("00002", "中电控股"), ("00011", "恒生银行"), ("00012", "恒基地产"),
    ("00017", "新世界发展"), ("00019", "太古股份公司A"), ("00023", "东亚银行"),
    ("00083", "信和置业"), ("00101", "恒隆地产"), ("00241", "阿里健康"),
    ("00267", "中信股份"), ("00291", "华润啤酒"), ("00316", "东方海外国际"),
    ("00322", "康师傅控股"), ("00384", "中国燃气"), ("00425", "敏实集团"),
    ("00522", "ASMPT"), ("00656", "复星国际"), ("00669", "创科实业"),
    ("00688", "中国海外发展"), ("00753", "中国国航"), ("00788", "中国铁塔"),
    ("00823", "领展房产基金"), ("00868", "信义玻璃"), ("00916", "龙源电力"),
    ("00960", "龙湖集团"), ("00992", "联想集团"), ("01038", "长江基建集团"),
    ("01044", "恒安国际"), ("01093", "石药集团"), ("01113", "长实集团"),
    ("01209", "华润万象生活"), ("01378", "中国宏桥"), ("01658", "邮储银行"),
    ("01772", "赣锋锂业"), ("01818", "招金矿业"), ("01919", "中远海控"),
    ("01929", "周大福"), ("02007", "碧桂园服务"), ("02013", "微盟集团"),
    ("02018", "瑞声科技"), ("02196", "复星医药"), ("02313", "申洲国际"),
    ("02319", "蒙牛乳业"), ("02333", "长城汽车"), ("02382", "舜宇光学科技"),
    ("02518", "汽车之家-S"), ("02618", "京东物流"), ("02688", "新奥能源"),
    ("02899", "紫金矿业"), ("03328", "交通银行"), ("03333", "中国恒大"),
    ("03888", "金山软件"), ("03968", "招商银行"), ("03993", "洛阳钼业"),
    ("06030", "中信证券"), ("06185", "康希诺生物"), ("06618", "京东健康"),
    ("06690", "海尔智家"), ("06823", "香港电讯-SS"), ("09626", "哔哩哔哩-W"),
    ("09698", "万国数据-SW"), ("09899", "云音乐"),
]

POPULAR_US_SHARES = [
    ("AAPL", "Apple Inc."), ("MSFT", "Microsoft"), ("GOOGL", "Alphabet"),
    ("AMZN", "Amazon"), ("NVDA", "NVIDIA"), ("META", "Meta"),
    ("TSLA", "Tesla"), ("BABA", "Alibaba"), ("JD", "JD.com"),
    ("PDD", "PDD Holdings"), ("BIDU", "Baidu"), ("NIO", "NIO Inc."),
    ("XPEV", "XPeng Inc."), ("LI", "Li Auto"), ("TCOM", "Trip.com"),
    ("AMD", "AMD"), ("INTC", "Intel"), ("QCOM", "Qualcomm"),
    ("AVGO", "Broadcom"), ("TXN", "Texas Instruments"),
    ("ADBE", "Adobe"), ("CRM", "Salesforce"), ("ORCL", "Oracle"),
    ("NOW", "ServiceNow"), ("SNOW", "Snowflake"),
    ("JPM", "JPMorgan"), ("BAC", "Bank of America"), ("GS", "Goldman Sachs"),
    ("V", "Visa"), ("MA", "Mastercard"), ("WMT", "Walmart"),
    ("KO", "Coca-Cola"), ("PEP", "PepsiCo"), ("MCD", "McDonald's"),
    ("NKE", "Nike"), ("SBUX", "Starbucks"),
    ("JNJ", "J&J"), ("PFE", "Pfizer"), ("UNH", "UnitedHealth"),
    ("XOM", "Exxon Mobil"), ("CAT", "Caterpillar"), ("BA", "Boeing"),
    ("SPY", "SPDR S&P 500 ETF"), ("QQQ", "Invesco QQQ Trust"),
    ("DIS", "Disney"), ("UBER", "Uber"), ("PYPL", "PayPal"),
    ("BILI", "Bilibili"), ("TME", "Tencent Music"),
    # Extended: more US stocks (cold/unpopular coverage)
    ("ABNB", "Airbnb"), ("AFRM", "Affirm"), ("AIG", "AIG"),
    ("AMAT", "Applied Materials"), ("AMGN", "Amgen"), ("AXP", "Amex"),
    ("AZN", "AstraZeneca"), ("BLK", "BlackRock"), ("BMY", "Bristol Myers"),
    ("C", "Citigroup"), ("CHTR", "Charter"), ("CI", "Cigna"),
    ("CL", "Colgate"), ("COIN", "Coinbase"), ("COP", "ConocoPhillips"),
    ("COST", "Costco"), ("CSCO", "Cisco"), ("CVS", "CVS Health"),
    ("CVX", "Chevron"), ("DAL", "Delta Air Lines"), ("DE", "Deere"),
    ("DDOG", "Datadog"), ("DKNG", "DraftKings"), ("DOCU", "DocuSign"),
    ("EBAY", "eBay"), ("F", "Ford"), ("FDX", "FedEx"),
    ("GE", "General Electric"), ("GILD", "Gilead"), ("GM", "General Motors"),
    ("HD", "Home Depot"), ("HON", "Honeywell"), ("IBM", "IBM"),
    ("LCID", "Lucid"), ("LLY", "Eli Lilly"), ("LMT", "Lockheed"),
    ("LOW", "Lowe's"), ("LRCX", "Lam Research"), ("LULU", "Lululemon"),
    ("MAR", "Marriott"), ("MDB", "MongoDB"), ("MDLZ", "Mondelez"),
    ("MMM", "3M"), ("MO", "Altria"), ("MRK", "Merck"),
    ("MRVL", "Marvell"), ("MU", "Micron"), ("NFLX", "Netflix"),
    ("NOC", "Northrop"), ("OXY", "Occidental"), ("PANW", "Palo Alto"),
    ("PG", "Procter & Gamble"), ("PLTR", "Palantir"), ("PM", "Philip Morris"),
    ("PTON", "Peloton"), ("RBLX", "Roblox"), ("RIVN", "Rivian"),
    ("RTX", "Raytheon"), ("SHOP", "Shopify"), ("SNAP", "Snap"),
    ("SOFI", "SoFi"), ("SQ", "Block"), ("SYK", "Stryker"),
    ("T", "AT&T"), ("TGT", "Target"), ("TMUS", "T-Mobile"),
    ("TSM", "TSMC"), ("TTD", "The Trade Desk"), ("TWLO", "Twilio"),
    ("UNP", "Union Pacific"), ("UPS", "UPS"), ("VZ", "Verizon"),
    ("WDAY", "Workday"), ("WFC", "Wells Fargo"), ("ZM", "Zoom"),
    ("ZS", "Zscaler"),
]


def get_popular_stock_list(market: str) -> pd.DataFrame:
    """Return DataFrame with columns 代码, 名称 for the given market."""
    stocks = {
        "A股": POPULAR_A_SHARES,
        "港股": POPULAR_HK_SHARES,
        "美股": POPULAR_US_SHARES,
    }.get(market, [])
    return pd.DataFrame(stocks, columns=["代码", "名称"])


def get_all_popular_stocks() -> dict:
    """Return {market: [(code, name), ...]} for all markets."""
    return {"A股": POPULAR_A_SHARES, "港股": POPULAR_HK_SHARES, "美股": POPULAR_US_SHARES}


# ============================================================
# Full market stock lists (fetched from API, cached in memory)
# ============================================================

_full_stock_cache = {}
_full_stock_lock = threading.Lock()
_FULL_CACHE_TTL = 86400  # 24 hours


def _fetch_full_a_shares() -> list:
    """Fetch all A-share stocks from Sina Market Center API (paginated, 4 boards)."""
    s = requests.Session()
    s.trust_env = False
    all_stocks = []
    seen = set()
    # All A-share boards: Shanghai main, Shenzhen main, STAR (kcb), ChiNext (cyb)
    nodes = ["sh_a", "sz_a", "kcb", "cyb"]
    base_url = "http://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"

    for node in nodes:
        for page in range(1, 60):  # up to 60 pages = 6000 stocks per board
            try:
                params = {
                    "page": page, "num": 100, "sort": "symbol", "asc": 1,
                    "node": node, "symbol": "", "_s_r_a": "init",
                }
                r = s.get(base_url, params=params, timeout=30)
                items = r.json()
                if not items:
                    break
                added = 0
                for item in items:
                    code = item.get("code", "")
                    name = item.get("name", "")
                    if code and name and code not in seen:
                        seen.add(code)
                        all_stocks.append((code, name))
                        added += 1
                if added == 0:
                    break
            except Exception as e:
                log_warning("stock_lists", f"分页获取股票列表失败(page={page}): {e}")
                break

    return all_stocks


def get_full_stock_pool(market: str) -> list:
    """Get the full stock pool for a market. Falls back to popular list.
    Returns list of (code, name) tuples.
    """
    now = time.time()

    with _full_stock_lock:
        if market in _full_stock_cache:
            data, ts = _full_stock_cache[market]
            if now - ts < _FULL_CACHE_TTL:
                return data

    stocks = []

    if market == "A股":
        # Try Sina API for full A-share list
        fetched = _fetch_full_a_shares()
        if fetched and len(fetched) > 100:
            stocks = fetched
        else:
            stocks = list(POPULAR_A_SHARES)
    elif market == "港股":
        stocks = list(POPULAR_HK_SHARES)
    elif market == "美股":
        stocks = list(POPULAR_US_SHARES)

    with _full_stock_lock:
        _full_stock_cache[market] = (stocks, now)

    return stocks


def invalidate_stock_cache():
    """Clear the full stock list cache."""
    global _full_stock_cache
    with _full_stock_lock:
        _full_stock_cache.clear()
