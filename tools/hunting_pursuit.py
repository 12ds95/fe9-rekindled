"""Hunting Ring pursuit, layered over committed offensive map actions."""

import struct

from hunting_ring_eligibility import ENTRY as RING_MATCH, build as ring_matching
from hunting_ring_items import FLYING, PERSONAL
from hunting_ring_switch import FLAG as RING_FLAG
from fe9_text import encode_chinese
from laguz_item_extension_init_probe import LOOKUP
from laguz_status_labels_lab import Code
from laguz_transform_lab import branch, rom
from parity_command import OBJECT as PARITY_ENTRY, SELECTED as PARITY_SELECTION
from pursuit_effect_assets import resources as effect_resources

FLAG = 0x80003EB0
CONTEXT = 0x802ED5C8
BATTLE = 0x8032EEFC
GAME = 0x8032E788
STATE = 0x817E0284
ELIGIBLE = 0x817E02B8
START = 0x817DDB64
AFTER = 0x817DDC58
RESUME = 0x817DDDA8
MENU = 0x817DBCCC
LIST = 0x817DBD10
LIST_HEADER = LIST + 24
ATTACK = 0x817DBD30
CHARGE = 0x817DBD70
VORTEX_AVAILABLE = 0x817DBDA8
CANCEL = 0x817E0CA8
RADIUS = 0x817DD374
CANTO = 0x817DC1E4
RESET = 0x817DC240
CLAMP = 0x817DB2D4
BOOKKEEP = 0x817E20CC
MAP_EFFECT = 0x817E00C4
END_CHECK = 0x817E0B90
PURSUIT_DISPLAY = 0x817E1088
PURSUIT_LABEL = 0x817E10F0
AI_STATE = 0x817E01A8
AI_RESUME = 0x817DFA10
FOCUS = 0x817DF9A0
AI_RESUME_NEXT = 0x817E6374
AI_NATIVE = 0x817E362C
AI_SELECT = 0x817E4BE0
AI_MOVE = 0x817DD3B4
AI_WORK = 0x80329460
PHASE = 0x8032E799
AI_CANTO = 0x800F99FC
PROC_GOTO = 0x8000C040
HOSTILE = 0x817DC200
CLEAR_SELECTION = 0x817DC214
GAMBLE_AVAILABLE = 0x817DDAF8
STATIONARY_WAIT, STATIONARY_WAIT_END = 0x817D55E4, 0x817D5680

# Word offsets in session RAM. Only the current map action uses these.
ACTOR, TARGET, OFFER, ACTIVE = 0, 4, 8, 12
BUDGET, FIGHTS, KILLS, EXTRA = 16, 20, 24, 28
PERSON, TILE, PROCESS, VICTIM, ANIMATION = 32, 36, 40, 44, 48
ATTACK_ENTRY, GAMBLE_ENTRY, VORTEX_ENTRY, WAIT_ENTRY = 0x80364DAC, 0x80364DB4, 0x80364E0C, 0x80364D98
ATTACK_ACTION, GAMBLE_ACTION, VORTEX_ACTION = 15, 21, 29
NATIVE_INIT = 0x801A5524
NATIVE_CANTO = 0x800275BC
SETTLE = 0x80028058
MAP_EFFECT_CREATE = 0x80052EEC
MAP_EFFECT_BIND = 0x80052988
MAP_EFFECT_START = 0x80052328
DRAW_UNIT_RANGE = 0x800A901C
SHOW_MAP_LABEL = 0x8008FF80
MARK_MOVEMENT = 0x800EE5EC
END_MOVEMENT_RANGE = 0x800494AC
WAIT_CONFIRM = 0x80077B48
SET_MAP_CURSOR = 0x8014A5D8
CENTER_MAP_ON_UNIT = 0x8014A514

BEQ, BNE, BLE, B = 0x41820000, 0x40820000, 0x40810000, 0x48000000
BLR = 0x4E800020


def load(c, r, value):
    c.e(0x3C000000 | r << 21 | value >> 16)
    c.e(0x60000000 | r << 21 | r << 16 | (value & 0xFFFF))


def mem(c, op, r, base, offset):
    c.e(op | r << 21 | base << 16 | offset)


def lw(c, r, base, off):
    mem(c, 0x80000000, r, base, off)


def stw(c, r, base, off):
    mem(c, 0x90000000, r, base, off)


def lb(c, r, base, off):
    mem(c, 0x88000000, r, base, off)


def sb(c, r, base, off):
    mem(c, 0x98000000, r, base, off)


