"""Generate the PWA PNG icons (stdlib only, no image libraries).

Draws a full-bleed royal-blue square with a white check mark kept inside the
maskable "safe zone", so one image works for both `any` and `maskable`.

Usage:  python scripts/make_icons.py
"""

import math
import struct
import zlib
from pathlib import Path

BLUE = (0x2F, 0x55, 0xD4)
WHITE = (0xFF, 0xFF, 0xFF)
# Check-mark polyline in unit coordinates (same shape as favicon.svg), within the 80% safe zone.
POINTS = [(18 / 64, 33 / 64), (27 / 64, 42 / 64), (46 / 64, 22 / 64)]
STROKE = 6 / 64
SAMPLES = 3  # supersampling per axis for anti-aliasing

OUT = Path(__file__).resolve().parent.parent / "frontend" / "static" / "icons"


def _dist_to_segment(px: float, py: float, a: tuple[float, float], b: tuple[float, float]) -> float:
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _coverage(x: int, y: int, size: int) -> float:
    hit = 0
    for sy in range(SAMPLES):
        for sx in range(SAMPLES):
            u = (x + (sx + 0.5) / SAMPLES) / size
            v = (y + (sy + 0.5) / SAMPLES) / size
            d = min(_dist_to_segment(u, v, POINTS[i], POINTS[i + 1]) for i in range(len(POINTS) - 1))
            if d <= STROKE / 2:
                hit += 1
    return hit / (SAMPLES * SAMPLES)


def _png(size: int) -> bytes:
    rows = bytearray()
    for y in range(size):
        rows.append(0)  # filter: none
        for x in range(size):
            c = _coverage(x, y, size)
            rows.extend(round(BLUE[i] + (WHITE[i] - BLUE[i]) * c) for i in range(3))

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)  # 8-bit RGB
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + chunk(b"IEND", b"")
    )


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for s in (192, 512):
        (OUT / f"icon-{s}.png").write_bytes(_png(s))
        print(f"wrote icon-{s}.png")
