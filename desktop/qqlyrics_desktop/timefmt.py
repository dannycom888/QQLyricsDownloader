# SPDX-License-Identifier: GPL-3.0-only
"""Formats milliseconds as mm:ss.xx, rounding to the nearest 10 ms.

This mirrors LDDC's ms2roundedtime EXACTLY (Python round(), i.e. banker's
rounding on exact .5 boundaries) -- the user's existing library was built
with it, and the feasibility samples reproduce byte-for-byte with it.
(Note: the Android port used Math.round/half-up, which differs by 10 ms on
those rare exact-half timestamps.)
"""
from __future__ import annotations


def format_ms(ms: int) -> str:
    rounded = round(ms / 10) * 10
    total_sec = rounded // 1000
    m = total_sec // 60
    s = total_sec % 60
    cs = (rounded % 1000) // 10
    return f"{int(m):02d}:{int(s):02d}.{cs:02d}"


def format_duration(sec: float) -> str:
    total = int(sec)
    return f"{total // 60}:{total % 60:02d}"
