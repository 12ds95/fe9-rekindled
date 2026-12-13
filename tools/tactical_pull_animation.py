"""Blocking native Proc animates both Pull models before logical settlement.
Only visual x/y are changed here; native action finalization owns coordinates.
"""

import struct
from laguz_status_labels_lab import Code
from laguz_transform_lab import branch, rom
from patch_ppc import PPC

START, TICK, SCRIPT, DATA, DISPATCH = 0x817E0700, 0x817E0E20, 0x817E08E0, 0x817E0910, 0x817E08B0

MOTION_FLAG = 0x80003E3C
TURN, FX = 0x817E0C40, 0x817E1920
REACH, REACH_INIT = 0x817E0BD8, 0x817D7AB4
REACH_STEP = 0x817E1DF4
SET_POSE = 0x817DE218
STAGED_CAVES = ((REACH_INIT, 0x817D7B00), (SET_POSE, 0x817DE260))
POSE_PAIR = 0x817E1BC8
IMPACT = 0x817E0D00
DRAG_STEP, DRAG_WEIGHTS = 0x817E240C, 0x817E2108
REACH_STEPS = (0.5, 1.5, 3.0, 4.25, 5.0, 4.5, 3.5, 2.0, 0.0)
REACH_FRAMES = 2 * len(REACH_STEPS)
DRAG_STEPS = (0.5, 1.0, *(1.625,) * 8, 1.0, 0.5)
assert sum(DRAG_STEPS) == 16


