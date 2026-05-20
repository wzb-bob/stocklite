"""Reusable UI components — mobile nav, trust badges, auto-refresh."""
import streamlit as st


def render_mobile_nav():
    """Fixed bottom navigation bar for mobile screens."""
    st.markdown("""
    <style>
        @media (max-width: 768px) {
            .mobile-nav {
                position: fixed;
                bottom: 0;
                left: 0;
                right: 0;
                z-index: 9999;
                background: rgba(10,10,15,0.95);
                backdrop-filter: blur(20px);
                -webkit-backdrop-filter: blur(20px);
                border-top: 1px solid rgba(255,255,255,0.06);
                display: flex;
                justify-content: space-around;
                padding: 8px 4px;
                padding-bottom: max(8px, env(safe-area-inset-bottom));
            }
            .mobile-nav-item {
                text-align: center;
                color: #666;
                font-size: 0.65rem;
                text-decoration: none !important;
                padding: 4px 8px;
                border-radius: 8px;
                transition: all 0.15s ease;
                flex: 1;
                max-width: 72px;
                display: flex;
                flex-direction: column;
                align-items: center;
                cursor: pointer;
            }
            .mobile-nav-item .icon {
                font-size: 1.2rem;
                display: block;
                margin-bottom: 2px;
            }
            .mobile-nav-item.here {
                color: #26A69A;
            }
            .mobile-nav-spacer {
                height: 70px;
                display: none;
            }
            @media (max-width: 768px) {
                .mobile-nav-spacer {
                    display: block;
                }
            }
        }
        @media (min-width: 769px) {
            .mobile-nav { display: none; }
            .mobile-nav-spacer { display: none; }
        }
    </style>
    """, unsafe_allow_html=True)


def render_mobile_nav_bar(current: str = "home"):
    """Render the actual nav bar HTML. current: home|screener|news|ai|settings|upgrade|orders"""
    items = [
        ("home", "⛵", "首页", "/"),
        ("screener", "🔍", "选股", "/pages/03_screener"),
        ("news", "📡", "情报", "/pages/04_news"),
        ("ai", "🤖", "AI投顾", "/pages/09_ai_chat"),
        ("settings", "⚙️", "设置", "/pages/06_settings"),
    ]
    links = []
    for key, icon, label, href in items:
        cls = "mobile-nav-item here" if key == current else "mobile-nav-item"
        links.append(
            f'<a href="{href}" target="_self" class="{cls}">'
            f'<span class="icon">{icon}</span>{label}</a>'
        )
    st.markdown(
        '<div class="mobile-nav-spacer"></div>'
        '<div class="mobile-nav">' + "".join(links) + '</div>',
        unsafe_allow_html=True
    )


def render_auto_refresh(interval_seconds: int = 60):
    """Auto-refresh countdown timer — shows real-time feel."""
    st.markdown(f"""
    <style>
        .auto-refresh-badge {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: rgba(38,166,154,0.08);
            border: 1px solid rgba(38,166,154,0.15);
            border-radius: 16px;
            padding: 4px 12px;
            font-size: 0.72rem;
            color: #26A69A;
        }}
        .auto-refresh-dot {{
            width: 6px;
            height: 6px;
            border-radius: 50%;
            background: #26A69A;
            animation: pulse 2s ease-in-out infinite;
        }}
        @keyframes pulse {{
            0%, 100% {{ opacity: 1; }}
            50% {{ opacity: 0.3; }}
        }}
    </style>
    <div class="auto-refresh-badge">
        <div class="auto-refresh-dot"></div>
        实时数据 · {interval_seconds}s 自动刷新
    </div>
    <meta http-equiv="refresh" content="{interval_seconds}">
    """, unsafe_allow_html=True)


def render_trust_strip():
    """Horizontal trust signal strip for payment/upgrade pages."""
    st.markdown("""
    <style>
        .trust-strip {
            display: flex;
            justify-content: center;
            gap: 32px;
            padding: 16px 0;
            flex-wrap: wrap;
        }
        .trust-item {
            display: flex;
            align-items: center;
            gap: 6px;
            color: #888;
            font-size: 0.78rem;
        }
        .trust-item .icon {
            font-size: 1.1rem;
        }
    </style>
    <div class="trust-strip">
        <div class="trust-item"><span class="icon">🔒</span> 加密传输</div>
        <div class="trust-item"><span class="icon">🛡️</span> 隐私保护</div>
        <div class="trust-item"><span class="icon">🔄</span> 7天无理由退款</div>
        <div class="trust-item"><span class="icon">⚡</span> 即时激活</div>
    </div>
    """, unsafe_allow_html=True)


def render_freshness_badge(label: str, ttl_minutes: int = 5):
    """显示数据新鲜度标签。label: 数据名称, ttl_minutes: 缓存时长（分钟）"""
    from datetime import datetime
    now = datetime.now().strftime("%H:%M:%S")
    st.markdown(
        f"<span style='color:#555;font-size:0.7rem;'>"
        f"🕐 {label}更新于 {now} · 缓存{ttl_minutes}分钟"
        f"</span>",
        unsafe_allow_html=True,
    )


def render_pro_upsell(feature_name: str, page: str = "pages/08_upgrade.py"):
    """Standardized upgrade prompt widget."""
    st.warning(f"🔒 **{feature_name}** 为专业版功能")
    col_u1, col_u2 = st.columns([2, 1])
    with col_u1:
        st.info("🚀 升级专业版解锁全部功能：无限查看 · 全市场选股 · AI深度分析 · 策略回测 · 价格预警")
    with col_u2:
        if st.button("🚀 立即升级", type="primary", use_container_width=True):
            st.switch_page(page)
