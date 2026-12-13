"""Native full-battle Laguz gauge overlay for verified GFEJ01.
Display-only: native pending arithmetic runs on a stack copy; real units and
commit timing are unchanged. No persistent state.
"""

import struct

SITE = 0x800D2D48
ORIGINAL = 0x480F23D1
ENTRY = 0x80005200
# Keep the original pages and extend through verified padding after the
# exception stubs. Page ends beside transformation code and flags are explicit.
PAGES = (
    0x80005200,
    0x80005300,
    0x80003500,
    0x80003600,
    0x800041E0,
    0x800042E0,
    0x800047E0,
    0x80004AE0,
    0x80004BE0,
    0x800050E0,
    0x800051E0,
)
CONSTANTS = 0x800050F0
HUD_ENDS = {
    **{p: p + 0x20 for p in PAGES[4:]},
    0x80003600: 0x80003678,
    0x800041E0: 0x800041FC,
    0x800050E0: CONSTANTS,
}
DATA = 0x80003700
STATE_HELPER = 0x80004E00
# Native action flags at 0x8032FBA8. Staves (0x4) and items (0x8) use
# the battle HUD but skip the actual post-combat gauge update.
STAFF_OR_ITEM = 0x000C
ACTION_FLAGS = 0x800051EC


def branch(a, b, link=False):
    assert (b - a) % 4 == 0 and -0x2000000 <= b - a < 0x2000000
    return 0x48000000 | ((b - a) & 0x3FFFFFC) | int(link)


class Code:
    def __init__(self, pages=PAGES, ends=None):
        self.pages = pages
        self.pc = pages[0]
        self.page = 0
        self.words = {}
        self.labels = {}
        self.fix = []
        self.ends = {p: (p & ~0xFF) + 0xAC for p in pages}
        self.ends.update(ends or {})

    def room(self):
        if self.pc == self.ends[self.pages[self.page]] - 4:
            self.page += 1
            assert self.page < len(self.pages), "HUD code cave exhausted"
            target = self.pages[self.page]
            self.words[self.pc] = branch(self.pc, target)
            self.pc = target

    def emit(self, w):
        self.room()
        a = self.pc
        self.words[a] = w
        self.pc += 4
        return a

    def label(self, n):
        self.room()
        self.labels[n] = self.pc

    def jump(self, op, n):
        self.fix.append((self.emit(op), op, n))

    def call(self, target):
        a = self.emit(0)
        self.words[a] = branch(a, target, True)

    def finish(self):
        for a, op, n in self.fix:
            self.words[a] = op | (
                (self.labels[n] - a) & (0x3FFFFFC if op & 0xFC000000 == 0x48000000 else 0xFFFC)
            )
        assert all(any(p <= a < self.ends[p] for p in self.pages) for a in self.words)
        return self.words


