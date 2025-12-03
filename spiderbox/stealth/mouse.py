from __future__ import annotations

import asyncio
import random

from playwright.async_api import Page


def bezier_path(
    start: tuple[float, float],
    end: tuple[float, float],
    num_points: int = 20,
) -> list[tuple[float, float]]:
    """Generate a bezier curve with random control points between start and end."""
    n_controls = random.randint(3, 5)
    controls = [start]

    for i in range(n_controls):
        t = (i + 1) / (n_controls + 1)
        mid_x = start[0] + (end[0] - start[0]) * t
        mid_y = start[1] + (end[1] - start[1]) * t

        spread_x = abs(end[0] - start[0]) * 0.3
        spread_y = abs(end[1] - start[1]) * 0.3
        cx = mid_x + random.uniform(-spread_x, spread_x)
        cy = mid_y + random.uniform(-spread_y, spread_y)
        controls.append((cx, cy))

    controls.append(end)

    points: list[tuple[float, float]] = []
    for i in range(num_points):
        t = i / (num_points - 1)
        # ease in/out: slow near endpoints, fast in the middle
        t = t * t * (3 - 2 * t)
        pt = _de_casteljau(controls, t)
        points.append(pt)

    return points


def _de_casteljau(
    controls: list[tuple[float, float]], t: float,
) -> tuple[float, float]:
    pts = list(controls)
    while len(pts) > 1:
        pts = [
            (pts[i][0] * (1 - t) + pts[i + 1][0] * t,
             pts[i][1] * (1 - t) + pts[i + 1][1] * t)
            for i in range(len(pts) - 1)
        ]
    return pts[0]


async def human_click(page: Page, selector: str) -> None:
    element = await page.query_selector(selector)
    if element is None:
        raise ValueError(f"element not found: {selector}")

    bbox = await element.bounding_box()
    if bbox is None:
        raise ValueError(f"element has no bounding box: {selector}")

    target_x = bbox["x"] + bbox["width"] * random.uniform(0.3, 0.7)
    target_y = bbox["y"] + bbox["height"] * random.uniform(0.3, 0.7)

    mouse = page.mouse
    current = await page.evaluate("() => ({x: 0, y: 0})")
    start = (float(current["x"]), float(current["y"]))
    path = bezier_path(start, (target_x, target_y))

    for i, (x, y) in enumerate(path):
        # variable speed: slower at start and end
        progress = i / len(path)
        if progress < 0.2 or progress > 0.8:
            delay = random.uniform(8, 18)
        else:
            delay = random.uniform(3, 8)

        await mouse.move(x, y)
        await asyncio.sleep(delay / 1000)

    await mouse.click(target_x, target_y)
