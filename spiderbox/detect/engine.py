from __future__ import annotations

import logging
from urllib.parse import urlparse

import httpx

from spiderbox.core.exceptions import DetectionError
from spiderbox.core.models import DetectionResult, EvasionProfile
from spiderbox.db.store import SpiderboxDB
from spiderbox.detect.signatures import SIGNATURES, SignalCheck, SystemSignature

log = logging.getLogger(__name__)

_CACHE_TTL_HOURS = 24
_MIN_CONFIDENCE = 0.3

_GENERIC_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)

# TODO: pull evasion profiles from config file once config.py is wired up
EVASION_PROFILES: dict[str, EvasionProfile] = {
    "cloudflare": EvasionProfile(
        stealth_level="high",
        require_browser=True,
        tls_rotation=True,
        min_delay_ms=2000,
        proxy_type="residential",
        canvas_spoofing=True,
    ),
    "datadome": EvasionProfile(
        stealth_level="high",
        require_browser=True,
        tls_rotation=True,
        min_delay_ms=3000,
        proxy_type="residential",
        canvas_spoofing=True,
    ),
    "perimeterx": EvasionProfile(
        stealth_level="high",
        require_browser=True,
        tls_rotation=True,
        min_delay_ms=2500,
        proxy_type="residential",
        canvas_spoofing=True,
        sensor_data_handling=True,
    ),
    "akamai": EvasionProfile(
        stealth_level="high",
        require_browser=True,
        tls_rotation=True,
        min_delay_ms=2000,
        proxy_type="residential",
        sensor_data_handling=True,
    ),
    "none": EvasionProfile(
        stealth_level="low",
        require_browser=False,
        tls_rotation=False,
        min_delay_ms=500,
        proxy_type="datacenter",
    ),
}


class DetectionEngine:
    def __init__(self, db: SpiderboxDB) -> None:
        self._db = db

    def probe(self, url: str, skip_cache: bool = False) -> DetectionResult:
        domain = urlparse(url).netloc
        if not domain:
            raise DetectionError(f"couldn't parse domain from url: {url}")

        try:
            resp = httpx.get(
                url,
                headers={"User-Agent": _GENERIC_UA},
                follow_redirects=True,
                timeout=15.0,
            )
        except httpx.HTTPError as exc:
            raise DetectionError(f"probe request failed: {exc}") from exc

        header_names = set(resp.headers.keys())
        cookie_names = set(resp.cookies.keys())

        content_type = resp.headers.get("content-type", "")
        body = resp.text if "html" in content_type.lower() else ""

        scores: dict[str, dict[str, list[str]]] = {}
        best_system = "none"
        best_confidence = 0.0

        for sig in SIGNATURES:
            matched_signals = self._score_signature(
                sig, header_names, resp.headers, cookie_names, body,
            )
            all_checks = sig.header_checks + sig.cookie_checks + sig.body_checks
            matched_names = set(
                matched_signals.get("headers", [])
                + matched_signals.get("cookies", [])
                + matched_signals.get("body", [])
            )
            raw_score = sum(c.weight for c in all_checks if c.name in matched_names)
            confidence = raw_score / sig.max_score if sig.max_score > 0 else 0.0

            scores[sig.system] = matched_signals

            if confidence > best_confidence:
                best_confidence = confidence
                best_system = sig.system

        if best_confidence < _MIN_CONFIDENCE:
            best_system = "none"
            best_confidence = 0.0

        # check for cloudflare server header value specifically
        version = None
        if best_system == "cloudflare":
            server_val = resp.headers.get("server", "")
            if "cloudflare" in server_val.lower():
                version = "v2"  # modern CF stack

        return DetectionResult(
            system=best_system,
            confidence=round(best_confidence, 3),
            version=version,
            raw_signals=scores.get(best_system, {}),
        )

    def get_evasion_profile(self, result: DetectionResult) -> EvasionProfile:
        return EVASION_PROFILES.get(result.system, EVASION_PROFILES["none"])

    def _score_signature(
        self,
        sig: SystemSignature,
        header_names: set[str],
        headers: httpx.Headers,
        cookie_names: set[str],
        body: str,
    ) -> dict[str, list[str]]:
        matched: dict[str, list[str]] = {"headers": [], "cookies": [], "body": []}

        for check in sig.header_checks:
            for hname in header_names:
                if check.pattern.search(hname):
                    matched["headers"].append(check.name)
                    break

        for check in sig.cookie_checks:
            for cname in cookie_names:
                if check.pattern.search(cname):
                    matched["cookies"].append(check.name)
                    break

        if body:
            for check in sig.body_checks:
                if check.pattern.search(body):
                    matched["body"].append(check.name)

        return matched
