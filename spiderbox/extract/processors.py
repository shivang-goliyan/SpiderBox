import re
from collections.abc import Callable
from urllib.parse import urljoin


def strip_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def strip_currency(value: str) -> str:
    return re.sub(r"[£$€¥₹,]", "", value).strip()


def to_float(value: str) -> float | None:
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def to_int(value: str) -> int | None:
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return None


def absolute_url(base_url: str) -> Callable[[str], str]:
    def _resolve(path: str) -> str:
        if path.startswith(("http://", "https://")):
            return path
        return urljoin(base_url, path)

    return _resolve
