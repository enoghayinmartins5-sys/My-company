"""Terminal presentation helpers (no dependencies, degrades gracefully)."""
from __future__ import annotations

import os
import shutil
import sys

_ENABLED = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _ENABLED else text


def bold(t: str) -> str:
    return c("1", t)


def dim(t: str) -> str:
    return c("2", t)


def cyan(t: str) -> str:
    return c("36", t)


def green(t: str) -> str:
    return c("32", t)


def yellow(t: str) -> str:
    return c("33", t)


def red(t: str) -> str:
    return c("31", t)


def magenta(t: str) -> str:
    return c("35", t)


def width(default: int = 78) -> int:
    try:
        return min(100, max(60, shutil.get_terminal_size().columns))
    except Exception:
        return default


BANNER = r"""
   ____  __  __ _   _ ___ ____ ___  ____  ____
  / __ \|  \/  | \ | |_ _/ ___/ _ \|  _ \|  _ \
 | |  | | \  / |  \| || | |  | | | | |_) | |_) |
 | |__| | |\/| | |\  || | |__| |_| |  _ <|  __/
  \____/|_|  |_|_| \_|___\____\___/|_| \_\_|
"""


def banner() -> str:
    from . import config

    return (
        cyan(BANNER)
        + f"  {bold('Ω')} {bold('OMNICORP')} v{config.VERSION} — "
        + f"{bold(f'{config.HEADCOUNT:,}')} AI agents · every digital profession on Earth\n"
        + dim(f"  {len(__import__('omnicorp.taxonomy', fromlist=['x']).CATALOG.divisions)} divisions · "
              "hierarchy · genius floor enforced · memory that does not grow\n")
    )


def header(text: str) -> str:
    w = width()
    return f"\n{bold(cyan('━' * w))}\n{bold(cyan(' ' + text))}\n{bold(cyan('━' * w))}"


def kv(pairs: list[tuple[str, object]], indent: int = 2) -> str:
    pad = max((len(str(k)) for k, _ in pairs), default=0)
    return "\n".join(
        f"{' ' * indent}{dim(str(k).ljust(pad))}  {v}" for k, v in pairs
    )


def table(rows: list[list[str]], headers: list[str] | None = None, indent: int = 2) -> str:
    if not rows:
        return ""
    cols = len(rows[0])
    all_rows = ([headers] if headers else []) + rows
    widths = [max(len(str(r[i])) for r in all_rows) for i in range(cols)]
    out = []
    if headers:
        out.append(" " * indent + "  ".join(bold(str(h).ljust(widths[i])) for i, h in enumerate(headers)))
        out.append(" " * indent + dim("  ".join("─" * w for w in widths)))
    for r in rows:
        out.append(" " * indent + "  ".join(str(v).ljust(widths[i]) for i, v in enumerate(r)))
    return "\n".join(out)


def bar(value: float, maximum: float = 1.0, length: int = 22, color=green) -> str:
    frac = 0 if maximum <= 0 else max(0.0, min(1.0, value / maximum))
    filled = int(round(frac * length))
    return color("█" * filled) + dim("░" * (length - filled))


def box(title: str, body: str) -> str:
    w = width()
    top = f"{bold('┌─ ' + title + ' ')}{'─' * max(0, w - len(title) - 5)}{'┐'}"
    bottom = f"└{'─' * (w - 2)}┘"
    lines = []
    for line in body.splitlines():
        clean = line
        # crude visible-length calc that ignores ANSI codes
        import re
        visible = len(re.sub(r"\033\[[0-9;]*m", "", clean))
        lines.append(f"│ {clean}{' ' * max(0, w - visible - 3)}│")
    return "\n".join([top] + lines + [bottom])
