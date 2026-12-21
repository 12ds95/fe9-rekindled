"""Route revised Tactical descriptions through the native item and skill readers."""

from fe9_text import encode_map_help
from patch_ppc import PPC

ITEM_HELP, ITEM_HELP_END = 0x817D4E80, 0x817D4F60
SKILL_HELP_FIRST, SKILL_HELP_SECOND, SKILL_HELP_END = 0x817D5024, 0x817D5030, 0x817D5130
TEXT, TEXT_END = 0x817CFA80, 0x817CFC00
BNE, BLR = 0x40820000, 0x4E800020

BLOSSOM_BOOK = 179  # IID_FRAC90
# The original MH_I_FRAC90 through the closing quote, before the exclusive-use suffix.
BLOSSOM_HELP = bytes.fromhex("8ddd9098935f89c288c88a6c93be8b5a945c0a816591e58aed985890ac8166")
BOON_NATIVE = bytes.fromhex("8e6795e9986f934993af94ba0a89f08f9c88d98fed8ff391d4")
COMBO_END = "各击可必杀，耐久为0则停"
ASTRA_HELP = '命中后技巧/2，需2点耐久\n最多5击，各击半伤可必杀\n1、3、5击各耗1点耐久'
AETHER_HELP = "命中后发动率为技巧\n首击吸血，次击穿防3/4\n" + COMBO_END
PARITY_HELP = "主动攻击指令\n双方无视地形和支援\n双方战斗技能无效"


def build():
    import beorcguard_movement
    import dragon_breath_range
    import dragon_mastery
    import field_balance
    import general_skill_books
    import laguz_masteries
    import mastery_balance
    import parity_command

    words = {}
    data = bytearray()

    def store(raw):
        ptr = TEXT + len(data)
        data.extend(raw + b"\0")
        return ptr

    def route(code, reg, entries):
        for entry_id, flag, raw in entries:
            skip = f"skip_{entry_id}"
            code.cmp(reg, entry_id)
            code.j(BNE, skip)
            code.load_address(12, flag)
            code.lwz(12, 12, 0)
            code.cmp(12, 1)
            code.j(BNE, skip)
            code.load_address(3, raw if isinstance(raw, int) else store(raw))
            code.e(BLR)
            code.label(skip)

    item = PPC(ITEM_HELP, ITEM_HELP_END)
    item.lhz(11, 3, 14)
    route(
        item,
        11,
        (
            (BLOSSOM_BOOK, general_skill_books.FLAG, BLOSSOM_HELP),
            *(
                (
                    iid,
                    dragon_breath_range.FLAG,
                    encode_map_help(f"{color}龙吐息，射程1-2\n耐久不减\n不能交换、不能卸下"),
                )
                for iid, color in zip(dragon_mastery.BREATHS, ("白", "红"))
            ),
        ),
    )
    item.tail(beorcguard_movement.HELP)
    words.update(item.finish())

    skill = PPC(SKILL_HELP_FIRST, SKILL_HELP_END)
    skill.load_address(10, laguz_masteries.SKILL_HELP_FIRST)
    skill.jmp("lookup")
    assert skill.pc == SKILL_HELP_SECOND
    skill.load_address(10, laguz_masteries.SKILL_HELP_SECOND)
    skill.label("lookup")
    skill.lbz(11, 3, 0x18)
    route(
        skill,
        11,
        (
            (52, field_balance.SHATTER, field_balance.HELP),
            (mastery_balance.ASTRA, mastery_balance.FLAG, encode_map_help(ASTRA_HELP)),
            (mastery_balance.AETHER, mastery_balance.FLAG, encode_map_help(AETHER_HELP)),
            (
                dragon_mastery.BOON,
                dragon_mastery.FLAG,
                BOON_NATIVE + b"\n" + encode_map_help(f"不能卸下，占{dragon_mastery.BOON_CP}CP"),
            ),
            (parity_command.SKILL_ID, parity_command.FLAG, encode_map_help(PARITY_HELP)),
        ),
    )
    skill.e(0x7D4903A6)  # mtctr r10
    skill.e(0x4E800420)  # bctr
    words.update(skill.finish())

    data.extend(bytes(-len(data) % 4))
    assert TEXT + len(data) <= TEXT_END
    words.update({TEXT + i: int.from_bytes(data[i : i + 4], "big") for i in range(0, len(data), 4)})
    return words
