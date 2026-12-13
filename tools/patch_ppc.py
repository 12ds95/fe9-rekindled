"""Small PowerPC emitter for the guarded GFEJ01 OnFrame payload."""

from laguz_status_labels_lab import Code
from laguz_transform_lab import branch


class PPC(Code):
    def d(self, op, rt, ra, imm):
        assert -32768 <= imm <= 65535
        self.e(op << 26 | rt << 21 | ra << 16 | (imm & 0xFFFF))

    def x(self, op, rt, ra, rb, rc=False):
        self.e(31 << 26 | rt << 21 | ra << 16 | rb << 11 | op << 1 | rc)

    def li(self, rd, v):
        self.d(14, rd, 0, v)

    def load_address(self, rd, a):
        self.d(15, rd, 0, a >> 16)
        self.d(24, rd, rd, a & 0xFFFF)

    def addi(self, rd, ra, imm):
        self.d(14, rd, ra, imm)

    def lwz(self, rd, ra, off):
        self.d(32, rd, ra, off)

    def stw(self, rs, ra, off):
        self.d(36, rs, ra, off)

    def lbz(self, rd, ra, off):
        self.d(34, rd, ra, off)

    def stb(self, rs, ra, off):
        self.d(38, rs, ra, off)

    def lhz(self, rd, ra, off):
        self.d(40, rd, ra, off)

    def cmp(self, ra, v):
        self.d(11, 0, ra, v)

    def cmpw(self, ra, rb, *, unsigned=False):
        self.x(32 if unsigned else 0, 0, ra, rb)

    def mr(self, rd, rs):
        self.x(444, rs, rd, rs)

    def andi(self, rd, rs, mask):
        self.d(28, rs, rd, mask)

    def add(self, rd, ra, rb):
        self.x(266, rd, ra, rb)

    def sub(self, rd, ra, rb):
        self.x(40, rd, rb, ra)

    def slwi(self, rd, rs, shift):
        self.e(0x54000000 | rs << 21 | rd << 16 | shift << 11 | (31 - shift) << 1)

    def srwi(self, rd, rs, shift):
        self.e(0x54000000 | rs << 21 | rd << 16 | (32 - shift) << 11 | shift << 6 | 62)

    def jmp(self, name, *, link=False):
        self.fix.append((self.pc, 0x48000000 | link, name))
        self.e(0)

    def tail(self, address):
        self.e(branch(self.pc, address))

    def enter(self, first=32, size=32):
        self.d(37, 1, 1, -size)
        self.e(0x7C0802A6)  # mflr r0
        self.stw(0, 1, size + 4)
        if first < 32:
            self.d(47, first, 1, size - 4 * (32 - first))

    def leave(self, first=32, size=32, *, returns=True):
        if first < 32:
            self.d(46, first, 1, size - 4 * (32 - first))
        self.lwz(0, 1, size + 4)
        self.e(0x7C0803A6)  # mtlr r0
        self.addi(1, 1, size)
        if returns:
            self.e(0x4E800020)

    def finish(self):
        assert self.pc <= self.limit, (hex(self.pc), hex(self.limit))
        for a, op, name in self.fix:
            delta = self.labels[name] - a
            mask = 0x03FFFFFC if op >> 26 == 18 else 0xFFFC
            assert -(mask + 4) // 2 <= delta < (mask + 4) // 2
            self.words[a] = op | (delta & mask)
        return self.words
