import logging
import random
from datetime import datetime, timedelta
from urllib.parse import urlparse

from spiderbox.core.exceptions import ProxyError
from spiderbox.core.models import ProxyEntry
from spiderbox.db.store import SpiderboxDB

log = logging.getLogger(__name__)

_QUARANTINE_MINUTES = 30
_SCORE_THRESHOLD = 0.2
_DEFAULT_SCORE = 0.5


class ProxyPool:
    def __init__(self, db: SpiderboxDB) -> None:
        self.db = db

def _row_to_entry(row: object) -> ProxyEntry:
    return ProxyEntry(
        id=row["id"],  # type: ignore[index]
        url=row["url"],  # type: ignore[index]
        protocol=row["protocol"],  # type: ignore[index]
        host=row["host"],  # type: ignore[index]
        port=row["port"],  # type: ignore[index]
        active=bool(row["active"]),  # type: ignore[index]
    )
