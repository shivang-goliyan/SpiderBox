from __future__ import annotations

import logging
from typing import Any

from curl_cffi import requests as curl_requests

log = logging.getLogger(__name__)


class StealthSession:
    """Wrapper around curl_cffi for TLS-fingerprinted HTTP requests."""

    def __init__(self, tls_profile: str = "chrome_120") -> None:
        self._profile = tls_profile
        self._session: curl_requests.Session = curl_requests.Session(  # type: ignore[type-arg]
            impersonate=tls_profile,  # type: ignore[arg-type]
        )

    @property
    def profile(self) -> str:
        return self._profile

    def get(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        **kwargs: Any,
    ) -> Any:
        return self._session.get(url, headers=headers or {}, **kwargs)

    def post(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        data: Any = None,
        json: Any = None,
        **kwargs: Any,
    ) -> Any:
        return self._session.post(url, headers=headers or {}, data=data, json=json, **kwargs)

    def close(self) -> None:
        self._session.close()

    def __enter__(self) -> StealthSession:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()
