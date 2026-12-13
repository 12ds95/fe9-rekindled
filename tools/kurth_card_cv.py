"""Composite Kurthnaga’s card from FE09 portraits and native paper."""

import struct

import numpy as np

from laguz_item_reference_audit import files
from laguz_transform_lab import rom
from rom_patch import Gcz
from black_dragon_beast_shape import cmpr_palette


def decode(tpl):
    """GameCube CMPR, BGRA for OpenCV."""
    assert struct.unpack_from(">HHII", tpl, 20) == (376, 528, 14, 64)
    out = np.zeros((376, 528, 4), np.uint8)
    for y in range(0, 376, 4):
        for x in range(0, 528, 4):
            pos = 64 + (y // 8 * 66 + x // 8) * 32 + ((y % 8) // 4 * 2 + x % 8 // 4) * 8
            a, b, indices = struct.unpack_from(">HHI", tpl, pos)
            pal = [
                (0, 0, 0, 0) if c is None else (*(round(255 * v) for v in c[::-1]), 255)
                for c in cmpr_palette(a, b)
            ]
            for j in range(16):
                out[y + j // 4, x + j % 4] = pal[(indices >> (30 - j * 2)) & 3]
    return out


def paper():
    disc = Gcz(rom.WIDE)
    try:
        cards = {
            path: decode(disc.read(off, size))
            for path, off, size in files(disc)
            if path in ("ending/ena.tpl", "ending/ike.tpl", "ending/gatrie.tpl")
        }
    finally:
        disc.f.close()
    ena, ike, gatrie = [cards[f"ending/{key}.tpl"] for key in ("ena", "ike", "gatrie")]
    # Sample the empty lower-right quadrant, folded to fill the old silhouette.
    # Keep the original outer decoration, text panel and torn alpha boundary.
    y, x = np.indices(ena.shape[:2])
    sx = np.maximum(x, 527 - x)
    sy = np.where(y >= 216, y, 216 + np.abs((y + 4) % 208 - 104))
    tile = ena[sy, sx].astype(np.float32)
    tile[:, :, :3] *= (1 - 0.105 * np.clip((65 - y) / 48, 0, 1))[:, :, None]
    native = ena.copy()
    native[32:216, 272:320] = gatrie[32:216, 272:320]
    native[32:216, 320:500] = ike[32:216, 320:500]
    # Restore the panel corner where Gatrie's shoulder meets the border.
    native[190:216, 272:320] = ena[190:216, 272:320]
    native[144:190, 272:320] = gatrie[90:136, 272:320]
    native[64:104, 292:480] = ike[108:148, 292:480]
    # The bottom edge under Ena's costume is clean on the opposite side.
    native[358:, 54:246] = ena[358:, 282:474][:, ::-1]
    edge = np.minimum.reduce([x, 527 - x, y, 375 - y])
    weight = np.clip((edge - 16) / 5, 0, 1)
    weight[(x >= 272) & (x < 500) & (y >= 32) & (y < 216)] = 0
    weight[(x >= 308) & (y >= 216)] = 0
    weight[(x < 42) & (y < 46)] = 0
    return native * (1 - weight[:, :, None]) + tile * weight[:, :, None]


def ink_density(mask, luma, detail):
    # Let the paper show through highlights, retaining the darker contour lines.
    return mask * np.clip(0.425 - 0.36 * luma + 0.28 * np.maximum(-detail, 0), 0.08, 0.52)


def native_portrait():
    """Assemble the large FE09 portrait with the resting mouth and both eyes open."""
    from black_dragon_portrait import ANIMATION_WINDOWS, LARGE, PORTRAITS, SIGNATURE, atlas
    from laguz_assets import decompress

    name, _, dimensions = PORTRAITS[LARGE]
    disc = Gcz(rom.WIDE)
    try:
        index = {path: (off, size) for path, off, size in files(disc)}
        raw = decompress(disc.read(*index[f"Face/{name}.cms"]))
    finally:
        disc.f.close()
    if any(struct.unpack_from(">I", raw, off)[0] != word for off, word in SIGNATURE[LARGE].items()):
        raise ValueError("Unexpected L_KURTHNAGA portrait")
    _, colors = atlas(raw, dimensions)
    palette = np.asarray(colors, dtype=np.uint8)
    (table,) = struct.unpack_from(">I", raw, 8)
    (main_palette,) = struct.unpack_from(">I", raw, table + 4)

    def layer(frame, size):
        texture, pal = struct.unpack_from(">II", raw, table + 8 * frame)
        h, w, fmt, offset = struct.unpack_from(">HHII", raw, texture)
        if (w, h) != size or fmt != 9 or pal != main_palette:
            raise ValueError(f"Unexpected CI8 layer {frame}")
        # GameCube CI8 stores 8 x 4 tiles in row-major order.
        tiles = np.frombuffer(raw, np.uint8, w * h, offset).reshape(h // 4, w // 8, 4, 8)
        return palette[tiles.transpose(0, 2, 1, 3).reshape(h, w)]

    face = layer(0, dimensions)
    for frame, (window, frames) in zip((3, 7, 10), ANIMATION_WINDOWS[LARGE], strict=True):
        if frame not in frames:
            raise ValueError("Unexpected portrait animation order")
        left, top, right, bottom = window
        face[top:bottom, left:right] = layer(frame, (right - left, bottom - top))
    return face


def compose_fe09():
    """Return an RGBA card in memory. The CMPR encoder adds the name afterwards."""
    from PIL import Image, ImageFilter

    art = Image.fromarray(native_portrait())
    art = art.crop(art.getchannel("A").getbbox())
    # Fit the entire bust between the torn edges, left of the name panel at x=272.
    scale = min(248 / art.width, 338 / art.height)
    art = art.resize((round(art.width * scale), round(art.height * scale)), Image.Resampling.LANCZOS)
    mask = np.asarray(art.getchannel("A"), dtype=np.float32) / 255
    gray = art.convert("L")
    luma = np.asarray(gray, dtype=np.float32) / 255
    detail = luma - np.asarray(gray.filter(ImageFilter.GaussianBlur(2.2)), dtype=np.float32) / 255
    ink = ink_density(mask, luma, detail)
    out = paper()
    x, y = 146 - art.width // 2, 21
    out[y : y + art.height, x : x + art.width, :3] *= 1 - ink[:, :, None]
    bgra = np.rint(out).clip(0, 255).astype(np.uint8)
    return Image.fromarray(bgra[:, :, [2, 1, 0, 3]])
