from __future__ import annotations

import logging
from urllib.parse import urlparse

from spiderbox.core.exceptions import DetectionError
from spiderbox.core.models import DetectionResult
from spiderbox.db.store import SpiderboxDB

log = logging.getLogger(__name__)

_CACHE_TTL_HOURS = 24
_MIN_CONFIDENCE = 0.3

_GENERIC_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


class DetectionEngine:
    def __init__(self, db: SpiderboxDB) -> None:
        self._db = db
