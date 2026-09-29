from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from .scrobbles import normalize_name
from .theme import BACKGROUND, FONT_STACK, GRID, LIGHT_THEME, DARK_THEME, MUTED, TEXT, css_variables


def escape(value: Any) -> str:
    return html.escape(str(value), quote=True)


def truncate(value: str, max_chars: int) -> str:
    value = normalize_name(value)
    if len(value) <= max_chars:
        return value
    return value[: max(1, max_chars - 1)].rstrip() + "…"


def svg_root(width: int, height: int, body: list[str]) -> str:
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img">',
            "<style>",
            ":root {",
            *css_variables(LIGHT_THEME),
            "}",
            "@media (prefers-color-scheme: dark) {",
            "  :root {",
            *css_variables(DARK_THEME, indent="    "),
            "  }",
            "}",
            f"text {{ font-family: {FONT_STACK}; fill: var(--text); }}",
            ".title { font-size: 28px; font-weight: 750; fill: var(--text); }",
            ".subtitle { font-size: 15px; fill: var(--muted); }",
            ".label { font-size: 14px; fill: var(--text); }",
            ".small { font-size: 12px; fill: var(--muted); }",
            ".metric { font-size: 25px; font-weight: 750; fill: var(--text); }",
            "</style>",
            f'<rect width="{width}" height="{height}" rx="0" fill="{BACKGROUND}"/>',
            *body,
            "</svg>",
            "",
        ]
    )


def write_svg(path: Path, width: int, height: int, body: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw_svg = svg_root(width, height, body)
    minified = "".join(line.strip() for line in raw_svg.splitlines() if line.strip())
    path.write_text(minified, encoding="utf-8", newline="\n")


def render_empty_chart(
    path: Path,
    title: str,
    subtitle: str,
    message: str = "目前沒有足夠資料",
    *,
    corner_radius: int = 8,
) -> None:
    width = 1000
    height = 260
    body = [
        f'<text x="32" y="52" class="title" fill="{TEXT}">{escape(title)}</text>',
        f'<text x="32" y="80" class="subtitle">{escape(subtitle)}</text>',
        f'<rect x="32" y="112" width="{width - 64}" height="96" rx="{corner_radius}" '
        f'fill="var(--card-bg)" stroke="{GRID}"/>',
        f'<text x="{width / 2}" y="165" text-anchor="middle" class="label" fill="{MUTED}">'
        f"{escape(message)}</text>",
    ]
    write_svg(path, width, height, body)
