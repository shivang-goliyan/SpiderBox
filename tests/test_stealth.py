import json
from pathlib import Path

import pytest

from spiderbox.stealth.patches import (
    patch_canvas,
    patch_navigator,
)

PROFILES_PATH = Path(__file__).parent.parent / "spiderbox" / "data" / "profiles.json"


@pytest.fixture()
def profiles() -> list[dict]:
    with open(PROFILES_PATH) as f:
        return json.load(f)


@pytest.fixture()
def chrome_profile(profiles: list[dict]) -> dict:
    return next(p for p in profiles if p["name"] == "chrome_120_win")


@pytest.fixture()
def firefox_profile(profiles: list[dict]) -> dict:
    return next(p for p in profiles if "firefox" in p["name"])


class TestNavigatorPatch:
    def test_webdriver_undefined(self, chrome_profile):
        js = patch_navigator(chrome_profile)
        assert "webdriver" in js
        assert "undefined" in js

    def test_platform_set(self, chrome_profile):
        js = patch_navigator(chrome_profile)
        assert "Win32" in js

    def test_vendor_set(self, chrome_profile):
        js = patch_navigator(chrome_profile)
        assert "Google Inc." in js

    def test_languages_set(self, chrome_profile):
        js = patch_navigator(chrome_profile)
        assert "en-US" in js

    def test_plugins_injected(self, chrome_profile):
        js = patch_navigator(chrome_profile)
        assert "PDF Viewer" in js

    def test_firefox_no_plugins(self, firefox_profile):
        js = patch_navigator(firefox_profile)
        assert "PDF Viewer" not in js


class TestCanvasPatch:
    def test_hooks_toDataURL(self):
        js = patch_canvas()
        assert "toDataURL" in js

    def test_hooks_toBlob(self):
        js = patch_canvas()
        assert "toBlob" in js

    def test_adds_noise(self):
        js = patch_canvas()
        assert "noise" in js.lower() or "Math.sqrt" in js
