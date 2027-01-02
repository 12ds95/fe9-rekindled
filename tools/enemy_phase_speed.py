"""GFEJ01 player and non-player phases. Keep native combat bookkeeping and drive only presentation."""
from patch_ppc import PPC, branch
from fe9_text import encode_chinese
from laguz_transform_lab import rom

START, END = 0x8179AA00, 0x8179B000
GAME = 0x8032E788
INSERT, DRAFT = 3, 0x6A
BEQ, BNE, BLT, BGT = 0x41820000, 0x40820000, 0x41800000, 0x41810000
TITLES = ('我方回合', '敌方回合')
# 0xA7 is the last padding byte of the persisted native options block.
OPTIONS = (0xA7, 0x9F)
NATIVE_SPEED = (0x80186C90, 0x80187048, 0x801875E4, 0x8018784C)
PROCS, EVENT = 0x802A4898, 0x80291AB8
MODES = ('无', '正常', '快速', '极简')
NATIVE, NORMAL, FAST, MINIMAL = range(len(MODES))
MODE_HELP = '快速只加速移动。极简跳过攻击动作。'
HELP = '选无时使用游戏速度。' + MODE_HELP
ENEMY_HELP = '友军和中立军也适用。' + MODE_HELP
# Native animation selector, independent of game speed and per-unit overrides.
SELECT = (0x801A2F64, 0x801A3260)
MOVE = 0x80186D68
ROUTE, CONTACT, RECOVER = 0x80098340, 0x800978B4, 0x80097D84
SCRIPT, TICK = 0x8028473C, 0x80284834
DIRECT = 0x7F00  # map proc +44, replaces an action ID only while skipping the motion
GAP = 12


