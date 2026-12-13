"""Keep exhausted Laguz mobile while closing active map command entry points."""

import struct

import hunting_pursuit as hunt
from hunting_ring_eligibility import CANTO_ENTRY as CANTO_RING_MATCH
from laguz_heron_form import BEAST_JOBS
from laguz_masteries import HAWK_OBJECT
from laguz_status_labels_lab import STATE_HELPER
from fe9_text import encode_map_help
from laguz_exhausted_commands_lab import ACTION_SITE, AVAIL_SITE, build as legacy
from laguz_transform_lab import branch, rom
from parity_command import OBJECT as PARITY
from patch_ppc import PPC
from tactical_pull_image import OBJ as PULL

BASE, END = 0x817D6600, 0x817D6B00
FLAG, HELP_SITE, HELP_REFRESH_SITE = 0x800043B0, 0x80023E98, 0x800243C0
CANTO_CHECK = BASE
RING_CANTO, RING_CANTO_END = 0x817D8E80, 0x817D8F00
# Begin after the Tactical activation table's last behavior entry.
EXHAUSTED_UNIT, EXHAUSTED_UNIT_END = 0x817C0E00, 0x817C0E70
BEQ, BNE, BGE, BLE = 0x41820000, 0x40820000, 0x40800000, 0x40810000
BCTRL, BLR = 0x4E800421, 0x4E800020
ATTACK = hunt.ATTACK_ENTRY
EXTRA_COMMANDS = (PARITY, PULL, HAWK_OBJECT)
HELP_TEXT = "力竭中，不能使用此指令"


