from __future__ import annotations


def fmt_vnd(value: int | float) -> str:
    """Format VND: 2,500,000 -> 2.5M / 1,200,000,000 -> 1.2B"""
    if value >= 1e9:
        return f"{value/1e9:.2f}B"
    elif value >= 1e6:
        return f"{value/1e6:.1f}M"
    elif value >= 1e3:
        return f"{value/1e3:.0f}K"
    return str(int(value))


def fmt_number(value: int | float) -> str:
    return f"{int(value):,}"


def pct_change_label(old, new) -> str:
    if old == 0:
        return "N/A"
    pct = (new - old) / old * 100
    sign = "+" if pct >= 0 else ""
    return f"{sign}{pct:.1f}%"


def growth_color(pct_str: str) -> str:
    if pct_str.startswith("+"):
        return "green"
    if pct_str.startswith("-"):
        return "red"
    return "gray"
