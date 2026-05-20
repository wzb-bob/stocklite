from core.deep_link import (
    generate_trade_clipboard, generate_broker_links,
    get_preferred_broker_links, copy_to_clipboard, TRADE_GUIDANCE,
)


def test_generate_trade_clipboard():
    text = generate_trade_clipboard("600519", "茅台", 1850.0, 100, 185000, 1795.0, 1920.0)
    assert "600519" in text and "茅台" in text and "1850.00" in text and "1795.00" in text


def test_generate_broker_links_contains_all_brokers():
    links = generate_broker_links("600519")
    assert "ths" in links
    assert "eastmoney" in links
    assert "futunn" in links
    assert "600519" in links["ths"]["deep_link"]


def test_generate_broker_links_handles_no_code_placeholder():
    links = generate_broker_links("00700")
    for key, info in links.items():
        assert "name" in info
        assert "deep_link" in info
        assert "web_link" in info


def test_get_preferred_broker_puts_preferred_first():
    links = get_preferred_broker_links("600519", broker_key="ths")
    keys = list(links.keys())
    assert keys[0] == "ths"


def test_get_preferred_broker_without_preference():
    links = get_preferred_broker_links("600519", broker_key="")
    assert len(links) >= 3


def test_get_preferred_broker_unknown_key():
    links = get_preferred_broker_links("600519", broker_key="nonexistent")
    assert len(links) >= 3


def test_trade_guidance_has_four_steps():
    assert len(TRADE_GUIDANCE) == 4
    for step_key in ["step1", "step2", "step3", "step4"]:
        assert step_key in TRADE_GUIDANCE
        assert "title" in TRADE_GUIDANCE[step_key]
        assert "body" in TRADE_GUIDANCE[step_key]


def test_copy_to_clipboard_returns_bool():
    result = copy_to_clipboard("test text")
    assert isinstance(result, bool)
