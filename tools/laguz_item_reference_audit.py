"""Read-only item-key reference audit. Absence of references does NOT prove an ID unused."""

import re, struct
from rom_patch import Gcz
from laguz_assets import decompress, unpack


def files(disc):
    off, size = struct.unpack(">II", disc.read(0x424, 8))
    fst = disc.read(off, size)
    count = int.from_bytes(fst[8:12], "big")
    names = count * 12
    stack = []
    for i in range(1, count):
        while stack and i >= stack[-1][1]:
            stack.pop()
        word, offset, length = struct.unpack_from(">III", fst, i * 12)
        start = names + (word & 0xFFFFFF)
        name = fst[start : fst.index(b"\0", start)].decode("ascii")
        path = "/".join([x[0] for x in stack] + [name])
        if word >> 24:
            stack.append((name, length))
        else:
            yield path, offset, length


def audit(path):
    disc = Gcz(path)
    try:
        assert disc.read(0, 6) == b"GFEJ01"
        refs = {}
        scanned = []
        errors = []
        for name, off, size in files(disc):
            if not (
                name == "FE8Data.bin"
                or name.startswith(("Scripts/", "shop/"))
                or name.endswith("/dispos.cmp")
            ):
                continue
            raw = disc.read(off, size)
            try:
                raw = decompress(raw)
                entries = unpack(raw) if raw[:4] == b"pack" else {"": raw}
            except (AssertionError, IndexError, ValueError) as e:
                errors.append({"path": name, "error": type(e).__name__})
                continue
            for sub, data in entries.items():
                label = name + (":" + sub if sub else "")
                scanned.append(label)
                for key in sorted(set(re.findall(rb"IID_[A-Z0-9_]+\x00", data))):
                    refs.setdefault(key[:-1].decode(), []).append(label)
        return {
            "game": "GFEJ01",
            "scope": "FE8Data definitions, Scripts, shop, decompressed chapter dispos",
            "warning": "String presence is a lead, not executed-reference proof. Missing keys may still have numeric/native-code references; no ID is approved for reuse.",
            "scanned_count": len(scanned),
            "scanned": scanned,
            "errors": errors,
            "references": dict(sorted(refs.items())),
        }
    finally:
        disc.f.close()
