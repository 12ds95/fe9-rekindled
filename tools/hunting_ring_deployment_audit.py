"""Read-only candidate sources in actual GFEJ01 deployment files, all difficulties."""

import struct, hashlib
from rom_patch import Gcz
from laguz_item_reference_audit import files
from laguz_assets import unpack
from fe9_charm_distribution_audit import deployment_fields
from laguz_transform_lab import rom


def inspect(chapters=(10, 11, 19, 24, 25, 26), *, include_common=False):
    disc = Gcz(rom.WIDE)
    result = []
    try:
        for filename, off, size in files(disc):
            if filename not in {f"zmap/bmap{i}/dispos.cmp" for i in chapters}:
                continue
            for member, b in unpack(disc.read(off, size)).items():
                if not (include_common and member == "dispos_c.bin") and member not in ("dispos_n.bin", "dispos_h.bin", "dispos_m.bin"):
                    continue
                total, extent, relocs, nsec = struct.unpack_from(">4I", b)
                assert total == len(b)
                table = 32 + extent + 4 * relocs
                names = table + 8 * nsec

                def text(pos):
                    return b[pos : b.index(0, pos)].decode("ascii")

                roots = {
                    text(names + n): p
                    for p, n in (struct.unpack_from(">II", b, table + i * 8) for i in range(nsec))
                }
                for group, start in roots.items():
                    end = min([v for v in roots.values() if v > start] + [extent])
                    n = b[32 + start]
                    if end - start < 4 + n * 108:
                        continue
                    units = []
                    for i in range(n):
                        row = b[36 + start + i * 108 : 36 + start + (i + 1) * 108]

                        def key(at):
                            v = int.from_bytes(row[at : at + 4], "big")
                            return text(32 + v) if v else None

                        units.append(
                            {
                                "row": i,
                                "pid": key(0),
                                "job": key(4),
                                "items": [key(j) for j in range(12, 44, 4)],
                                "skills": [key(j) for j in range(44, 64, 4)],
                                "ai": [key(j) for j in (76, 80, 84)],
                                **deployment_fields(row),
                            }
                        )
                    result.append(
                        {
                            "file": filename,
                            "member": member,
                            "group": group,
                            "sha256": hashlib.sha256(b).hexdigest(),
                            "units": units,
                        }
                    )
    finally:
        disc.f.close()
    return {
        "game": "GFEJ01",
        "scope": "Read-only candidate metadata; no deployment changes",
        "groups": result,
    }
