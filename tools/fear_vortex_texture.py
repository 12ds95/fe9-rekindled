"""Generate an original ground mist texture in GX CI4 layout."""

from math import atan2, cos, exp, hypot, sin
import struct

SIZE = 32
TEXTURE = 0x817D4100
# A nearly black core, a dense purple band and low-opacity outer wisps.
# RGB5A3 encodes the three layers with independent color and opacity.
COLORS = (
    (0, 0, 0, 0),
    (2, 1, 3, 1),
    (2, 1, 4, 2),
    (2, 0, 4, 3),
    (2, 0, 4, 5),
    (1, 0, 3, 6),
    (1, 0, 2, 7),
    (0, 0, 1, 7),
    (0, 0, 0, 7),
    (3, 1, 4, 1),
    (4, 1, 6, 2),
    (4, 1, 7, 3),
    (5, 1, 7, 4),
    (3, 0, 5, 5),
    (3, 1, 5, 3),
    (2, 1, 4, 1),
)
# Keep the violet body and the opacity of the first boss preview. Only the
# ribbon colors change, from translucent red-purple to crimson highlights.
BOSS_COLORS = (
    *COLORS[:9],
    (4, 1, 4, 1),
    (6, 1, 3, 2),
    (9, 2, 3, 3),
    (12, 3, 4, 4),
    (6, 0, 3, 5),
    (5, 1, 4, 3),
    (3, 1, 4, 1),
)
# Preserve the second preview's burgundy core and red curls. Use violet in
# the lower-opacity parts of those same curls to keep the hues interleaved.
BOSS_CRIMSON_COLORS = (
    (0, 0, 0, 0),
    (4, 0, 7, 1),
    (5, 1, 6, 2),
    (6, 1, 8, 3),
    (6, 0, 3, 5),
    (4, 0, 2, 6),
    (3, 0, 1, 7),
    (2, 0, 1, 7),
    (1, 0, 0, 7),
    (4, 1, 8, 1),
    (6, 1, 7, 2),
    (7, 1, 4, 3),
    (9, 2, 4, 4),
    (7, 1, 2, 5),
    (7, 2, 7, 3),
    (4, 1, 7, 1),
)
PALETTE = TEXTURE + SIZE * SIZE // 2


def shade(x, y, *, boss=False):
    x = x * 1.10 + 0.06
    y = y * 0.94 - 0.035
    if boss:
        inner = exp(-5 * (x * x + y * y))
        x += (0.08 + 0.19 * y) * inner
        y += (0.07 * sin(7 * x + 0.5) - 0.03) * inner
    radius = hypot(x, y)
    angle = atan2(y, x)
    warp = 0.68 * sin(3 * angle - 5 * radius) + 0.32 * sin(7 * angle + 4 * radius)
    phase = 2 * angle + 11 * radius + warp
    if boss:
        phase += 0.68 * sin(angle - 4 * radius + 0.4) * exp(-3 * radius * radius)
    ridge = (0.5 + 0.5 * cos(phase)) ** 3
    breakup = 0.68 + 0.32 * sin(4 * angle + 9 * radius + warp)
    core = exp(-8.2 * radius * radius) * (0.84 + 0.16 * breakup)
    ribbon = ridge * breakup * max(0, 1 - radius / (0.89 + 0.11 * sin(angle - 0.4)))
    if core > 0.65:
        return 7 + int(core > 0.84)
    if core > 0.18:
        if ribbon > 0.29:
            return 13
        return min(6, 2 + int(7.0 * core))
    if ribbon > 0.06:
        return min(12, 9 + int(11 * ribbon))
    if ribbon > 0.028:
        return 9
    feather = max(0, 1 - hypot(x + 0.1, y - 0.08) / 0.83)
    if feather * breakup > 0.10:
        return 1
    return 0


def data(colors=COLORS, *, boss=False):
    assert len(colors) == 16
    # GX CI4 stores 8x8 tiles, two four-bit palette indices per byte.
    image = bytearray()
    for y in range(0, SIZE, 8):
        for x in range(0, SIZE, 8):
            for row in range(y, y + 8):

                def index(col):
                    k = 2 / SIZE
                    return shade((col + 0.5) * k - 1, (row + 0.5) * k - 1, boss=boss)

                image.extend(index(col) << 4 | index(col + 1) for col in range(x, x + 8, 2))
    palette = b"".join(struct.pack(">H", a << 12 | r << 8 | g << 4 | b) for r, g, b, a in colors)
    assert len(image) == PALETTE - TEXTURE
    return bytes(image) + palette
