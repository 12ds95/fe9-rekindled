"""Original gold report frame with a dark fill for readable white HUD text."""

import struct

from laguz_status_labels_lab import Code
from laguz_transform_lab import branch, rom

DRAW, LOAD, RELEASE = 0x817E13F0, 0x817E1580, 0x817E15C0
DRAW_POSITIONED = DRAW + 4
BEXP_FRAME = 0x817E1600
REPORT_TPL = 0x80275A92
FRAME_SIZE = 32 + 8 * 36


def frame_data(address, x0, y0, x3, y3):
    x1, x2, y1, y2 = x0 + 26, x3 - 26, y0 + 18, y3 - 18
    raw = bytearray(struct.pack(">8f", x0 + 2, y0 + 2, x3 - 2, y3 - 2, 0, -1, 30, 1))
    # The report stores four corners plus horizontal and vertical gold
    # strips. Crop the transparent texture padding and mirror opposing strips.
    tiles = (
        (0, x0, y0, x1, y1, 0, 0, 26, 18),
        (1, x2, y0, x3, y1, 0, 0, 26, 18),
        (2, x0, y2, x1, y3, 0, 0, 26, 18),
        (3, x2, y2, x3, y3, 0, 0, 26, 18),
        (4, x1, y0, x2, y0 + 4, 0, 0, 8, 4),
        (4, x1, y3 - 4, x2, y3, 0, 4, 8, 0),
        (5, x0, y1, x0 + 4, y2, 0, 0, 4, 8),
        (5, x3 - 4, y1, x3, y2, 4, 0, 0, 8),
    )
    for tile in tiles:
        raw.extend(struct.pack(">I8f", *tile))
    assert len(raw) == FRAME_SIZE
    return {address + 4 * i: w for i, (w,) in enumerate(struct.iter_unpack(">I", raw))}


def build():
    assert rom.D[rom.fo(REPORT_TPL) : rom.fo(REPORT_TPL) + 18] == b"window/report.tpl\0"
    c = Code(DRAW, LOAD)
    emit = lambda *words: [c.e(w) for w in words]
    # r3 = acquired TPL, r4 = rectangle table, positioned entry r5 = x/y offset.
    emit(0x38A00000)
    assert c.pc == DRAW_POSITIONED
    emit(0x9421FFE0, 0x7C0802A6, 0x90010024, 0xBF810010, 0x7CBC2B78, 0x7C7D1B78, 0x7C9E2378, 0x3BE00000)
    c.call(0x8000A228)
    emit(0xC03E0010, 0xC05E0010, 0xC07E0018, 0xC09E001C)
    c.call(0x80009D44)
    emit(0xC03E0014)
    c.call(0x80009BDC)
    emit(0x38600000, 0x38800012)
    c.call(0x8000A144)
    c.call(0x80009B68)
    c.call(0x8000A218)
    emit(0x38600001)
    c.call(0x80007898)
    emit(0xC03E0000, 0xC05E0004, 0xC07E0010, 0xFC801890)
    c.j(0x48000001, "offset")
    c.call(0x80007838)
    emit(0xC03E0008, 0xC05E000C, 0xC07E0010, 0xFC801890)
    c.j(0x48000001, "offset")
    c.call(0x80007818)
    emit(0x38600013, 0x38800023, 0x38A00039, 0x38C000F3)
    c.call(0x800076AC)
    c.call(0x800075D8)
    c.call(0x80007884)
    emit(0xC03E0014, 0x3BDE0020)
    c.call(0x80009BDC)
    c.label("tile")
    c.call(0x8000A228)
    emit(0x7FA3EB78, 0x809E0000, 0x38A00011)
    c.call(0x80009F60)
    c.call(0x8000A218)
    emit(0x38600001)
    c.call(0x80007898)
    emit(0xC03E0004, 0xC05E0008, 0xC07E0014, 0xC09E0018)
    c.j(0x48000001, "offset")
    c.call(0x80007838)
    emit(0xC03E000C, 0xC05E0010, 0xC07E001C, 0xC09E0020)
    c.j(0x48000001, "offset")
    c.call(0x80007818)
    emit(0x386000FF, 0x388000FF, 0x38A000FF, 0x38C000FF)
    c.call(0x800076AC)
    c.call(0x800075D8)
    c.call(0x80007884)
    emit(0x3BFF0001, 0x3BDE0024, 0x2C1F0008)
    c.j(0x41820000, "return")
    c.e(branch(c.pc, c.labels["tile"]))
    c.label("return")
    emit(0xBB810010, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020)
    c.label("offset")
    emit(0x2C1C0000, 0x4D820020, 0xC0BC0000, 0xC0DC0004, 0xEC21282A, 0xEC42302A, 0x4E800020)
    words = c.finish()

    # For BEXP the native phase is blocked during the initial resource load.
    # The process owns one cache reference, released when accepting the window.
    c = Code(LOAD, RELEASE)
    emit(0x9421FFF0, 0x7C0802A6, 0x90010014, 0x90610008, 0x38630038, 0x3C808027, 0x60845A92)
    c.call(0x8006E180)
    emit(0x80810008, 0x80010014, 0x7C0803A6, 0x38210010, 0x4E800020)
    words.update(c.finish())

    c = Code(RELEASE, BEXP_FRAME)
    emit(0x9421FFF0, 0x7C0802A6, 0x90010014, 0x90610008, 0x80630038)
    c.call(0x8005BAEC)
    emit(0x80610008, 0x38000000, 0x90030038, 0x80630018, 0x80010014, 0x7C0803A6, 0x38210010)
    c.e(branch(c.pc, 0x8002DB0C))
    words.update(c.finish())
    words.update(frame_data(BEXP_FRAME, 118, 111, 490, 290))
    return words
