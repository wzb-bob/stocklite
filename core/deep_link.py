# core/deep_link.py
"""One-click trade: URL Scheme deep links → clipboard fallback → guidance."""
from config import BROKER_SCHEMES

TRADE_CLIPBOARD_TEMPLATE = """股票：{name}（{code}）
建议买入价：{price} 元
建议数量：{quantity} 股
预估金额：{amount} 元
止损价：{stop_loss} 元
止盈价：{take_profit} 元
———————————————
以上数据来自 StockLite，仅供参考"""


def generate_trade_clipboard(code, name, price, quantity, amount, stop_loss, take_profit) -> str:
    return TRADE_CLIPBOARD_TEMPLATE.format(
        name=name, code=code, price=f"{price:.2f}", quantity=quantity,
        amount=f"{amount:.2f}", stop_loss=f"{stop_loss:.2f}", take_profit=f"{take_profit:.2f}",
    )


def generate_broker_links(code: str) -> dict:
    """Generate deep link + web link for each supported broker."""
    return {
        key: {
            "name": scheme["name"],
            "deep_link": scheme["deep_link"].format(code=code) if "{code}" in scheme["deep_link"] else scheme["deep_link"],
            "web_link": scheme["web_link"],
        }
        for key, scheme in BROKER_SCHEMES.items()
    }


def get_preferred_broker_links(code: str, broker_key: str = "") -> dict:
    """Return broker links, putting the preferred broker first."""
    all_links = generate_broker_links(code)
    if broker_key and broker_key in all_links:
        preferred = {broker_key: all_links.pop(broker_key)}
        preferred.update(all_links)
        return preferred
    return all_links


def copy_to_clipboard(text: str) -> bool:
    try:
        import pyperclip
        pyperclip.copy(text)
        return True
    except Exception:
        try:
            import subprocess
            subprocess.run(["clip"], input=text.encode(), shell=True, check=False)
            return True
        except Exception:
            return False


TRADE_GUIDANCE = {
    "step1": {
        "title": "确认交易参数",
        "body": "检查价格、数量、止损止盈位是否符合你的预期。参数根据你的风险画像自动生成。",
    },
    "step2": {
        "title": "选择券商",
        "body": "点击下方券商按钮跳转到交易App。如果跳转失败，系统已自动将交易信息复制到剪贴板。",
    },
    "step3": {
        "title": "在券商App中确认下单",
        "body": "打开券商App后，粘贴剪贴板内容（Ctrl+V），核对信息后提交订单。",
    },
    "step4": {
        "title": "记录交易",
        "body": "回到 StockLite，使用模拟交易功能记录你的操作，方便后续复盘追踪。",
    },
}
