"""Reyson active half form and legacy equipped-band Galdr."""

from laguz_transform_lab import DEMI_BAND, EQUIPPED_ACCESSORY, branch, rom
from patch_ppc import PPC

HUMAN_JOBS = (86, 87, 88)
BEAST_JOBS = (99, 100, 101)
JOB, JOB_ID, LEVEL, FLAGS = 0x18C, 0x38, 0x19A, 0x1A0
PERSON, PERSON_ID, REYSON = 0x188, 0x18, 69
FLAG = 0x80005018
AVAILABLE, HALF_NAME, HALF_MARKER = 0x8000466C, 0x8000474C, 0x80004B98
DISABLED = 0x80004680
MANUAL_PREIMAGES = {
    AVAILABLE: 0x889F019A,  # lbz r4,level(r31)
    HALF_NAME: 0x38630010,  # addi r3,r3,16 (half-form label)
    HALF_MARKER: 0x64844000,  # oris r4,r4,0x4000 (half-form marker)
}
LOAD_FLAGS, LOAD_PREIMAGE = 0x8003BC90, 0x7FE4FB78  # mr r4,r31
MENU_CODE, MENU_END = 0x817D4CEC, 0x817D4E00
LOAD_CODE, LOAD_END = 0x817D5464, 0x817D5500
CHANT_ACTION, CHANT_BEAST, CHANT_SINGLE = 0x80075BA0, 0x80075BCC, 0x80075BE0
CHANT_ROUTE, CHANT_ROUTE_END = 0x817E1778, 0x817E1800
DEMI_RESTRICTION, DEMI_DENIED = 0x800928DC, 0x800928F0
DEMI_CODE, DEMI_END = 0x817D3EE4, 0x817D3F60
CONTEXT = 0x802ED5C8
LE, EQ, NE = 0x40810000, 0x41820000, 0x40820000


def _if_heron(c, unit, jobs, target, *, missing):
    c.lwz(11, unit, JOB)
    c.cmp(11, 0)
    c.j(EQ, missing)
    c.lhz(11, 11, JOB_ID)
    c.addi(11, 11, -jobs[0])
    assert jobs == tuple(range(jobs[0], jobs[-1] + 1))
    c.d(10, 0, 11, jobs[-1] - jobs[0])  # cmplwi r11, class range
    c.j(LE, target)


def _allow_reyson(c, unit, allowed, blocked):
    c.lwz(11, unit, PERSON)
    c.cmp(11, 0)
    c.j(EQ, blocked)
    c.lhz(11, 11, PERSON_ID)
    c.cmp(11, REYSON)
    c.j(NE, blocked)
    c.d(15, 11, 0, FLAG >> 16)
    c.lwz(11, 11, FLAG & 0xFFFF)
    c.cmp(11, 1)
    c.j(EQ, allowed)


