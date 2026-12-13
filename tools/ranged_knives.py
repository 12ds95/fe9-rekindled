"""FE9 throwing knives and eligibility-checked enemy sidearm distribution."""

from typing import NamedTuple

from fe9_text import encode_chinese
from hunting_ring_items import FLYING, FLYING_INIT, VARIANTS_BASE
from laguz_charm_distribution import CHAPTER
from laguz_item_extension_init_probe import LOOKUP, POOL_SLOTS, REGISTER, REGISTRY
from laguz_transform_lab import branch, rom
from patch_ppc import PPC
from ranged_swords import STRIDE, words
import ranged_sword_effects as effects

BASE = VARIANTS_BASE - 0x2000
INIT, TEXT, FINAL_INIT, DEPLOY = BASE, BASE + 0x500, BASE + 0x700, BASE + 0x800
DBX, DBX_END = BASE + 0x1100, BASE + 0x1600
ANIMATION = BASE + 0xC00
MAP_ADAPTER = BASE + 0xE00
FLAG = 0x80003BA8
FIRST, COUNT = FLYING + 1, FLYING + 3
DEPLOY_SITE, NATIVE_SETUP, NATIVE_USABLE = 0x8003E1BC, 0x8009099C, 0x80091900
DAGGER, THIEF = 60, 71
FIRST_CHAPTER = 12  # internal C12, displayed chapter 11
THROW_MOTION_SITE, NATIVE_MOTION = 0x801117A4, 0x80110B30
THROW_MARKER_SITE, NATIVE_MARKER = 0x800CF744, 0x800E2C00
THROW_CAMERA_SITE, IMPACT_CAMERA, SKIP_IMPACT_CAMERA = 0x800CF784, 0x800CF788, 0x800CF798
ATTACK_MOTION, CRITICAL_MOTION = 0x8026DD9E, 0x8026DDAA
BEQ, BNE, BLT, BGE = 0x41820000, 0x40820000, 0x41800000, 0x40800000


class Knife(NamedTuple):
    key: str
    name: str
    model: str
    chapter: int
    might: int
    hit: int
    weight: int
    uses: int
    price: int


KNIVES = (
    Knife("THROW_IRON", "铁投刀", "KNIFE", FIRST_CHAPTER, 1, 80, 4, 25, 20),
    Knife("THROW_STEEL", "钢投刀", "DAGGER", 19, 3, 75, 5, 20, 40),
    Knife("THROW_SILVER", "银投刀", "STILETTO", 25, 5, 75, 6, 15, 85),
)


def key(knife, prefix="IID"):
    return f"{prefix}_FE9P_{knife.key}"


def weapon_assets():
    return tuple((key(knife)[4:], knife.model) for knife in KNIVES), DBX, DBX_END


def resources():
    raw, pointers = bytearray(), {}

    def put(label, data):
        pointers[label] = TEXT + len(raw)
        raw.extend(data + b"\0")

    put("template", b"IID_DAGGER")
    put("help", encode_chinese("射程1-2 物理攻击"))
    for knife in KNIVES:
        put(knife.key, encode_chinese(knife.name))
        for prefix in ("IID", "MIID", "MH"):
            identifier = key(knife, prefix)
            put(identifier, identifier.encode("ascii"))
    assert TEXT + len(raw) <= DEPLOY
    return bytes(raw), pointers


