"""Points for the small progress chart. The SVG itself is drawn by the template
reading_check/_spark.html, so every value passes through Jinja's escaping."""

from __future__ import annotations

from dataclasses import dataclass

WIDTH, HEIGHT, PAD, TOP = 320, 100, 12, 24  # TOP leaves room for value labels


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    value: int


@dataclass(frozen=True)
class Chart:
    points: list[Point]
    width: int = WIDTH
    height: int = HEIGHT
    pad: int = PAD

    @property
    def polyline(self) -> str:
        return " ".join(f"{p.x},{p.y}" for p in self.points)


def chart_points(values: list[int]) -> Chart | None:
    """Words correct per minute over time, oldest on the left. None if no values."""
    if not values:
        return None
    top = max(max(values), 1)
    n = len(values)
    step = (WIDTH - 2 * PAD) / (n - 1) if n > 1 else 0
    pts = []
    for i, v in enumerate(values):
        x = PAD + i * step if n > 1 else WIDTH / 2
        y = HEIGHT - PAD - (v / top) * (HEIGHT - PAD - TOP)
        pts.append(Point(round(x, 1), round(y, 1), v))
    return Chart(pts)
