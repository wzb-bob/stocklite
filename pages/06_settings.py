# pages/06_settings.py
import streamlit as st
from core.database import get_db
from core.profile import get_profile, save_profile
from core.cache import invalidate_cache
from core.auth import get_current_user, is_logged_in
from utils.logger import log_info

st.set_page_config(page_title="StockLite · 设置", page_icon="⚙️", layout="wide")

if not is_logged_in():
    st.warning("请先登录")
    st.stop()

st.title("⚙️ 设置")

profile = get_profile()

tab1, tab2, tab3, tab4, tab5 = st.tabs(["个人信息", "数据源", "意见反馈", "关于", "账户安全"])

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
    from core.llm import is_ai_available
    if is_ai_available():
        from config import AI_MODEL
        st.markdown(f"**AI投顾：** Claude API（{AI_MODEL}）+ 实时数据驱动的智能分析")
    else:
        st.markdown("**AI投顾：** 基于规则引擎+实时数据驱动的智能分析（配置 ANTHROPIC_API_KEY 解锁 Claude AI）")
    st.text_input("Tushare Token（可选）", type="password", key="tushare")
    st.text_input("LLM API Key（可选，增强AI投顾）", type="password", key="llm_key")
    if st.button("🗑️ 清除数据缓存", use_container_width=True):
        invalidate_cache()
        st.success("缓存已清除")

with tab3:
    st.subheader("意见反馈")
    st.caption("你的建议帮助我们改进产品。遇到 bug 或有功能需求，欢迎告诉我们。")

    user = get_current_user()
    username = user["username"] if user else "匿名用户"

    feedback_text = st.text_area("反馈内容", placeholder="描述你遇到的问题，或建议的新功能...", height=120, key="feedback_input")
    contact = st.text_input("联系方式（选填）", placeholder="微信号/邮箱，方便我们回复你", key="feedback_contact")

    if st.button("提交反馈", type="primary", use_container_width=True, key="submit_feedback"):
        if not feedback_text.strip():
            st.error("请输入反馈内容")
        else:
            try:
                conn = get_db()
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS feedbacks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT,
                        content TEXT NOT NULL,
                        contact TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                conn.execute(
                    "INSERT INTO feedbacks (username, content, contact) VALUES (?, ?, ?)",
                    (username, feedback_text.strip(), contact.strip() if contact else None),
                )
                conn.commit()
                conn.close()
                log_info("feedback", f"用户 {username} 提交反馈: {feedback_text[:50]}...")
                st.success("感谢你的反馈！我们会认真对待每一条建议。")
            except Exception as e:
                st.error(f"提交失败，请稍后重试: {e}")

with tab4:
    st.subheader("关于 StockLite 轻舟")
    st.markdown("""
    **轻舟已过万重山** — 帮用户穿越信息冗余，直达决策。

    - **版本**: V1.5.0 Alpha
    - **技术栈**: Python · Streamlit · akshare · yfinance · pandas_ta · Plotly · Docker
    - **数据来源**: 新浪财经 + akshare + yfinance（全免费）
    - **免责声明**: 所有信号仅供参考，不构成投资建议

    **已上线功能：**
    - AI 智能投顾 · AI 新闻解读 · 三市场选股
    - 全市场5000+股票 · 模拟交易 · 付费会员系统

    **V2 规划：** 微信支付自动激活 · 价格预警推送 · LLM深度集成
    **V3 规划：** 多用户系统 · 微信小程序 · 量化策略编辑器
    """)

with tab5:
    st.subheader("修改密码")
    st.caption("建议使用至少8位包含字母和数字的密码")

    old_pwd = st.text_input("当前密码", type="password", key="change_old_pwd")
    new_pwd = st.text_input("新密码", type="password", key="change_new_pwd")
    confirm_new = st.text_input("确认新密码", type="password", key="change_confirm_pwd")

    if st.button("更新密码", type="primary", use_container_width=True, key="do_change_pwd"):
        if not old_pwd:
            st.error("请输入当前密码")
        elif not new_pwd or len(new_pwd) < 4:
            st.error("新密码至少4位")
        elif new_pwd != confirm_new:
            st.error("两次新密码不一致")
        elif old_pwd == new_pwd:
            st.error("新密码不能与当前密码相同")
        else:
            from core.auth import login_user, get_current_user
            user = get_current_user()
            if not user:
                st.error("请先登录")
            else:
                # Verify old password
                success, msg, _ = login_user(user["username"], old_pwd)
                if not success:
                    st.error("当前密码错误")
                else:
                    # Update password
                    import hashlib, os
                    salt = os.urandom(32)
                    dk = hashlib.pbkdf2_hmac("sha256", new_pwd.encode("utf-8"), salt, 100000)
                    store = f"{salt.hex()}:{dk.hex()}"
                    conn = get_db()
                    conn.execute(
                        "UPDATE users SET password_hash = ? WHERE username = ?",
                        (store, user["username"]),
                    )
                    conn.commit()
                    conn.close()
                    st.success("密码已更新，下次登录时使用新密码")
