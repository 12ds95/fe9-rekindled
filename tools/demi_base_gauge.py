"""Preserve native chapter-start Laguz gauges in preparation menus."""

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FLAG = 0x80003EB8
PLAYER_ROSTER = 0x802C8364
BASE_ROSTER = 0x802C83A0
BASE_PROC, PROC_FIND = 0x8028E8B4, 0x8000C090
DEPLOYMENT_PROC = 0x8028A384
START_GAUGE = 0x8003B4A4
BASE_SETUP = 0x8000C588
RESTORE_SITE, RESTORE = 0x8003B22C, 0x817E0ED0
REPAIR_SITE, REPAIR = 0x80166DFC, 0x817D4600
DEPLOYMENT_REPAIR_SITE, DEPLOYMENT_SETUP = 0x80117C3C, 0x800A67F4
DEPLOYMENT_REPAIR = REPAIR + 0x18
BEQ, BNE = 0x41820000, 0x40820000


def build():
    preimages = {
        RESTORE_SITE: 0x981F019C,
        REPAIR_SITE: branch(REPAIR_SITE, BASE_SETUP, True),
        DEPLOYMENT_REPAIR_SITE: branch(DEPLOYMENT_REPAIR_SITE, DEPLOYMENT_SETUP, True),
    }
    for site, expected in preimages.items():
        assert rom.u32(site) == expected, hex(site)

    def check_enabled(code, inactive):
        code.d(15, 12, 0, FLAG >> 16)  # lis r12,0x8000
        code.lwz(12, 12, FLAG & 0xFFFF)
        code.cmp(12, 1)
        code.j(BNE, inactive)

    # The native beast-to-human path writes zero before refreshing the Band
    # flags. Both preparation menus use the native chapter-start initializer.
    c = PPC(RESTORE, 0x817E0F40)
    check_enabled(c, "native")
    c.lwz(12, 31, 0x190)
    assert BASE_ROSTER >> 16 == PLAYER_ROSTER >> 16
    c.d(15, 11, 0, BASE_ROSTER >> 16)
    c.d(24, 11, 10, BASE_ROSTER & 0xFFFF)  # ori r10,r11,base roster offset
    c.cmpw(12, 10)
    c.j(BEQ, "restore")
    c.d(24, 11, 11, PLAYER_ROSTER & 0xFFFF)
    c.cmpw(12, 11)
    c.j(BNE, "native")
    # The player roster is shared by the base, deployment and live maps.
    c.load_address(3, BASE_PROC)
    c.call(PROC_FIND)
    c.cmp(3, 0)
    c.j(BNE, "restore")
    c.load_address(3, DEPLOYMENT_PROC)
    c.call(PROC_FIND)
    c.cmp(3, 0)
    c.j(BEQ, "native")
    c.label("restore")
    c.mr(3, 31)
    c.call(START_GAUGE)
    c.tail(RESTORE_SITE + 4)
    c.label("native")
    c.li(0, 0)  # PROC_FIND may have clobbered the native zero.
    c.e(preimages[RESTORE_SITE])
    c.tail(RESTORE_SITE + 4)
    words = c.finish()

    # Repair after loading the roster. Ordinary deployment saves resume at
    # the menu setup callback, which also runs after returning from a submenu.
    # Repair old human-form zero gauges, leaving other saved values alone.
    c = PPC(REPAIR, REPAIR + 0xB0)
    c.enter(30)
    c.call(BASE_SETUP)
    c.jmp("repair")
    assert c.pc == DEPLOYMENT_REPAIR
    c.enter(30)
    c.call(DEPLOYMENT_SETUP)
    c.label("repair")
    check_enabled(c, "done")
    c.load_address(30, PLAYER_ROSTER)
    c.label("roster")
    c.lwz(31, 30, 0)
    c.label("unit")
    c.cmp(31, 0)
    c.j(BEQ, "next_roster")
    c.lbz(0, 31, 0x19C)
    c.cmp(0, 0)
    c.j(BNE, "next")
    c.lwz(0, 31, 0x1BC)
    c.andi(0, 0, 0x300)
    c.cmp(0, 0x100)  # Laguz with human class, excluding transformed classes
    c.j(BNE, "next")
    c.mr(3, 31)
    c.call(START_GAUGE)
    c.label("next")
    c.lwz(31, 31, 0x184)
    c.jmp("unit")
    c.label("next_roster")
    c.load_address(12, BASE_ROSTER)
    c.cmpw(30, 12)
    c.j(BEQ, "done")
    c.mr(30, 12)
    c.jmp("roster")
    c.label("done")
    c.leave(30)
    words.update(c.finish())
    hooks = {
        RESTORE_SITE: branch(RESTORE_SITE, RESTORE),
        REPAIR_SITE: branch(REPAIR_SITE, REPAIR, True),
        DEPLOYMENT_REPAIR_SITE: branch(DEPLOYMENT_REPAIR_SITE, DEPLOYMENT_REPAIR, True),
    }
    return words, hooks, preimages
