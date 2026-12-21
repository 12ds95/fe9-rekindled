"""Load Kurthnaga's hooded body on the recruited character's map route."""

import struct

from black_dragon_breath_impact import REGISTER_PACK
from black_dragon_full_human import archive
from black_dragon_full_resources import RENDER_TABLE, compress_edits
from black_dragon_human_model import KURTHNAGA, assets
from laguz_strike_rules import KURTH
from laguz_assets import decompress
from laguz_item_reference_audit import files
from laguz_transform_lab import rom
from patch_ppc import PPC, branch
from ranged_sword_effects import OPEN_SITE
from rom_patch import Gcz


# The optional combined redraw/prewarm image needs extra hook rows.
ARENA_BASE, DATA_END = 0x816E1000, RENDER_TABLE - 0x100
OPEN, PACK, CODE_END = 0x8179A000, 0x8179A100, 0x8179A240
MODEL = "AID_KLTNAGE_N"
PATH = f"{KURTHNAGA}/pack.cmp"
DONOR = "ymu/dragon_2as/pack.cmp"
BEQ, BNE, BLT, BGT = 0x41820000, 0x40820000, 0x41800000, 0x41810000


def build(state, native_open, native_pack, expand):
    disc = Gcz(rom.WIDE)
    try:
        paths = {name: (offset, size) for name, offset, size in files(disc)}
        model = archive(assets(disc, paths))
        donor_size = len(decompress(disc.read(*paths[DONOR])))
    finally:
        disc.f.close()
    assert len(model) <= donor_size

    data = bytearray()

    def store(raw):
        address = ARENA_BASE + len(data)
        data.extend(raw)
        data.extend(bytes(-len(data) % 4))
        return address

    path = store(PATH.encode() + b"\0")
    donor = store(DONOR.encode() + b"\0")
    package = store(compress_edits(model))
    assert ARENA_BASE + len(data) <= DATA_END
    words = {ARENA_BASE + index * 4: value for index, (value,) in enumerate(struct.iter_unpack(">I", data))}

    def check_route(code):
        code.load_address(12, state)
        code.lwz(0, 12, 4)
        code.cmp(0, 1)
        code.j(BLT, "stock")
        code.cmp(0, 3)
        code.j(BGT, "stock")
        code.j(BLT, "actor_ready")
        code.lwz(11, 12, 8)
        code.cmp(11, 0)
        code.j(BEQ, "stock")
        code.lwz(11, 11, 0x188)
        code.cmp(11, 0)
        code.j(BEQ, "stock")
        code.lhz(8, 11, 0x18)
        code.cmp(8, KURTH.id)
        code.j(BNE, "stock")
        code.label("actor_ready")
        code.mr(11, 3)
        code.lbz(8, 11, 0)
        code.cmp(8, ord("/"))
        code.j(BNE, "path")
        code.addi(11, 11, 1)
        code.label("path")
        code.load_address(12, path)
        code.label("byte")
        code.lbz(8, 11, 0)
        code.lbz(9, 12, 0)
        code.cmpw(8, 9)
        code.j(BNE, "stock")
        code.cmp(8, 0)
        code.j(BEQ, "match")
        code.addi(11, 11, 1)
        code.addi(12, 12, 1)
        code.jmp("byte")
        code.label("match")

    code = PPC(OPEN, PACK)
    check_route(code)
    code.load_address(3, donor)
    code.label("stock")
    code.tail(native_open)
    words.update(code.finish())

    code = PPC(PACK, CODE_END)
    check_route(code)
    code.lwz(11, 3, 0x3C)
    code.load_address(12, len(model))
    code.cmpw(11, 12, unsigned=True)
    code.j(BLT, "stock")
    code.enter(first=30, size=32)
    code.mr(30, 3)
    code.lwz(31, 30, 0x38)
    code.mr(3, 31)
    code.load_address(4, package)
    code.load_address(5, len(model))
    code.call(expand)
    code.mr(3, 31)
    code.load_address(4, len(model))
    code.call(0x801FFA38)
    code.mr(3, 30)
    code.leave(first=30, size=32, returns=False)
    code.label("stock")
    code.tail(native_pack)
    words.update(code.finish())

    hooks = {OPEN_SITE: branch(OPEN_SITE, OPEN, True), REGISTER_PACK: branch(REGISTER_PACK, PACK)}
    return words, hooks, {site: rom.u32(site) for site in hooks}
