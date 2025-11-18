from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class SignalCheck:
    """Single check — a name/key and a regex pattern to match against."""
    name: str
    pattern: re.Pattern[str]
    weight: float = 1.0


@dataclass(frozen=True)
class SystemSignature:
    system: str
    header_checks: list[SignalCheck] = field(default_factory=list)
    cookie_checks: list[SignalCheck] = field(default_factory=list)
    body_checks: list[SignalCheck] = field(default_factory=list)

    @property
    def max_score(self) -> float:
        return sum(
            c.weight
            for c in self.header_checks + self.cookie_checks + self.body_checks
        )


def _sig(name: str, pattern: str, weight: float = 1.0) -> SignalCheck:
    return SignalCheck(name=name, pattern=re.compile(pattern, re.IGNORECASE), weight=weight)


SIGNATURES: list[SystemSignature] = [
    SystemSignature(
        system="cloudflare",
        header_checks=[
            _sig("cf-ray", r"^cf-ray$", weight=2.0),
            _sig("server-cf", r"^server$", weight=1.5),
            _sig("cf-cache-status", r"^cf-cache-status$", weight=0.8),
        ],
        cookie_checks=[
            _sig("__cf_bm", r"__cf_bm", weight=1.5),
            _sig("cf_clearance", r"cf_clearance", weight=2.0),
            _sig("__cflb", r"__cflb", weight=0.5),
        ],
        body_checks=[
            _sig("cdn-cgi-path", r"/cdn-cgi/", weight=1.0),
            _sig("turnstile-widget", r"challenges\.cloudflare\.com", weight=2.0),
            _sig("cf-challenge-page", r"cf-challenge-running|cf_chl_opt", weight=2.5),
            _sig("ray-id-meta", r'cf-ray', weight=0.5),
        ],
    ),

    SystemSignature(
        system="datadome",
        header_checks=[
            _sig("x-datadome", r"^x-datadome$", weight=2.5),
            _sig("x-dd-b", r"^x-dd-b$", weight=1.0),
            _sig("x-dd-type", r"^x-dd-type$", weight=1.0),
        ],
        cookie_checks=[
            _sig("datadome", r"^datadome$", weight=2.5),
        ],
        body_checks=[
            _sig("captcha-delivery", r"geo\.captcha-delivery\.com", weight=2.5),
            _sig("dd-js", r"js\.datadome\.co", weight=1.5),
            _sig("dd-interstitial", r"DataDome", weight=1.0),
        ],
    ),
]
