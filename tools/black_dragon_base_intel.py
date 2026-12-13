"""Append the mysterious traveller to Chapter 31's native base reports."""

import struct

from fe9_text import encode_chinese
from patch_ppc import PPC, branch


BASE = 0x817BE000
BIND, ACTIVE, DIRECTORY = BASE, BASE + 4, BASE + 0x40
EVENT, SCRIPT = BASE + 0x200, BASE + 0x240
TITLE, TALK_KEY, CLEAR_KEY = BASE + 0x300, BASE + 0x320, BASE + 0x340
TALK, GUEST_NAME, NATIVE_NAME = BASE + 0x360, BASE + 0x440, BASE + 0x450
LOAD, NORMALIZE = BASE + 0x800, 0x800138D4
TITLE_MARKER = 0x150  # The suffix of the existing F15154730 string, unused as a key.
FLAG_OFFSET = 0x48  # The sixth native base report flag, registered by C31.
BEQ, BNE = 0x41820000, 0x40820000
REPORT_KEY = b"MS_31_INFO_KURTH"
REPORT_TITLE = "谜之旅人"
ELLIPSIS = b"$MC\x81c\x81c$MD"


def report_text(template):
    background, delimiter, _ = template.partition(b"$<")
    assert delimiter and background.startswith(b"$R") and b"$B" in background
    return (
        background
        + delimiter
        + b"$F3$FCL_IKE2|$F3$P"
        + encode_chinese("你找我？")
        + b"$K"
        + b"$F1$FCL_KURTHNAGA|$F1$P"
        + ELLIPSIS
        + b"$K"
        + b"$F1$FD$F3$P"
        + ELLIPSIS
        + encode_chinese("走了啊。")
        + b"$K"
    )


def build(scene, talk, rom):
    strings, table = struct.unpack_from("<2I", scene, 0x24)
    assert (strings, table) == (0x2C, 0x1E5C)
    assert scene[TITLE_MARKER - 1 : TITLE_MARKER + 9] == b"F15154730\0"
    entries = 0
    while struct.unpack_from("<I", scene, table + entries * 4)[0]:
        entries += 1
    assert entries == 67 and DIRECTORY + (entries + 2) * 4 <= EVENT

    def call(key, count):
        offset = scene.index(key + b"\0", strings, table) - strings
        return b"\x38" + struct.pack(">HB", offset, count)

    event = bytearray(scene[0x1FC0:0x1FDC])
    assert event[0xC:0x10] == b"\x0e\x00\x03\x00"
    struct.pack_into("<4H", event, 0x10, entries, 0, FLAG_OFFSET, TITLE_MARKER - strings)
    script = call(b"Check", 0) + b"\x3d\x00\x05\x19\x01\x39"
    for address in (TALK_KEY, CLEAR_KEY):
        script += b"\x1b" + struct.pack(">I", address) + call(b"TalkEvent", 1) + b"\x20"
    script += bytes((0x1C, FLAG_OFFSET)) + call(b"set", 1) + b"\x20\x19\x00\x39"

    words = {BIND: 0, ACTIVE: 0}
    for address, raw, end in (
        (EVENT, bytes(event), SCRIPT),
        (SCRIPT, script, TITLE),
        (TITLE, encode_chinese(REPORT_TITLE) + b"\0", TALK_KEY),
        (TALK_KEY, REPORT_KEY + b"\0", CLEAR_KEY),
        (CLEAR_KEY, b"MS_31_INFO_KURTH_END\0", TALK),
        (TALK, talk + b"\0", GUEST_NAME),
        (GUEST_NAME, b"???\0", NATIVE_NAME),
        (NATIVE_NAME, b"MPID_KURTHNAGA\0", LOAD),
    ):
        padded = raw + bytes(-len(raw) % 4)
        assert address + len(padded) <= end
        words.update({address + i * 4: word for i, (word,) in enumerate(struct.iter_unpack(">I", padded))})

    c = PPC(LOAD, BASE + 0xA00)
    for offset, expected in ((0, 0x636D6200), (4, 0x4333312E), (8, 0x636D6200), (0x28, table)):
        c.lwz(0, 29, offset)
        c.load_address(4, expected)
        c.cmpw(0, 4)
        c.j(BNE, "native")
    c.load_address(4, BIND)
    c.stw(29, 4, 0)
    c.li(0, 0)
    c.stw(0, 4, ACTIVE - BIND)
    c.addi(4, 29, table)
    c.load_address(5, DIRECTORY)
    c.li(6, entries)
    c.e(0x7CC903A6)  # mtctr r6
    c.label("copy")
    c.lwz(0, 4, 0)
    c.stw(0, 5, 0)
    c.addi(4, 4, 4)
    c.addi(5, 5, 4)
    c.j(0x42000000, "copy")
    c.load_address(6, EVENT)
    c.sub(0, 6, 29)
    c.x(662, 0, 0, 5)  # stwbrx r0,0,r5: native little-endian scene offset
    c.li(0, 0)
    c.stw(0, 5, 4)
    c.stw(0, 6, 0)
    c.addi(7, 6, 4)
    c.load_address(0, SCRIPT)
    c.sub(0, 0, 29)
    c.x(662, 0, 0, 7)
    # Native normalization overwrites this descriptor on publication.
    for offset in range(0xC, len(event), 4):
        c.load_address(0, struct.unpack_from(">I", event, offset)[0])
        c.stw(0, 6, offset)
    c.load_address(4, DIRECTORY)
    c.sub(4, 4, 29)
    c.stw(4, 29, 0x28)
    c.label("native")
    assert rom.u32(NORMALIZE) == 0x801D0024
    c.e(rom.u32(NORMALIZE))
    c.tail(NORMALIZE + 4)
    words.update(c.finish())
    return words, branch(NORMALIZE, LOAD)