def build():
    c = PPC(MENU_CODE, MENU_END)
    menu = {}

    def redirect(site):
        assert rom.u32(site) == 0
        menu[site] = branch(site, c.pc)

    # The existing menu and action callbacks already allow Revert and full
    # gauge before reaching this site. Both use this check for the half range.
    redirect(AVAILABLE)
    _if_heron(c, 31, HUMAN_JOBS, "heron_available", missing="full_only")
    c.label("normal_available")
    c.e(MANUAL_PREIMAGES[AVAILABLE])
    c.tail(AVAILABLE + 4)
    c.label("heron_available")
    _allow_reyson(c, 31, "normal_available", "full_only")
    c.label("full_only")
    c.tail(DISABLED)

    # Below 20 gauge other Herons still show the full transformation name.
    redirect(HALF_NAME)
    _if_heron(c, 4, HUMAN_JOBS, "heron_name", missing="name_done")
    c.label("half_name")
    c.e(MANUAL_PREIMAGES[HALF_NAME])
    c.label("name_done")
    c.tail(HALF_NAME + 4)
    c.label("heron_name")
    _allow_reyson(c, 4, "half_name", "name_done")
    c.jmp("name_done")

    # Native transformation has already switched the unit to its beast job.
    redirect(HALF_MARKER)
    _if_heron(c, 3, BEAST_JOBS, "heron_commit", missing="commit_done")
    c.label("commit_half")
    c.e(MANUAL_PREIMAGES[HALF_MARKER])
    c.label("commit_done")
    c.tail(HALF_MARKER + 4)
    c.label("heron_commit")
    _allow_reyson(c, 3, "commit_half", "commit_done")
    c.jmp("commit_done")
    code = c.finish()

    # Preserve valid Reyson half states in ordinary saves. The legacy cleanup
    # still applies to other Herons and when the feature is off.
    assert rom.u32(LOAD_FLAGS) == LOAD_PREIMAGE
    c = PPC(LOAD_CODE, LOAD_END)
    c.lwz(12, 30, FLAGS)
    c.d(29, 12, 11, 0x4000)  # andis. r11,r12,0x4000
    c.j(EQ, "load_done")
    _if_heron(c, 30, BEAST_JOBS, "clear_half", missing="load_done")
    c.jmp("load_done")
    c.label("clear_half")
    _allow_reyson(c, 30, "load_done", "drop_marker")
    c.label("drop_marker")
    c.e(0x558C0080)  # clear bit 30 in r12
    c.stw(12, 30, FLAGS)
    c.label("load_done")
    c.e(LOAD_PREIMAGE)
    c.tail(LOAD_FLAGS + 4)
    code.update(c.finish())

    # Both active half form and an equipped Demi Band use single-target
    # Galdr. Full transformations still refresh the area.
    route_preimage = 0x3C60802F
    assert rom.u32(CHANT_BEAST) == route_preimage
    assert rom.u32(CHANT_SINGLE + 4) == 0x38000012
    c = PPC(CHANT_ROUTE, CHANT_ROUTE_END)
    c.load_address(12, CONTEXT)
    c.lwz(12, 12, 0)
    c.lwz(11, 12, FLAGS)
    c.d(29, 11, 11, 0x4000)  # active half-form marker
    c.j(EQ, "check_band")
    _allow_reyson(c, 12, "single_target", "check_band")
    c.label("check_band")
    _if_heron(c, 12, BEAST_JOBS, "equipped_accessory", missing="area")
    c.label("area")
    c.e(route_preimage)
    c.tail(CHANT_BEAST + 4)
    c.label("equipped_accessory")
    c.mr(3, 12)
    c.call(EQUIPPED_ACCESSORY)
    c.cmp(3, 0)
    c.j(EQ, "area")
    c.lwz(3, 3, 0)
    c.lhz(3, 3, 14)
    c.cmp(3, DEMI_BAND)
    c.j(NE, "area")
    c.label("single_target")
    c.tail(CHANT_SINGLE)
    code.update(c.finish())

    # This shared equipment predicate is called by the base and map menus.
    # Reject the Demi Band for both Heron forms, even without EQREV_A.
    equip_preimage = 0x387E01BC
    assert rom.u32(DEMI_RESTRICTION) == equip_preimage
    assert rom.u32(DEMI_DENIED) == 0x38600000
    c = PPC(DEMI_CODE, DEMI_END)
    c.lhz(11, 31, 14)
    c.cmp(11, DEMI_BAND)
    c.j(NE, "equip_native")
    for jobs in (HUMAN_JOBS, BEAST_JOBS):
        _if_heron(c, 30, jobs, "equip_denied", missing="equip_native")
    c.label("equip_native")
    c.e(equip_preimage)
    c.tail(DEMI_RESTRICTION + 4)
    c.label("equip_denied")
    c.tail(DEMI_DENIED)
    code.update(c.finish())
    hooks = menu | {
        LOAD_FLAGS: branch(LOAD_FLAGS, LOAD_CODE),
        CHANT_BEAST: branch(CHANT_BEAST, CHANT_ROUTE),
        DEMI_RESTRICTION: branch(DEMI_RESTRICTION, DEMI_CODE),
    }
    preimages = MANUAL_PREIMAGES | {
        LOAD_FLAGS: LOAD_PREIMAGE,
        CHANT_BEAST: route_preimage,
        DEMI_RESTRICTION: equip_preimage,
    }
    return code, hooks, preimages