def initializer(pointers, allocation_count):
    c = PPC(INIT, TEXT)
    c.enter(27, 64)
    _, effect_pointers = effects.resources(blade=True)

    def require(register, value):
        c.cmp(register, value)
        c.j(BNE, "fail")

    c.lwz(0, 13, -0x7BC0)
    require(0, FLYING)
    c.lwz(31, 13, -0x7BBC)
    c.load_address(4, 0x80000010)
    c.cmpw(31, 4, unsigned=True)
    c.j(BLT, "fail")
    c.load_address(4, 0x81800000 - allocation_count * STRIDE)
    c.cmpw(31, 4, unsigned=True)
    c.j(BGE, "fail")
    c.andi(0, 31, 3)
    c.j(BNE, "fail")
    for offset, expected in ((-16, STRIDE), (-12, allocation_count)):
        c.lwz(0, 31, offset)
        require(0, expected)
    c.load_address(3, pointers["template"])
    c.call(LOOKUP)
    c.addi(30, 31, (DAGGER - 1) * STRIDE)
    c.cmpw(3, 30)
    c.j(BNE, "fail")
    c.lhz(0, 30, 14)
    require(0, DAGGER)
    c.lhz(0, 30, 0x12)
    require(0, 0x0808)
    for knife in KNIVES:
        for prefix in ("IID", "MIID", "MH"):
            c.load_address(3, pointers[key(knife, prefix)])
            c.call(LOOKUP)
            require(3, 0)
    effect_keys = (effects.BLADE, effects.BLADE + "_2D")
    for name in effect_keys:
        c.load_address(3, effect_pointers[name])
        c.call(LOOKUP)
        require(3, 0)
    c.load_address(4, REGISTRY)
    c.lwz(0, 4, 0)
    c.cmp(0, POOL_SLOTS)
    c.j(BGE, "fail")
    c.lwz(6, 4, 4)
    c.load_address(4, 0x80000000)
    c.cmpw(6, 4, unsigned=True)
    c.j(BLT, "fail")
    c.load_address(4, 0x81800000 - POOL_SLOTS * 16)
    c.cmpw(6, 4, unsigned=True)
    c.j(BGE, "fail")
    c.andi(0, 6, 3)
    c.j(BNE, "fail")
    c.li(4, POOL_SLOTS)
    c.li(5, 0)
    c.label("scan")
    c.lwz(0, 6, 8)
    c.cmp(0, 0)
    c.j(BNE, "used")
    c.addi(5, 5, 1)
    c.cmp(5, len(KNIVES) * 3 + len(effect_keys))
    c.j(BEQ, "copy")
    c.label("used")
    c.addi(6, 6, 16)
    c.d(13, 4, 4, -1)  # addic.
    c.j(BNE, "scan")
    c.jmp("fail")

    c.label("copy")
    for iid, knife in enumerate(KNIVES, FIRST):
        c.addi(29, 31, (iid - 1) * STRIDE)
        c.mr(5, 29)
        c.mr(4, 30)
        c.li(6, STRIDE // 4)
        c.e(0x7CC903A6)  # mtctr r6
        c.label(f"copy_{iid}")
        c.lwz(0, 4, 0)
        c.stw(0, 5, 0)
        c.addi(4, 4, 4)
        c.addi(5, 5, 4)
        c.j(0x42000000, f"copy_{iid}")
        for index, prefix in enumerate(("IID", "MIID", "MH")):
            c.load_address(4, pointers[key(knife, prefix)])
            c.stw(4, 29, index * 4)
        for offset, value in ((14, iid), (16, knife.price)):
            c.li(4, value)
            c.d(44, 4, 29, offset)
        for offset, value in (
            (0x18, knife.uses),
            (0x19, knife.might),
            (0x1A, knife.hit),
            (0x1B, knife.weight),
            (0x1C, 0),
            (0x1E, 2),
        ):
            c.li(4, value)
            c.stb(4, 29, offset)
        c.li(4, 0x40)  # Native map projectile route.
        c.stw(4, 29, 0x38)
        c.load_address(4, effect_pointers[effects.BLADE])
        c.stw(4, 29, 0x40)
        for prefix, target in (("IID", None), ("MIID", knife.key), ("MH", "help")):
            c.load_address(3, pointers[key(knife, prefix)])
            if target is None:
                c.mr(4, 29)
            else:
                c.load_address(4, pointers[target])
            c.call(REGISTER)
    for name in effect_keys:
        c.load_address(3, effect_pointers[name])
        c.load_address(4, effect_pointers["record_" + name])
        c.call(REGISTER)
    c.li(0, COUNT)
    c.stw(0, 13, -0x7BC0)
    c.li(3, 1)
    c.jmp("done")
    c.label("fail")
    c.li(3, 0)
    c.label("done")
    c.leave(27, 64)
    return c.finish()


def deployment():
    # Shared native constructor runs for opening units and scripted reinforcements.
    c = PPC(DEPLOY, BASE + 0xC00)
    c.load_address(12, FLAG)
    c.lwz(0, 12, 0)
    c.cmp(0, 1)
    c.j(BNE, "native")
    c.lbz(0, 29, 9)
    c.cmp(0, 1)
    c.j(BNE, "native")
    c.load_address(12, CHAPTER)
    c.lbz(7, 12, 0)
    c.cmp(7, FIRST_CHAPTER)
    c.j(BLT, "native")
    c.cmp(7, 32)
    c.j(BGE, "native")
    c.lwz(0, 28, 0x1C0)
    c.andi(0, 0, 1 << (34 - 32))  # SID_EQUIPKNIFE from class or personal skill
    c.j(BEQ, "native")
    c.lwz(0, 28, 0x1BC)
    c.andi(0, 0, 1 << 6)  # native boss indicator
    c.j(BNE, "native")

    c.enter(28, 48)
    c.li(31, FIRST)
    for i, knife in enumerate(KNIVES[1:], 1):
        c.cmp(7, knife.chapter)
        c.j(BLT, "item")
        c.li(31, FIRST + i)
    c.label("item")
    c.lwz(30, 13, -0x7BBC)
    c.addi(0, 31, -1)
    c.d(7, 0, 0, STRIDE)  # mulli
    c.add(30, 30, 0)
    c.lhz(0, 30, 14)
    c.cmpw(0, 31)
    c.j(BNE, "restore")
    c.mr(3, 28)
    c.mr(4, 30)
    c.call(NATIVE_USABLE)
    c.cmp(3, 0)
    c.j(BEQ, "restore")

    c.li(31, 0)  # first empty weapon slot
    c.li(8, 0)  # existing item to drop
    c.li(9, 0)  # native melee knife already carried
    c.li(7, 0)
    c.addi(6, 28, 0x1CC)
    c.label("scan")
    c.lwz(5, 6, 0)
    c.cmp(5, 0)
    c.j(BEQ, "vacant")
    c.lbz(0, 6, 5)
    c.andi(0, 0, 0x40)
    c.j(BEQ, "kind")
    c.li(8, 1)
    c.label("kind")
    c.lbz(0, 5, 0x12)
    c.cmp(0, 8)
    c.j(BNE, "next")
    c.lbz(0, 5, 0x1E)
    c.cmp(0, 2)
    c.j(BGE, "restore")  # already equipped with a ranged knife
    c.li(9, 1)
    c.jmp("next")
    c.label("vacant")
    c.cmp(7, 4)
    c.j(BGE, "next")
    c.cmp(31, 0)
    c.j(BNE, "next")
    c.mr(31, 6)
    c.label("next")
    c.addi(6, 6, 8)
    c.addi(7, 7, 1)
    c.cmp(7, 8)
    c.j(BLT, "scan")
    c.cmp(31, 0)
    c.j(BEQ, "restore")
    c.lwz(6, 28, 0x18C)
    c.lhz(7, 6, 0x38)
    c.cmp(7, THIEF)
    c.j(BNE, "other_job")
    c.cmp(9, 0)
    c.j(BEQ, "restore")
    # Never compete with a story/loot drop. Some thieves carry stealable knives.
    c.cmp(8, 0)
    c.j(BNE, "no_drop")
    c.load_address(12, CHAPTER)
    c.lbz(0, 12, 0)
    c.andi(0, 0, 1)
    c.j(BNE, "no_drop")
    c.li(5, 0x40)
    c.jmp("give")
    c.label("other_job")
    # Sparse deterministic sampling for other eligible jobs, including
    # knife sages without a native dagger. Deployment does not roll combat RNG.
    c.lbz(5, 29, 0x0B)
    c.lbz(0, 29, 0x0C)
    c.add(5, 5, 0)
    c.andi(0, 5, 3)
    c.j(BNE, "restore")
    c.label("no_drop")
    c.li(5, 0)
    c.label("give")
    c.stw(30, 31, 0)
    c.lbz(0, 30, 0x18)
    c.slwi(0, 0, 24)
    c.slwi(5, 5, 16)
    c.x(444, 5, 0, 0)  # or r0,r5,r0
    c.stw(0, 31, 4)
    c.label("restore")
    c.leave(28, 48, returns=False)
    c.label("native")
    c.mr(3, 28)
    c.tail(NATIVE_SETUP)
    return c.finish()


def animation():
    c = PPC(ANIMATION, MAP_ADAPTER)

    def knife_pose(fallback):
        # The full battle actor's resolved model prefix is "kn_".
        c.lwz(12, 3, 0x15C)
        c.cmp(12, 0)
        c.j(BEQ, fallback)
        c.lbz(0, 12, 0)
        c.cmp(0, ord("k"))
        c.j(BNE, fallback)
        c.lbz(0, 12, 1)
        c.cmp(0, ord("n"))
        c.j(BNE, fallback)

    # FE9 has a flying knife model path but no knife throw clips. Keep the
    # native throw state machine, using the current class's knife strike pose.
    c.label("motion")
    knife_pose("motion_native")
    c.lbz(0, 4, 0)
    c.cmp(0, 0x95)  # native "必殺投げ"
    c.j(BEQ, "critical")
    c.load_address(4, ATTACK_MOTION)
    c.jmp("motion_native")
    c.label("critical")
    c.load_address(4, CRITICAL_MOTION)
    c.label("motion_native")
    c.tail(NATIVE_MOTION)

    c.label("marker")
    knife_pose("marker_native")
    c.li(4, 0)  # release the physical projectile at the knife clip's hit cue
    c.label("marker_native")
    c.tail(NATIVE_MARKER)

    # The ranged camera state has already handled bows (kind 3). Let a
    # kind-5 knife use the same impact camera request as a kind-6 throw,
    # without changing the projectile kind or the attacker's launch camera.
    c.label("impact_camera")
    c.j(BEQ, "show_impact")  # Displaced native branch after the kind-6 comparison.
    c.cmp(3, 5)
    c.j(BNE, "skip_impact")
    c.lwz(3, 31, 0x9C)  # Full-battle attacker for this strike.
    knife_pose("skip_impact")
    c.label("show_impact")
    c.tail(IMPACT_CAMERA)
    c.label("skip_impact")
    c.tail(SKIP_IMPACT_CAMERA)
    return c.finish(), c.labels


def build(*, job_initializer=None, allocation_count=COUNT, item_initializer=INIT):
    raw, pointers = resources()
    visuals, labels = animation()
    native = {DEPLOY_SITE: NATIVE_SETUP, THROW_MOTION_SITE: NATIVE_MOTION, THROW_MARKER_SITE: NATIVE_MARKER}
    targets = {
        DEPLOY_SITE: DEPLOY,
        THROW_MOTION_SITE: labels["motion"],
        THROW_MARKER_SITE: labels["marker"],
    }
    pre = {site: branch(site, target, True) for site, target in native.items()}
    pre[THROW_CAMERA_SITE] = 0x40820014
    hooks = {site: branch(site, target, True) for site, target in targets.items()}
    hooks[THROW_CAMERA_SITE] = branch(THROW_CAMERA_SITE, labels["impact_camera"])
    assert all(rom.u32(site) == expected for site, expected in pre.items())
    c = PPC(FINAL_INIT, DEPLOY)
    c.enter()
    c.call(FLYING_INIT)
    c.cmp(3, 1)
    c.j(BNE, "done")
    c.call(item_initializer)
    c.label("done")
    c.leave(returns=job_initializer is None)
    if job_initializer is not None:
        c.tail(job_initializer)
    assert TEXT + len(raw) <= FINAL_INIT
    return (
        initializer(pointers, allocation_count) | words(TEXT, raw) | c.finish() | deployment() | visuals,
        hooks,
        pre,
    )