def li(c, r, value):
    c.e(0x38000000 | r << 21 | value)


def cmp(c, r, value=0):
    c.e(0x28000000 | r << 16 | value)


def same(c, a, b):
    c.e(0x7C000040 | a << 16 | b << 11)


def prologue(c):
    for w in (0x9421FFE0, 0x7C0802A6, 0x90010024):
        c.e(w)


def epilogue(c):
    for w in (0x80010024, 0x7C0803A6, 0x38210020):
        c.e(w)


def tail(c, address):
    c.e(branch(c.pc, address))


def active(c, context, actor, scratch, no="native"):
    """Pick up the selector only while it belongs to this committed action."""
    load(c, scratch, STATE)
    lw(c, actor, scratch, ACTIVE)
    cmp(c, actor)
    c.j(BEQ, no)
    lw(c, 0, context, 0)
    same(c, 0, actor)
    c.j(BNE, no)
    lb(c, 0, context, 0x12)
    cmp(c, 0, 1)
    c.j(BNE, no)


def combat_action(c, context, fallback="native"):
    # Parity uses the native Attack action and its own menu entry.
    lb(c, 0, context, 8)
    cmp(c, 0, ATTACK_ACTION)
    c.j(BEQ, "combat")
    cmp(c, 0, GAMBLE_ACTION)
    c.j(BEQ, "combat")
    cmp(c, 0, VORTEX_ACTION)
    c.j(BNE, fallback)
    c.label("combat")