def build(predicate, *, staged=False):
    for a, v in {
        0x8000CA70: 0x9421FFF0,
        0x8004FF0C: 0x9421FFF0,
        0x8004B0D4: 0x9421FFF0,
        0x80185404: 0x7FC4F378,
        0x80185424: 0xD3830024,
        0x8000CBFC: 0x4E800421,
        0x801854EC: 0x9421FF60,
        0x8004F154: 0x9421FFA0,
        0x802905A8: 0x0000100A,
    }.items():
        assert rom.u32(a) == v, hex(a)
    c = Code(START, DISPATCH)
    e = c.e

    def const(r, v):
        e(0x3C000000 | r << 21 | v >> 16)
        e(0x60000000 | r << 21 | r << 16 | v & 65535)

    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93E1001C, 0x93C10018, 0x7C7F1B78, 0x7C9E2378):
        e(w)
    e(0x809F0004)
    e(0x807F0000)
    c.call(predicate)
    e(0x2C030000)
    c.j(0x41820000, "end")
    const(3, SCRIPT)
    e(0x7FC4F378)
    c.call(0x8000CA70)
    e(0x2C030000)
    c.j(0x41820000, "end")
    e(0x809F0000)
    e(0x80BF0004)
    e(0x90830030)
    e(0x90A30034)
    # Model positions have tile-center offsets, which cancel in the common delta.
    for w in (
        0xC0040004,
        0xC0240008,
        0xC0450004,
        0xC0650008,
        0xD0030044,
        0xD0230048,
        0xD043004C,
        0xD0630050,
        0xEC001028,
        0xEC211828,
    ):
        e(w)  # f0=Ax-Bx, f1=Ay-By
    const(12, DATA)
    e(0xC04C0000)
    e(0xEC0000B2)
    e(0xEC2100B2)  # /16
    e(0xD0030038)
    e(0xD023003C)
    e(0x38000000 | (len(DRAG_STEPS) if staged else 16))
    e(0x90030040)
    c.label("end")
    for w in (0x83C10018, 0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    words = c.finish()
    c = Code(DISPATCH, SCRIPT)
    for w in (0x7FE3FB78, 0x7FC4F378):
        c.e(w)
    c.call(START)
    c.e(branch(c.pc, 0x80027348))
    words.update(c.finish())

    if staged:
        # Start the tackle pose directly: there is no blend Proc to outlive the
        # reach and replace either model's walk or idle after the action advances.
        init = PPC(*STAGED_CAVES[0])
        init.enter(31)
        init.mr(31, 3)
        init.li(0, REACH_FRAMES)
        init.stw(0, 31, 0x58)
        init.lwz(3, 31, 0x30)
        init.li(4, 6)
        init.call(0x8004F154)
        init.lwz(3, 31, 0x30)
        init.d(15, 0, 0, 0x3FC0)  # 1.5 clip frames per map tick
        init.stw(0, 3, 0x78)
        init.leave(31)
        words.update(init.finish())

        # Restore the native playback rate for the abbreviated walk and idle.
        action = PPC(*STAGED_CAVES[1])
        action.enter(31)
        action.mr(31, 3)
        action.call(0x8004F154)
        action.d(15, 0, 0, 0x3F80)
        action.stw(0, 31, 0x78)
        action.leave(31)
        words.update(action.finish())

        # Advance only the actor during anticipation. Both retreat paths start
        # from their original visual positions once the reach ends.
        reach = PPC(REACH_STEP, 0x817E1E40)
        reach.lwz(4, 3, 0x58)
        reach.li(0, REACH_FRAMES)
        reach.sub(0, 0, 4)
        reach.e(0x5400083A)  # rlwinm r0,r0,1,0,29: (tick // 2) * 4
        reach.load_address(5, DATA + 4)
        reach.add(5, 5, 0)
        reach.d(48, 0, 5, 0)  # lfs f0,0(r5)
        for axis, origin, delta in ((1, 0x44, 0x38), (2, 0x48, 0x3C)):
            reach.d(48, axis, 3, origin)
            reach.d(48, 3, 3, delta)
            reach.e(0xEC630032)  # fmuls f3,f3,f0
            reach.e(0xEC000028 | axis << 21 | axis << 16 | 3 << 11)  # fsubs axis,axis,f3
        reach.lwz(3, 3, 0x30)
        reach.tail(0x8004FF0C)
        assert not words.keys() & reach.words.keys()
        words.update(reach.finish())

        pose = PPC(POSE_PAIR, 0x817E1C10)
        pose.enter(31)
        pose.mr(31, 3)
        pose.stw(4, 1, 8)
        pose.lwz(3, 31, 0x30)
        pose.call(SET_POSE)
        pose.lwz(3, 31, 0x34)
        pose.lwz(4, 1, 8)
        pose.leave(31, returns=False)
        pose.tail(SET_POSE)
        words.update(pose.finish())

        drag = PPC(DRAG_STEP, 0x817E2440)
        drag.lwz(4, 3, 0x40)
        drag.d(8, 0, 4, len(DRAG_STEPS))  # subfic r0,r4,frame_count
        drag.slwi(0, 0, 2)
        drag.load_address(5, DRAG_WEIGHTS)
        drag.x(535, 0, 5, 0)  # lfsx f0,r5,r0
        for axis, offset in ((1, 0x38), (2, 0x3C)):
            drag.d(48, axis, 3, offset)
            drag.e(0xEC000032 | axis << 21 | axis << 16)  # fmuls axis,axis,f0
            drag.d(52, axis, 3, 0x5C + 4 * (axis - 1))
        drag.tail(TICK)
        words.update(drag.finish())
        words.update(
            {
                DRAG_WEIGHTS + 4 * index: int.from_bytes(struct.pack(">f", weight), "big")
                for index, weight in enumerate(DRAG_STEPS)
            }
        )

        reach = PPC(REACH, TURN)
        reach.enter(31)
        reach.mr(31, 3)
        reach.lwz(0, 31, 0x58)
        reach.cmp(0, 0)
        reach.j(0x41820000, "finish")
        reach.call(REACH_STEP)
        reach.lwz(0, 31, 0x58)
        reach.d(13, 0, 0, -1)  # addic. r0,r0,-1
        reach.stw(0, 31, 0x58)
        reach.j(0x40820000, "done")
        reach.mr(3, 31)
        reach.call(IMPACT)
        reach.mr(3, 31)
        reach.li(4, 1)  # native move loop, only during the retreat
        reach.call(POSE_PAIR)
        reach.label("finish")
        reach.mr(3, 31)
        reach.call(0x8000C158)
        reach.label("done")
        reach.leave(31)
        words.update(reach.finish())

    c = Code(TICK, 0x817E0F40)
    e = c.e
    for w in (0x9421FFF0, 0x7C0802A6, 0x90010014, 0x93E1000C, 0x7C7F1B78):
        e(w)
    dx, dy = (0x5C, 0x60) if staged else (0x38, 0x3C)
    for unit, x, y in ((0x30, 0x44, 0x48), (0x34, 0x4C, 0x50)):
        e(0xC03F0000 | x)
        e(0xC05F0000 | y)
        e(0xC01F0000 | dx)
        e(0xEC21002A)
        e(0xC01F0000 | dy)
        e(0xEC42002A)
        e(0xD03F0000 | x)
        e(0xD05F0000 | y)
        e(0x807F0000 | unit)
        c.call(0x8004FF0C)
    e(0x801F0040)
    e(0x3400FFFF)
    e(0x901F0040)
    c.j(0x40820000, "end")
    const(12, MOTION_FLAG)
    e(0x800C0000)
    e(0x2C000000)
    c.j(0x41820000, "finish")
    if staged:
        e(0x7FE3FB78)
        e(0x38800000)
        c.call(POSE_PAIR)  # native wait, both models
    else:
        e(0x807F0030)
        e(0x38800000)
        c.call(0x8004F154)
    c.label("finish")
    e(0x7FE3FB78)
    c.call(0x8000C158)
    c.label("end")
    for w in (0x83E1000C, 0x80010014, 0x7C0803A6, 0x38210010, 0x4E800020):
        e(w)
    words.update(c.finish())
    # Turn before translating, using the native shortest-path rotation Proc.
    c = Code(TURN, IMPACT)
    e = c.e
    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93E1001C, 0x7C7F1B78, 0x807F0030, 0x809F0034):
        e(w)
    c.call(0x8004B0D4)
    e(0xD03F0054)
    const(3, 0x802905A0)
    e(0x7FE4FB78)
    c.call(0x8000CA70)
    e(0x2C030000)
    c.j(0x41820000, "end")
    for w in (
        0x809F0030,
        0x90830030,
        0xC03F0054,
        0xD0230034,
        0x38000000 | (8 if staged else 16),
        0x90030038,
    ):
        e(w)
    c.label("end")
    for w in (0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    words.update(c.finish())
    # Native TACKLE cone originates at the target and expands toward the target's
    # far side (actor -> target), opposite the subsequent Pull displacement.
    if staged:
        c = Code(FX, FX + 0x30)
        e = c.e
        e(0x38000000)
        e(0x90030058)
        const(12, MOTION_FLAG)
        e(0x800C0000)
        e(0x2C000000)
        c.j(0x41820000, "slide_only")
        e(branch(c.pc, REACH_INIT))
        c.label("slide_only")
        e(branch(c.pc, IMPACT))
        words.update(c.finish())
    c = Code(IMPACT, TICK)
    e = c.e
    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024, 0x93E1001C, 0x7C7F1B78):
        e(w)
    if not staged:
        const(12, MOTION_FLAG)
        e(0x800C0000)
        e(0x2C000000)
        c.j(0x41820000, "no_motion")
        e(0x7FE3FB78)
        c.call(0x801854EC)
        c.label("no_motion")
    # Root-owned native effect finishes its own resource/animation lifecycle;
    # the short Pull movement Proc must not destroy it after sixteen ticks.
    const(3, 0x8027280D)
    e(0x38800000)
    c.call(0x80052EEC)
    e(0x2C030000)
    c.j(0x41820000, "sound")
    e(0x90610008)
    e(0x809F0034)
    for w in (0xC0240004, 0xC0440008, 0xC064000C):
        e(w)
    c.call(0x8005296C)
    for w in (0x80610008, 0x80630030, 0xC01F0054, 0xD0030024):
        e(w)
    c.label("sound")
    const(3, 0x80272818)
    e(0x80BF0034)
    for w in (0xC0250004, 0xC0450008, 0xC065000C, 0x38800064):
        e(w)
    c.call(0x80144E80)
    for w in (0x83E1001C, 0x80010024, 0x7C0803A6, 0x38210020, 0x4E800020):
        e(w)
    words.update(c.finish())
    # Proc_Start executes commands synchronously until the first yield. START
    # can populate actor/target only after the allocator returns: never call
    # TURN before this yield (recycled Proc+34 may contain e.g. float1.0).
    script = (0x100A, 0x200F, TURN, 0x100A, 0x200F, FX if staged else IMPACT)
    if staged:
        script += (0x201A, REACH)
    script += (0x201A, DRAG_STEP if staged else TICK, 0)
    words.update({SCRIPT + 4 * i: command for i, command in enumerate(script)})
    words.update(
        {
            DATA + 4 * index: int.from_bytes(struct.pack(">f", value), "big")
            for index, value in enumerate((1 / 16, *REACH_STEPS) if staged else (1 / 16,))
        }
    )
    return words
