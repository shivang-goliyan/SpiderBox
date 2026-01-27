from spiderbox.core.exceptions import (
    ConfigError,
    DetectionError,
    ExtractionError,
    ProxyError,
    SpiderboxError,
)


def test_hierarchy():
    assert issubclass(DetectionError, SpiderboxError)
    assert issubclass(ProxyError, SpiderboxError)
    assert issubclass(ExtractionError, SpiderboxError)
    assert issubclass(ConfigError, SpiderboxError)


def test_catchable_as_base():
    try:
        raise ProxyError("pool empty")
    except SpiderboxError as e:
        assert "pool empty" in str(e)
