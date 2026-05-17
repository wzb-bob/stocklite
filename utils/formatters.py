# utils/formatters.py


def fmt_price(price: float) -> str:
    if price is None:
        return "--"
    return f"{price:.2f}"


def fmt_pct(pct: float) -> str:
    if pct is None:
        return "--"
    sign = "+" if pct > 0 else ""
    return f"{sign}{pct * 100:.2f}%"


def fmt_volume(vol: int) -> str:
    if vol is None:
        return "--"
    if vol >= 100_000_000:
        return f"{vol / 100_000_000:.2f}亿"
    if vol >= 10_000:
        return f"{vol / 10_000:.2f}万"
    return str(vol)


def pct_color(pct: float) -> str:
    if pct is None or pct == 0:
        return "gray"
    return "green" if pct > 0 else "red"


def up_down_emoji(pct: float) -> str:
    if pct is None or pct == 0:
        return "—"
    return "▲" if pct > 0 else "▼"


def fmt_amount(amount: float) -> str:
    if amount is None:
        return "--"
    if abs(amount) >= 100_000_000:
        return f"{amount / 100_000_000:.2f}亿"
    if abs(amount) >= 10_000:
        return f"{amount / 10_000:.2f}万"
    return f"{amount:.2f}"


# ============================================================
# Multi-market currency support
# ============================================================

MARKET_CURRENCY = {
    "A股": ("¥", "元"),
    "港股": ("HK$", "港元"),
    "美股": ("$", "美元"),
}


def get_currency_symbol(market: str) -> str:
    """Return currency symbol for market: ¥ / HK$ / $."""
    return MARKET_CURRENCY.get(market, ("¥", "元"))[0]


def get_currency_name(market: str) -> str:
    """Return currency name for market: 元 / 港元 / 美元."""
    return MARKET_CURRENCY.get(market, ("¥", "元"))[1]


def fmt_price_currency(price, market: str) -> str:
    """Format price with correct currency symbol for market."""
    if price is None:
        return "--"
    sym = get_currency_symbol(market)
    return f"{sym}{price:.2f}"
