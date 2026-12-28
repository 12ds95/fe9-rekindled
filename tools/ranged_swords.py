"""Physical range-one-to-two swords for the guarded GFEJ01 tactical image."""

from functools import lru_cache
import struct
from typing import NamedTuple

from fe9_boss_audit import Gcz, files, metadata
from fe9_text import encode_chinese
from laguz_charm_distribution import CHAPTER
from laguz_item_extension_init_probe import LOOKUP, POOL_SLOTS, REGISTER, REGISTRY
from laguz_transform_lab import branch, rom
from patch_ppc import PPC
import ranged_sword_effects as effects
import pursuit_effect_assets as pursuit_effect
import bird_wrath_assets as bird_effect
import fear_effect_assets as fear_effect
import wing_guard_assets as wing_effect

BASE = 0x817DAA00
INIT, RESOURCES, RESOURCES_END, FORGE, DEPLOY = (BASE + x for x in (0, 0x620, 0x800, 0xA00, 0xBE0))
SHOP, SHOP_END = 0x817DA500, 0x817DA600
ALLY_LANCE, ALLY_DEPLOY, ALLY_DEPLOY_END = 0x817DEDA8, 0x817DEE00, 0x817DEFA0
POLICY, FORGE_LIST = (BASE + x for x in (0x1100, 0x1400))
VISUAL = BASE + 0x1600
RANGED_SKILLS = VISUAL + 0x100
FLAG = 0x80003EBC
COUNT, PREVIOUS_COUNT, STRIDE = 197, 194, 72
SHOP_SITE, NATIVE_SHOP = 0x8016CC3C, 0x8018EB50
JAVELIN, HAND_AXE = 29, 44
IRON_LANCE, STEEL_LANCE, SILVER_LANCE = 21, 23, 24
FORGE_SITE, DEPLOY_SITE = 0x80131B9C, 0x8003E158
FORGE_BYTES, FORGE_SWORD_SLOT = 5 * 9 * 8, 4 * 8
FORGE_CHAPTER = 9  # Base of player chapter 8, internal C09.
REPLACEMENT_BUCKETS = 7  # out of 32 stable deployment buckets
DROP_BUCKETS = 3  # only for single-weapon classes with no existing drop
DEPLOYMENT_SALT = 26
GENERIC = frozenset(
    {
        "PID_ZAKO",
        "PID_ZAKO_2",
        "PID_14_SRD",
        "PID_15_PEDDLING",
        "PID_178_TANAS",
        "PID_178_TANAS_1",
        "PID_178_TANAS_3",
    }
)
ENEMY_CARRIER, OTHER_CARRIER, PARTNER_CARRIER = 1, 2, 4
OTHER_COMBATANTS = frozenset({"PID_WAYU", "PID_C_ZAKO"})
RANGED_ANIMATION = 0x40  # ItemData high trait word, native "stormsw".
MASTERY_CLEAR_SITES = (0x801A63B8, 0x801A63D0)  # Luna, Sol.
FULL_IMPACT_ENTRY, FULL_IMPACT_END = 0x817D4F88, 0x817D5000
FULL_PROJECTILE_HIT, NATIVE_IMPACT = 0x800CF51C, 0x80112380
NATIVE_CLEAR_SKILL = 0x80103664
MAP_STRIKE_FLAGS_SITE = 0x80097F24
NATIVE_MAP_STRIKE_FLAGS = 0x8009575C
MAP_PROJECTILE_MARKER_SITE, NATIVE_ANIMATION_MARKER = 0x80097434, 0x8005EC78


class Sword(NamedTuple):
    source: str
    original_id: int
    key: str
    name: str
    rank: str
    uses: int
    might: int
    hit: int
    weight: int
    price_per_use: int
    first_chapter: int


SWORDS = (
    Sword("IID_IRONSWORD", 1, "WIND_EDGE", "风切剑", "E", 25, 4, 70, 9, 25, 6),
    Sword("IID_STEELSWORD", 4, "GALE_EDGE", "烈风剑", "D", 20, 8, 60, 11, 95, 14),
    Sword("IID_SILVERSWORD", 5, "TEMPEST_EDGE", "旋风剑", "A", 18, 12, 65, 12, 220, 21),
)
HELP = "射程1-2 物理攻击"


def words(address, data):
    data += bytes(-len(data) % 4)
    return {address + 4 * i: value for i, (value,) in enumerate(struct.iter_unpack(">I", data))}


def item_id(index):
    return PREVIOUS_COUNT + 1 + index


def item_key(sword, prefix="IID"):
    return f"{prefix}_FE9P_{sword.key}"


