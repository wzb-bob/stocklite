"""StockLite 首页 — AI 驱动的智能股票仪表盘"""
import streamlit as st

from core.database import get_db, init_db
from core.profile import get_profile
from core.onboarding import show_onboarding
from core.signals import compute_signal_stars
from core.membership import is_pro, get_tier_config
from core.auth import is_logged_in, get_current_user_id_str, get_current_user, logout_user, login_user, register_user, set_current_user
from utils.logger import log_error, log_warning

# Ensure database is initialized on first run
init_db()
from data_sources.a_share import get_a_share_realtime, get_a_share_kline, get_a_share_stock_list
from data_sources.hk_share import get_hk_realtime, get_hk_kline
from data_sources.us_share import get_us_realtime, get_us_kline
from utils.formatters import fmt_price, fmt_pct, pct_color, up_down_emoji, get_currency_symbol
from utils.validators import detect_market, is_valid_stock_code, normalize_code
from utils.ui_components import render_mobile_nav, render_mobile_nav_bar, render_auto_refresh, render_trust_strip, render_freshness_badge
from utils.health import render_health_indicator

st.set_page_config(page_title="StockLite · 轻舟", page_icon="⛵", layout="wide")

from data_sources.demo import DEMO_STOCKS
_demo_mode = len(DEMO_STOCKS) > 0

profile = get_profile()
risk_style = profile["risk_style"]
risk_emoji = {"conservative": "🛡️", "balanced": "⚖️", "aggressive": "🔥"}
risk_labels = {"conservative": "保守", "balanced": "均衡", "aggressive": "积极"}

# ============================================================
# Design System — Professional Dark Theme
# ============================================================
st.markdown("""
<style>
    * { font-family: 'Inter', 'Microsoft YaHei', 'PingFang SC', sans-serif; }

    .stApp { background: linear-gradient(135deg, #0a0a0f 0%, #111119 50%, #0d0d14 100%); }

    .stTextInput > div > div > input {
        background: rgba(255,255,255,0.04) !important;
        border: 1px solid rgba(255,255,255,0.08) !important;
        border-radius: 12px !important;
        color: #fff !important;
        height: 48px !important;
        font-size: 1rem !important;
    }
    .stTextInput > div > div > input:focus {
        border-color: rgba(38, 166, 154, 0.4) !important;
        box-shadow: 0 0 0 2px rgba(38, 166, 154, 0.1) !important;
    }

    .stButton > button {
        border-radius: 10px !important;
        font-weight: 600 !important;
        transition: all 0.15s ease !important;
        border: 1px solid rgba(255,255,255,0.1) !important;
        background: rgba(255,255,255,0.05) !important;
        color: #ccc !important;
    }
    .stButton > button:hover {
        background: rgba(255,255,255,0.1) !important;
        border-color: rgba(255,255,255,0.2) !important;
        color: #fff !important;
    }
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #26A69A, #1a8a7f) !important;
        border: none !important;
        color: #fff !important;
    }

    [data-testid="stMetric"] {
        background: rgba(255,255,255,0.03);
        border: 1px solid rgba(255,255,255,0.06);
        border-radius: 12px;
        padding: 16px;
    }

    hr { border-color: rgba(255,255,255,0.06) !important; margin: 24px 0 !important; }

    .badge-buy { background: rgba(38,166,154,0.15); color: #26A69A; padding: 4px 14px; border-radius: 20px; font-weight: 600; font-size: 0.8rem; }
    .badge-sell { background: rgba(239,83,80,0.15); color: #EF5350; padding: 4px 14px; border-radius: 20px; font-weight: 600; font-size: 0.8rem; }
    .badge-hold { background: rgba(255,167,38,0.12); color: #FFA726; padding: 4px 14px; border-radius: 20px; font-weight: 600; font-size: 0.8rem; }

    .disclaimer { color: #555; font-size: 0.72rem; text-align: center; margin-top: 48px; padding: 24px; border-top: 1px solid rgba(255,255,255,0.05); }

    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    header[data-testid="stHeader"] { background: transparent; }
</style>
""", unsafe_allow_html=True)

# ============================================================
# Header
# ============================================================
st.markdown("""
<div style="display:flex;align-items:center;gap:10px;margin-bottom:8px;">
    <span style="font-size:1.6rem;">⛵</span>
    <span style="font-size:1.5rem;font-weight:700;color:#fff;">StockLite</span>
    <span style="font-size:0.72rem;color:#666;background:rgba(255,255,255,0.04);padding:2px 10px;border-radius:10px;">轻舟</span>
</div>
""", unsafe_allow_html=True)

