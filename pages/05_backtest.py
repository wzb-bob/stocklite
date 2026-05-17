# pages/05_backtest.py
import streamlit as st
from collections import defaultdict
from core.database import get_db
from utils.formatters import fmt_price, fmt_amount, get_currency_symbol

st.set_page_config(page_title="StockLite · 复盘", page_icon="📋", layout="wide")
st.title("📋 模拟交易记录")

conn = get_db()
try:
    trades = conn.execute("SELECT * FROM sim_trades ORDER BY created_at DESC LIMIT 100").fetchall()
finally:
    conn.close()

if not trades:
    st.info("还没有模拟交易记录。去个股详情页进行模拟买卖来记录你的判断！")
    st.stop()

total_buy = sum(t["amount"] for t in trades if t["trade_type"] == "buy")
total_sell = sum(t["amount"] for t in trades if t["trade_type"] == "sell")
total_pnl = total_sell - total_buy

# Win rate approximation: match sells to buys per stock
stock_trades = defaultdict(list)
for t in trades:
    stock_trades[t["code"]].append(t)
wins, closed = 0, 0
for code, tlist in stock_trades.items():
    buys = [t for t in tlist if t["trade_type"] == "buy"]
    sells = [t for t in tlist if t["trade_type"] == "sell"]
    for i, s in enumerate(sells):
        if i < len(buys) and s["price"] > buys[i]["price"]:
            wins += 1
        closed += 1
win_rate = (wins / closed * 100) if closed > 0 else 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("总交易", len(trades))
col2.metric("买入", sum(1 for t in trades if t["trade_type"] == "buy"))
col3.metric("累计盈亏", f"{total_pnl:+.2f} 元")
col4.metric("模拟胜率", f"{win_rate:.1f}%" if closed > 0 else "--")

st.divider()

st.subheader("⚙️ 策略回测")
st.info("**V2 将支持完整策略回测：** 5个经典策略模板 · 收益曲线 · 最大回撤 · 夏普比率 · 自动导入模拟交易记录")

st.divider()
st.subheader("📜 交易历史")
for t in trades:
    emoji = "🔴 买入" if t["trade_type"] == "buy" else "🟢 卖出"
    color = "#EF5350" if t["trade_type"] == "buy" else "#26A69A"
    sym = get_currency_symbol(t.get('market', 'A股'))
    st.markdown(
        f"<span style='color:{color}'>{emoji}</span> **{t['name']}** ({t['code']}) · "
        f"{sym}{fmt_price(t['price'])} × {t['quantity']}股 = {sym}{fmt_amount(t['amount'])} · "
        f"信号{'⭐' * (t['signal_stars'] or 0)} · {str(t['created_at'])[:19] if t['created_at'] else ''}",
        unsafe_allow_html=True,
    )