def effect_weapons():
    return tuple((item_key(sword)[4:], sword.source[4:]) for sword in SWORDS)


def resources():
    data, pointers = bytearray(), {}

    def store(key, value, *, localized=False):
        pointers[key] = RESOURCES + len(data)
        if localized:
            value = encode_chinese(value)
        else:
            value = value.encode("ascii")
        data.extend(value + b"\0")

    for sword in SWORDS:
        for prefix in ("IID", "MIID", "MH"):
            key = item_key(sword, prefix)
            store(key, key)
        store(sword.source, sword.source)
        store(sword.key, sword.name, localized=True)
    store("help", HELP, localized=True)
    assert RESOURCES + len(data) <= RESOURCES_END
    return bytes(data), pointers


@lru_cache(maxsize=1)
def class_and_person_policy():
    disc = Gcz(rom.WIDE)
    try:
        raw = next(disc.read(offset, size) for name, offset, size in files(disc) if name == "FE8Data.bin")
    finally:
        disc.f.close()
    sections, reference, _ = metadata(raw)
    jobs, persons = (sections[name] for name in ("JobData", "PersonData"))
    job_count, person_count = (struct.unpack_from(">I", raw, start)[0] for start in (jobs, persons))
    job_groups, person_groups = bytearray(job_count + 1), bytearray(person_count + 1)
    for number in range(1, job_count + 1):
        row = jobs + 4 + 100 * (number - 1)
        ranks = reference(row + 20) or ""
        job_groups[number] = 2 if sum(c != "-" for c in ranks) > 1 else 1
    for number in range(1, person_count + 1):
        row = persons + 4 + 84 * (number - 1)
        pid = reference(row)
        if pid in GENERIC or pid.startswith("PID_DAYNE_"):
            person_groups[number] = ENEMY_CARRIER
        elif pid in OTHER_COMBATANTS:
            person_groups[number] = OTHER_CARRIER
        elif pid == "PID_MELTY":  # Tanith's temporary reinforcement squad.
            person_groups[number] = PARTNER_CARRIER
    assert job_groups[6] == 1 and job_groups[17] == 2 and job_groups[26] == 2
    assert not person_groups[46] and not person_groups[1]
    return bytes(job_groups), bytes(person_groups)


def switch(c, failure, flag=FLAG):
    c.load_address(12, flag)
    c.lwz(0, 12, 0)
    c.cmp(0, 1)
    c.j(0x40820000, failure)


def chapter_gate(c, failure, first):
    c.load_address(12, CHAPTER)
    c.lbz(7, 12, 0)
    c.cmp(7, first)
    c.j(0x41800000, failure)
    c.cmp(7, 31)
    c.j(0x41810000, failure)