def build(*, settle=SETTLE, canto_check=ELIGIBLE, focus=FOCUS, ai_resume=AI_RESUME):
    originals = {
        0x800269EC: branch(0x800269EC, NATIVE_INIT, True),
        0x80027018: branch(0x80027018, NATIVE_INIT, True),
        0x80027FF0: branch(0x80027FF0, NATIVE_CANTO, True),
        0x8027F770: SETTLE,
        0x80072BC0: branch(0x80072BC0, 0x80023790, True),
        0x80077598: 0x881F0012,
        0x8007723C: 0x881D0012,
        0x80077270: 0x881D0012,
        0x800755EC: 0x88030012,
        WAIT_CONFIRM: 0x3C60802F,
        0x800274D4: 0x40820038,
        0x80027508: 0x981D0011,
        0x80028218: branch(0x80028218, 0x80027444, True),
        0x80028510: branch(0x80028510, 0x80039688, True),
        0x80027634: 0x38600000,
        0x800277FC: 0x98BF0016,
        0x800273F0: branch(0x800273F0, 0x80039688, True),
        0x8027F768: 0x800BC350,
        0x800A88EC: branch(0x800A88EC, SHOW_MAP_LABEL, True),
        0x800A906C: branch(0x800A906C, 0x80039688, True),
        0x80289304: 0x00032011,  # AI conditional jump to native Canto
        0x80289308: AI_CANTO,
        0x800F9B54: 0x981C0030,  # clear the AI decision category
        0x8003988C: 0x80010014,  # native movement getter epilogue
    }
    for address, expected in originals.items():
        assert rom.u32(address) == expected, hex(address)
    for address, expected in {
        0x8027F738: 0x80027F5C,
        0x8027F760: 0x800BE068,
        0x80281D08: ATTACK_ENTRY,
        0x80281D50: VORTEX_ENTRY,
        0x80281D0C: GAMBLE_ENTRY,
        0x80077208: 0x38000000 | GAMBLE_ACTION,
        0x8027F58C: 0x800269DC,
        0x8027F5A4: 0x800269DC,  # Gamble and Attack share the committed entry.
        0x80281D68: WAIT_ENTRY,
        0x802833B4: 0x80077578,
        0x80282BBC: 0x800755D4,
        0x80075690: 0x38000000 | VORTEX_ACTION,
        0x8027F5C4: 0x80026FDC,  # Vortex dispatch
        0x80027030: 0x38800000 | ATTACK_ACTION,  # Vortex's native hit calculation mode.
        0x800279C0: 0x880D8967,  # battle animation skip byte
        0x800279D4: 0x80850CAC,  # native battle mode flags
        0x800279E0: branch(0x800279E0, 0x80097000, True),
        0x80097838: branch(0x80097838, MAP_EFFECT_CREATE, True),
        0x80098268: branch(0x80098268, MAP_EFFECT_BIND, True),
        0x80098270: branch(0x80098270, MAP_EFFECT_START, True),
    }.items():
        assert rom.u32(address) == expected, hex(address)

    # Canto initialization clears its unconfirmed destination, and native
    # action settlement centers the map cursor on that destination.
    for address, expected in {
        0x8002755C: 0x98C3000D,
        0x80027560: 0x98C3000E,
        0x80028130: 0x88A6000D,
        0x80028138: 0x8806000E,
    }.items():
        assert rom.u32(address) == expected, hex(address)

    words = {STATE + i: 0 for i in range(0, 52, 4)}
    words.update({AI_STATE: 0, AI_STATE + 4: 0})
    words.update(ring_matching())
    for i, entry in enumerate((ATTACK_ENTRY, GAMBLE_ENTRY, PARITY_ENTRY, VORTEX_ENTRY, WAIT_ENTRY, 0)):
        words[LIST + 4 * i] = entry
    words.update({LIST_HEADER: LIST, LIST_HEADER + 4: 0x80282AC8})

    # Native beast/race flags cover ordinary half, full, Demi Band and royals.
    # A zero-gauge beast can keep attacking only if its band grants the native
    # permanent-form exemption. The native getter reports 20 for royals.
    c = Code(ELIGIBLE, 0x817E0440)
    load(c, 8, FLAG)
    lw(c, 0, 8, 0)
    cmp(c, 0, 1)
    c.j(BNE, "no")
    lw(c, 0, 8, RING_FLAG - FLAG)
    cmp(c, 0, 1)
    c.j(BNE, "no")
    cmp(c, 3)
    c.j(BEQ, "no")
    lw(c, 4, 3, 0x190)
    cmp(c, 4)
    c.j(BEQ, "no")
    lb(c, 5, 4, 8)
    load(c, 4, PHASE)
    lb(c, 0, 4, 0)
    same(c, 0, 5)
    c.j(BNE, "no")
    lb(c, 0, 3, 0x1A8)
    cmp(c, 0)
    c.j(BEQ, "no")
    lw(c, 0, 3, 0x1BC)
    c.e(0x70000300)  # andi. r0,r0,0x300
    cmp(c, 0, 0x300)
    c.j(BNE, "no")
    prologue(c)
    stw(c, 3, 1, 8)
    c.call(RING_MATCH)
    cmp(c, 3)
    c.j(BEQ, "form_done")
    lw(c, 3, 1, 8)
    c.call(0x8003B404)
    cmp(c, 3)
    c.j(BNE, "form_done")
    lw(c, 3, 1, 8)
    c.call(0x800902D8)
    c.label("form_done")
    epilogue(c)
    c.e(BLR)
    c.label("no")
    li(c, 3, 0)
    c.e(BLR)
    words.update(c.finish())

    # The first BattleUnit is the initiator. Hook the committed Attack and
    # Vortex dispatches before native initialization and after target selection.
    c = Code(START, AFTER)
    prologue(c)
    for reg in (3, 4, 5):
        stw(c, reg, 1, 4 + 4 * reg)
    load(c, 12, STATE)
    li(c, 0, 0)
    stw(c, 0, 12, TARGET)
    stw(c, 0, 12, OFFER)
    load(c, 11, CONTEXT)
    lw(c, 0, 11, 0)
    same(c, 0, 4)
    c.j(BNE, "end")
    lw(c, 0, 12, ACTIVE)
    same(c, 0, 4)
    c.j(BEQ, "chase")
    li(c, 0, 0)
    for field in (ACTIVE, FIGHTS, KILLS, EXTRA):
        stw(c, 0, 12, field)
    c.j(B, "eligible")
    c.label("chase")
    li(c, 0, 0)
    sb(c, 0, 11, 0x12)  # allow ordinary Canto after a nonkill
    lw(c, 8, 12, EXTRA)
    c.e(0x39080001)
    stw(c, 8, 12, EXTRA)
    c.label("eligible")
    c.e(0x7C832378)  # mr r3,r4
    c.call(ELIGIBLE)
    cmp(c, 3)
    c.j(BEQ, "end")
    lw(c, 5, 1, 24)
    lb(c, 0, 5, 0x1A8)
    cmp(c, 0)
    c.j(BEQ, "end")
    lw(c, 3, 1, 20)
    c.e(0x7CA42B78)  # mr r4,r5
    c.call(HOSTILE)
    cmp(c, 3, 1)
    c.j(BNE, "end")
    load(c, 12, STATE)
    lw(c, 4, 1, 20)
    lw(c, 5, 1, 24)
    stw(c, 4, 12, ACTOR)
    stw(c, 5, 12, TARGET)
    lw(c, 6, 4, 0x188)
    stw(c, 6, 12, PERSON)
    lw(c, 6, 12, FIGHTS)
    c.e(0x38C60001)
    stw(c, 6, 12, FIGHTS)
    c.label("end")
    for reg in (3, 4, 5):
        lw(c, reg, 1, 4 + 4 * reg)
    epilogue(c)
    tail(c, NATIVE_INIT)
    words.update(c.finish())

    c = Code(HOSTILE, RESET)
    lw(c, 3, 3, 0x190)
    lw(c, 4, 4, 0x190)
    lb(c, 3, 3, 8)
    lb(c, 4, 4, 8)
    tail(c, 0x80014E0C)  # Native player/partner/enemy faction relation.
    words.update(c.finish())

    # Consume once, using both native combat participants and committed map HP.
    # A qualifying kill defers movement/menu until the native event callbacks.
    c = Code(AFTER, 0x817DDD68)  # The remaining space before RESUME holds mastery hit handling.
    prologue(c)
    stw(c, 3, 1, 8)
    load(c, 12, STATE)
    lw(c, 5, 12, TARGET)
    li(c, 0, 0)
    for field in (TARGET, OFFER, ACTIVE):
        stw(c, 0, 12, field)
    cmp(c, 5)
    c.j(BEQ, "native")
    combat_action(c, 3)
    lw(c, 4, 3, 0)
    lw(c, 0, 12, ACTOR)
    same(c, 0, 4)
    c.j(BNE, "native")
    lw(c, 0, 3, 4)
    same(c, 0, 5)
    c.j(BNE, "native")
    load(c, 11, BATTLE)
    lw(c, 0, 11, 0x280)
    same(c, 0, 4)
    c.j(BNE, "native")
    lw(c, 0, 11, 0x560)
    same(c, 0, 5)
    c.j(BNE, "native")
    lb(c, 0, 11, 0x488)
    cmp(c, 0)
    c.j(BNE, "native")
    lb(c, 0, 5, 0x1A8)
    cmp(c, 0)
    c.j(BNE, "native")
    stw(c, 5, 12, VICTIM)
    lw(c, 0, 11, 0xCAC)
    stw(c, 0, 12, ANIMATION)
    lw(c, 6, 12, KILLS)
    c.e(0x38C60001)
    stw(c, 6, 12, KILLS)
    c.e(0x7C832378)
    c.call(ELIGIBLE)
    cmp(c, 3)
    c.j(BEQ, "native")
    load(c, 12, STATE)
    lw(c, 4, 12, ACTOR)
    stw(c, 4, 12, OFFER)
    stw(c, 31, 12, PROCESS)  # native 80027f5c holds the action proc in r31
    mem(c, 0xA0000000, 0, 4, 0x19E)
    stw(c, 0, 12, TILE)
    li(c, 3, 0)
    epilogue(c)
    c.e(BLR)
    c.label("native")
    lw(c, 3, 1, 8)
    epilogue(c)
    tail(c, NATIVE_CANTO)
    words.update(c.finish())

    # Events may terminate the proc or remove/relocate the actor. Resume only
    # from the same committed action after those callbacks have returned.
    c = Code(RESUME, 0x817DDF00)
    prologue(c)
    stw(c, 3, 1, 8)
    load(c, 12, STATE)
    load(c, 11, CONTEXT)
    lw(c, 4, 12, OFFER)
    li(c, 0, 0)
    stw(c, 0, 12, OFFER)
    cmp(c, 4)
    c.j(BEQ, "native")
    lw(c, 0, 12, PROCESS)
    same(c, 0, 3)
    c.j(BNE, "native")
    lw(c, 5, 12, VICTIM)
    lb(c, 0, 5, 0x1A8)
    cmp(c, 0)
    c.j(BNE, "native")
    lw(c, 0, 11, 0)
    same(c, 0, 4)
    c.j(BNE, "native")
    combat_action(c, 11)
    lw(c, 0, 4, 0x188)
    lw(c, 5, 12, PERSON)
    same(c, 0, 5)
    c.j(BNE, "native")
    mem(c, 0xA0000000, 0, 4, 0x19E)
    lw(c, 5, 12, TILE)
    same(c, 0, 5)
    c.j(BNE, "native")
    # The native occupancy builder excludes these low-byte map state flags.
    lw(c, 0, 4, 0x1A0)
    c.e(0x700000DC)  # andi. r0,r0,0xdc
    c.j(BNE, "native")
    c.e(0x7C832378)
    c.call(ELIGIBLE)
    cmp(c, 3)
    c.j(BEQ, "native")
    load(c, 12, STATE)
    load(c, 3, CONTEXT)
    lw(c, 4, 12, ACTOR)
    stw(c, 4, 12, ACTIVE)
    lb(c, 0, 3, 0x11)
    stw(c, 0, 12, BUDGET)
    c.call(0x800275A0)
    load(c, 12, STATE)
    lw(c, 3, 12, ACTOR)
    c.call(0x800A8840)  # native Canto selector, origin is the last confirmed tile
    load(c, 12, STATE)
    lw(c, 3, 12, ACTOR)
    lw(c, 4, 12, BUDGET)
    c.call(focus)
    load(c, 12, STATE)
    lw(c, 3, 12, ACTOR)
    c.call(MAP_EFFECT)
    load(c, 12, STATE)
    lw(c, 0, 12, BUDGET)
    li(c, 4, 3)
    cmp(c, 0)
    c.j(BNE, "goto")
    li(c, 4, 6)
    c.label("goto")
    lw(c, 3, 1, 8)
    epilogue(c)
    tail(c, 0x8000C040)
    c.label("native")
    lw(c, 3, 1, 8)
    epilogue(c)
    tail(c, settle)
    words.update(c.finish())

    # Keep attack coverage until Wait is confirmed. The zero-budget menu
    # bypassed native movement confirmation, which normally closes the view.
    c = Code(STATIONARY_WAIT, STATIONARY_WAIT_END)
    load(c, 9, CONTEXT)
    active(c, 9, 10, 12)
    lw(c, 0, 12, BUDGET)
    cmp(c, 0)
    c.j(BNE, "native")
    prologue(c)
    c.call(END_MOVEMENT_RANGE)
    epilogue(c)
    c.label("native")
    c.e(originals[WAIT_CONFIRM])
    tail(c, WAIT_CONFIRM + 4)
    words.update(c.finish())

    c = Code(END_CHECK, 0x817E0C40)
    # Keep the native victory/defeat result and discard a pending offer if
    # the chapter is already leaving, even if the action proc still exists.
    prologue(c)
    c.call(0x800BC350)
    cmp(c, 3)
    c.j(BEQ, "done")
    load(c, 12, STATE)
    li(c, 0, 0)
    stw(c, 0, 12, OFFER)
    stw(c, 0, 12, TARGET)
    load(c, 12, AI_STATE)
    stw(c, 0, 12, 0)
    c.label("done")
    epilogue(c)
    c.e(BLR)
    words.update(c.finish())

    c = Code(MENU, LIST)
    load(c, 11, CONTEXT)
    active(c, 11, 10, 12)
    load(c, 3, LIST_HEADER)
    c.label("native")
    tail(c, CLEAR_SELECTION)
    words.update(c.finish())

    c = Code(CLEAR_SELECTION, RESET)
    load(c, 11, PARITY_SELECTION)
    li(c, 0, 0)
    stw(c, 0, 11, 0)
    tail(c, 0x80023790)
    words.update(c.finish())

    # Gamble has two native Canto checks. Its skill, weapon and target
    # checks still run and the exhaustion guard still wraps the callback.
    c = Code(GAMBLE_AVAILABLE, START)
    active(c, 29, 10, 12)
    li(c, 0, 0)
    c.e(BLR)
    c.label("native")
    lb(c, 0, 29, 0x12)
    c.e(BLR)
    words.update(c.finish())

    c = Code(ATTACK, CHARGE)
    active(c, 31, 10, 12)
    li(c, 0, 0)
    tail(c, 0x8007759C)
    c.label("native")
    lb(c, 0, 31, 0x12)
    tail(c, 0x8007759C)
    words.update(c.finish())

    # Skip only the Canto menu restriction. The native Vortex skill and
    # target-list checks, selection, and command execution still run.
    c = Code(VORTEX_AVAILABLE, 0x817DBE00)
    active(c, 3, 10, 12)
    li(c, 0, 0)
    tail(c, 0x800755F0)
    c.label("native")
    lb(c, 0, 3, 0x12)
    tail(c, 0x800755F0)
    words.update(c.finish())

    c = Code(CHARGE, 0x817DBE00)
    # Preserve the native bne's condition on the ordinary movement path.
    c.j(BEQ, "charge")
    active(c, 29, 10, 12, "skip")
    c.label("charge")
    tail(c, 0x800274D8)
    c.label("skip")
    tail(c, 0x8002750C)
    words.update(c.finish())

    c = Code(CLAMP, 0x817DB400)
    # The native subtraction has already run. Reject bookkeeping anomalies
    # before they can turn an invalid path cost into extra movement.
    c.e(0x7C0B0378)  # mr r11,r0 (new remainder)
    active(c, 29, 10, 12)
    lb(c, 0, 29, 0x11)
    same(c, 11, 0)
    c.j(BLE, "native")
    li(c, 11, 0)
    c.label("native")
    sb(c, 11, 29, 0x11)
    tail(c, 0x8002750C)
    words.update(c.finish())

    c = Code(CANCEL, 0x817E0D00)
    active(c, 4, 10, 12)
    lw(c, 0, 12, BUDGET)
    sb(c, 0, 4, 0x11)
    c.label("native")
    tail(c, 0x80027444)
    words.update(c.finish())

    c = Code(RADIUS, 0x817DD400)
    load(c, 11, CONTEXT)
    active(c, 11, 10, 12)
    lb(c, 3, 11, 0x11)
    c.e(BLR)
    c.label("native")
    tail(c, 0x80039688)
    words.update(c.finish())

    # Native map activity counters use full allowance minus the remainder.
    # For a pursuit leg its starting allowance is the previous remainder.
    c = Code(BOOKKEEP, 0x817E2140)
    load(c, 12, AI_STATE)
    lw(c, 0, 12, 0)
    same(c, 0, 3)
    c.j(BNE, "player")
    lw(c, 3, 12, 4)
    c.e(BLR)
    c.label("player")
    load(c, 12, STATE)
    lw(c, 0, 12, ACTIVE)
    same(c, 0, 3)
    c.j(BNE, "native")
    lw(c, 3, 12, BUDGET)
    c.e(BLR)
    c.label("native")
    tail(c, 0x80039688)
    words.update(c.finish())

    c = Code(MAP_EFFECT, 0x817E0180)
    # Pursuit resumes on the map after native combat and events. The previous
    # combat renderer does not decide whether this map effect can start.
    c.e(0x880D8967)  # native animation skip
    cmp(c, 0)
    c.j(BNE, "done")
    prologue(c)
    stw(c, 3, 1, 8)
    c.call(RING_MATCH)
    cmp(c, 3)
    c.j(BEQ, "return")
    _, (orange, green, blue), *_ = effect_resources()
    load(c, 4, orange)
    cmp(c, 3, PERSONAL)
    c.j(BEQ, "effect")
    load(c, 4, green)
    cmp(c, 3, FLYING)
    c.j(BNE, "effect")
    load(c, 4, blue)
    c.label("effect")
    c.e(0x7C832378)  # mr r3,r4
    stw(c, 3, 1, 16)
    c.call(LOOKUP)
    cmp(c, 3)
    c.j(BEQ, "return")
    lw(c, 3, 1, 16)
    li(c, 4, 0)  # nonblocking constructor defaults to the active map root
    c.call(MAP_EFFECT_CREATE)
    cmp(c, 3)
    c.j(BEQ, "return")
    stw(c, 3, 1, 12)
    lw(c, 4, 1, 8)
    c.call(MAP_EFFECT_BIND)
    lw(c, 3, 1, 12)
    c.call(MAP_EFFECT_START)
    c.label("return")
    epilogue(c)
    c.label("done")
    c.e(BLR)
    words.update(c.finish())

    c = Code(PURSUIT_DISPLAY, PURSUIT_LABEL)
    # Canto already set the native selector's action state. Reuse the normal
    # unit range display, with RADIUS supplying only the remaining allowance.
    # r30 is the actor preserved by the native Canto selector.
    load(c, 12, STATE)
    lw(c, 0, 12, ACTIVE)
    same(c, 0, 30)
    c.j(BNE, "native")
    prologue(c)
    c.e(0x7FC3F378)  # mr r3,r30
    c.call(DRAW_UNIT_RANGE)
    load(c, 3, PURSUIT_LABEL)
    epilogue(c)
    c.label("native")
    tail(c, SHOW_MAP_LABEL)
    words.update(c.finish())
    text = (encode_chinese("再移动攻击") + b"\0").ljust(12, b"\0")
    words.update(
        {PURSUIT_LABEL + 4 * i: value for i, (value,) in enumerate(struct.iter_unpack(">I", text))}
    )

    c = Code(CANTO, RESET)
    # The alternate Ring eligibility uses the existing Canto checks.
    c.e(0x7FE3FB78)
    c.call(canto_check)
    cmp(c, 3)
    c.j(BEQ, "no")
    tail(c, 0x8002763C)
    c.label("no")
    li(c, 3, 0)
    tail(c, 0x800276EC)
    words.update(c.finish())

    # AI Attack settles in a different child proc. Its parent calls this
    # callback after native death, dialogue and chapter transition checks.
    c = Code(ai_resume, ai_resume + 0x210)
    prologue(c)
    stw(c, 3, 1, 8)
    load(c, 12, STATE)
    li(c, 0, 0)
    stw(c, 0, 12, (AI_STATE - STATE) & 0xFFFF)
    lw(c, 5, 12, TARGET)
    stw(c, 0, 12, TARGET)
    cmp(c, 5)
    c.j(BEQ, "native")
    load(c, 11, CONTEXT)
    lw(c, 4, 11, 0)
    lw(c, 0, 12, ACTOR)
    same(c, 0, 4)
    c.j(BNE, "native")
    lw(c, 0, 11, 4)
    same(c, 0, 5)
    c.j(BNE, "native")
    combat_action(c, 11)
    lw(c, 0, 4, 0x188)
    lw(c, 6, 12, PERSON)
    same(c, 0, 6)
    c.j(BNE, "native")
    lb(c, 0, 5, 0x1A8)
    cmp(c, 0)
    c.j(BNE, "native")
    load(c, 6, BATTLE)
    lw(c, 0, 6, 0x280)
    same(c, 0, 4)
    c.j(BNE, "native")
    lw(c, 0, 6, 0x560)
    same(c, 0, 5)
    c.j(BNE, "native")
    lb(c, 0, 6, 0x488)
    cmp(c, 0)
    c.j(BNE, "native")
    tail(c, AI_RESUME_NEXT)
    c.label("native")
    tail(c, AI_NATIVE)
    words.update(c.finish())

    # Focus the actor at the confirmed Canto origin and make the stationary
    # shortcut equivalent to confirming movement at that exact position.
    c = Code(focus, focus + 0x70)
    prologue(c)
    stw(c, 3, 1, 8)
    c.e(0x7C852378)  # mr r5,r4 (movement allowance)
    lb(c, 4, 3, 0x19F)
    lb(c, 3, 3, 0x19E)
    cmp(c, 5)
    c.j(BNE, "mark")
    # The direct command menu skips native movement confirmation. Committing
    # the current tile here also covers Wait and a follow-up that fails to kill.
    load(c, 11, CONTEXT)
    sb(c, 3, 11, 0xD)
    sb(c, 4, 11, 0xE)
    c.label("mark")
    c.call(MARK_MOVEMENT)
    load(c, 3, GAME)
    lw(c, 4, 1, 8)
    epilogue(c)
    tail(c, CENTER_MAP_ON_UNIT)
    words.update(c.finish())

    c = Code(AI_NATIVE, 0x817E3680)
    lw(c, 3, 1, 8)
    c.call(AI_CANTO)
    c.e(0x5460063F)
    c.j(BNE, "done")
    lw(c, 3, 1, 8)
    li(c, 4, 3)
    epilogue(c)
    tail(c, PROC_GOTO)
    c.label("done")
    epilogue(c)
    c.e(BLR)
    words.update(c.finish())

    c = Code(AI_RESUME_NEXT, 0x817E6440)
    # Repeat the native iterator only when it still points after this actor.
    load(c, 7, AI_WORK)
    lw(c, 7, 7, 0x218)
    cmp(c, 7)
    c.j(BEQ, "native")
    lw(c, 0, 7, 0xFFFC)
    same(c, 0, 4)
    c.j(BNE, "native")
    c.e(0x7C832378)
    c.call(ELIGIBLE)
    cmp(c, 3)
    c.j(BEQ, "native")
    load(c, 11, CONTEXT)
    lb(c, 5, 11, 0x11)
    cmp(c, 5, 20)
    c.j(0x41810000, "native")
    lw(c, 4, 11, 0)
    load(c, 12, AI_STATE)
    stw(c, 4, 12, 0)
    stw(c, 5, 12, 4)
    load(c, 7, AI_WORK)
    lw(c, 6, 7, 0x218)
    c.e(0x38C6FFFC)
    stw(c, 6, 7, 0x218)
    lw(c, 0, 4, 0x1A0)
    c.e(0x5400003C)  # clear the native acted bit
    stw(c, 0, 4, 0x1A0)
    load(c, 12, STATE)
    load(c, 6, BATTLE)
    lw(c, 0, 6, 0xCAC)
    stw(c, 0, 12, ANIMATION)
    c.e(0x7C832378)
    c.call(MAP_EFFECT)
    lw(c, 3, 1, 8)
    li(c, 4, 0)  # label 0 selects a unit, label 1 launches its prepared action
    epilogue(c)
    tail(c, PROC_GOTO)
    c.label("native")
    tail(c, AI_NATIVE)
    words.update(c.finish())

    c = Code(AI_SELECT, 0x817E4C80)
    c.e(originals[0x800F9B54])
    load(c, 12, AI_STATE)
    lw(c, 0, 12, 0)
    same(c, 0, 30)
    c.j(BNE, "native")
    load(c, 27, AI_WORK)
    c.call(0x800F9524)  # native offensive choices include Vortex
    lb(c, 0, 27, 0x21C)
    cmp(c, 0, 0)
    c.j(BEQ, "canto")
    combat_action(c, 29, "canto")
    tail(c, 0x800F9BE8)
    c.label("canto")
    load(c, 12, AI_STATE)
    li(c, 0, 0)
    stw(c, 0, 12, 0)
    sb(c, 0, 27, 0x21C)
    li(c, 0, ATTACK_ACTION)
    sb(c, 0, 29, 8)
    c.e(0x7F83E378)  # mr r3,r28, the AI parent
    c.call(AI_CANTO)
    c.e(0x5460063F)
    c.j(BEQ, "wait")
    load(c, 0, 0x8028930C)  # native post-Attack Canto commands
    stw(c, 0, 28, 4)
    tail(c, 0x800F9C6C)
    c.label("wait")
    c.e(0x7F83E378)
    li(c, 4, 3)
    c.call(PROC_GOTO)
    tail(c, 0x800F9C6C)
    c.label("native")
    tail(c, 0x800F9B58)
    words.update(c.finish())

    c = Code(AI_MOVE, 0x817DD400)
    # Cap this actor's movement after native status and equipment modifiers.
    load(c, 12, AI_STATE)
    lw(c, 0, 12, 0)
    same(c, 0, 30)
    c.j(BNE, "native")
    lw(c, 0, 12, 4)
    same(c, 3, 0)
    c.j(BLE, "native")
    c.e(0x7C030378)  # mr r3,r0
    c.label("native")
    c.e(originals[0x8003988C])
    tail(c, 0x80039890)
    words.update(c.finish())

    c = Code(RESET, 0x817DC300)
    # The native full action initializer also runs after Reyson refreshes a
    # unit. The Canto initializer at 80027528 leaves the session intact.
    c.e(originals[0x800277FC])
    load(c, 12, CONTEXT)
    same(c, 12, 31)
    c.j(BNE, "done")
    load(c, 12, STATE)
    for field in (TARGET, OFFER, ACTIVE):
        stw(c, 5, 12, field)  # original r5 is zero
    c.label("done")
    tail(c, 0x80027800)
    words.update(c.finish())

    hooks = {
        0x800269EC: branch(0x800269EC, START, True),
        0x80027018: branch(0x80027018, START, True),
        0x80027FF0: branch(0x80027FF0, AFTER, True),
        0x8027F770: RESUME,
        0x80072BC0: branch(0x80072BC0, MENU, True),
        0x80077598: branch(0x80077598, ATTACK),
        0x8007723C: branch(0x8007723C, GAMBLE_AVAILABLE, True),
        0x80077270: branch(0x80077270, GAMBLE_AVAILABLE, True),
        0x800755EC: branch(0x800755EC, VORTEX_AVAILABLE),
        WAIT_CONFIRM: branch(WAIT_CONFIRM, STATIONARY_WAIT),
        0x800274D4: branch(0x800274D4, CHARGE),
        0x80027508: branch(0x80027508, CLAMP),
        0x80028218: branch(0x80028218, CANCEL, True),
        0x80028510: branch(0x80028510, RADIUS, True),
        0x80027634: branch(0x80027634, CANTO),
        0x800277FC: branch(0x800277FC, RESET),
        0x800273F0: branch(0x800273F0, BOOKKEEP, True),
        0x8027F768: END_CHECK,
        0x800A88EC: branch(0x800A88EC, PURSUIT_DISPLAY, True),
        0x800A906C: branch(0x800A906C, RADIUS, True),
        0x80289304: 0x0000200F,
        0x80289308: ai_resume,
        0x800F9B54: branch(0x800F9B54, AI_SELECT),
        0x8003988C: branch(0x8003988C, AI_MOVE),
    }
    return words, hooks, originals
