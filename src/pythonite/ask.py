"""A list with checkboxes in the terminal."""
from __future__ import annotations

import os
import re
import sys


def can_ask() -> bool:
    return sys.stdin is not None and sys.stdin.isatty() and sys.stdout.isatty() and not os.environ.get("CI")


def keys():
    """Yields up, down, space, enter, a and quit, on Windows and elsewhere."""
    if os.name == "nt":
        import msvcrt
        while True:
            c = msvcrt.getwch()
            if c in "\x00\xe0":
                yield {"H": "up", "P": "down"}.get(msvcrt.getwch(), "")
            else:
                yield name(c)
    import termios
    import tty
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        while True:
            c = os.read(fd, 8).decode(errors="replace")
            yield {"\x1b[A": "up", "\x1b[B": "down", "\x1bOA": "up", "\x1bOB": "down"}.get(c) or name(c[:1])
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def name(c: str) -> str:
    return {" ": "space", "\r": "enter", "\n": "enter", "\x03": "quit", "\x1b": "quit", "q": "quit", "k": "up", "j": "down"}.get(c, c.lower())


def checklist(title: str, rows: list[tuple[str, str]], on: set[int]) -> list[int]:
    """Lets the person tick some rows; returns their positions. At least one."""
    on, at, note = set(on), next(iter(sorted(on)), 0), ""
    if os.name == "nt":
        os.system("")           # turns on the codes for moving the cursor
    wide = max(len(a) for a, _ in rows)
    print(f"{title}\n  arrows: move   space: tick   a: all   enter: done\n")

    def draw(again=True):
        out = f"\x1b[{len(rows) + 1}A" * again
        for i, (a, b) in enumerate(rows):
            mark = "[x]" if i in on else "[ ]"
            line = f"{'>' if i == at else ' '} {mark} {a:<{wide}}  {b}".rstrip()
            out += "\x1b[2K" + (f"\x1b[1m{line}\x1b[0m" if i == at else line) + "\n"
        print(out + f"\x1b[2K{note}", flush=True)
    draw(False)
    ks = keys()
    try:
        for k in ks:
            note = ""
            if k in ("up", "down"):
                at = (at + (1 if k == "down" else -1)) % len(rows)
            elif k == "space":
                on ^= {at}
            elif k == "a":
                on = set() if len(on) == len(rows) else set(range(len(rows)))
            elif k == "quit":
                raise KeyboardInterrupt
            elif k == "enter":
                if on:
                    return sorted(on)
                note = "Tick at least one"
            draw()
    finally:
        ks.close()


def words(texts) -> list[str]:
    """["26.1,26.3", "26.4"] -> ["26.1", "26.3", "26.4"]"""
    return [w for t in texts or () for w in re.split(r"[\s,]+", t) if w]
