from __future__ import annotations


FONT_STACK = "Inter, Segoe UI, Noto Sans TC, Helvetica, Arial, sans-serif"
TEXT = "var(--text)"
MUTED = "var(--muted)"
GRID = "var(--grid)"
BACKGROUND = "var(--bg)"

LIGHT_THEME = {
    "bg": "#f6f8fa",
    "text": "#172033",
    "muted": "#667085",
    "grid": "#e5e7eb",
    "card-bg": "#ffffff",
    "heat-c0": "#ebedf0",
    "heat-c1": "#fecaca",
    "heat-c2": "#f87171",
    "heat-c3": "#ef4444",
    "heat-c4": "#991b1b",
    "heat-empty": "#ffffff",
    "line-stroke": "#dc2626",
    "line-fill": "#fee2e2",
    "stripe-bg": "#ffffff",
    "clock-c0": "#ffffff",
    "clock-c1": "#dbeafe",
    "clock-c2": "#93c5fd",
    "clock-c3": "#3b82f6",
    "clock-c4": "#1d4ed8",
    "up-color": "#16a34a",
    "down-color": "#dc2626",
    "primary-color": "#2563eb",
}

DARK_THEME = {
    "bg": "#161b22",
    "text": "#c9d1d9",
    "muted": "#8b949e",
    "grid": "#30363d",
    "card-bg": "#21262d",
    "heat-c0": "#0d1117",
    "heat-c1": "#3b1818",
    "heat-c2": "#6f1d1d",
    "heat-c3": "#b91c1c",
    "heat-c4": "#f87171",
    "heat-empty": "#0d1117",
    "line-stroke": "#f87171",
    "line-fill": "#450a0a",
    "stripe-bg": "#21262d",
    "clock-c0": "#21262d",
    "clock-c1": "#1e293b",
    "clock-c2": "#1e3a8a",
    "clock-c3": "#3b82f6",
    "clock-c4": "#60a5fa",
    "up-color": "#34d399",
    "down-color": "#f87171",
    "primary-color": "#60a5fa",
}


def css_variables(values: dict[str, str], indent: str = "  ") -> list[str]:
    return [f"{indent}--{name}: {value};" for name, value in values.items()]
