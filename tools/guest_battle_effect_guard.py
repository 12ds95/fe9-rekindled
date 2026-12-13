"""Build the FE09 battle-frame FIFO marker for an initialized isolated save."""

from hashlib import sha256
import json
from pathlib import Path

from laguz_transform_lab import branch, rom
from patch_ppc import PPC
from combat_skill_hud import BUFFER, HEAD, LANES, LANE_SIZE, NOTICE_PROC, SCRIPT, TAIL, TIMER

SITE, PROJECTION = 0x800144FC, 0x80066878
ENTRY, END = 0x817C1000, 0x817C1200
FIND_PROC, FULL_BATTLE = 0x8000C090, 0x80292CF8
EFFECT_PROCS = (0x80292D1C, 0x802804E8)
PROC_POOL, PROC_SIZE, PROC_COUNT = 0x802A4898, 0x70, 256
MARKER = 0x6A465900
TAG = 0x4C475A31
VERSION = "lab1"
GROUP = "FE09 - Full battle effect redraw marker (lab1)"
COLD_FLAG = 0x800051E4
COLD_GROUP = "FE09 - Full battle effect redraw (lab2)"
EQ, NE, LT, GE = 0x41820000, 0x40820000, 0x41800000, 0x40800000


def payload(*, quiet=False, cold=False):
    code = PPC(ENTRY, END)
    code.enter()
    if cold:
        code.load_address(12, COLD_FLAG)
        code.lwz(12, 12, 0)
        code.cmp(12, 1)
        code.j(NE, "projection")
    code.load_address(3, FULL_BATTLE)
    code.call(FIND_PROC)
    code.cmp(3, 0)
    code.j(EQ, "projection")
    # The battle owns effect processes while some of their instance slots are idle.
    # Require a currently bound effect descriptor before blocking replay.
    code.load_address(4, PROC_POOL)
    code.load_address(5, PROC_POOL + PROC_SIZE * PROC_COUNT)
    code.load_address(6, EFFECT_PROCS[0])
    code.load_address(7, EFFECT_PROCS[1])
    code.load_address(10, 0x80000000)
    code.load_address(11, 0x817FFF80)
    code.label("slot")
    code.lwz(8, 4, 0)
    code.cmpw(8, 6)
    code.j(EQ, "instance")
    code.cmpw(8, 7)
    code.j(NE, "next")
    code.label("instance")
    for source, offset in ((4, 0x30), (8, 0x2C), (8, 0)):
        code.lwz(8, source, offset)
        code.cmpw(8, 10, unsigned=True)
        code.j(LT, "next")
        code.cmpw(8, 11, unsigned=True)
        code.j(GE, "next")
    code.lwz(8, 8, 0)
    code.load_address(9, int.from_bytes(b"EID_", "big"))
    code.cmpw(8, 9)
    code.j(EQ, "redraw")
    code.label("next")
    code.addi(4, 4, PROC_SIZE)
    code.cmpw(4, 5)
    code.j(LT, "slot")

    code.load_address(3, BUFFER)
    code.lwz(3, 3, NOTICE_PROC)
    code.load_address(4, PROC_POOL)
    code.cmpw(3, 4, unsigned=True)
    code.j(LT, "quiet")
    code.cmpw(3, 5, unsigned=True)
    code.j(GE, "quiet")
    code.lwz(0, 3, 0)
    code.load_address(4, SCRIPT)
    code.cmpw(0, 4)
    code.j(NE, "quiet")
    for side in range(2):
        lane = LANES + side * LANE_SIZE
        code.lbz(4, 3, lane + TIMER)
        code.cmp(4, 0)
        code.j(NE, "redraw")
        code.lbz(4, 3, lane + HEAD)
        code.lbz(5, 3, lane + TAIL)
        code.cmpw(4, 5)
        code.j(NE, "redraw")
    code.label("quiet")
    code.load_address(10, MARKER)
    code.jmp("marker")
    code.label("redraw")
    code.load_address(10, MARKER | (0 if quiet else 1))
    code.label("marker")
    code.load_address(11, 0xCC008000)
    code.li(12, 0x61)
    code.stb(12, 11, 0)
    code.stw(10, 11, 0)
    code.label("projection")
    code.li(3, 0)
    code.leave(returns=False)
    code.tail(PROJECTION)
    return code.finish()


def tactical_extension():
    """Install the marker after Tactical authenticates its complete image."""
    native = branch(SITE, PROJECTION, True)
    assert rom.u32(SITE) == native and rom.u32(COLD_FLAG) == 0
    return payload(cold=True), {SITE: branch(SITE, ENTRY, True)}, {SITE: native}


def rows(tactical_words):
    """Return native preimages and writes for a verified Tactical memory image."""
    words = payload()
    assert SITE not in tactical_words
    assert rom.u32(SITE) == branch(SITE, PROJECTION, True)
    patches = {address: (value, address ^ TAG) for address, value in words.items()}
    assert all(tactical_words.get(address) == prior for address, (_, prior) in patches.items())
    patches[SITE] = branch(SITE, ENTRY, True), rom.u32(SITE)
    return patches


def build(output: Path):
    from tactical_disarm_image import candidate

    _, tactical_words, *_ = candidate(swords=True, knives=True, recruitment=True, recruitment_full=True)
    patches = rows(tactical_words)
    text = "# Initialized isolated Tactical savestate only. Requires Dolphin marker support.\n"
    text += f"[OnFrame]\n${GROUP}\n"
    # Publish the native branch after the destination instructions.
    text += "".join(
        f"0x{a:08X}:dword:0x{after:08X}:0x{before:08X}\n" for a, (after, before) in patches.items()
    )
    text += f"\n[OnFrame_Disabled]\n${GROUP}\n"
    manifest = {
        "version": VERSION,
        "game_id": "GFEJ01",
        "group": GROUP,
        "default_enabled": False,
        "cold_boot_supported": False,
        "dolphin_parent": "6fcaf37",
        "dolphin_marker_commit": "4827120",
        "before_projection": f"0x{SITE:08X}",
        "marker": f"0x{MARKER:08X}",
        "patched_words": len(patches),
        "ini_sha256": sha256(text.encode()).hexdigest(),
        "validation": "docs/fe09-battle-effect-redraw.md",
    }
    output.write_text(text)
    output.with_suffix(".json").write_text(json.dumps(manifest, indent=2) + "\n")
    return patches
