"""轻量级文件日志 — 记录错误和警告，不依赖外部服务"""
import os
import logging
import logging.handlers
import traceback
from datetime import datetime

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
LOG_FILE = os.path.join(LOG_DIR, "stocklite.log")

_logger = None


def _get_logger():
    global _logger
    if _logger is not None:
        return _logger

    os.makedirs(LOG_DIR, exist_ok=True)

    _logger = logging.getLogger("stocklite")
    _logger.setLevel(logging.WARNING)

    if _logger.handlers:
        return _logger

    handler = logging.handlers.RotatingFileHandler(
        LOG_FILE, maxBytes=2 * 1024 * 1024, backupCount=2, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    _logger.addHandler(handler)
    return _logger


def _format(module: str, message: str, exc: Exception = None) -> str:
    msg = f"[{module}] {message}"
    if exc:
        msg += f" | {type(exc).__name__}: {exc}"
    return msg


def log_error(module: str, message: str, exc: Exception = None):
    """记录错误。module 是页面或模块名（如 home/screener/stock_detail）"""
    try:
        _get_logger().error(_format(module, message, exc))
    except Exception:
        pass


def log_warning(module: str, message: str):
    """记录警告"""
    try:
        _get_logger().warning(_format(module, message))
    except Exception:
        pass


def log_info(module: str, message: str):
    """记录一般信息"""
    try:
        _get_logger().info(_format(module, message))
    except Exception:
        pass


def read_recent_logs(lines: int = 100) -> list[str]:
    """读取最近 N 行日志，用于管理面板展示"""
    try:
        if not os.path.exists(LOG_FILE):
            return []
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            all_lines = f.readlines()
        return all_lines[-lines:]
    except Exception:
        return []


def read_recent_errors(lines: int = 200) -> list[str]:
    """只读取最近的 ERROR 级别日志"""
    try:
        all_logs = read_recent_logs(lines)
        return [l for l in all_logs if "| ERROR |" in l]
    except Exception:
        return []


def get_log_stats() -> dict:
    """返回日志统计：总行数、错误数、警告数、文件大小"""
    try:
        if not os.path.exists(LOG_FILE):
            return {"total_lines": 0, "errors": 0, "warnings": 0, "size_mb": 0}
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            lines = f.readlines()
        errors = sum(1 for l in lines if "| ERROR |" in l)
        warnings = sum(1 for l in lines if "| WARNING |" in l)
        size_mb = os.path.getsize(LOG_FILE) / (1024 * 1024)
        return {
            "total_lines": len(lines),
            "errors": errors,
            "warnings": warnings,
            "size_mb": round(size_mb, 2),
        }
    except Exception:
        return {"total_lines": 0, "errors": 0, "warnings": 0, "size_mb": 0}


def clear_logs():
    """清空日志文件"""
    try:
        if os.path.exists(LOG_FILE):
            open(LOG_FILE, "w").close()
        return True
    except Exception:
        return False
