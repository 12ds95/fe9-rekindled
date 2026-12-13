"""Read-only local FE9/FE10 animation archive inspection (no game assets in Git)."""

import struct


def decompress(b):
    if b[:1] != b"\x10":
        return b
    n = int.from_bytes(b[1:4], "little")
    assert 0 < n <= 64 * 1024 * 1024
    out = bytearray()
    i = 4
    while len(out) < n:
        flags = b[i]
        i += 1
        for bit in range(7, -1, -1):
            if len(out) == n:
                break
            if flags & (1 << bit):
                v = int.from_bytes(b[i : i + 2], "big")
                i += 2
                length = (v >> 12) + 3
                distance = (v & 4095) + 1
                assert distance <= len(out) and len(out) + length <= n
                for _ in range(length):
                    out.append(out[-distance])
            else:
                out.append(b[i])
                i += 1
    return bytes(out)


def unpack(b):
    b = decompress(b)
    assert b[:4] == b"pack"
    n = int.from_bytes(b[4:6], "big")
    assert 8 + n * 16 <= len(b)
    files = {}
    for i in range(n):
        zero, name, start, size = struct.unpack_from(">4I", b, 8 + i * 16)
        assert zero == 0 and name < len(b) and start + size <= len(b)
        name = b[name : b.index(b"\0", name)].decode("ascii")
        assert name not in files
        files[name] = b[start : start + size]
    return files
