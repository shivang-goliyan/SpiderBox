from dataclasses import dataclass, field
from typing import Any


@dataclass
class DetectionResult:
    system: str
    confidence: float
    version: str | None = None
    raw_signals: dict[str, Any] = field(default_factory=dict)


@dataclass
class EvasionProfile:
    stealth_level: str
    require_browser: bool
    tls_rotation: bool
    min_delay_ms: int
    proxy_type: str
    canvas_spoofing: bool = False
    sensor_data_handling: bool = False


@dataclass
class ProxyEntry:
    id: int
    url: str
    protocol: str
    host: str
    port: int
    active: bool = True


@dataclass
class ScrapeMetadata:
    url: str
    domain: str
    detection_system: str | None
    proxy_id: int | None
    stealth_level: str
    duration_ms: int
    status_code: int | None = None
    page_count: int = 1
    failed_urls: int = 0
