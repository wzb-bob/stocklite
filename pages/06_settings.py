# pages/06_settings.py
import streamlit as st
from core.database import get_db
from core.profile import get_profile, save_profile
from core.cache import invalidate_cache

st.set_page_config(page_title="StockLite · 设置", page_icon="⚙️", layout="wide")
st.title("⚙️ 设置")

profile = get_profile()

tab1, tab2, tab3 = st.tabs(["个人信息", "数据源", "关于"])

with tab1:
    st.subheader("投资画像")
    experience = st.selectbox("投资经验", ["刚入门", "1-3年", "3年以上"],
                              index=["刚入门", "1-3年", "3年以上"].index(profile.get("experience", "刚入门")))
    time_budget = st.selectbox("每日看盘时间", ["<30分钟", "30分-2小时", "全天候"],
                               index=["<30分钟", "30分-2小时", "全天候"].index(profile.get("time_budget", "<30分钟")))
    current_mkts = profile["markets"].split(",") if profile["markets"] else ["A股"]
    markets = st.multiselect("关注市场", ["A股", "港股", "美股"],
                             default=[m for m in current_mkts if m in ["A股", "港股", "美股"]])

    risk_labels = {"conservative": "🛡️ 稳健型", "balanced": "⚖️ 平衡型", "aggressive": "🔥 激进型"}
    risk_style = st.selectbox("风险偏好", list(risk_labels.keys()), format_func=lambda x: risk_labels[x],
                              index=list(risk_labels.keys()).index(profile.get("risk_style", "balanced")))

    capital = st.number_input("当前可投资金（元）", value=float(profile.get("capital", 0)), step=1000.0)

    trade_styles = ["定投长持", "波段操作", "短线快进快出"]
    current_style = profile.get("trade_style", "波段操作")
    style_idx = trade_styles.index(current_style) if current_style in trade_styles else 1
    trade_style = st.selectbox("操作风格", trade_styles, index=style_idx)

    brokers = ["暂不设置", "同花顺", "东方财富", "富途牛牛", "华泰涨乐", "老虎证券"]
    broker_map = {"": "暂不设置", "ths": "同花顺", "eastmoney": "东方财富", "futunn": "富途牛牛", "huatai": "华泰涨乐", "tiger": "老虎证券"}
    current_broker = broker_map.get(profile.get("broker", ""), "暂不设置")
    broker = st.selectbox("常用券商", brokers, index=brokers.index(current_broker) if current_broker in brokers else 0)
    broker_key_map = {v: k for k, v in broker_map.items()}

    if st.button("💾 保存设置", type="primary", use_container_width=True):
        save_profile(experience=experience, time_budget=time_budget, markets=",".join(markets),
                     risk_style=risk_style, capital=capital, trade_style=trade_style,
                     broker=broker_key_map.get(broker, ""))
        st.success("设置已保存")
        st.rerun()

    if st.button("🔄 重新开始引导", use_container_width=True):
        conn = get_db()
        conn.execute("UPDATE profile SET onboarded = 0 WHERE id = 1")
        conn.commit()
        conn.close()
        st.session_state.clear()
        st.switch_page("app.py")

with tab2:
    st.subheader("数据源配置")
    st.markdown("**当前：** A股=Sina+akshare | 港股=Sina+akshare | 美股=Sina+yfinance（全免费）")
    st.text_input("Tushare Token（可选）", type="password", key="tushare")
    st.text_input("AI 舆情 API Key（V2功能）", type="password", key="llm_key")
    if st.button("🗑️ 清除数据缓存", use_container_width=True):
        invalidate_cache()
        st.success("缓存已清除")

with tab3:
    st.subheader("关于 StockLite 轻舟")
    st.markdown("""
    **轻舟已过万重山** — 帮用户穿越信息冗余，直达决策。

    - **版本**: V1.0.0 MVP
    - **技术栈**: Python · Streamlit · akshare · yfinance · pandas_ta · Plotly
    - **免责声明**: 所有信号仅供参考，不构成投资建议

    **V2 规划：** 后台数据刷新 + 价格提醒 · AI舆情 · 完整回测引擎 · 通知
    **V3 规划：** 多用户系统 · 社区 · 微信小程序 · 付费数据源
    """)
