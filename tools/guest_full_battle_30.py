"""Generate a guarded FE09 full-battle render divider."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "rom")]
from guest_particle_fifo import outgoing_branches, rom
from laguz_transform_lab import branch
from patch_ppc import PPC

GROUP = "FE09 - Full battle 30 FPS (lab2)"
STEM = "guest-full-battle-30-lab2"
OUT = ROOT / "patches/experimental"
TAG = 0x4C475A31
TOP_SITE, END_SITE = 0x800144BC, 0x8001462C
GUARD, GUARD_FALLBACK = 0x800052E0, 0x80004F78
NATIVE_DISPATCH = 0x80261A90  # Alignment padding after the last .text function.
ENTRY, END_ENTRY = 0x817C0E70, 0x817D6840
PHASE, HOLDS = 0x817D68D0, 0x817D68D4
TACTICAL_LATCH = 0x817E643C
FULL_BATTLE, COMMAND_PLATE, DIALOGUE = 0x80292CF8, 0x80284520, 0x8028AE1C
FIND_PROC, RESET_DRAW_QUEUE, UPDATE = 0x8000C090, 0x800653B4, 0x800145E4
PRESENT, FINISH_METRICS, WAIT_VI = 0x8006D8E4, 0x8009CD20, 0x8020AF74
FLAGS, POOL_HI = -0x6B04, -0x7544
EQ, NE, GT = 0x41820000, 0x40820000, 0x41810000


def low_code():
    guard = PPC(GUARD, GUARD + 32)
    guard.lwz(0, 13, POOL_HI)
    guard.d(15, 12, 0, ENTRY >> 16)  # lis r12, upper arena bound
    guard.cmpw(0, 12, unsigned=True)
    guard.e(GT | ((GUARD_FALLBACK - guard.pc) & 0xFFFC))
    guard.lhz(0, 12, ENTRY & 0xFFFF)
    guard.d(10, 0, 0, 0x9421)  # First word of the installed stack-frame instruction.
    guard.e(NE | ((GUARD_FALLBACK - guard.pc) & 0xFFFC))
    guard.tail(ENTRY)

    fallback = PPC(GUARD_FALLBACK, GUARD_FALLBACK + 12)
    fallback.e(0x7C0802A6)  # mflr r0
    fallback.andi(0, 0, 0x200)  # Only the later call site's return address has this bit.
    fallback.tail(NATIVE_DISPATCH)
    dispatch = PPC(NATIVE_DISPATCH, NATIVE_DISPATCH + 16)
    dispatch.j(NE, "present")
    dispatch.lwz(3, 13, FLAGS)
    dispatch.e(0x4E800020)
    dispatch.label("present")
    dispatch.tail(PRESENT)
    return guard.finish() | fallback.finish() | dispatch.finish()


def payload():
    top = PPC(ENTRY, 0x817C0F80)
    top.enter()
    top.lwz(0, 1, 36)
    top.andi(0, 0, 0x200)
    top.j(EQ, "top")
    top.tail(END_ENTRY)
    top.label("top")
    top.load_address(12, TACTICAL_LATCH)
    top.lwz(0, 12, 0)
    top.cmp(0, 1)
    top.j(NE, "native")
    top.load_address(12, PHASE)
    top.lwz(0, 12, 0)
    top.stw(0, 1, 8)
    top.li(0, 0)
    top.stw(0, 12, 0)
    top.lwz(3, 13, FLAGS)
    top.andi(0, 3, 7)  # Leave original double waits and pending native draws in control.
    top.j(NE, "native")
    top.load_address(3, FULL_BATTLE)
    top.call(FIND_PROC)
    top.cmp(3, 0)
    top.j(EQ, "native")
    top.lwz(0, 3, 4)
    top.load_address(12, FULL_BATTLE + 0x20)  # Active battle loop script PC.
    top.cmpw(0, 12)
    top.j(NE, "native")
    for script in (COMMAND_PLATE, DIALOGUE):
        top.load_address(3, script)
        top.call(FIND_PROC)
        top.cmp(3, 0)
        top.j(NE, "native")
    top.load_address(12, PHASE)
    top.lwz(0, 1, 8)
    top.cmp(0, 1)
    top.j(EQ, "hold")
    top.li(0, 1)
    top.stw(0, 12, 0)
    top.label("native")
    top.lwz(3, 13, FLAGS)
    top.leave()
    top.label("hold")
    top.li(0, 2)
    top.stw(0, 12, 0)
    top.li(3, 0)
    top.call(RESET_DRAW_QUEUE)
    top.leave(returns=False)
    top.tail(UPDATE)

    end = PPC(END_ENTRY, PHASE)
    end.load_address(12, TACTICAL_LATCH)
    end.lwz(0, 12, 0)
    end.cmp(0, 1)
    end.j(NE, "present")
    end.load_address(12, PHASE)
    end.lwz(0, 12, 0)
    end.cmp(0, 2)
    end.j(NE, "present")
    end.li(0, 0)
    end.stw(0, 12, 0)
    end.lwz(11, 12, HOLDS - PHASE)
    end.addi(11, 11, 1)
    end.stw(11, 12, HOLDS - PHASE)
    end.call(FINISH_METRICS)
    end.call(WAIT_VI)
    end.leave()
    end.label("present")
    end.leave(returns=False)
    end.tail(PRESENT)
    return top.finish() | end.finish()


def tactical_words():
    return payload() | {PHASE: 0, HOLDS: 0}


def build(tactical: Path):
    native = {TOP_SITE: 0x806D94FC, END_SITE: branch(END_SITE, PRESENT, True)}
    assert all(rom.u32(address) == expected for address, expected in native.items())
    low = low_code()
    assert all(rom.u32(address) == 0 for address in low)
    # Zero-filled records at the end of .init terminate the SDK's ROM/BSS copy tables.
    assert not any(0x80005520 <= address < 0x80005600 for address in low)
    assert rom.u32(NATIVE_DISPATCH - 4) == 0x4E800020
    guards = {address: (0, word) for address, word in low.items()}
    for address, expected in native.items():
        guards[address] = (expected, branch(address, GUARD, True))
    staged = {
        int(address, 16): (int(value, 16), int(before, 16))
        for address, value, before in re.findall(
            r"(?mi)^0x([0-9a-f]{8}):dword:0x([0-9a-f]{8}):0x([0-9a-f]{8})$", tactical.read_text()
        )
    }
    for address, word in tactical_words().items():
        assert staged.get(address) == (word, address ^ TAG), hex(address)
    collision = staged.keys() & guards.keys()
    assert not collision, [hex(address) for address in sorted(collision)]
    incoming = [(source, target) for source, target in outgoing_branches() if target in low]
    assert not incoming, incoming
    text = "# GFEJ01 wide DOL. Requires a Tactical image with the battle divider payload.\n"
    text += f"[OnFrame]\n${GROUP}\n"
    text += "".join(
        f"0x{address:08X}:dword:0x{word:08X}:0x{before:08X}\n"
        for address, (before, word) in sorted(guards.items())
    )
    text += f"\n[OnFrame_Disabled]\n${GROUP}\n"
    manifest = {
        "version": "lab2",
        "game_id": "GFEJ01",
        "group": GROUP,
        "default_enabled": False,
        "baked_dol_sha256": sha256(rom.D).hexdigest(),
        "tactical_ini_sha256": sha256(tactical.read_bytes()).hexdigest(),
        "ini_sha256": sha256(text.encode()).hexdigest(),
        "guarded_words": len(guards),
        "tactical_payload_words": len(tactical_words()),
        "tactical_latch": {"address": hex(TACTICAL_LATCH), "value": 1},
        "mutable_words": [hex(PHASE), hex(HOLDS)],
    }
    (OUT / f"{STEM}.ini").write_text(text)
    (OUT / f"{STEM}.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return guards
