# core/deep_link.py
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
    return {
        key: {
            "name": scheme["name"],
            "deep_link": scheme["deep_link"].format(code=code),
            "web_link": scheme["web_link"],
        }
        for key, scheme in BROKER_SCHEMES.items()
    }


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
