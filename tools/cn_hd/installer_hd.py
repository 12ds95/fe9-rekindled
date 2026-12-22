"""Compile GFEJ01 Full-only colour transforms from the verified GCZ and OnFrame program.
No installed pack, texture dump or host font is an input to this builder.
"""

import gzip
import hashlib
import os
from pathlib import Path
import struct
import sys

if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    sys.path[:0] = [
        str(here),
        str(here.parent),
        str(here.parents[1] / "rom"),
        str(here.parents[1] / "patches"),
    ]

import numpy as np
from PIL import Image, ImageDraw
import dev_assets as assets
from dev_assets import gx, icons, fear, strike, vortex
from laguz_assets import decompress
from black_dragon_recruitment_breath import MAP_ATLASES
import black_dragon_breath_fx as breath
import black_dragon_breath_impact as impact


def models(ini):
    groups, active = assets.groups(ini.read_text())
    image = {
        int(r[:10], 16): int(r.split(":")[2], 16)
        for g in active
        for r in groups[g]
        if ":dword:" in r
    }

    def payload(a, n):
        return b"".join(struct.pack(">I", image[p]) for p in range(a, a + n, 4))

    for i, unit in enumerate(("dragon_2as", "dragon_2as2")):
        tpl = gx.source("ymu/" + unit + "/pack.cmp:tex_0.tpl")
        yield "map-" + str(i), next(
            assets.pages(tpl[:64] + payload(MAP_ATLASES + i * 8192, 8192))
        ), next(assets.pages(tpl))
    (descriptor,) = [
        p for p, v in image.items() if v == 0x800200C0 and 0x816EA000 < p < 0x81784B00
    ]
    addr = image[descriptor - 4]
    battle = decompress(
        b"\x10" + (131264).to_bytes(3, "little") + payload(addr, descriptor - addr)
    )
    for i, (new, old) in enumerate(
        zip(
            assets.pages(battle), assets.pages(gx.read("zu/asnd/asnd.tpl")), strict=True
        )
    ):
        if new[0] != old[0]:
            yield "battle-" + str(i), new, old


def layers(ini):
    mod = assets.Assets(ini)
    for stock, alias in assets.variants():
        for i, (new, old) in enumerate(zip(*mod.effect(stock, alias), strict=True)):
            if alias in fear.KEYS and i:
                assert not new[1].any()
                continue
            yield alias + "#" + str(i), new, old
    yield "skills", *mod.atlas()
    yield "strike", gx.decode(strike.WIDTH, strike.HEIGHT, 0, strike.texture()), None
    for full in (False, True):
        source = breath.FULL_SOURCE if full else breath.SOURCE
        tpl = gx.source("yme/" + source + ".cmp:" + source + ".tpl")
        data = breath.load(gx.disc, full=full).data
        names = impact.NAMES if full else (impact.MAP_NAME, impact.MAP_CRITICAL_NAME)
        pairs = [(source, tpl[: -len(data)] + data)]
        pairs.extend(
            (name[0], v.data)
            for name, (_, v) in zip(
                names, impact.load(gx.disc, map_mode=not full), strict=True
            )
        )
        for stock, altered in pairs:
            for i, new in enumerate(assets.pages(altered)):
                old = gx.texture("yme/" + stock + ".cmp:" + stock + ".tpl", i)
                if new[0] != old[0]:
                    yield stock + "#" + str(i), new, old
    yield from models(ini)