# ============================================================
# Login Gate
# ============================================================
if not is_logged_in():
    st.markdown("### 登录 StockLite")
    tab_login, tab_register = st.tabs(["登录", "注册"])

    with tab_login:
        login_user_input = st.text_input("用户名", key="login_username", placeholder="输入用户名")
        login_pwd = st.text_input("密码", type="password", key="login_password", placeholder="输入密码")
        if st.button("登录", type="primary", use_container_width=True, key="do_login"):
            success, msg, uid = login_user(login_user_input, login_pwd)
            if success:
                set_current_user(uid, login_user_input.strip())
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)

        # Forgot password
        with st.expander("🔐 忘记密码？"):
            st.caption("输入用户名提交重置请求，然后联系管理员提供验证码完成重置。")
            forgot_user = st.text_input("用户名", key="forgot_username", placeholder="输入你的用户名")
            if st.button("提交重置请求", key="submit_reset"):
                from core.auth import request_password_reset
                success, msg, code = request_password_reset(forgot_user)
                if success:
                    st.info(msg)
                    st.success(f"请将以下验证码发送给管理员：**{code}**")
                else:
                    st.info(msg)

    with tab_register:
        reg_user = st.text_input("用户名", key="reg_username", placeholder="2-30个字符")
        reg_pwd = st.text_input("密码", type="password", key="reg_password", placeholder="至少4位")
        reg_pwd2 = st.text_input("确认密码", type="password", key="reg_password2", placeholder="再次输入密码")
        if st.button("注册", type="primary", use_container_width=True, key="do_register"):
            if reg_pwd != reg_pwd2:
                st.error("两次密码不一致")
            else:
                success, msg, uid = register_user(reg_user, reg_pwd)
                if success:
                    set_current_user(uid, reg_user.strip())
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    st.divider()
    st.caption("注册即表示同意《服务条款》和《隐私政策》")
    st.stop()

# User is logged in
_user = get_current_user()
user_id_str = get_current_user_id_str()

st.markdown(
    f"<div style='display:flex;align-items:center;gap:10px;margin-bottom:12px;'>"
    f"<span style='color:#26A69A;font-size:0.82rem;'>👤 {_user['username']}</span>"
    f"</div>",
    unsafe_allow_html=True,
)

# Load watchlist count early for status bar
with get_db() as conn:
    watchlist_rows = conn.execute("SELECT * FROM watchlist ORDER BY added_at DESC").fetchall()

# Quick status row
st.markdown(
    f"<div style='display:flex;gap:20px;margin:0 0 12px;font-size:0.82rem;color:#888;'>"
    f"<span>{risk_emoji.get(risk_style, '')} {risk_labels.get(risk_style, '')}投资者</span>"
    f"<span>⭐ 自选 {len(watchlist_rows)} 只</span>"
    f"<span>💰 资金 {profile['capital']:,.0f} 元</span>"
    f"<span>📈 {profile.get('trade_style', '波段操作')}</span>"
    f"</div>",
    unsafe_allow_html=True,
)

if _demo_mode:
    st.info("💡 使用 Sina 财经实时数据。输入真实股票代码查看完整分析流程。")

# ============================================================
# Real-time status indicator
# ============================================================
render_auto_refresh(60)
render_health_indicator()

# ============================================================
# Onboarding Wizard (first-time users only)
# ============================================================
show_onboarding()

# Upgrade banner for free users
if not is_pro():
    bn1, bn2, bn3 = st.columns([6, 2, 2])
    with bn1:
        st.markdown(
            "🚀 **免费版** · 每日限看3只股票 · 仅热门选股 · "
            "[升级专业版](pages/08_upgrade.py) 解锁全市场5000+股票和AI深度分析"
        )
    with bn3:
        if st.button("🚀 升级专业版", key="upgrade_top", type="primary", use_container_width=True):
            st.switch_page("pages/08_upgrade.py")

# ============================================================
# Market Indices Bar
# ============================================================
@st.cache_data(ttl=60)
def load_indices():
    from data_sources.sina_finance import get_sina_realtime_indices
    return get_sina_realtime_indices()

idx_labels = {"sh000001": "上证", "sz399001": "深证", "hsi": "恒生", "ndx": "纳斯达克", "spx": "标普500"}
try:
    indices = load_indices()
    ic = st.columns(5)
    for i, (key, label) in enumerate(idx_labels.items()):
        d = indices.get(key, {})
        price = d.get("最新价")
        chg = d.get("涨跌幅")
        with ic[i]:
            if price:
                st.metric(label, f"{price:,.2f}", delta=f"{chg:+.2%}" if chg else None)
            else:
                st.metric(label, "--")
