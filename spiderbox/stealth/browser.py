from __future__ import annotations

import json
import logging
import random
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

_PROFILES_PATH = Path(__file__).parent.parent / "data" / "profiles.json"


class StealthManager:
    def __init__(self, profiles_path: Path | None = None) -> None:
        path = profiles_path or _PROFILES_PATH
        with open(path) as f:
            self._profiles: list[dict[str, Any]] = json.load(f)

        self._chrome = [p for p in self._profiles if "chrome" in p["name"].lower()]
        self._firefox = [p for p in self._profiles if "firefox" in p["name"].lower()]
        self._safari = [p for p in self._profiles if "safari" in p["name"].lower()]

    @property
    def profiles(self) -> list[dict[str, Any]]:
        return list(self._profiles)

    def _pick_profile(self, stealth_level: str) -> dict[str, Any]:
        if stealth_level == "low":
            return random.choice(self._profiles)

        # prefer chrome for medium/high — most common in the wild
        if stealth_level == "medium":
            pool = self._chrome or self._profiles
        else:
            pool = self._profiles

        return random.choice(pool)
