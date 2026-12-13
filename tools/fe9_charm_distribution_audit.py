"""Read chapter deployment metadata for charm placement; never mutate assets."""

import hashlib
import struct
from rom_patch import Gcz
from laguz_item_reference_audit import files
from laguz_assets import unpack

MAPS = ("bmap13", "bmap16", "bmap20", "bmap30")
LAGUZ_JOBS = {
    "JID_CAT",
    "JID_TIGER",
    "JID_LION",
    "JID_HAWK",
    "JID_CROW",
    "JID_REDDRAGON",
    "JID_WHITEDRAGON",
    "JID_BEAST_C",
    "JID_BEAST_T",
    "JID_BEAST_L",
    "JID_BIRD_C",
    "JID_BIRD_HA",
    "JID_DRAGON_R",
    "JID_DRAGON_W",
}


def deployment_fields(row):
    """GFEJ01 801054a8 parser, exercised against native PPC in tests.

    These are raw deployment bytes, not the reordered runtime descriptor.
    Drop bit0 is interpreted by 8003e0d8; bit1 has special priority rules.
    """
    assert len(row) == 108
    return {
        "spawn_xy": list(row[92:94]),
        "destination_xy": list(row[94:96]),
        "level": row[96],
        "faction": row[97],
        "deployment_flags": row[98],
        "initial_gauge": row[75],
        "item_flags": list(row[100:108]),
        "native_drop_slots": [i for i, v in enumerate(row[100:108]) if v & 1],
    }


def inspect(path):
    disc = Gcz(path)
    result = []
    try:
        assert disc.read(0, 6) == b"GFEJ01"
        for filename, off, size in files(disc):
            if filename not in {f"zmap/{m}/dispos.cmp" for m in MAPS}:
                continue
            for member, b in unpack(disc.read(off, size)).items():
                if member not in ("dispos_n.bin", "dispos_h.bin", "dispos_m.bin"):
                    continue
                total, extent, nrel, nsec = struct.unpack_from(">4I", b)
                assert total == len(b)
                table = 32 + extent + 4 * nrel
                names = table + 8 * nsec

                def text(pos):
                    assert 0 <= pos < len(b)
                    return b[pos : b.index(0, pos)].decode("ascii")

                roots = {
                    text(names + k): p
                    for p, k in (struct.unpack_from(">II", b, table + 8 * i) for i in range(nsec))
                }
                # Only initial ordinary opposition; exclude scripted events,
                # reinforcements and separately identified boss groups.
                group = next(k for k in roots if "_first_" in k and "_boss_" not in k)
                start = roots[group]
                n = b[32 + start]
                end = min(v for v in roots.values() if v > start)
                assert end - start == 4 + n * 108, (filename, member, group)
                units = []
                for i in range(n):
                    row = b[36 + start + i * 108 : 36 + start + (i + 1) * 108]

                    def key(pos):
                        v = int.from_bytes(row[pos : pos + 4], "big")
                        return text(32 + v) if v else None

                    job = key(4)
                    if job not in LAGUZ_JOBS:
                        continue
                    items = [key(j) for j in range(12, 44, 4)]
                    skills = [key(j) for j in range(44, 64, 4)]
                    assert all(k is None or k.startswith("IID_") for k in items)
                    assert all(k is None or k.startswith("SID_") for k in skills)
                    units.append(
                        {
                            "row": i,
                            "raw_offset": hex(36 + start + i * 108),
                            "pid": key(0),
                            "job": job,
                            "items": items,
                            "skills": skills,
                            "ai": [key(j) for j in (76, 80, 84)],
                            "fixed_beast": "SID_FIXEDBEAST" in skills,
                            **deployment_fields(row),
                        }
                    )
                result.append(
                    {
                        "file": filename,
                        "member": member,
                        "sha256": hashlib.sha256(b).hexdigest(),
                        "group": group,
                        "count": n,
                        "stride": 108,
                        "laguz": units,
                    }
                )
    finally:
        disc.f.close()
    assert len(result) == 12
    return {
        "scope": "Read-only placement leads; native descriptor mapping verified with PPC parser execution",
        "native_parser": "0x801054a8",
        "constructor": "0x8003ddc0",
        "insertion_candidate": "0x8003e154",
        "native_add_item": "0x80092fb8",
        "native_drop_check": "0x80092ccc",
        "inventory_drop_flag": "item+5 bit0x40",
        "groups": result,
        "pending": ["guarded deployment hook", "selected carrier/drop policy", "live enemy drop"],
    }