except Exception as e:
    log_error("home", "加载指数行情失败", e)

# Market breadth (A-share only)
@st.cache_data(ttl=120)
def get_market_breadth():
    from data_sources.a_share import get_a_share_stock_list, get_a_share_realtime
    a_list = get_a_share_stock_list()
    if len(a_list) <= 10:
        return None
    up_count, down_count = 0, 0
    for code, _ in a_list[:100]:
        try:
            rt = get_a_share_realtime(code)
            if not rt.empty:
                chg = rt.iloc[0].get("涨跌幅", 0)
                if chg and chg > 0:
                    up_count += 1
                elif chg and chg < 0:
                    down_count += 1
        except Exception as e:
            log_error("home", f"市场宽度-个股获取失败", e)
    if up_count + down_count == 0:
        return None
    return up_count, down_count, up_count + down_count

try:
    breadth = get_market_breadth()
    if breadth:
        up_count, down_count, total_sampled = breadth
        up_pct = up_count / total_sampled * 100
        breadth_color = "#26A69A" if up_pct >= 50 else "#EF5350"
        st.markdown(
            f"<div style='display:flex;align-items:center;gap:8px;margin:8px 0 16px;font-size:0.82rem;color:#999;'>"
            f"市场宽度 · 采样{total_sampled}只｜"
            f"<span style='color:{breadth_color};'>上涨 {up_count} ({up_pct:.0f}%)</span>｜"
            f"下跌 {down_count} ({100-up_pct:.0f}%)"
            f"</div>",
            unsafe_allow_html=True,
        )
except Exception as e:
    log_error("home", "市场宽度显示失败", e)

render_freshness_badge("指数行情", ttl_minutes=2)

# ============================================================
# Search Bar
# ============================================================
sc1, sc2, sc3 = st.columns([6, 1, 1])
with sc1:
    search_code = st.text_input(
        "搜索股票", placeholder="输入代码或名称 · 600519 / 00700 / AAPL / 茅台",
        key="main_search", label_visibility="collapsed"
    )
with sc2:
    search_clicked = st.button("🔍 查询", key="search_btn", width="stretch")
with sc3:
    if st.button("⛵ 选股器", width="stretch"):
        st.switch_page("pages/03_screener.py")

if search_clicked and search_code.strip():
    raw = search_code.strip()
    if is_valid_stock_code(raw):
        code = normalize_code(raw)
        market = detect_market(code)
    else:
        name_map = {
            "茅台": ("600519", "A股"), "腾讯": ("00700", "港股"),
            "苹果": ("AAPL", "美股"), "比亚迪": ("002594", "A股"),
            "宁德时代": ("300750", "A股"), "中芯国际": ("688981", "A股"),
            "阿里巴巴": ("BABA", "美股"), "特斯拉": ("TSLA", "美股"),
            "平安": ("601318", "A股"), "五粮液": ("000858", "A股"),
        }
        if raw in name_map:
            code, market = name_map[raw]
        else:
            st.warning("未识别该股票，请直接输入代码（如 600519）")
            st.stop()
    st.session_state.selected_stock = code
    st.session_state.selected_market = market
    st.switch_page("pages/02_stock_detail.py")

# Quick-access chips — dynamic from stock lists
st.caption("快速浏览")
from data_sources.stock_lists import get_all_popular_stocks
all_stocks = get_all_popular_stocks()
chips = []
for mkt in ["A股", "港股", "美股"]:
    for code, name in all_stocks.get(mkt, [])[:5]:
        chips.append((name, code, mkt))
chips = chips[:10]

chip_cols = st.columns(10)
for i, (label, pcode, pmarket) in enumerate(chips):
    with chip_cols[i]:
        if st.button(label, key=f"chip_{pcode}", width="stretch"):
            st.session_state.selected_stock = pcode
            st.session_state.selected_market = pmarket
            st.switch_page("pages/02_stock_detail.py")

st.divider()

# ============================================================
# Process watchlist signals (cached)
# ============================================================

if "watchlist_version" not in st.session_state:
    st.session_state.watchlist_version = 0

