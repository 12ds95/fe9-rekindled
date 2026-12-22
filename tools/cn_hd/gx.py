"""GFEJ01 local texture inventory. Hash tiled GX bytes before linearising."""

import struct, xxhash
from laguz_item_reference_audit import files
from laguz_assets import decompress
from rom_patch import Gcz


def open_disc(path):
    global disc, idx
    disc = Gcz(path)
    if disc.read(0, 6) != b"GFEJ01":
        raise ValueError("expected GFEJ01")
    idx = {n: (o, l) for n, o, l in files(disc)}
    pack.cache_clear()


def read(n):
    r = disc.read(*idx[n])
    return decompress(r) if r[:1] == b"\x10" and n.endswith((".cmp", ".cms")) else r


import numpy as np, functools




@functools.lru_cache(2)
def pack(n):
    return read(n)


def source(n):
    if ":" not in n:
        return pack(n)
    pkg, key = n.split(":", 1)
    a = pack(pkg)
    for i in range(int.from_bytes(a[4:6], "big")):
        _, p, start, count = struct.unpack_from(">4I", a, 8 + i * 16)
        if a[p : a.index(0, p)].decode() == key:
            return a[start : start + count]
    raise ValueError(n)


def rgb(v, fmt):
    v = v.astype(np.int32)

    def ex(v, b):
        return (v & ((1 << b) - 1)) * 255 // ((1 << b) - 1)

    if fmt == 4:
        cols = [ex(v, 5), ex(v >> 5, 6), ex(v >> 11, 5), np.full_like(v, 255)]
    else:
        cols = [
            np.where(v & 32768, ex(v >> s, 5), ex(v >> t, 4))
            for s, t in [(0, 0), (5, 4), (10, 8)]
        ] + [np.where(v & 32768, 255, ex(v >> 12, 3))]
    return np.stack(cols, -1).astype("uint8")


def texture(n, index):
    a = source(n)
    hdr, pal = struct.unpack_from(">II", a, 12 + 8 * index)
    h, w, fmt, start = struct.unpack_from(">HHII", a, hdr)
    return decode(w, h, fmt, a[start:], a, pal)


def decode(w, h, fmt, pixels, a=None, pal=None):
    tw = 8 if fmt in (14, 0, 1, 2, 8, 9) else 4
    th = 8 if fmt in (14, 0, 8) else 4
    X, Y = (w + tw - 1) // tw, (h + th - 1) // th
    length = X * Y * (64 if fmt == 6 else 32)
    data = pixels[:length]
    assert len(data) == length
    key = f"tex1_{w}x{h}_" + xxhash.xxh64(data).hexdigest()
    v = np.frombuffer(data, np.uint8)
    if fmt in (0, 8):
        v = np.stack([v >> 4, v & 15], 1).ravel()
        if fmt == 0:
            v = v * 17
    if fmt == 14:
        t = v.reshape(-1, 8)
        col = t[:, :4].copy().view(">u2").astype("int32")
        left, right = np.moveaxis(rgb(col, 4).astype("int32"), 1, 0)
        u = (left * 5 + right * 3) // 8
        z = (left * 3 + right * 5) // 8
        mask = col[:, 0] <= col[:, 1]
        u[mask] = (left[mask] + right[mask]) // 2
        z[mask] = u[mask]
        z[mask, 3] = 0
        colors = np.stack([left, right, u, z], 1).astype("uint8")
        code = (t[:, 4:, None] >> np.array([6, 4, 2, 0], np.uint8)) & 3
        c = (
            colors[np.arange(len(t))[:, None, None], code]
            .reshape(Y, X, 2, 2, 4, 4, 4)
            .transpose(0, 1, 2, 4, 3, 5, 6)
        )
    elif fmt in (0, 1, 2, 3):
        if fmt == 3:
            alpha, v = v[::2], v[1::2]
        elif fmt == 2:
            alpha, v = (v >> 4) * 17, (v & 15) * 17
        else:
            alpha = v
        c = np.stack([v, v, v, alpha], -1)
    elif fmt in (4, 5):
        c = rgb(v.view(">u2"), fmt)
    elif fmt == 6:
        c = (
            v.reshape(-1, 2, 16, 2)
            .transpose(0, 2, 1, 3)
            .reshape(-1, 4)[:, [3, 2, 1, 0]]
        )
    else:
        assert fmt in (8, 9)
        count, _, typ, ptr = struct.unpack_from(">HHII", a, pal)
        raw = a[ptr : ptr + count * 2]
        key += (
            "_"
            + xxhash.xxh64(raw[int(v.min()) * 2 : (int(v.max()) + 1) * 2]).hexdigest()
        )
        c = rgb(np.frombuffer(raw, ">u2"), typ + 3)[v]
    return (
        key + "_" + str(fmt),
        c.reshape(Y, X, th, tw, 4)
        .transpose(0, 2, 1, 3, 4)
        .reshape(Y * th, X * tw, 4)[:h, :w]
        .copy(),
    )