def build():
    c = PPC(START, END)
    hooks, pre = {}, {}

    def patch(a, original, new=None):
        assert rom.u32(a) == original and a not in hooks, hex(a)
        pre[a] = original
        hooks[a] = branch(a, c.pc) if new is None else new

    def text(s):
        addr = c.pc
        raw = encode_chinese(s) + b'\0'
        for i in range(0, len(raw), 4):
            c.e(int.from_bytes(raw[i:i+4].ljust(4, b'\0'), 'big'))
        return addr

    titles = list(map(text, TITLES))
    help_text, *names = map(text, (HELP, *MODES))
    # The last stock row (achievements) is conditional. Native initialization
    # already computes the visible count. Insert two virtual rows after game speed
    # without moving the adjacent script or changing any message-bank pointers.
    patch(0x801A8C8C, 0x7FE3FB78)
    c.lbz(3, 31, 0x31)
    c.addi(3, 3, len(TITLES))
    c.stb(3, 31, 0x31)
    c.load_address(4, GAME)
    for i, offset in enumerate(OPTIONS):
        c.lbz(3, 4, offset)
        c.andi(3, 3, 3)
        c.stb(3, 31, DRAFT+i)
    c.mr(3, 31)
    c.tail(0x801A8C90)
    # The original table enables every row up to count. Never read a 23rd row.
    patch(0x801A8018, 0x8C03FFF4, 0x38000001)
    patch(0x801AAA7C, 0x7C0300AE, 0x38000001)
    patch(0x801A80B0, 0x3C608029)
    c.lbz(3, 27, 0x31)
    c.addi(4, 4, 1)
    c.cmpw(4, 3)
    c.tail(0x801A80DC)

    patch(0x801A817C, 0x28000015)
    # Translate each native dispatch independently. Use r12 for the edit
    # pointer because the directional input code overwrites both r0 and r3.
    def remap(native, custom, enemy=None):
        c.cmp(0, INSERT)
        c.j(BLT, native)
        c.cmp(0, INSERT+1)
        c.j(BLT, custom)
        c.j(BEQ, enemy or custom)
        c.li(12, 2)
        c.sub(0, 0, 12)
        c.label(native)

    remap('index', 'edit')
    c.e(pre[0x801A817C])
    c.tail(0x801A8180)
    c.label('edit')
    c.add(12, 27, 0)
    c.lbz(4, 12, DRAFT-INSERT)
    for direction, bit, bound, delta in [('left', 1, 0, -1), ('right', 2, len(MODES)-1, 1)]:
        c.d(15, 3, 0, bit << 8)
        c.addi(0, 3, bit)
        c.x(28, 0, 0, 30, True)
        c.j(BEQ, direction)
        c.cmp(4, bound)
        c.j(BEQ, direction)
        c.addi(4, 4, delta)
        c.stb(4, 12, DRAFT-INSERT)
        c.tail(0x801A8AB4)
        c.label(direction)
    c.tail(0x801A8AC8)

    # Apply at the same point as the other options. Keep Trial Map, tutorial,
    # audio and camera flags intact. No writes to the separate card file here.
    patch(0x801A8D70, 0x88A3005E)
    for i, offset in enumerate(OPTIONS):
        c.lbz(5, 3, DRAFT+i)
        c.lbz(6, 4, (GAME + offset) & 0xffff)
        c.e(0x50A607BE)  # rlwimi r6,r5,0,30,31
        c.stb(6, 4, (GAME + offset) & 0xffff)
    c.e(pre[0x801A8D70])
    c.tail(0x801A8D74)

    patch(0x801AB428, 0x1C00000C)
    remap('help_native', 'help', 'enemy_help')
    c.e(pre[0x801AB428])
    c.tail(0x801AB42C)
    c.label('help')
    c.load_address(3, help_text)
    c.tail(0x801AB438)

    patch(0x801A9678, 0x1C9E000C)
    c.cmp(30, INSERT)
    c.j(BEQ, 'player_title')
    c.j(BLT, 'draw_native')
    c.cmp(30, INSERT+1)
    c.j(BEQ, 'enemy_title')
    c.addi(30, 30, -2)
    c.label('draw_native')
    c.e(pre[0x801A9678])
    c.tail(0x801A967C)
    for i, key in enumerate(('player_title', 'enemy_title')):
        c.label(key)
        c.li(30, i-2)
        c.load_address(3, titles[i])
        c.tail(0x801A9690)
    patch(0x801A96BC, 0x281E0015)
    c.cmp(30, 0)
    c.j(BLT, 'choices')
    c.e(pre[0x801A96BC])
    c.tail(0x801A96C0)
    c.label('choices')
    c.add(30, 31, 30)
    c.lbz(30, 30, DRAFT+2)
    # Use native four-choice spacing, retaining the current row and selected color.
    for i, name in enumerate(names):
        c.li(3, 1)
        c.cmp(30, i)
        c.j(BNE, 'draw%d' % i)
        c.li(3, 20)
        c.label('draw%d' % i)
        c.load_address(6, name)
        if i:
            c.d(48, 0, 2, (-0x5A48, -0x5A44, -0x5A40)[i-1])
            c.e(0xEC20F82A)  # fadds f1,f0,f31
        else:
            c.e(0xFC20F890)
        c.e(0xFC40F090)
        c.d(48, 3, 2, -0x5AA4)
        c.d(48, 4, 2, -0x5AA0)
        c.li(4, 0)
        c.li(5, 0)
        c.e(0x4CC63242)
        c.call(0x8000F844)
    c.tail(0x801AA950)

    # E_EventState can own movement even while GAME.phase still reads 0–3.
    # Zero-initialized settings follow native speed and animation selection.
    c.label('mode')
    c.d(37, 1, 1, -32)
    for i, reg in enumerate((0, 9, 10, 12)):
        c.stw(reg, 1, 8+4*i)
    c.load_address(12, GAME)
    c.lbz(11, 12, 17)
    # Only the four army phases have overrides. Red, yellow and green
    # share the enemy option. Other phase IDs keep native presentation.
    c.cmp(11, 3)
    c.j(BGT, 'native')
    c.cmp(11, 0)
    c.lbz(11, 12, OPTIONS[1])
    c.j(BNE, 'phase')
    c.lbz(11, 12, OPTIONS[0])
    c.label('phase')
    c.andi(11, 11, 3)
    c.cmp(11, NATIVE)
    c.j(BEQ, 'return_mode')
    c.load_address(12, PROCS)
    c.load_address(10, EVENT)
    c.li(9, 256)
    c.label('scan')
    c.lwz(0, 12, 0)
    c.cmpw(0, 10)
    c.j(BEQ, 'native')
    c.addi(12, 12, 0x70)
    c.addi(9, 9, -1)
    c.cmp(9, 0)
    c.j(BNE, 'scan')
    c.jmp('return_mode')
    c.label('native')
    c.li(11, NATIVE)
    c.label('return_mode')
    for i, reg in enumerate((0, 9, 10, 12)):
        c.lwz(reg, 1, 8+4*i)
    c.addi(1, 1, 32)
    c.e(0x4E800020)

    def mode():
        # Use the two original scratch registers. Keep native LR, r0, r9, r10.
        c.e(0x7D8802A6)  # mflr r12
        c.jmp('mode', link=True)
        c.e(0x7D8803A6)  # mtlr r12

    # Only replace the units' four native speed decisions. These are all
    # downstream of the no-acceleration flag, and all consume bit 5 of r0.
    for site in NATIVE_SPEED:
        patch(site, 0x8803009C)
        mode()
        c.lbz(0, 3, 0x9C)
        c.cmp(11, NATIVE)
        c.j(BEQ, f'speed{site}')
        c.li(0, 0)
        c.cmp(11, NORMAL)
        c.j(BEQ, f'speed{site}')
        c.li(0, 0x20)
        c.label(f'speed{site}')
        c.tail(site + 4)

    def guard(label, *, movement=False):
        if movement:
            c.lhz(11, 31, 0x52)
            c.andi(11, 11, 0x80)
            c.j(BNE, label)
        mode()
        if movement:
            c.cmp(11, FAST)
            c.j(BLT, label)
        else:
            c.cmp(11, MINIMAL)
            c.j(BNE, label)

    # Scale only the path interpolator's step. Keep its native clamp and
    # per-tile completion, terrain, visibility and route callbacks.
    patch(MOVE, 0xC01F003C)
    guard('move', movement=True)
    c.e(0xEC63182A)  # fadds f3,f3,f3
    c.e(0xEC63182A)
    c.label('move')
    c.e(pre[MOVE])
    c.tail(MOVE + 4)
    for site in SELECT:
        patch(site, 0x8803009C)
        guard(str(site))
        c.li(0, 0x40)
        c.tail(site + 4)
        c.label(str(site))
        c.e(pre[site])
        c.tail(site + 4)

    # Route only attack rounds. Use the existing map proc's repeating contact
    # step, leaving its start, skill notices, HP, EXP and cleanup scripts intact.
    assert rom.u32(TICK) == 0x201A and rom.u32(TICK+4) == 0x800978A0
    patch(ROUTE, 0x2C030002)
    guard('route')
    c.lbz(11, 31, 0x41)
    c.cmp(11, 1)
    c.j(BLT, 'route')
    c.li(11, DIRECT)
    c.d(44, 11, 31, 0x44)
    c.load_address(11, TICK)
    c.stw(11, 31, 4)
    c.li(11, 0)
    c.stw(11, 31, 0x10)
    c.tail(0x800983A4)
    c.label('route')
    c.e(pre[ROUTE])
    c.tail(ROUTE + 4)

    patch(CONTACT, 0x4BFFEDF1)
    c.lhz(11, 31, 0x44)
    c.cmp(11, DIRECT)
    c.j(BEQ, 'tick')
    c.call(0x800966A4)
    c.tail(CONTACT + 4)
    c.label('tick')
    c.lbz(11, 31, 0x43)
    c.cmp(11, 0)
    c.j(BEQ, 'ready')
    c.addi(11, 11, -1)
    c.stb(11, 31, 0x43)
    c.tail(0x80097E6C)
    c.label('ready')
    c.call(0x8017BA08)
    c.cmp(3, 0)
    c.j(BNE, 'wait')
    c.lbz(11, 31, 0x41)
    c.cmp(11, 0)
    c.j(BEQ, 'finish')
    c.d(42, 3, 31, 0x46)
    c.call(0x8009562C)
    c.mr(27, 3)
    c.d(42, 3, 31, 0x46)
    c.call(0x8009575C)
    c.mr(28, 3)
    c.cmp(27, 0x52)
    c.j(BEQ, 'miss')
    c.cmp(27, 0x50)
    c.j(BLT, 'finish')
    c.cmp(27, 0x51)
    c.j(BGT, 'finish')
    c.tail(0x80097914)
    c.label('miss')
    c.tail(0x80097CB8)
    c.label('finish')
    c.mr(3, 31)
    c.call(0x8000C158)
    c.label('wait')
    c.tail(0x80097E6C)

    patch(RECOVER, 0x281E0000)
    c.lhz(11, 31, 0x44)
    c.cmp(11, DIRECT)
    c.j(BEQ, 'next')
    c.e(pre[RECOVER])
    c.tail(RECOVER + 4)
    c.label('next')
    c.lbz(11, 31, 0x41)
    c.cmp(11, 0)
    c.j(BEQ, 'delay')
    for addr, offset in [(0x80095CA4, 0x46), (0x800965F8, 0x38), (0x80096600, 0x3C)]:
        c.call(addr)
        c.d(44 if offset == 0x46 else 36, 3, 31, offset)
    c.label('delay')
    c.li(11, GAP)
    c.stb(11, 31, 0x43)
    c.tail(0x80097E6C)

    # Append the second help path so movement and combat code keep their addresses.
    enemy_help = text(ENEMY_HELP)
    c.label('enemy_help')
    c.load_address(3, enemy_help)
    c.tail(0x801AB438)
    return c.finish(), hooks, pre