@st.cache_data(ttl=120)
def cached_watchlist_signals(_items_json: str, risk_style: str, _version: int):
    import json
    items = json.loads(_items_json)
    results = []
    for code, name, market in items:
        if market == "A股":
            rt = get_a_share_realtime(code)
        elif market == "港股":
            rt = get_hk_realtime(code)
        else:
            rt = get_us_realtime(code)

        price = rt.iloc[0].get("最新价") if not rt.empty else None
        pct_chg = rt.iloc[0].get("涨跌幅") if not rt.empty else None

        if market == "A股":
            kline = get_a_share_kline(code, count=120)
        elif market == "港股":
            kline = get_hk_kline(code, count=120)
        else:
            kline = get_us_kline(code, count=120)

        stars = compute_signal_stars(kline, risk_style) if not kline.empty else 0
        signal = "buy" if stars >= 3 else ("sell" if stars <= 1 else "hold")
        results.append({
            "code": code, "name": name, "market": market,
            "price": price, "pct_chg": pct_chg, "stars": stars, "signal": signal,
        })
    return results

import json
watchlist_items = [(r["code"], r["name"], r["market"]) for r in watchlist_rows]
items_json = json.dumps(watchlist_items, ensure_ascii=False)
watchlist_data = cached_watchlist_signals(items_json, risk_style, st.session_state.watchlist_version)

buy_count = sum(1 for d in watchlist_data if d["signal"] == "buy")
sell_count = sum(1 for d in watchlist_data if d["signal"] == "sell")

# Check price alerts against current watchlist prices
if is_pro():
    try:
        from core.price_alerts import check_all_user_alerts
        uid_str = get_current_user_id_str()
        # Build price map from watchlist data
        price_map = {}
        for d in watchlist_data:
            price_map[d["code"]] = {
                "price": d.get("price", d.get("realtime_price", 0)),
                "name": d["name"],
                "market": d["market"]
            }
        triggered = check_all_user_alerts(uid_str, price_map)
        if triggered:
            st.warning(
                "🔔 **价格预警触发！** "
                + " | ".join(
                    f"{a['name']}({a['code']}) {'突破' if a['direction']=='above' else '跌破'} "
                    f"{a['target_price']}元（当前 {a.get('current_price', '?')}元）"
                    for a in triggered
                )
            )
    except Exception as e:
        log_warning("home", f"预警检查失败: {e}")

# Sim P&L
with get_db() as conn:
    trades = conn.execute("SELECT * FROM sim_trades ORDER BY created_at DESC").fetchall()
total_buy = sum(t["amount"] for t in trades if t["trade_type"] == "buy")
total_sell = sum(t["amount"] for t in trades if t["trade_type"] == "sell")
total_pnl = total_sell - total_buy
total_pnl_pct = (total_pnl / total_buy * 100) if total_buy > 0 else 0

# ============================================================
# Today's Overview
# ============================================================
st.subheader("📊 今日概览")
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.metric("买入信号", f"{buy_count} 只")
with c2:
    st.metric("卖出信号", f"{sell_count} 只")
with c3:
    st.metric("风险模式", f"{risk_emoji.get(risk_style, '')} {risk_labels.get(risk_style, '')}")
with c4:
    st.metric("模拟盈亏", f"{total_pnl:+.0f}元", delta=f"{total_pnl_pct:+.1f}%")

# Portfolio summary (if trades exist)
if trades:
    st.divider()
    buy_trades = [t for t in trades if t["trade_type"] == "buy"]
    sell_trades = [t for t in trades if t["trade_type"] == "sell"]
    win_trades = [
        s for s in sell_trades
        if any(b["code"] == s["code"] and b["price"] < s["price"] for b in buy_trades)
    ]
    win_rate = len(win_trades) / len(sell_trades) * 100 if sell_trades else 0

    st.subheader("💼 模拟持仓总结")
    pc1, pc2, pc3, pc4, pc5 = st.columns(5)
    with pc1:
        st.metric("累计交易", f"{len(trades)} 笔")
    with pc2:
        st.metric("买入总额", f"{total_buy:,.0f}元")
    with pc3:
        st.metric("卖出总额", f"{total_sell:,.0f}元")
    with pc4:
        pnl_color = "normal" if total_pnl >= 0 else "inverse"
        st.metric("净盈亏", f"{total_pnl:+,.0f}元", delta=f"{total_pnl_pct:+.1f}%", delta_color=pnl_color)
    with pc5:
        st.metric("胜率", f"{win_rate:.0f}%" if sell_trades else "--")

st.divider()

# ============================================================
# Watchlist
# ============================================================
st.subheader("自选股")
render_freshness_badge("自选股", ttl_minutes=2)

if not watchlist_data:
    st.info("暂无自选股，去选股器添加你关注的股票吧")
