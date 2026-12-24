"""Lightweight inline SVG charts for the dashboard and analysis pages."""
from __future__ import annotations

import math
from html import escape


def _nice_max(value: float) -> float:
    if value <= 0:
        return 1
    magnitude = 10 ** math.floor(math.log10(value))
    for step in (1, 2, 2.5, 5, 10):
        candidate = step * magnitude
        if candidate >= value:
            return candidate
    return 10 * magnitude


def line_chart(
    points: list[dict],
    series: list[tuple[str, str, str]] | None = None,
    height: int = 230,
    width: int = 760,
) -> str:
    """Return an accessible inline SVG line chart for real data points."""
    if not points:
        return ""
    series = series or [
        ("total", "موارد قابل بررسی", "var(--sds-primary)"),
        ("high", "اولویت بالا", "var(--sds-danger)"),
    ]
    values = [float(point.get(key) or 0) for point in points for key, _, _ in series]
    max_value = _nice_max(max(values) if values else 1)
    pad_left, pad_right, pad_top, pad_bottom = 44, 18, 18, 32
    plot_w = width - pad_left - pad_right
    plot_h = height - pad_top - pad_bottom
    count = len(points)

    def x_at(index: int) -> float:
        if count == 1:
            return pad_left + plot_w / 2
        return pad_left + (plot_w * index / (count - 1))

    def y_at(value: float) -> float:
        return pad_top + plot_h * (1 - value / max_value)

    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="نمودار روند" preserveAspectRatio="xMidYMid meet">'
    ]
    # Horizontal grid lines and y labels
    for i in range(5):
        value = max_value * i / 4
        y = y_at(value)
        parts.append(
            f'<line x1="{pad_left}" y1="{y:.1f}" x2="{width - pad_right}" y2="{y:.1f}" '
            f'stroke="var(--sds-border)" stroke-width="1" stroke-dasharray="3 4"/>'
        )
        label = f"{int(value)}" if float(value).is_integer() else f"{value:.1f}"
        parts.append(
            f'<text x="{pad_left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="10" '
            f'fill="var(--sds-text-secondary)">{escape(label)}</text>'
        )
    # Series lines
    for key, label, color in series:
        coords = [(x_at(i), y_at(float(point.get(key) or 0))) for i, point in enumerate(points)]
        if len(coords) > 1:
            path = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
            parts.append(
                f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2.5" '
                f'stroke-linejoin="round" stroke-linecap="round"/>'
            )
        for index, (x, y) in enumerate(coords):
            value = points[index].get(key) or 0
            parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="var(--sds-surface)" stroke="{color}" stroke-width="2.5">'
                f"<title>{escape(label)} — {escape(str(points[index].get('label', '')))}: {escape(str(value))}</title></circle>"
            )
    # X labels
    for index, point in enumerate(points):
        x = x_at(index)
        parts.append(
            f'<text x="{x:.1f}" y="{height - 8}" text-anchor="middle" font-size="10" '
            f'fill="var(--sds-text-secondary)" direction="ltr">{escape(str(point.get("label", "")))}</text>'
        )
    parts.append("</svg>")
    legend = "".join(
        f'<span><span class="sds-legend-dot" style="background:{color}"></span>{escape(label)}</span>'
        for _, label, color in series
    )
    return f'<div class="sds-chart">{"".join(parts)}</div><div class="sds-chart-legend">{legend}</div>'


def hbar_list(items: list[dict], max_value: float | None = None) -> str:
    """Return horizontal bar rows. Each item: label, value, optional href."""
    if not items:
        return ""
    top = max_value or max((float(item.get("value") or 0) for item in items), default=1) or 1
    rows = []
    for item in items:
        value = float(item.get("value") or 0)
        width = max(2.0, min(100.0, value / top * 100))
        label = escape(str(item.get("label", "")))
        value_text = escape(str(item.get("value", 0)))
        inner = (
            f'<div class="sds-hbar-row"><span class="sds-hbar-url" title="{label}">{label}</span>'
            f'<span class="sds-hbar-value">{value_text}</span></div>'
            f'<div class="sds-bar-track"><div class="sds-bar-fill {escape(item.get("tone", "info"))}" style="width:{width:.1f}%"></div></div>'
        )
        if item.get("href"):
            rows.append(f'<a class="sds-priority-row" href="{escape(item["href"], quote=True)}" target="_self">{inner}</a>')
        else:
            rows.append(f'<div class="sds-priority-row">{inner}</div>')
    return f'<div class="sds-hbar-list">{"".join(rows)}</div>'
