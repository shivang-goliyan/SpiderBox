from __future__ import annotations

import json
import logging
import random
from pathlib import Path
from typing import Any

from playwright.async_api import Browser, BrowserContext

from spiderbox.core.models import DetectionResult
from spiderbox.stealth.patches import (
    patch_canvas,
    patch_chrome_object,
    patch_navigator,
    patch_webgl,
)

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

    def get_browser_config(
        self,
        detection_result: DetectionResult,
        stealth_level: str = "high",
        proxy: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        profile = self._pick_profile(stealth_level)
        init_scripts = self._build_scripts(profile, stealth_level)

        config: dict[str, Any] = {
            "profile": profile,
            "stealth_level": stealth_level,
            "init_scripts": init_scripts,
            "launch_args": [
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-first-run",
            ],
            "user_agent": profile["user_agent"],
        }

        if proxy:
            config["proxy"] = proxy

        return config

    async def create_context(
        self, browser: Browser, config: dict[str, Any],
    ) -> BrowserContext:
        context_opts: dict[str, Any] = {
            "user_agent": config["user_agent"],
            "viewport": {"width": 1920, "height": 1080},
            "locale": config["profile"].get("languages", ["en-US"])[0].replace("-", "_"),
        }

        if "proxy" in config:
            context_opts["proxy"] = config["proxy"]

        context = await browser.new_context(**context_opts)

        for script in config.get("init_scripts", []):
            await context.add_init_script(script)

        return context

    def _pick_profile(self, stealth_level: str) -> dict[str, Any]:
        if stealth_level == "low":
            return random.choice(self._profiles)

        # prefer chrome for medium/high — most common in the wild
        if stealth_level == "medium":
            pool = self._chrome or self._profiles
        else:
            pool = self._profiles

        return random.choice(pool)

    def _build_scripts(
        self, profile: dict[str, Any], stealth_level: str,
    ) -> list[str]:
        if stealth_level == "low":
            return []

        scripts = [patch_navigator(profile)]

        if stealth_level == "high":
            scripts.append(patch_canvas())
            scripts.append(patch_webgl(profile))

            is_chrome = "chrome" in profile.get("name", "").lower()
            if is_chrome:
                scripts.append(patch_chrome_object())

        return scripts
