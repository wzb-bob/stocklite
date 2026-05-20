# StockLite · 轻舟股票分析

> "轻舟已过万重山" — 帮用户穿越信息冗余，直达决策。

## 项目状态

**当前阶段**: V1 开发中，Task 1-5/12 已完成（子代理驱动开发模式）
**最后会话**: `b0e49d2c-b626-4948-bc2f-4d4e7271052e` (May 19, 2026)
**技术栈**: Streamlit + akshare/yfinance + SQLite + pandas_ta + plotly

## 已完成的 Tasks

| # | 任务 | 状态 |
|---|------|------|
| 1 | 项目脚手架 (requirements, config, dark theme) | DONE |
| 2 | 数据库层 (SQLite 4表: profile/watchlist/cache/sim_trades) | DONE |
| 3 | 数据缓存层 (get_or_fetch + TTL) | DONE |
| 4 | 工具函数 (validators, formatters) | DONE |
| 5 | 数据源 (A股akshare + 港股 + 美股yfinance) | DONE |

## 待完成的 Tasks

| # | 任务 |
|---|------|
| 6 | 用户画像 (profile读写) |
| 7 | 指标+信号引擎 (MACD/RSI/KDJ/布林带 + 0-5星评分) |
| 8 | 深链+引导页 (券商URL生成 + 5步引导) |
| 9 | 首页仪表盘 (三卡概览 + 自选列表 + 今日机会) |
| 10 | 个股详情页 (K线 + 指标 + 决策面板 + 交易弹窗) |
| 11 | 其余页面 (选股器/舆情/复盘/设置) |
| 12 | 集成测试 + README |

## 核心设计决策

- **方案**: 纯 Streamlit 一体化应用（方案A），MVP 阶段
- **目标用户**: 自己 + 小圈子朋友
- **市场**: A股 + 港股 + 美股
- **数据源**: 先用免费接口(akshare/新浪)，预留付费接口
- **用户引导**: 4步引导（经验→市场→风险→资金+风格），自动调整所有参数
- **直达交易**: URL Scheme + 剪贴板双保险，深链失败自动降级
- **风险画像**: 稳健型/平衡型/激进型，影响选股、止损、信号灵敏度
- **开发模式**: 子代理驱动 (subagent-driven)，每任务 → spec审查 → 代码质量审查

## 已知待修复

- `core/cache.py`: get_or_fetch 和 invalidate_cache 缺少 try/finally 连接关闭
- `core/database.py`: get_db() 建议加 check_same_thread=False 防 Streamlit 多线程问题

## 运行方式

```bash
pip install -r requirements.txt
streamlit run app.py
```