def build(item_id=190):
    _, _, previous = legacy(item_id, exhausted_unit=EXHAUSTED_UNIT)
    c = PPC(BASE, END)

    def gate(address, value, failure):
        c.load_address(12, address)
        c.lwz(0, 12, 0)
        c.cmp(0, value)
        c.j(BNE, failure)

    c.enter(31)
    c.mr(31, 3)
    c.call(RING_CANTO)
    c.cmp(3, 0)
    c.j(BNE, "canto_return")
    gate(hunt.RING_FLAG, 1, "canto_no")
    gate(FLAG, 1, "canto_no")
    c.mr(3, 31)
    c.call(EXHAUSTED_UNIT)
    c.cmp(3, 0)
    c.j(BEQ, "canto_return")
    c.mr(3, 31)
    c.call(hunt.RING_MATCH)
    c.jmp("canto_return")
    c.label("canto_no")
    c.li(3, 0)
    c.label("canto_return")
    c.leave(31)

    c.label("availability")
    c.enter(30)
    c.mr(31, 3)
    c.mr(30, 12)
    c.load_address(12, ATTACK)
    c.cmpw(31, 12)
    c.j(BEQ, "attack_visibility")

    # The legacy adapter already preserves native hidden/disabled results for
    # native commands. Apply the same rule to the additional command objects.
    c.jmp("extra_blocked", link=True)
    c.cmp(3, 0)
    c.j(BEQ, "native_avail")
    c.mr(3, 31)
    c.e(0x7FC903A6)  # mtctr r30
    c.e(BCTRL)
    c.cmp(3, 2)
    c.j(BGE, "avail_return")
    c.li(3, 2)
    c.label("avail_return")
    c.leave(30)

    c.label("attack_visibility")
    c.jmp("exhausted_actor", link=True)
    c.cmp(3, 0)
    c.j(BEQ, "native_avail")
    c.li(3, 3)
    c.leave(30)

    c.label("native_avail")
    c.mr(3, 31)
    c.mr(12, 30)
    c.e(0x7D8903A6)  # mtctr r12
    c.leave(30, returns=False)
    c.tail(previous["availability"])

    c.label("action")
    c.enter(31, 48)
    action_args = ((3, 8), (4, 12), (5, 16), (12, 20))
    for reg, slot in action_args:
        c.stw(reg, 1, slot)
    c.jmp("extra_blocked", link=True)
    c.cmp(3, 0)
    c.j(BEQ, "native_action")
    c.li(3, 0)
    c.leave(31, 48)
    c.label("native_action")
    for reg, slot in action_args:
        c.lwz(reg, 1, slot)
    c.e(0x7D8903A6)
    c.leave(31, 48, returns=False)
    c.tail(previous["action"])

    c.label("extra_blocked")
    for obj in EXTRA_COMMANDS:
        c.load_address(12, obj)
        c.cmpw(3, 12)
        c.j(BEQ, "exhausted_actor")
    c.li(3, 0)
    c.e(BLR)
    c.label("exhausted_actor")
    c.load_address(12, hunt.CONTEXT)
    c.lwz(3, 12, 0)
    c.tail(EXHAUSTED_UNIT)

    c.label("help")
    c.enter(30)
    c.mr(30, 3)
    c.mr(31, 12)
    c.jmp("extra_blocked", link=True)
    c.cmp(3, 0)
    c.j(BNE, "reason")
    c.mr(3, 30)
    c.call(previous["blocked"])
    c.cmp(3, 0)
    c.j(BNE, "reason")
    c.label("native_help")
    c.mr(3, 30)
    c.e(0x7FE903A6)  # mtctr r31
    c.leave(30, returns=False)
    c.e(0x4E800420)
    c.label("reason")
    text = END - 0x50
    c.load_address(3, text)
    c.leave(30)

    raw = encode_map_help(HELP_TEXT) + b"\0"
    raw += bytes(-len(raw) % 4)
    assert c.pc <= text and text + len(raw) <= 0x817D6AC8  # Followed by mastery roll preparation.
    words = c.finish()
    words.update({text + 4 * i: w for i, (w,) in enumerate(struct.iter_unpack(">I", raw))})
    sites = {
        AVAIL_SITE: "availability",
        ACTION_SITE: "action",
        HELP_SITE: "help",
        HELP_REFRESH_SITE: "help",
    }
    assert all(rom.u32(site) == BCTRL for site in sites)
    hooks = {site: branch(site, c.labels[name], True) for site, name in sites.items()}

    # The native continuation handles remaining movement, phase and action type.
    # Only Canto queries this Heron exception. Pursuit uses its original matcher.
    c = PPC(RING_CANTO, RING_CANTO_END)
    c.cmp(3, 0)
    c.j(BEQ, "native_ring")
    c.lwz(12, 3, 0x18C)
    c.cmp(12, 0)
    c.j(BEQ, "native_ring")
    c.lhz(12, 12, 0x38)
    c.addi(12, 12, -BEAST_JOBS[0])
    c.d(10, 0, 12, BEAST_JOBS[-1] - BEAST_JOBS[0])
    c.j(BLE, "heron_ring")
    c.label("native_ring")
    c.tail(hunt.ELIGIBLE)
    c.label("heron_ring")
    gate(hunt.RING_FLAG, 1, "no_ring")
    gate(hunt.FLAG, 1, "no_ring")
    c.tail(CANTO_RING_MATCH)
    c.label("no_ring")
    c.li(3, 0)
    c.e(BLR)
    words.update(c.finish())

    # Map commands use the same form classifier for every Laguz, including
    # noncombat Herons. Native royalty and permanent bands remain exempt.
    c = PPC(EXHAUSTED_UNIT, EXHAUSTED_UNIT_END)
    c.cmp(3, 0)
    c.j(BEQ, "allowed")
    c.lbz(0, 3, 0x19C)
    c.cmp(0, 0)
    c.j(BNE, "allowed")
    c.lbz(0, 3, 0x1A8)
    c.cmp(0, 0)
    c.j(BEQ, "allowed")
    c.enter()
    c.call(STATE_HELPER)
    c.cmp(3, 1)  # ordinary transformed, including active half form
    c.li(3, 0)
    c.j(BNE, "done")
    c.li(3, 1)
    c.label("done")
    c.leave()
    c.label("allowed")
    c.li(3, 0)
    c.e(BLR)
    words.update(c.finish())
    return words, hooks, dict.fromkeys(sites, BCTRL)
