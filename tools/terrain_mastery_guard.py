"""Keep offensive masteries out of the native terrain-break battle."""

from laguz_transform_lab import branch, rom
from patch_ppc import PPC

FLAG = 0x80003C74
SITE, NATIVE = 0x80026A60, 0x801A2DBC
ENTRY, END = 0x817DA040, 0x817DA0A0
SKILLS = 0x1BC  # The attacker's BattleUnit, already copied by 0x801A5174.

# Native offensive masteries suppressed for incompatible ranged combat,
# plus Laguz masteries that the tactical profile can trigger on a combat hit.
MASTERY_IDS = (
    45,
    47,
    48,
    49,
    51,
    53,
    56,
    57,  # Sol, Luna, Astra, Lethality, Deadeye, Colossus, Stun
    67,
    70,
    76,
    90,  # Vortex, Snarl, Aether, Flare
)


def build():
    original = branch(SITE, NATIVE, True)
    assert rom.u32(SITE) == original

    c = PPC(ENTRY, END)
    c.load_address(12, FLAG)
    c.lwz(12, 12, 0)
    c.cmp(12, 1)
    c.j(0x40820000, "native")
    for block in (1, 2):
        mask = sum(1 << (sid % 32) for sid in MASTERY_IDS if sid // 32 == block)
        offset = SKILLS + block * 4
        c.load_address(12, mask)
        c.lwz(0, 3, offset)
        c.x(60, 0, 0, 12)  # andc r0,r0,r12
        c.stw(0, 3, offset)
    c.label("native")
    c.tail(NATIVE)
    return c.finish(), {SITE: branch(SITE, ENTRY, True)}, {SITE: original}
