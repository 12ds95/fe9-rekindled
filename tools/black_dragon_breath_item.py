"""Publish Kurthnaga's natural weapon in the optional recruitment image."""

from fe9_text import encode_chinese, encode_map_help
from laguz_item_extension_init_probe import LOOKUP, POOL_SLOTS, REGISTER, REGISTRY
from laguz_item_extension_probe import STRIDE
from laguz_strike_rules import KURTH_BREATH_ID
from patch_ppc import PPC
from ranged_knives import COUNT, INIT as KNIFE_INIT
from ranged_swords import words


INIT_CHAIN, INIT, TEXT, END = 0x817BEA00, 0x817BEA20, 0x817BEC00, 0x817BEE00
DBX = 0x817BED00
ITEM_ID = KURTH_BREATH_ID
ITEM_KEY = TEXT
KEYS = ("IID_FE9P_BLACKBREATH", "MIID_FE9P_BLACKBREATH", "MH_I_FE9P_BLACKBREATH")
WEAPON_NAME = KEYS[0][4:]
NAME = "吐息"
HELP = f"{NAME}，射程1-2\n耐久不减\n不能交换、不能卸下"
NE, LT, GE = 0x40820000, 0x41800000, 0x40800000


def battle_dbx():
    from black_dragon_breath_fx import FULL_ALIAS

    path = f"xwp/{WEAPON_NAME}.dbx\0".encode()
    content = (
        f"{{\nclass Weapon\nname {WEAPON_NAME}\nmodel WHITEBREATH\nshow 1\nkind 11\n"
        f"missile 1\neffectId {FULL_ALIAS}\n}}\n\\\n\0"
    ).encode()
    assert DBX + len(path) + len(content) <= END
    return DBX, path + content, DBX + len(path)


def build():
    from black_dragon_recruitment import RECRUIT_BOOT
    from dragon_breath_range import WHITE_BREATH

    assert COUNT + 1 == ITEM_ID  # Keep the persisted weapon ID fixed.
    raw = bytearray()
    pointers = {}
    for label, value in (
        *((key, key.encode("ascii")) for key in KEYS),
        ("source", b"IID_WHITEBREATH"),
        ("name", encode_chinese(NAME)),
        ("help", encode_map_help(HELP)),
    ):
        pointers[label] = TEXT + len(raw)
        raw.extend(value + b"\0")
    assert TEXT + len(raw) <= DBX

    chain = PPC(INIT_CHAIN, INIT)
    chain.enter()
    chain.call(KNIFE_INIT)
    chain.leave(returns=False)
    chain.tail(RECRUIT_BOOT)

    c = PPC(INIT, TEXT)
    c.enter(29, 48)

    def require(register, expected):
        c.cmp(register, expected)
        c.j(NE, "fail")

    c.lwz(0, 13, -0x7BC0)
    require(0, COUNT)
    c.lwz(31, 13, -0x7BBC)
    c.load_address(4, 0x80000010)
    c.cmpw(31, 4, unsigned=True)
    c.j(LT, "fail")
    c.load_address(4, 0x81800000 - ITEM_ID * STRIDE)
    c.cmpw(31, 4, unsigned=True)
    c.j(GE, "fail")
    c.andi(0, 31, 3)
    c.j(NE, "fail")
    for offset, expected in ((-16, STRIDE), (-12, ITEM_ID)):
        c.lwz(0, 31, offset)
        require(0, expected)
    c.load_address(3, pointers["source"])
    c.call(LOOKUP)
    c.addi(30, 31, (WHITE_BREATH - 1) * STRIDE)
    c.cmpw(3, 30)
    c.j(NE, "fail")
    c.lhz(0, 30, 14)
    require(0, WHITE_BREATH)
    for key in KEYS:
        c.load_address(3, pointers[key])
        c.call(LOOKUP)
        require(3, 0)
    c.load_address(4, REGISTRY)
    c.lwz(0, 4, 0)
    c.cmp(0, POOL_SLOTS - len(KEYS) + 1)
    c.j(GE, "fail")

    c.addi(29, 31, (ITEM_ID - 1) * STRIDE)
    c.mr(3, 29)
    c.mr(4, 30)
    c.li(5, STRIDE)
    c.call(0x800054F4)  # memcpy
    for index, key in enumerate(KEYS):
        c.load_address(4, pointers[key])
        c.stw(4, 29, 4 * index)
    c.li(0, ITEM_ID)
    c.d(44, 0, 29, 14)  # sth r0,14(r29)
    c.li(0, 2)
    c.stb(0, 29, 0x1E)
    for key, value in zip(KEYS, (None, "name", "help"), strict=True):
        c.load_address(3, pointers[key])
        if value is None:
            c.mr(4, 29)
        else:
            c.load_address(4, pointers[value])
        c.call(REGISTER)
    c.li(0, ITEM_ID)
    c.stw(0, 13, -0x7BC0)
    c.li(3, 1)
    c.jmp("done")
    c.label("fail")
    c.li(3, 0)
    c.label("done")
    c.leave(29, 48)
    return chain.finish() | c.finish() | words(TEXT, raw)
