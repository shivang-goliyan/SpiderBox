import re


def strip_whitespace(value: str) -> str:
    return re.sub(r'\s+', ' ', value).strip()


def strip_currency(value: str) -> str:
    return re.sub(r'[£$€¥₹,]', '', value).strip()
