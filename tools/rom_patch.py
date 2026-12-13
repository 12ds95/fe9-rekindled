"""Read GCZ blocks without writing to the source file."""

import pathlib, struct, zlib

RAW = 1 << 63


def require(condition, message):
    if not condition:
        raise SystemExit("错误: " + message)


class Gcz:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.f = self.path.open("rb")
        self.header = struct.unpack("<IIQQII", self.f.read(32))
        magic, _, self.stored, self.disc, self.bs, self.count = self.header
        require(magic == 0xB10BC001, f"{self.path.name} 不是 GCZ")
        self.pointers = struct.unpack(f"<{self.count}Q", self.f.read(self.count * 8))
        self.checksums = struct.unpack(f"<{self.count}I", self.f.read(self.count * 4))
        self.base = 32 + self.count * 12
        require(self.path.stat().st_size == self.base + self.stored, f"{self.path.name} 大小与头部不符")
        self.dol_offset = struct.unpack(">I", self.read(0x420, 4))[0]
        h = self.read(self.dol_offset, 0xD8)
        offsets, addresses, sizes = (struct.unpack(">18I", h[i : i + 0x48]) for i in (0, 0x48, 0x90))
        self.sections = [(a, s, o) for o, a, s in zip(offsets, addresses, sizes) if s]

    def stored_block(self, i):
        start = self.pointers[i] & ~RAW
        end = self.pointers[i + 1] & ~RAW if i + 1 < self.count else self.stored
        self.f.seek(self.base + start)
        data = self.f.read(end - start)
        require(zlib.adler32(data) & 0xFFFFFFFF == self.checksums[i], f"{self.path.name} 块 {i} 校验和错误")
        return data, self.pointers[i] & RAW

    def block(self, i):
        data, raw = self.stored_block(i)
        return data if raw else zlib.decompress(data)

    def read(self, offset, size):
        data = b"".join(self.block(i) for i in range(offset // self.bs, (offset + size - 1) // self.bs + 1))
        return data[offset % self.bs : offset % self.bs + size]

    def locate(self, address):
        hits = [
            self.dol_offset + o + address - a
            for a, s, o in self.sections
            if a <= address and address + 4 <= a + s
        ]
        require(
            len(hits) == 1 and address % 4 == 0,
            f"地址 {address:#x} 不在 main.dol 的已加载段内，不能写入 ROM",
        )
        return hits[0]

    def word(self, address):
        return struct.unpack(">I", self.read(self.locate(address), 4))[0]
