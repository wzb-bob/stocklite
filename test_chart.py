import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np

st.set_page_config(page_title="Chart Test", layout="wide")
st.title("K线图测试")

# Generate simple test data
np.random.seed(42)
dates = pd.date_range(end=pd.Timestamp.now(), periods=100, freq="B")
close = 100 * np.cumprod(1 + np.random.normal(0.0003, 0.02, 100))
open_p = close * (1 + np.random.normal(0, 0.005, 100))
high = np.maximum(open_p, close) * (1 + abs(np.random.normal(0, 0.008, 100)))
low = np.minimum(open_p, close) * (1 - abs(np.random.normal(0, 0.008, 100)))
volume = np.random.randint(1000000, 20000000, 100)

df = pd.DataFrame({"open": open_p, "high": high, "low": low, "close": close, "volume": volume})

fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.05, row_heights=[0.5, 0.25, 0.25])
x = list(range(len(df)))

fig.add_trace(go.Candlestick(x=x, open=df["open"], high=df["high"], low=df["low"], close=df["close"],
    name="K线", increasing_line_color="#26A69A", decreasing_line_color="#EF5350"), row=1, col=1)

colors = ["#26A69A" if df["close"].iloc[i] >= df["open"].iloc[i] else "#EF5350" for i in range(len(df))]
fig.add_trace(go.Bar(x=x, y=df["volume"], name="量", marker_color=colors, showlegend=False), row=2, col=1)

fig.update_layout(template="plotly_dark", height=600, margin=dict(l=0,r=0,t=20,b=0),
    paper_bgcolor="#0E1117", plot_bgcolor="#0E1117")
fig.update_xaxes(showgrid=False)
fig.update_yaxes(showgrid=False)

st.plotly_chart(fig, use_container_width=True)
st.success("如果看到K线图，说明Plotly正常工作！")