def initializer(ptrs, allocation_count=COUNT, *, blade=False):
    c = PPC(INIT, RESOURCES)
    c.enter(26, 64)
    _, effect_ptrs = effects.resources(blade)

    def equal(register, value):
        c.cmp(register, value)
        c.j(0x40820000, "fail")

    c.lwz(0, 13, -0x7BC0)
    equal(0, PREVIOUS_COUNT)
    c.lwz(31, 13, -0x7BBC)
    for fence, reject in ((0x80000010, 0x41800000), (0x81800000 - allocation_count * STRIDE, 0x41810000)):
        c.load_address(4, fence)
        c.cmpw(31, 4, unsigned=True)
        c.j(reject, "fail")
    c.andi(0, 31, 3)
    c.j(0x40820000, "fail")
    for off, expected in ((-16, STRIDE), (-12, allocation_count)):
        c.lwz(0, 31, off)
        equal(0, expected)
    for sword in SWORDS:
        c.load_address(3, ptrs[sword.source])
        c.call(LOOKUP)
        c.addi(4, 31, (sword.original_id - 1) * STRIDE)
        c.cmpw(3, 4)
        c.j(0x40820000, "fail")
        c.lhz(0, 4, 14)
        equal(0, sword.original_id)
        c.lwz(0, 4, 56)
        equal(0, 0)
        c.lwz(0, 4, 60)
        equal(0, 1)
        c.lwz(0, 4, 64)
        equal(0, 0)
        c.lwz(0, 4, 68)
        equal(0, 0)
        for prefix in ("IID", "MIID", "MH"):
            c.load_address(3, ptrs[item_key(sword, prefix)])
            c.call(LOOKUP)
            equal(3, 0)
    effects.check_registry(c, effect_ptrs, "fail")
    c.call(wing_effect.VERIFY if blade else pursuit_effect.CHECK)
    equal(3, 0)
    c.load_address(4, REGISTRY)
    c.lwz(0, 4, 0)
    c.cmp(0, POOL_SLOTS)
    c.j(0x40800000, "fail")
    c.lwz(27, 4, 4)
    for fence, reject in ((0x80000000, 0x41800000), (0x81800000 - POOL_SLOTS * 16, 0x41810000)):
        c.load_address(4, fence)
        c.cmpw(27, 4, unsigned=True)
        c.j(reject, "fail")
    c.andi(0, 27, 3)
    c.j(0x40820000, "fail")
    c.li(4, POOL_SLOTS)
    c.li(5, 0)
    c.label("scan")
    c.lwz(0, 27, 8)
    c.cmp(0, 0)
    c.j(0x40820000, "used")
    c.addi(5, 5, 1)
    effect_count = 2 * len(effects.EFFECTS) + len(pursuit_effect.KEYS)
    if blade:
        effect_count += len(bird_effect.KEYS) + len(fear_effect.KEYS) + 1
    c.cmp(5, len(SWORDS) * 3 + effect_count)
    c.j(0x41820000, "copy")
    c.label("used")
    c.addi(27, 27, 16)
    c.d(13, 4, 4, -1)  # addic. r4,r4,-1
    c.j(0x40820000, "scan")
    c.jmp("fail")

    c.label("copy")
    for index, sword in enumerate(SWORDS):
        new_id = item_id(index)
        c.addi(28, 31, (sword.original_id - 1) * STRIDE)
        c.addi(29, 31, (new_id - 1) * STRIDE)
        c.mr(5, 29)
        c.li(6, STRIDE // 4)
        c.e(0x7CC903A6)  # mtctr r6
        c.label(f"copy_{index}")
        c.lwz(0, 28, 0)
        c.stw(0, 5, 0)
        c.addi(28, 28, 4)
        c.addi(5, 5, 4)
        c.j(0x42000000, f"copy_{index}")
        for offset, prefix in enumerate(("IID", "MIID", "MH")):
            c.load_address(4, ptrs[item_key(sword, prefix)])
            c.stw(4, 29, offset * 4)
        for offset, value in ((14, new_id), (16, sword.price_per_use)):
            c.li(4, value)
            c.d(44, 4, 29, offset)
        for offset, value in (
            (0x18, sword.uses),
            (0x19, sword.might),
            (0x1A, sword.hit),
            (0x1B, sword.weight),
            (0x1E, 2),
        ):
            c.li(4, value)
            c.stb(4, 29, offset)
        c.li(4, RANGED_ANIMATION)
        c.stw(4, 29, 0x38)
        c.load_address(4, effect_ptrs[effects.EFFECTS[index]])
        c.stw(4, 29, 0x40)
        for prefix, target in (("IID", None), ("MIID", sword.key), ("MH", "help")):
            c.load_address(3, ptrs[item_key(sword, prefix)])
            if target:
                c.load_address(4, ptrs[target])
            else:
                c.mr(4, 29)
            c.call(REGISTER)
    effects.publish_registry(c, effect_ptrs)
    c.call(wing_effect.PUBLISH if blade else pursuit_effect.PUBLISH)
    c.li(0, COUNT)
    c.stw(0, 13, -0x7BC0)
    c.li(3, 1)
    c.jmp("return")
    c.label("fail")
    c.li(3, 0)
    c.label("return")
    c.leave(26, 64)
    return c.finish()


def weapon_shop(key, knife_stock=None):
    c = PPC(SHOP, SHOP_END)
    c.enter(29, 64)
    c.mr(29, 4)
    c.call(NATIVE_SHOP)
    c.mr(31, 3)
    for register in (31, 29):
        c.cmp(register, 0)
        c.j(0x41820000, "done")
    # Use the same null-terminated stock list the native shop just consumed.
    c.label("stock")
    c.lwz(3, 29, 0)
    c.cmp(3, 0)
    c.j(0x41820000, "done")
    c.call(LOOKUP)
    c.cmp(3, 0)
    c.j(0x41820000, "next")
    c.lhz(0, 3, 14)
    c.cmp(0, HAND_AXE)
    c.j(0x40820000, "check_knife")
    switch(c, "next")
    c.load_address(30, key)
    c.jmp("append")
    c.label("check_knife")
    if knife_stock is not None:
        knife_flag, knife_key = knife_stock
        c.cmp(0, JAVELIN)
        c.j(0x40820000, "next")
        switch(c, "next", knife_flag)
        c.load_address(30, knife_key)
    else:
        c.jmp("next")
    c.label("append")
    c.mr(3, 30)
    c.call(LOOKUP)
    c.cmp(3, 0)
    c.j(0x41820000, "next")
    c.addi(3, 1, 0x20)
    c.call(0x8001BF18)
    c.addi(3, 1, 0x20)
    c.mr(4, 30)
    c.call(0x8001CCF0)
    c.addi(0, 31, 0x44)
    c.stw(0, 1, 0x14)
    c.addi(3, 1, 8)
    c.addi(4, 31, 0x40)
    c.addi(5, 1, 0x14)
    c.addi(6, 1, 0x20)
    c.call(0x80191AB0)
    c.addi(3, 1, 0x20)
    c.li(4, -1)
    c.call(0x8001BDA4)
    c.label("next")
    c.addi(29, 29, 4)
    c.jmp("stock")
    c.label("done")
    c.mr(3, 31)
    c.leave(29, 64)
    return c.finish()


def forge_menu(key, name, iron):
    # Five weapon families by nine (IID, label) pairs. Null IIDs are vacant
    # entries, not terminators. The unused sword HND slot is for ranged swords.
    c = PPC(FORGE, ALLY_DEPLOY)
    c.enter(31, 32)
    c.call(LOOKUP)
    c.mr(31, 3)
    c.cmp(31, 0)
    c.j(0x41820000, "done")
    switch(c, "done")
    chapter_gate(c, "done", FORGE_CHAPTER)
    c.lwz(4, 31, 0)
    c.cmp(4, 0)
    c.j(0x41820000, "done")
    c.load_address(5, iron)
    c.mr(3, 4)
    c.mr(4, 5)
    c.call(0x8022E9A0)
    c.cmp(3, 0)
    c.j(0x40820000, "done")
    c.lwz(0, 31, FORGE_SWORD_SLOT)
    c.cmp(0, 0)
    c.j(0x40820000, "done")
    c.load_address(3, key)
    c.call(LOOKUP)
    c.cmp(3, 0)
    c.j(0x41820000, "done")
    c.load_address(5, FORGE_LIST)
    c.mr(4, 31)
    c.li(6, FORGE_BYTES // 4)
    c.e(0x7CC903A6)  # mtctr r6
    c.label("copy")
    c.lwz(0, 4, 0)
    c.stw(0, 5, 0)
    c.addi(5, 5, 4)
    c.addi(4, 4, 4)
    c.j(0x42000000, "copy")
    c.load_address(31, FORGE_LIST)
    c.load_address(0, key)
    c.stw(0, 31, FORGE_SWORD_SLOT)
    c.load_address(0, name)
    c.stw(0, 31, FORGE_SWORD_SLOT + 4)
    c.label("done")
    c.mr(3, 31)
    c.leave(31, 32)
    return c.finish()


def deployment(job_groups, person_groups, chapter_policy=None):
    c = PPC(DEPLOY, effects.DBX_DATA)
    switch(c, "native")
    c.lbz(0, 29, 9)  # native deployment faction
    c.cmp(0, 1)
    c.j(0x40820000, "allied")
    chapter_gate(c, "native", SWORDS[0].first_chapter)
    c.lwz(6, 28, 0x188)
    c.lhz(8, 6, 0x18)
    c.cmp(8, len(person_groups))
    c.j(0x40800000, "native")
    c.load_address(5, POLICY + len(job_groups))
    c.x(87, 0, 5, 8)  # lbzx
    c.cmp(0, ENEMY_CARRIER)
    c.j(0x40820000, "native")
    c.lwz(6, 28, 0x18C)
    c.lhz(6, 6, 0x38)
    c.cmp(6, len(job_groups))
    c.j(0x40800000, "native")
    c.load_address(5, POLICY)
    c.x(87, 6, 5, 6)
    c.cmp(6, 0)
    c.j(0x41820000, "native")
    # Stable across soft resets and independent of the combat RNG.
    c.d(7, 8, 8, 3)  # mulli
    c.d(7, 5, 7, 11)
    c.add(8, 8, 5)
    for offset, salt in ((0x0B, 13), (0x0C, 7), (0x0D, 5), (0x0E, 9), (0x0A, 3)):
        c.lbz(5, 29, offset)
        c.d(7, 5, 5, salt)
        c.add(8, 8, 5)
    c.srwi(5, 8, 5)
    c.srwi(9, 8, 11)
    if chapter_policy is not None:
        # Separate the chapter 24 silver carrier from its old bucket peer.
        c.cmp(7, chapter_policy.SILVER_OPENING)
        c.j(0x40820000, "fold")
        c.srwi(10, 8, chapter_policy.SILVER_OPENING_FOLD)
        c.x(316, 8, 8, 10)
        c.label("fold")
    c.x(316, 8, 8, 5)  # xor
    c.x(316, 8, 8, 9)
    c.d(26, 8, 8, DEPLOYMENT_SALT)  # xori
    c.andi(8, 8, 31)
    if chapter_policy is not None:
        c.e(0x7D2802A6)  # mflr r9; the leaf policy preserves r9
        c.call(chapter_policy.ENTRY)
        c.e(0x7D2803A6)  # mtlr r9
    c.cmp(8, REPLACEMENT_BUCKETS)
    c.j(0x40800000, "native")
    c.enter(25, 48)
    c.mr(31, 28)
    c.mr(30, 7)
    c.mr(29, 6)
    c.mr(28, 8)
    for skill in (6, 92):
        c.addi(3, 31, 0x1BC)
        c.li(4, skill)
        c.call(0x80103538)
        c.andi(0, 3, 0xFF)
        c.j(0x40820000, "restore")
    c.li(27, 0)  # selected weapon slot
    c.li(26, 0)  # selected tier, ID195..197
    c.li(25, 0)  # existing drop (including non-weapon inventory)
    c.li(6, 0)
    c.addi(5, 31, 0x1CC)
    c.label("scan")
    c.lbz(0, 5, 5)
    c.andi(0, 0, 0x40)
    c.j(0x41820000, "weapon")
    c.mr(25, 5)
    c.label("weapon")
    c.cmp(6, 4)
    c.j(0x40800000, "next")
    c.lwz(4, 5, 0)
    c.cmp(4, 0)
    c.j(0x41820000, "next")
    c.lhz(0, 4, 14)
    for index, sword in enumerate(SWORDS):
        c.cmp(0, sword.original_id)
        c.j(0x40820000, f"other_{index}")
        first = (
            sword.first_chapter
            if chapter_policy is None
            else min(sword.first_chapter, chapter_policy.FIRST)
        )
        c.cmp(30, first)
        c.j(0x41800000, "next")
        c.cmp(26, item_id(index))
        c.j(0x40800000, "next")
        c.li(26, item_id(index))
        c.mr(27, 5)
        c.jmp("next")
        c.label(f"other_{index}")
    c.label("next")
    c.addi(5, 5, 8)
    c.addi(6, 6, 1)
    c.cmp(6, 8)
    c.j(0x41800000, "scan")
    c.cmp(26, 0)
    c.j(0x41820000, "restore")
    # A multi-weapon class never drops the new sword. Single-weapon classes
    # keep a native sword drop, or gain one in a subset of the selected buckets.
    # An unrelated original drop never competes with the new sword.
    c.li(7, 0)
    c.cmp(29, 1)
    c.j(0x40820000, "replace")
    c.cmp(25, 0)
    c.j(0x41820000, "new_drop")
    c.cmpw(25, 27)
    c.j(0x41820000, "drop")
    c.jmp("replace")
    c.label("new_drop")
    c.cmp(28, DROP_BUCKETS)
    c.j(0x40800000, "replace")
    c.label("drop")
    c.li(7, 0x40)
    c.label("replace")
    c.lwz(5, 13, -0x7BBC)
    c.addi(6, 26, -1)
    c.d(7, 6, 6, STRIDE)
    c.add(5, 5, 6)
    c.lhz(0, 5, 14)
    c.cmpw(0, 26)
    c.j(0x40820000, "restore")
    c.stw(5, 27, 0)
    c.lbz(0, 5, 0x18)
    c.stb(0, 27, 4)
    c.lbz(0, 27, 5)
    c.andi(0, 0, 0xBF)
    c.x(444, 0, 0, 7)
    c.stb(0, 27, 5)
    c.label("restore")
    c.leave(25, 48, returns=False)
    c.label("native")
    c.lwz(4, 28, 0x18C)  # displaced native instruction
    c.e(0x4E800020)
    c.label("allied")
    c.tail(ALLY_DEPLOY)
    return c.finish()


def allied_deployment(job_groups, person_groups, silver_opening):
    c = PPC(ALLY_DEPLOY, ALLY_DEPLOY_END)
    # Only actual combatants can receive this sidearm. The green army also
    # contains cutscene actors and civilians. The yellow fliers need sword rank.
    c.cmp(0, 2)
    c.li(9, OTHER_CARRIER)
    c.j(0x41820000, "carrier")
    c.cmp(0, 3)
    c.j(0x40820000, "native")
    c.li(9, PARTNER_CARRIER)
    c.label("carrier")
    chapter_gate(c, "native", SWORDS[0].first_chapter)
    c.lwz(6, 28, 0x188)
    c.lhz(8, 6, 0x18)
    c.cmp(8, len(person_groups))
    c.j(0x40800000, "native")
    c.load_address(5, POLICY + len(job_groups))
    c.x(87, 0, 5, 8)  # lbzx
    c.x(28, 0, 0, 9, rc=True)  # and.
    c.j(0x41820000, "native")
    c.lwz(6, 28, 0x18C)
    c.lbz(10, 6, 0x2C)  # Base sword rank, before the constructor writes Unit+20C.
    c.addi(5, 28, 0x1CC)
    c.lwz(4, 5, 0)
    c.cmp(4, 0)
    c.j(0x41820000, "native")
    c.lhz(8, 4, 14)
    c.cmp(9, PARTNER_CARRIER)
    c.j(0x40820000, "green_tier")
    # Match Tanith's roles by original weapon, including the all-Falcon squad.
    c.cmp(8, JAVELIN)
    c.j(0x41820000, "lance_sidearm")
    c.cmp(8, SILVER_LANCE)
    c.j(0x40820000, "native")
    c.cmp(7, silver_opening)
    c.j(0x41800000, "steel")
    c.jmp("silver")
    c.label("green_tier")
    for tier, ids in (
        ("iron", (1, 3, IRON_LANCE)),
        ("steel", (4, STEEL_LANCE)),
        ("silver", (5, SILVER_LANCE)),
    ):
        for source in ids:
            c.cmp(8, source)
            c.j(0x41820000, tier)
    c.jmp("native")
    for index, tier in enumerate(("iron", "steel", "silver")):
        c.label(tier)
        if index:
            c.cmp(7, silver_opening if index == 2 else SWORDS[index].first_chapter)
            c.j(0x41800000, "native")
        c.li(8, item_id(index))
        if index < 2:
            c.jmp("slots")
    c.label("slots")
    c.cmp(10, 0)
    c.j(0x41820000, "native")
    c.li(6, 4)
    c.li(7, 0)
    c.label("scan")
    c.lwz(4, 5, 0)
    c.cmp(4, 0)
    c.j(0x40820000, "occupied")
    c.cmp(7, 0)
    c.j(0x40820000, "next")
    c.mr(7, 5)
    c.jmp("next")
    c.label("occupied")
    c.lbz(0, 4, 0x12)  # Melee weapon types: sword, lance and axe.
    c.cmp(0, 2)
    c.j(0x41810000, "next")
    c.lbz(0, 4, 0x1E)  # Maximum range.
    c.cmp(0, 2)
    c.j(0x40800000, "native")
    c.label("next")
    c.addi(5, 5, 8)
    c.d(13, 6, 6, -1)  # addic.
    c.j(0x40820000, "scan")
    c.cmp(7, 0)
    c.j(0x41820000, "native")
    c.label("record")
    c.lwz(5, 13, -0x7BBC)
    c.addi(6, 8, -1)
    c.d(7, 6, 6, STRIDE)
    c.add(5, 5, 6)
    c.lhz(0, 5, 14)
    c.cmpw(0, 8)
    c.j(0x40820000, "native")
    c.lbz(0, 5, 0x16)  # Required weapon experience.
    c.cmpw(10, 0)
    c.j(0x40800000, "grant")
    c.lbz(0, 29, 8)  # Native spawn will raise the rank to match held weapons.
    c.andi(0, 0, 1)
    c.j(0x41820000, "native")
    c.label("grant")
    c.stw(5, 7, 0)
    c.lbz(0, 5, 0x18)
    c.slwi(0, 0, 24)
    c.stw(0, 7, 4)  # Full durability, no equipment or drop flags.
    c.label("native")
    c.lwz(4, 28, 0x18C)
    c.e(0x4E800020)

    # The stock javelin carrier has an empty second slot. Keep the javelin equipped.
    lance = PPC(ALLY_LANCE, ALLY_DEPLOY)
    lance.labels["native"] = c.labels["native"]
    lance.lwz(0, 5, 8)
    lance.cmp(0, 0)
    lance.j(0x40820000, "native")
    lance.addi(7, 5, 8)
    lance.li(8, IRON_LANCE)
    lance.lbz(10, 6, 0x2D)  # The lance sidearm uses the class's lance rank.
    lance.tail(c.labels["record"])
    c.labels["lance_sidearm"] = ALLY_LANCE
    return {**c.finish(), **lance.finish()}


def visual_models(pointers):
    # The game constructs xwp filenames from IID+4. Use the corresponding
    # native pack in forge and story. Battle uses separate weapon definitions.
    c = PPC(VISUAL, RANGED_SKILLS)
    c.label("alias")
    for index, sword in enumerate(SWORDS):
        c.load_address(12, pointers[item_key(sword)])
        c.cmpw(3, 12)
        c.j(0x40820000, f"other_{index}")
        c.load_address(3, pointers[sword.source])
        c.e(0x4E800020)
        c.label(f"other_{index}")
    c.e(0x4E800020)
    c.label("forge")
    c.enter()
    c.jmp("alias", link=True)
    c.addi(29, 3, 4)  # displaced addi r29,r3,4
    c.leave()
    c.label("story")
    c.enter()
    c.mr(3, 29)
    c.jmp("alias", link=True)
    c.mr(29, 3)  # later archive member lookup also uses the basename
    c.addi(3, 3, 4)
    c.leave()
    sites = {
        0x8018E480: ("forge", 0x3BA30004),
        0x801EC0D8: ("story", 0x387D0004),
    }
    return (
        c.finish(),
        {site: branch(site, c.labels[label], True) for site, (label, _) in sites.items()},
        {site: value for site, (_, value) in sites.items()},
    )


def ranged_battle(knife_ids=None, entry=RANGED_SKILLS):
    # Native two-tile setup clears each incompatible skill for both sides.
    # Luna and Sol use overlays with the ordinary ranged strike. Skip only
    # their clears with our swords. r31 is the temporary battle participant.
    c = PPC(entry, entry + 0x200)

    def check_sword(pointer, fallback, include_knife):
        c.lhz(0, pointer, 14)
        if include_knife:
            c.cmp(0, knife_ids[0])
            c.j(0x41800000, "sword_marker")
            c.cmp(0, knife_ids[1])
            c.j(0x40810000, "projectile_marker")
            c.jmp(fallback)
            c.label("sword_marker")
        c.cmp(0, item_id(0))
        c.j(0x41800000, fallback)
        c.cmp(0, item_id(len(SWORDS) - 1))
        c.j(0x41810000, fallback)

    def check_map_sword(fallback, include_knife=False):
        c.lwz(12, 13, -0x78A0)  # Map playback's current side, as in 800952C8.
        for offset in (None, 0, 0x28C):
            if offset is not None:
                c.lwz(12, 12, offset)
            c.cmp(12, 0)
            c.j(0x41820000, fallback)
        check_sword(12, fallback, include_knife)

    c.lwz(12, 31, 0x284)  # The native gate has already found the sword here.
    check_sword(12, "clear", False)
    c.e(0x4E800020)
    c.label("clear")
    c.tail(NATIVE_CLEAR_SKILL)

    c.label("map")
    # Skip the melee critical clip in the map action selector. The native
    # effect scheduler still sees the original Sol and Luna flags.
    c.enter(size=16)
    c.call(NATIVE_MAP_STRIKE_FLAGS)
    c.load_address(12, 0x8032EEFC)  # Native battle state.
    c.lwz(0, 12, 0xCA8)
    c.cmp(0, 2)
    c.j(0x41800000, "map_done")
    check_map_sword("map_done")
    c.e(0x54630102)  # rlwinm r3,r3,0,4,1: clear only map flags 0x30000000.
    c.label("map_done")
    c.leave(size=16)

    c.label("map_projectile_marker")
    c.load_address(12, 0x8032EEFC)
    c.lwz(0, 12, 0xCA8)
    c.cmp(0, 2)
    c.j(0x41800000, "check_marker")
    check_map_sword("check_marker", include_knife=knife_ids is not None)
    # Play the native projectile sequence on the ordinary sword impact marker.
    # This marker exists on the regular swing for both promoted and base jobs.
    c.label("projectile_marker")
    c.li(4, 0)
    c.label("check_marker")
    c.tail(NATIVE_ANIMATION_MARKER)
    # The physical projectile path calls the receiver with r4 = 0 even
    # when the strike command was critical. Change only its effect argument.
    # +0x21c is overwritten on kills. +0x210 retains the attack command.
    battle = c.finish()
    labels = c.labels
    c = PPC(FULL_IMPACT_ENTRY, FULL_IMPACT_END)
    c.lwz(12, 31, 0x210)
    c.cmp(12, 1)
    c.j(0x40820000, "impact")
    c.lbz(12, 31, 0x179)  # roar_presentation.BORROWED_SCENE
    c.cmp(12, 0)
    c.j(0x40820000, "impact")
    c.load_address(12, 0x8032EEFC)
    c.lwz(11, 12, 0xCA8)
    c.cmp(11, 2)
    c.j(0x40820000, "impact")
    c.addi(11, 12, 0x8A0)
    c.lwz(0, 31, 0x1FC)
    c.cmpw(0, 11)
    c.j(0x40820000, "impact")  # ignore scripted streams
    # +0x174 is the command"s attacking side, independent of screen order.
    c.lwz(11, 31, 0x174)
    c.d(10, 0, 11, 1)  # cmplwi r11,1
    c.j(0x41810000, "impact")
    c.d(7, 11, 11, 0x2E0)  # mulli r11,r11,sizeof(participant)
    c.add(12, 12, 11)
    c.lwz(12, 12, 0x28C)  # weapon snapshot survives the last use
    c.cmp(12, 0)
    c.j(0x41820000, "impact")
    check_sword(12, "impact", False)
    c.li(4, 1)
    c.label("impact")
    c.tail(NATIVE_IMPACT)
    return {**battle, **c.finish()}, labels["map"], labels["map_projectile_marker"]


def build(
    *,
    allocation_count=COUNT,
    knife_dbx=None,
    knife_ids=None,
    knife_stock=None,
    battle_entry=RANGED_SKILLS,
    late_distribution=False,
    publish_more=None,
    extra_dbx=None,
    additional_dbx=(),
    dbx_table=None,
):
    from ranged_sword_distribution import SILVER_OPENING

    raw, pointers = resources()
    key = pointers[item_key(SWORDS[0])]
    name = pointers[item_key(SWORDS[0], "MIID")]
    jobs, persons = class_and_person_policy()
    assert POLICY + len(jobs) + len(persons) <= FORGE_LIST
    code = {}
    visual, visual_hooks, visual_original = visual_models(pointers)
    battle_code, map_strike, map_projectile_marker = ranged_battle(knife_ids, battle_entry)
    effect_code, effect_hooks, effect_original = effects.build(
        effect_weapons(),
        knife_dbx=knife_dbx,
        publish_more=publish_more,
        extra_dbx=extra_dbx,
        additional_dbx=additional_dbx,
        dbx_table=dbx_table,
    )
    chapter_policy = None
    if late_distribution:
        import ranged_sword_distribution as chapter_policy

        code.update(chapter_policy.build())
    for component in (
        initializer(pointers, allocation_count, blade=knife_dbx is not None),
        words(RESOURCES, raw),
        weapon_shop(key, knife_stock),
        forge_menu(key, name, pointers[SWORDS[0].source]),
        deployment(jobs, persons, chapter_policy),
        allied_deployment(jobs, persons, SILVER_OPENING),
        words(POLICY, jobs + persons),
        words(FORGE_LIST, bytes(FORGE_BYTES)),
        visual,
        battle_code,
        effect_code,
    ):
        assert not code.keys() & component.keys()
        code.update(component)
    preimages = {
        **visual_original,
        **effect_original,
        FULL_PROJECTILE_HIT: branch(FULL_PROJECTILE_HIT, NATIVE_IMPACT, True),
        **{site: branch(site, NATIVE_CLEAR_SKILL, True) for site in MASTERY_CLEAR_SITES},
        MAP_STRIKE_FLAGS_SITE: branch(MAP_STRIKE_FLAGS_SITE, NATIVE_MAP_STRIKE_FLAGS, True),
        MAP_PROJECTILE_MARKER_SITE: branch(MAP_PROJECTILE_MARKER_SITE, NATIVE_ANIMATION_MARKER, True),
        SHOP_SITE: branch(SHOP_SITE, NATIVE_SHOP, True),
        FORGE_SITE: branch(FORGE_SITE, LOOKUP, True),
        DEPLOY_SITE: 0x809C018C,
    }
    assert all(rom.u32(address) == value for address, value in preimages.items())
    hooks = {
        **visual_hooks,
        **effect_hooks,
        FULL_PROJECTILE_HIT: branch(FULL_PROJECTILE_HIT, FULL_IMPACT_ENTRY, True),
        **{site: branch(site, battle_entry, True) for site in MASTERY_CLEAR_SITES},
        MAP_STRIKE_FLAGS_SITE: branch(MAP_STRIKE_FLAGS_SITE, map_strike, True),
        MAP_PROJECTILE_MARKER_SITE: branch(MAP_PROJECTILE_MARKER_SITE, map_projectile_marker, True),
        **{
            site: branch(site, target, True)
            for site, target in ((SHOP_SITE, SHOP), (FORGE_SITE, FORGE), (DEPLOY_SITE, DEPLOY))
        },
    }
    return code, hooks, preimages
