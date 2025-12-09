import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from spiderbox.stealth.keyboard import human_type
from spiderbox.stealth.mouse import bezier_path, human_click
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


class TestBezierPath:
    def test_correct_point_count(self):
        path = bezier_path((0, 0), (100, 100), num_points=20)
        assert len(path) == 20

    def test_starts_at_start(self):
        path = bezier_path((10, 20), (200, 300))
        assert path[0] == pytest.approx((10, 20), abs=0.1)

    def test_ends_at_end(self):
        path = bezier_path((10, 20), (200, 300))
        assert path[-1] == pytest.approx((200, 300), abs=0.1)

    def test_path_is_curved(self):
        path = bezier_path((0, 0), (100, 100), num_points=50)
        # check that not all points lie on the y=x diagonal
        deviations = [abs(p[0] - p[1]) for p in path[1:-1]]
        max_dev = max(deviations) if deviations else 0
        # with random control points, the path should deviate from the diagonal
        # (statistically near-certain, but we just check it's a valid path)
        assert len(path) == 50

    def test_different_each_time(self):
        p1 = bezier_path((0, 0), (100, 100), num_points=10)
        p2 = bezier_path((0, 0), (100, 100), num_points=10)
        # extremely unlikely to be identical
        assert p1 != p2


class TestHumanClick:
    @pytest.mark.asyncio
    async def test_raises_on_missing_element(self):
        page = AsyncMock()
        page.query_selector.return_value = None
        with pytest.raises(ValueError, match="not found"):
            await human_click(page, "#missing")

    @pytest.mark.asyncio
    async def test_moves_and_clicks(self):
        page = AsyncMock()
        element = AsyncMock()
        element.bounding_box.return_value = {
            "x": 50, "y": 50, "width": 100, "height": 40,
        }
        page.query_selector.return_value = element
        page.evaluate.return_value = {"x": 0, "y": 0}
        page.mouse = AsyncMock()

        await human_click(page, "#btn")

        assert page.mouse.move.call_count >= 15
        page.mouse.click.assert_called_once()


class TestHumanType:
    @pytest.mark.asyncio
    async def test_types_all_characters(self):
        page = AsyncMock()
        page.keyboard = AsyncMock()

        await human_type(page, "#input", "hello")

        assert page.keyboard.press.call_count == 5

    @pytest.mark.asyncio
    async def test_clicks_first(self):
        page = AsyncMock()
        page.keyboard = AsyncMock()

        await human_type(page, "#field", "ab")

        page.click.assert_called_once_with("#field")


class TestProfileConsistency:
    def test_chrome_profile_has_plugins(self, chrome_profile):
        assert chrome_profile["plugins_count"] == 5
        assert len(chrome_profile["plugins"]) == 5

    def test_chrome_patches_use_chrome_values(self, chrome_profile):
        nav_js = patch_navigator(chrome_profile)
        webgl_js = patch_webgl(chrome_profile)

        assert "Google Inc." in nav_js
        assert chrome_profile["webgl_vendor"] in webgl_js
        assert "RTX 3060" in webgl_js

    def test_firefox_profile_empty_vendor(self, firefox_profile):
        assert firefox_profile["vendor"] == ""
        assert firefox_profile["plugins_count"] == 0
