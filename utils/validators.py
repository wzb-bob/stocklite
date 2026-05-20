# utils/validators.py
import re

MAX_CODE_LENGTH = 20

A_SHARE_PATTERNS = [
    re.compile(r'^(60[0123]\d{3})$'),
    re.compile(r'^(00[0123]\d{3})$'),
    re.compile(r'^(30[0123]\d{3})$'),
    re.compile(r'^(68[8]\d{3})$'),
]
HK_PATTERN = re.compile(r'^(\d{4,5})$')
US_PATTERN = re.compile(r'^[A-Z]{1,5}$')


def _sanitize(text: str) -> str:
    """Remove control characters and trim whitespace."""
    if not isinstance(text, str):
        return ""
    return re.sub(r'[\x00-\x1f\x7f]', '', text)[:MAX_CODE_LENGTH].strip()


def _strip_prefix_suffix(code: str) -> str:
    code = code.upper().strip()
    code = re.sub(r'^(SH|SZ|HK|US)', '', code)
    code = re.sub(r'\.(SH|SZ|HK|US)$', '', code)
    return code


def detect_market(code: str) -> str:
    code = _sanitize(code)
    if not code:
        return "未知"
    code = _strip_prefix_suffix(code)
    for pat in A_SHARE_PATTERNS:
        if pat.match(code):
            return "A股"
    if HK_PATTERN.match(code) and len(code) in (4, 5):
        return "港股"
    if US_PATTERN.match(code):
        return "美股"
    return "未知"


def is_valid_stock_code(code: str) -> bool:
    return detect_market(code) != "未知"


def normalize_code(code: str) -> str:
    return _strip_prefix_suffix(_sanitize(code))


def sanitize_text_input(text: str, max_length: int = 200) -> str:
    """Sanitize free-text user input: strip control chars, limit length."""
    if not isinstance(text, str):
        return ""
    return _sanitize(text)[:max_length]
