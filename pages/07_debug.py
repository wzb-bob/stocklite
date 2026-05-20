"""Debug page — minimal stock detail"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from data_sources.a_share import get_a_share_kline, get_a_share_realtime
from data_sources.hk_share import get_hk_realtime, get_hk_kline
from data_sources.us_share import get_us_realtime, get_us_kline
from utils.indicators import compute_all_indicators
from core.auth import is_logged_in
from utils.validators import detect_market, normalize_code
from utils.formatters import get_currency_symbol

if not is_logged_in():
    st.warning("请先登录")
    st.stop()

code = st.text_input("输入股票代码", placeholder="600519", value=st.session_state.get("selected_stock", "") or "")

if code:
    code = normalize_code(code)
    market = detect_market(code)
    
    if market == "未知":
        st.warning("无效代码")
        st.stop()

    st.title(f"📈 {code} ({market})")

    # Fetch data based on market
    if market == "A股":
        kline = get_a_share_kline(code, count=250)
        rt = get_a_share_realtime(code)
    elif market == "港股":
        kline = get_hk_kline(code, count=250)
        rt = get_hk_realtime(code)
    else:
        kline = get_us_kline(code, count=250)
        rt = get_us_realtime(code)
    
    st.write(f"K线数据: {len(kline)} 行")
    st.write(f"实时数据: {'有' if not rt.empty else '无'}")
    
    if kline.empty:
        st.error("无K线数据")
        st.stop()
    
    # Price
    current_price = None
    if not rt.empty:
        for col in ["最新价", "price", "close"]:
            val = rt.iloc[0].get(col)
            if val is not None and not (isinstance(val, float) and pd.isna(val)):
                current_price = float(val)
                break
    if current_price is None:
        for col in ["收盘", "close", "最新价"]:
            if col in kline.columns:
                val = kline[col].iloc[-1]
                if val is not None and pd.notna(val):
                    current_price = float(val)
                    break
    
    sym = get_currency_symbol(market) if market != "未知" else "¥"
    st.metric("当前价格", f"{sym}{current_price:.2f}" if current_price else "无")
    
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
    
    st.write(f"列: {df.columns.tolist()}")
    
    # Compute indicators
    ind = compute_all_indicators(df)
    st.write(f"指标: {list(ind.keys())}")
    
    # Build chart
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True,
        vertical_spacing=0.05, row_heights=[0.5, 0.25, 0.25])
    
    x_vals = list(range(len(df)))
    
    fig.add_trace(go.Candlestick(x=x_vals, open=df["open"], high=df["high"],
        low=df["low"], close=df["close"], name="K线",
        increasing_line_color="#26A69A", decreasing_line_color="#EF5350"), row=1, col=1)
    
    if "ma5" in ind:
        fig.add_trace(go.Scatter(x=x_vals, y=ind["ma5"], name="MA5",
            line=dict(color="#FFA726", width=1)), row=1, col=1)
    
    close_vals = df["close"]
    open_vals = df["open"]
    vol_colors = ["#26A69A" if close_vals.iloc[i] >= open_vals.iloc[i] else "#EF5350"
        for i in range(len(df))]
    fig.add_trace(go.Bar(x=x_vals, y=df.get("volume", [0]*len(df)),
        name="量", marker_color=vol_colors, showlegend=False), row=2, col=1)
    
    if "macd" in ind and "macd_signal" in ind and "macd_hist" in ind:
        macd_hist = ind["macd_hist"].values
        hist_colors = ["#26A69A" if v >= 0 else "#EF5350" for v in macd_hist]
        fig.add_trace(go.Bar(x=x_vals, y=macd_hist, name="MACD柱",
            marker_color=hist_colors, showlegend=False), row=3, col=1)
        fig.add_trace(go.Scatter(x=x_vals, y=ind["macd"].values, name="MACD",
            line=dict(color="#FFA726", width=1)), row=3, col=1)
        fig.add_trace(go.Scatter(x=x_vals, y=ind["macd_signal"].values, name="Signal",
            line=dict(color="#42A5F5", width=1)), row=3, col=1)
    
    fig.update_layout(template="plotly_dark", height=600,
        margin=dict(l=0, r=0, t=20, b=0),
        paper_bgcolor="#0E1117", plot_bgcolor="#0E1117")
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(showgrid=False)
    
    st.plotly_chart(fig, use_container_width=True)
    st.success("✅ K线图已渲染")
else:
    st.info("请输入股票代码查看K线图")
