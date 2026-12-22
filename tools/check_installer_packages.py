"""Check actual offline assets in the Android and Windows 0.2 installers."""
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile
import sys
import zlib


def windows_assembly(data, name):
    # .NET single-file bundle v6 (the header offset immediately precedes the marker).
    marker = data.index(bytes.fromhex("8b1202b96a612038727b930214d7a032"))
    header, = unpack_from("<Q", data, marker-8)
    major, minor, count = unpack_from("<III", data, header)
    if (major, minor) != (6, 0):
        raise ValueError("Unsupported bundle format")
    cursor = header + 12

    def string():
        nonlocal cursor
        size = 0
        for shift in range(0, 35, 7):
            n = data[cursor]
            cursor += 1
            size |= (n & 127) << shift
            if n < 128:
                cursor += size
                return data[cursor-size:cursor].decode()
        raise ValueError("Invalid bundle string")

    string()
    cursor += 40
    for _ in range(count):
        offset, size, packed, kind = unpack_from("<QQQB", data, cursor)
        cursor += 25
        if string() == name and kind == 1:
            raw = data[offset:offset+(packed or size)]
            assembly = zlib.decompress(raw, -15) if packed else raw
            if len(assembly) != size:
                raise ValueError("Incomplete installer assembly")
            return assembly
    raise ValueError("Missing installer assembly")


def check(recipes, exe, apk):
    assembly = windows_assembly(exe.read_bytes(), exe.with_suffix(".dll").name)
    with ZipFile(apk) as package:
        assets = sorted(path for path in package.namelist() if path.startswith("assets/"))
        if assets != ["assets/full.gz", "assets/hd.gz", "assets/plus.gz"]:
            raise ValueError(assets)
        for path in assets:
            data = (recipes / Path(path).name).read_bytes()
            if not data or package.read(path) != data or assembly.count(data) != 1:
                raise ValueError("Missing or different recipe: " + path)
            print("Verified Windows and Android", path, len(data))


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
