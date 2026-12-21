"""GFEJ01 Sally menu: enter the native skill editor as a blocking map child."""
from patch_ppc import PPC, branch

GROUP = 'Preparation skills'
# Last word of the 0x80005680 padding after the Laguz stone return branch.
FLAG = 0x8000569C
START, END = 0x8179A400, 0x8179A600
TABLE, OBJECT, VTABLE = START + 0x100, START + 0x130, START + 0x140
RETURN_SCRIPT = START + 0x1A0
SALLY_FADE, SALLY_RESTORE = 0x8028A3C8, 0x8028A480
NATIVE_TABLE, ITEM_VTABLE = 0x8028A35C, 0x8028A7D0
INSERT = 4
SKILL_ID = 0x89
OUTFIT, EDUCATE = 0x8016C058, 0x801BC054
NAME, HELP = 0x80167CE4, 0x80167D10
SET_TABLE, REMEMBER, OPEN = 0x80117DF0, 0x80119044, 0x80115ED0
PRE = {SET_TABLE: 0x38A5A35C, REMEMBER: 0x38030080, OPEN: 0x48056189}
SELECTED, ROWS = -0x7360, -0x7368  # r13
ACTION = 0x802ED5D0
BEQ, BNE, BLT = 0x41820000, 0x40820000, 0x41800000


def build():
    from laguz_transform_lab import rom
    assert all(rom.u32(a) == word for a, word in PRE.items())
    assert rom.u32(FLAG) == 0 and rom.u32(SET_TABLE - 16) == 0x3CA08029
    rows = [rom.u32(NATIVE_TABLE + i*4) for i in range(10)]
    assert rows == [0x803653F0 + 8*i for i in range(9)] + [0]
    vtable = [rom.u32(ITEM_VTABLE + i*4) for i in range(21)]
    assert vtable[3:5] == [0x801196A8, 0x801196D4]
    assert vtable[8] == 0x801196E4 and vtable[11] == 0x801196F8

    c = PPC(START, TABLE)
    hooks = {SET_TABLE: branch(SET_TABLE, c.pc)}
    c.e(PRE[SET_TABLE])
    c.d(15, 12, 0, FLAG >> 16)
    c.lwz(12, 12, FLAG & 0xffff)
    c.cmp(12, 1)
    c.j(BNE, 'table_ready')
    c.load_address(5, TABLE)
    c.label('table_ready')
    c.tail(SET_TABLE + 4)

    # The native input loop records a table index, including hidden commands.
    # Use the active table, so an already-created menu keeps its original IDs.
    hooks[REMEMBER] = branch(REMEMBER, c.pc)
    c.e(PRE[REMEMBER])
    c.lwz(11, 13, ROWS)
    c.load_address(12, TABLE)
    c.cmpw(11, 12)
    c.j(BNE, 'remember')
    c.cmp(3, INSERT)
    c.j(BLT, 'remember')
    c.li(0, SKILL_ID)
    c.j(BEQ, 'remember')
    c.addi(0, 3, 0x7f)
    c.label('remember')
    c.tail(REMEMBER + 4)

    # Reuse the item's hide/restore path. Switch to Skills (0x81) only
    # after Sally consumed the Items action. Never open the base/BEXP selector.
    hooks[OPEN] = branch(OPEN, c.pc, True)
    c.lbz(12, 13, SELECTED)
    c.cmp(12, SKILL_ID)
    c.j(BEQ, 'skills')
    c.tail(OUTFIT)
    c.label('skills')
    c.load_address(12, ACTION)
    c.li(0, 0x81)
    c.stb(0, 12, 0)
    # BasesEducate exits through a black fade (mode 3). At the base its
    # parent fades back in. Sally normally relies on BasesOutfit to do it.
    # This CALL already advanced the parent's PC to SALLY_RESTORE. Resume
    # through Sally's own mode-2 fade instead, then restore the map and menu.
    # Keep the original script root so GOTO 1 resolves in BMapSallyProc.
    c.load_address(12, RETURN_SCRIPT)
    c.stw(12, 3, 4)
    c.tail(EDUCATE)

    vtable[3:5] = [NAME, HELP]
    vtable[8] = c.pc
    c.lbz(0, 13, SELECTED)
    c.d(8, 0, 0, SKILL_ID)  # subfic
    c.e(0x7C000034)  # cntlzw
    c.e(0x5403DE3E)  # srwi r3,r0,5
    c.e(0x4E800020)
    vtable[11] = c.pc
    c.tail(0x801196F8)
    words = c.finish()
    assert rom.u32(SALLY_RESTORE - 4) == 0x80115E90
    resume = [rom.u32(a) for a in (SALLY_FADE, SALLY_FADE + 4,
                                   SALLY_RESTORE, SALLY_RESTORE + 4, SALLY_RESTORE + 8)]
    assert resume == [0x00022103, 200, 0x201A, 0x80115CE0, 0x0001100C]
    assert RETURN_SCRIPT + len(resume)*4 <= END
    words.update({RETURN_SCRIPT + 4*i: v for i, v in enumerate(resume)})
    rows.insert(INSERT, OBJECT)
    words[OBJECT] = VTABLE
    for addr, values, limit in ((TABLE, rows, OBJECT), (VTABLE, vtable, RETURN_SCRIPT)):
        assert addr + 4*len(values) <= limit
        words.update({addr + 4*i: v for i, v in enumerate(values)})
    return words, hooks, PRE.copy()


def add(definitions, enabled):
    for state, value in (('ON', 1), ('OFF', 0)):
        name = f'$FE09 - {GROUP} {state}'
        definitions[name] = [f'0x{FLAG:08X}:dword:0x{value:08X}:0x{1-value:08X}']
        if value:
            enabled.append(name)