def mist(boss):
    palette = np.array(
        [
            (a * 255 / 7, 17 * r, 17 * g, 17 * b)
            for r, g, b, a in (vortex.BOSS_CRIMSON_COLORS if boss else vortex.COLORS)
        ]
    )
    palette[:, 1:] *= palette[:, :1] / 255
    n = vortex.SIZE * 16
    xy = [(i + 0.5) * 2 / n - 1 for i in range(n)]
    shades = np.fromiter(
        (vortex.shade(x, y, boss=boss) for y in xy for x in xy), dtype="u1"
    )
    result = palette[shades].reshape(n // 4, 4, n // 4, 4, 4).mean((1, 3))
    result[:, :, 1:] *= 255 / np.maximum(result[:, :, :1], 0.001)
    return np.rint(result).clip(0, 255).astype("u1").tobytes()


def transfer(src, dst, model=False):
    """Signed Q6 gain and RGB bias, only at the native lattice. The HD guide
    supplies the fine structure and alpha at install time."""
    assert np.array_equal(src[:, :, 3], dst[:, :, 3])
    light = src[:, :, :3].max(2, keepdims=True).astype("f")
    target = dst[:, :, 2::-1].astype("f")

    def mean(v):
        for axis in (0, 1):
            pad = [(0, 0)] * 3
            pad[axis] = (2, 2)
            slices = np.lib.stride_tricks.sliding_window_view(
                np.pad(v, pad, mode="reflect"), 5, axis=axis
            )
            v = (slices * np.array([1, 4, 6, 4, 1], dtype="f")).sum(-1) / 16
        return v

    m = mean(light)
    slope = (mean(target * light) - mean(target) * m) / (
        np.maximum(mean(light * light) - m * m, 0) + 64
    )
    if model:
        slope = np.clip(slope, 0.18, 0.84)
    gain = np.rint(slope.clip(-0.25, 1.2) * 64)
    bias = np.rint(target - light * gain / 64)
    return np.concatenate(
        (gain.astype("i1").view("u1"), bias.astype(">i2").view("u1")), 2
    ).tobytes()


def heading():
    # Optical layout of the two characters inside the mod's original ink boxes.
    field = Image.new("L", (640, 384))
    draw = ImageDraw.Draw(field)

    def stroke(*pts):
        draw.polygon([(x * 4, y * 4) for x, y in zip(pts[::2], pts[1::2])], 255)

    def bar(x, y, end):
        stroke(
            x, y, end - 10, y, end - 6, y - 5, end + 1, y + 1, end, y + 3, x + 1, y + 3
        )

    bar(7, 21, 76)
    stroke(38, 4, 48, 6, 45, 10, 45, 78, 38, 80)
    stroke(35, 22, 43, 23, 35, 38, 27, 49, 16, 59, 4, 66, 15, 55, 26, 40)
    stroke(46, 23, 49, 23, 57, 36, 66, 46, 79, 53, 73, 61, 64, 53, 55, 41)
    bar(23, 55, 61)
    bar(87, 15, 112)
    bar(81, 28, 146)
    stroke(
        118,
        4,
        127,
        6,
        124,
        10,
        125,
        32,
        127,
        47,
        131,
        57,
        136,
        64,
        142,
        68,
        147,
        55,
        146,
        71,
        148,
        78,
        144,
        80,
        135,
        75,
        128,
        66,
        123,
        55,
        120,
        42,
    )
    stroke(130, 9, 138, 12, 141, 17, 140, 22, 136, 21)
    stroke(100, 35, 109, 37, 106, 40, 106, 68, 100, 69)
    stroke(87, 42, 96, 44, 93, 47, 93, 71, 87, 71)
    bar(104, 47, 116)
    stroke(80, 70, 106, 66, 123, 62, 110, 68, 84, 78)
    mask = np.asarray(field.resize((160, 96), Image.Resampling.LANCZOS))
    return np.repeat(mask[:, :, None], 4, axis=2).tobytes()


def skill_changes(a, b):
    assert (icons.IMPACT, icons.IRE_ICON, icons.WEAPON_BREAK, icons.DISARM_ICON) == (
        32,
        95,
        16,
        96,
    )

    def tile(img, i):
        y, x = divmod(i - 1, 32)
        return img[32 * y : 32 * y + 32, 32 * x : 32 * x + 32]

    data = bytearray()
    for i, j in [(32, 95), (16, 96)]:
        x, y = tile(a, i), tile(b, j)
        colour = np.frombuffer(transfer(x, y), "u1").reshape(32, 32, 9)
        weight = (x != y).any(2, keepdims=True).astype("u1") * 255
        data.extend(np.concatenate([colour, weight], axis=2).tobytes())
    return data


def records(ini):
    seen = {}
    for name, (key, b), old in layers(ini):
        src, a = old or ("-", None)
        h, w = b.shape[:2]
        if name.startswith("EID_FEAR"):
            kind, data = "draw", mist(name.split("#")[0] == fear.BOSS_KEY)
            src = "-"
        elif name == "strike":
            kind, data = "draw", heading()
        elif name == "skills":
            kind, data = "skills", skill_changes(a, b)
        elif np.all(b == b[0, 0]):
            kind, data = "solid", bytes(b[0, 0, [3, 2, 1, 0]])
            src = "-"
        else:
            kind, data = "tone", transfer(a, b, name.startswith(("map-", "battle-")))
        if key in seen:
            assert seen[key] == (kind, data)
            continue
        seen[key] = (kind, data)
        yield key, src, kind, w, h, data
    donors = [
        gx.texture("ymu/" + unit + "/pack.cmp:tex_0.tpl", 0)[0]
        for unit in ("cathood", "bl_kl")
    ]
    from black_dragon_human_model import assets as human

    tpl = human(gx.disc, gx.idx)["tex_0.tpl"]
    key, b = next(assets.pages(tpl))
    assert b.shape == (128, 256, 4)
    yield key, ",".join(donors), "pair", 256, 128, b""


def build(ini, out):
    if (
        not __debug__
        or hashlib.sha256(ini.read_bytes()).hexdigest()
        != "9b67eac980a985236b39f4ff027740a839b758284f0135290d17a005e91411a3"
    ):
        raise ValueError(
            "Expected dev189-cn1 Full. Revalidate the texture map on profile changes."
        )
    gx.open_disc(Path(os.environ["FE9_ROM"]))
    try:
        rows = list(records(ini))
    finally:
        gx.disc.f.close()
    assert len(rows) == len({r[0] for r in rows}) == 66
    index = "".join(
        f"{k} {s} {op} {w} {h} {len(data)}\n" for k, s, op, w, h, data in rows
    )
    assert (
        hashlib.sha256(index.encode("ascii")).hexdigest()
        == "e25c81abaf21594f1540c8e056c563f1b657e515a9c9b218b4d58005325c0b81"
    )
    with out.open("xb") as file, gzip.GzipFile(
        fileobj=file, filename="", mode="wb", mtime=0
    ) as stream:
        for key, src, kind, w, h, data in rows:
            stream.write(f"{key} {src} {kind} {w} {h} {len(data)}\n".encode("ascii"))
            stream.write(data)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