else:
    for data in watchlist_data:
        c1, c2, c3, c4, c5 = st.columns([2.5, 1.5, 1.5, 1.5, 1])
        with c1:
            st.markdown(f"**{data['name']}**  `{data['code']}`")
        with c2:
            sym = get_currency_symbol(data.get('market', 'A股'))
            st.markdown(f"{sym}{fmt_price(data['price'])}")
        with c3:
            if data["pct_chg"] is not None:
                color = pct_color(data["pct_chg"])
                emoji = up_down_emoji(data["pct_chg"])
                st.markdown(f"<span style='color:{color};font-weight:500;'>{emoji} {fmt_pct(data['pct_chg'])}</span>", unsafe_allow_html=True)
            else:
                st.write("--")
        with c4:
            st.write("⭐" * data["stars"] + "☆" * (5 - data["stars"]))
        with c5:
            if data["signal"] == "buy":
                st.markdown('<span class="badge-buy">买入</span>', unsafe_allow_html=True)
            elif data["signal"] == "sell":
                st.markdown('<span class="badge-sell">卖出</span>', unsafe_allow_html=True)
            else:
                st.markdown('<span class="badge-hold">观望</span>', unsafe_allow_html=True)

st.divider()

# ============================================================
# Opportunity Scanner — Multi-Market
# ============================================================
st.subheader(f"机会扫描 · {risk_labels.get(risk_style, '')}风格")
render_freshness_badge("机会扫描", ttl_minutes=5)

from data_sources.stock_lists import get_full_stock_pool

klines = {"A股": get_a_share_kline, "港股": get_hk_kline, "美股": get_us_kline}
rts = {"A股": get_a_share_realtime, "港股": get_hk_realtime, "美股": get_us_realtime}


@st.cache_data(ttl=300)
def scan_opportunities_cache(risk_key: str, is_pro_user: bool):
    from core.persistent_cache import load_persistent, save_persistent

    cache_key = f"opp_scan:{risk_key}:{is_pro_user}"
    cached, expired = load_persistent(cache_key)
    if cached is not None and not expired:
        return cached

    import random
    rng = random.Random(hash(risk_key) + 42)
    results = []
    max_per_market = 500 if is_pro_user else 30
    for mkt in ["A股", "港股", "美股"]:
        try:
            pool = get_full_stock_pool(mkt)
            if len(pool) > max_per_market:
                pool = rng.sample(pool, max_per_market)
            for code, name in pool:
                try:
                    kline = klines[mkt](code, count=120)
                    if kline.empty:
                        continue
                    stars = compute_signal_stars(kline, risk_key)
                    if stars >= 4:
                        rt = rts[mkt](code)
                        price = rt.iloc[0].get("最新价") if not rt.empty else None
                        sym = get_currency_symbol(mkt)
                        results.append({
                            "code": code, "name": name, "mkt": mkt,
                            "stars": stars, "price": price, "sym": sym,
                        })
                except Exception:
                    continue
        except Exception as e:
            log_error("home", f"机会扫描-{mkt}市场失败", e)
            continue
    results.sort(key=lambda x: x["stars"], reverse=True)
    save_persistent(cache_key, results, ttl=600)
    return results


try:
    with st.spinner("正在扫描多市场机会信号..."):
        all_opps = scan_opportunities_cache(risk_style, is_pro())
    max_opp = 2 if not is_pro() else 30
    opp_found = 0
    for r in all_opps:
        if opp_found >= max_opp:
            break
        cc1, cc2, cc3 = st.columns([4, 1.5, 1])
        with cc1:
            st.markdown(f"**{r['name']}**  `{r['code']}` ({r['mkt']}) — 多指标共振信号")
        with cc2:
            st.markdown(f"{'⭐' * r['stars']}  {r['sym']}{fmt_price(r['price'])}")
        with cc3:
            if st.button("查看", key=f"opp_{r['mkt']}_{r['code']}", width="stretch"):
                st.session_state.selected_stock = r['code']
                st.session_state.selected_market = r['mkt']
                st.switch_page("pages/02_stock_detail.py")
        opp_found += 1

    if opp_found == 0:
        st.info("当前暂无符合你风格的机会信号，稍后再来看看")
    elif not is_pro() and opp_found >= 2:
        st.info(f"🚀 **免费版仅展示{opp_found}条**。[升级专业版](/pages/08_upgrade.py) 解锁更多机会")
except Exception as e:
    log_error("home", "机会扫描模块失败", e)
    st.info("机会扫描模块暂不可用")

# ============================================================
# Footer
# ============================================================
render_trust_strip()
st.markdown(
    '<div class="disclaimer">⛵ StockLite 轻舟 · AI 技术分析仅供参考 · 股市有风险，投资需谨慎 · 加密传输 · 7天无理由退款</div>',
    unsafe_allow_html=True,
)

# ============================================================
# Mobile Bottom Navigation
# ============================================================
render_mobile_nav()
render_mobile_nav_bar(current="home")
