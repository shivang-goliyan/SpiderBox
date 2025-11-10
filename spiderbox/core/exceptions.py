class SpiderboxError(Exception):
    """Base for all spiderbox errors."""


class DetectionError(SpiderboxError):
    """Raised when detection probing fails or returns invalid data."""


class ProxyError(SpiderboxError):
    """Proxy connection, rotation, or pool errors."""


class ExtractionError(SpiderboxError):
    """Data extraction failures — missing selectors, malformed HTML, etc."""


class ConfigError(SpiderboxError):
    """Bad configuration file or conflicting CLI flags."""
