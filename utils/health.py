"""数据源健康检查 — 快速探测上游 API 是否可达"""
import time
import requests
from utils.logger import log_warning

_cache = {"ts": 0, "status": {}, "all_ok": True}


def check_data_sources() -> dict:
    """检查各数据源可达性。缓存60秒。返回 {source: bool, 'all_ok': bool}"""
    global _cache
    now = time.time()
    if now - _cache["ts"] < 60:
        return _cache

    results = {}
    session = requests.Session()
    session.trust_env = False

    # Sina Finance (used for A/HK/US realtime + kline)
    try:
        r = session.get("https://hq.sinajs.cn/list=sh600519", timeout=5)
        results["sina"] = r.status_code < 500
    except Exception:
        results["sina"] = False

    # Eastmoney (used by akshare for A-share)
    try:
        r = session.get("https://push2his.eastmoney.com", timeout=5)
        results["eastmoney"] = r.status_code < 500
    except Exception:
        results["eastmoney"] = False

    # Yahoo Finance (used for US)
    try:
        r = session.get("https://finance.yahoo.com", timeout=5)
        results["yahoo"] = r.status_code < 500
    except Exception:
        results["yahoo"] = False

    all_ok = all(results.values())

    if not all_ok:
        failed = [k for k, v in results.items() if not v]
        log_warning("health", f"数据源不可用: {failed}")

    _cache = {"ts": now, "status": results, "all_ok": all_ok}
    return _cache


def render_health_indicator():
    """在 UI 中渲染数据源状态指示器"""
    import streamlit as st
    health = check_data_sources()

    if health["all_ok"]:
        color = "#26A69A"
        text = "数据源正常"
    else:
        failed = [k for k, v in health["status"].items() if not v]
        failed_count = len(failed)
        color = "#EF5350" if failed_count >= 2 else "#FFA726"
        text = f"部分数据源离线({','.join(failed)})"

    st.markdown(f"""
    <div style="display:inline-flex;align-items:center;gap:5px;font-size:0.7rem;color:{color};">
        <div style="width:6px;height:6px;border-radius:50%;background:{color};display:inline-block;"></div>
        {text}
    </div>
    """, unsafe_allow_html=True)
