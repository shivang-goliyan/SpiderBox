import json
from pathlib import Path

import pytest

from spiderbox.stealth.patches import (
    patch_canvas,
    patch_chrome_object,
    patch_navigator,
    patch_webgl,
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


class TestWebglPatch:
    def test_overrides_vendor(self, chrome_profile):
        js = patch_webgl(chrome_profile)
        assert chrome_profile["webgl_vendor"] in js

    def test_overrides_renderer(self, chrome_profile):
        js = patch_webgl(chrome_profile)
        assert "RTX 3060" in js

    def test_handles_webgl2(self, chrome_profile):
        js = patch_webgl(chrome_profile)
        assert "WebGL2RenderingContext" in js


class TestChromeObject:
    def test_creates_chrome_runtime(self):
        js = patch_chrome_object()
        assert "chrome.runtime" in js or "window.chrome" in js

    def test_creates_load_times(self):
        js = patch_chrome_object()
        assert "loadTimes" in js

    def test_creates_csi(self):
        js = patch_chrome_object()
        assert "chrome.csi" in js or "window.chrome.csi" in js
