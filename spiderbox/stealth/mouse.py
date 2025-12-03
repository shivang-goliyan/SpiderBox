from __future__ import annotations

import random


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
