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

    SystemSignature(
        system="perimeterx",
        header_checks=[
            _sig("x-px-cookies", r"^x-px", weight=2.0),
        ],
        cookie_checks=[
            _sig("_px", r"^_px$", weight=2.0),
            _sig("_pxhd", r"^_pxhd$", weight=2.0),
            _sig("_pxvid", r"^_pxvid$", weight=1.0),
            _sig("_pxde", r"^_pxde$", weight=1.0),
        ],
        body_checks=[
            _sig("px-collector", r"/api/v2/collector", weight=2.0),
            _sig("px-captcha", r"perimeterx", weight=1.5),
            _sig("px-block-script", r"px-captcha", weight=1.5),
            _sig("px-cdn", r"client\.perimeterx\.net", weight=2.0),
        ],
    ),

    SystemSignature(
        system="akamai",
        header_checks=[
            _sig("x-akamai-transformed", r"^x-akamai", weight=2.0),
            _sig("akamai-grn", r"^akamai-grn$", weight=1.5),
        ],
        cookie_checks=[
            _sig("ak_bmsc", r"^ak_bmsc$", weight=2.5),
            _sig("bm_sz", r"^bm_sz$", weight=2.0),
            _sig("bm_sv", r"^bm_sv$", weight=1.5),
            _sig("_abck", r"^_abck$", weight=2.0),
        ],
        body_checks=[
            _sig("sensor-data", r"sensor_data", weight=2.5),
            _sig("akamai-bmp", r"akamaibmp", weight=1.0),
            _sig("bot-manager", r"ak\.bmsc", weight=1.5),
        ],
    ),
]