def state_helper():
    # Read-only classification: 0 human, 1 normal beast, 2 permanent/held form.
    # Native royal SID and equipped-item exclusion, not cached writable flags.
    c = Code((STATE_HELPER,))
    e = c.emit
    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93E1001C, 0x7C7F1B78, 0x387F01BC, 0x3880000A):
        e(w)
    c.call(0x80103538)
    e(0x2C030000)
    c.jump(0x40820000, "permanent")
    e(0x7FE3FB78)
    c.call(0x800902D8)
    e(0x2C030000)
    c.jump(0x40820000, "permanent")
    e(0x387F01BC)
    e(0x38800009)
    c.call(0x80103538)
    c.jump(0x48000000, "done")
    c.label("permanent")
    e(0x38600002)
    c.label("done")
    for w in (0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    return c.finish()


def build():
    c = Code(ends=HUD_ENDS)
    e = c.emit
    call = c.call

    def li(r, v):
        e(0x38000000 | (r << 21) | (v & 65535))

    def mr(d, s):
        e(0x7C000378 | (s << 21) | (d << 16) | (s << 11))

    def addi(d, s, v):
        e(0x38000000 | (d << 21) | (s << 16) | (v & 65535))

    def lfs(f, off, r=30):
        e((48 << 26) | (f << 21) | (r << 16) | off)

    def draw_rect():
        call(0x80007790)
        call(0x800075D8)
        call(0x80007884)

    e(0x9421FD00)
    e(0x7C0802A6)
    e(0x90010304)
    e(0xBEE1001C)
    call(0x801C5118)
    e(0x3FC08000)
    e(0x63DE3700)
    li(26, 0)
    e(0x3F608033)
    addi(27, 27, -0x1104)
    c.label("unit")
    # Match the native GaugeL/GaugeR draw guard at 800dcf3c. The UI stores
    # these pointers in participant order, while +274 orders screen sides.
    e(0x5740103A)
    addi(3, 31, 0xA4)
    e(0x7C63002E)  # lwzx r3,r3,r0
    e(0x2C030000)
    c.jump(0x41820000, "next")
    for op in (0x8803003C, 0x8803002C):
        e(op)
        e(0x2C000000)
        c.jump(0x41820000, "next")
    e(0x80830038)
    e(0x2C040000)
    c.jump(0x41820000, "next")
    e(0x8804002C)
    e(0x2C000000)
    c.jump(0x41820000, "next")
    # Parent alpha animates with the native HP window, including dialogue.
    # Quantize just as the native health fill does before submitting.
    e(0x3CA08000)
    lfs(0, 0x6C, 4)
    lfs(1, (CONSTANTS + 8) & 0xFFFF, 5)
    e(0xEC000072)  # fmuls f0,f0,f1
    e(0xFC00001E)
    e(0xD8010040)
    e(0x82E10044)  # fctiwz ; stfd ; lwz r23
    e(0x2C170000)
    c.jump(0x40810000, "next")
    # Use the HP gauge draw depth, so the native screen fade covers both.
    e(0x80030044)
    e(0x3C604330)
    e(0x90610040)
    e(0x90010044)
    e(0xC8010040)
    e(0xC8250000 | (CONSTANTS & 0xFFFF))
    e(0xEC000828)
    e(0xD0010048)
    addi(3, 27, 0x1BC)
    li(4, 8)
    call(0x80103538)
    e(0x2C030000)
    c.jump(0x41820000, "next")
    mr(3, 27)
    call(0x8003B404)
    e(0x547D063E)  # clrlwi r29,r3,24
    e(0x281D0014)
    c.jump(0x40810000, "clamped")
    li(29, 20)
    c.label("clamped")
    # Animate the pending result in the settle window and keep it while HP is visible.
    # Native commit remains on the map; run its arithmetic on a stack-only copy.
    e(0x801F000C)
    e(0x2C00002C)
    c.jump(0x41800000, "value_ready")
    c.jump(0x41810000, "final_value")
    e(0x801F0010)
    e(0x2C000014)
    c.jump(0x41810000, "value_ready")
    c.label("final_value")
    e(0x881B01A8)
    e(0x2C000000)
    c.jump(0x41820000, "value_ready")
    call(ACTION_FLAGS)
    c.jump(0x40820000, "value_ready")
    e(0x2C1A0000)
    c.jump(0x41820000, "copy_unit")
    e(0x70600100)
    c.jump(0x40820000, "value_ready")
    c.label("copy_unit")
    addi(3, 1, 0x60)
    mr(4, 27)
    li(5, 0xA0)
    e(0x7CA903A6)
    c.label("copy_word")
    e(0x80040000)
    e(0x90030000)
    addi(3, 3, 4)
    addi(4, 4, 4)
    c.jump(0x42000000, "copy_word")
    addi(3, 1, 0x60)
    call(0x8003B328)
    addi(3, 1, 0x60)
    call(0x8003B404)
    e(0x801F000C)
    e(0x2C00002C)
    c.jump(0x40820000, "target_value")
    e(0x801F0010)
    e(0x2C00000A)
    c.jump(0x40810000, "target_value")
    e(0x7C63EA14)
    e(0x5463F87E)  # midpoint (old+new)/2, both nonnegative
    c.label("target_value")
    mr(29, 3)
    c.label("value_ready")
    mr(3, 27)
    call(STATE_HELPER)
    mr(25, 3)
    e(0x839F0274)
    e(0x7F9CD278)  # lwz r28,274(r31); xor r28,r28,r26
    e(0x579C07FE)
    e(0x579C103A)  # mask side bit then slwi 2
    addi(24, 30, 0x10)
    e(0x7F18E214)  # add r24,r24,r28
    call(0x80009AF8)
    lfs(1, 0)
    lfs(2, 0)
    lfs(3, 0x48, 1)
    lfs(4, 4)
    call(0x80009D44)
    li(3, 0)
    li(4, 2)
    call(0x8000A144)
    call(0x8000A218)
    # Draw fill (human blue / transformed gold); use color selection once.
    li(3, 1)
    call(0x80007898)
    li(3, 32)
    li(4, 160)
    li(5, 224)
    mr(6, 23)
    e(0x2C190000)
    c.jump(0x41820000, "color")
    li(3, 224)
    li(4, 176)
    li(5, 64)
    e(0x2C190002)
    c.jump(0x40820000, "color")
    li(3, 184)
    li(4, 128)
    li(5, 240)
    c.label("color")
    call(0x800076AC)
    lfs(1, 0, 24)
    lfs(2, 0x18)
    lfs(4, 0x1C)
    e(0x57A0103A)
    addi(3, 30, 0x44)
    e(0x7C630214)
    lfs(3, 0, 3)
    e(0xEC61182A)
    draw_rect()
    # Primitive queue is LIFO within a batch: enqueue backing after fill.
    li(3, 1)
    call(0x80007898)
    li(3, 255)
    e(0x1CD700E6)
    e(0x7CC61B96)  # mulli r6,r23,230; divwu r6,r6,r3
    li(3, 40)
    li(4, 40)
    li(5, 48)
    call(0x800076AC)
    lfs(1, 0, 24)
    lfs(0, 0x2C)
    e(0xEC210028)
    lfs(2, 0x30)
    lfs(4, 0x34)
    lfs(3, 0, 24)
    lfs(0, 0x38)
    e(0xEC63002A)
    draw_rect()
    # Use native font and formatting path, preserving ordinary text scale.
    call(0x8000A228)
    li(3, 0)
    li(4, 0x13)
    call(0x8000A144)
    mr(3, 23)
    call(0x80009B5C)
    call(0x8000A218)
    lfs(1, 0, 24)
    lfs(0, 0x24)
    e(0xEC21002A)
    lfs(2, 0x28)
    lfs(3, 8)
    lfs(4, 0)
    li(3, 1)
    li(4, 0)
    li(5, 0)
    addi(6, 30, 0x3C)
    e(0x2C190002)
    c.jump(0x40820000, "text")
    addi(6, 30, 0x98)
    c.label("text")
    mr(7, 29)
    e(0x4CC63182)
    call(0x8000F844)
    call(0x80009AF8)
    c.label("next")
    addi(27, 27, 0x2E0)
    addi(26, 26, 1)
    e(0x2C1A0002)
    c.jump(0x41800000, "unit")
    e(0xBAE1001C)
    e(0x80010304)
    e(0x7C0803A6)
    e(0x38210300)
    e(0x4E800020)
    out = c.finish()
    raw = b"".join(
        struct.pack(">f", v)
        for v in (
            0.0,
            1.0,
            0.75,
            5.0,
            100.0,
            380.0,
            100.0,
            106.0,
            100.0,
            104.0,
            94.0,
            1.0,
            99.0,
            107.0,
            101.0,
        )
    )
    raw += b"%d/20\0\0\0"
    raw += b"".join(struct.pack(">f", i * 5.0) for i in range(21))
    raw += b"%d/20*\0\0"
    assert len(raw) <= 0xAC
    out.update({DATA + i: int.from_bytes(raw[i : i + 4], "big") for i in range(0, len(raw), 4)})
    assert not any(CONSTANTS + i in out for i in (0, 4, 8))
    out.update({CONSTANTS: 0x43300000, CONSTANTS + 4: 0, CONSTANTS + 8: 0x437F0000})
    out.update(state_helper())
    action_flags = {
        ACTION_FLAGS: 0x3C608033,
        ACTION_FLAGS + 4: 0x8063FBA8,  # r3 is reused for the defender exclusion.
        ACTION_FLAGS + 8: 0x70600000 | STAFF_OR_ITEM,
        ACTION_FLAGS + 12: 0x4E800020,
    }
    assert not out.keys() & action_flags.keys()
    out.update(action_flags)
    return out


def hooks(enabled):
    return {SITE: branch(SITE, ENTRY, True) if enabled else ORIGINAL}


def preimages():
    return {**{a: 0 for a in build()}, SITE: ORIGINAL}
