"""Opt-in Chapter 31 recruitment preview for the isolated Tactical profile."""

from functools import lru_cache
import struct

import black_dragon_base_intel as intel
import black_dragon_portrait as portrait
from black_dragon_breath_item import INIT as BREATH_INIT, ITEM_KEY
from fe9_text import encode_chinese
from hunting_ring_eligibility import build as ring_eligibility
from hunting_ring_items import FLYING
from laguz_assets import decompress, unpack
from laguz_item_reference_audit import files
from laguz_strike_rules import KURTH, LEGACY_KURTH_ID
from laguz_transform_lab import rom
from patch_ppc import PPC, branch
from rom_patch import Gcz


BASE, DATA, END = 0x817BF000, 0x817BF800, 0x817C0000
MENU_SITE, MAP_SET, MAP_VALUE, SPAWN_ROW, LOOKUP = (
    0x800B6E94,
    0x800BAB68,
    0x800BAB80,
    0x80104E54,
    0x8000D330,
)
RESERVATION_BASE, STORY_DATA, TALK_EVENT = 0x817B1000, 0x817BD000, 0x800B8F9C
DEFEAT_KEY = 0x800A6B78
MENU_NATIVE, MENU_SETUP, EVENT_PARENT = 0x8006E2A4, 0x80023790, 0x800BE718
MAP_VALUES, EVENT_VM, PERSON_TABLE = 0x8032E788, -0x7C20, -0x7BCC
JOB_TABLE, RECORD_SIZE = -0x7BC4, 100
PERSON_START_GAUGE, HUMAN_AID = 0x56, 0x5C
PERSON_SLOT, LEGACY_PERSON_SLOT, HUMAN_JOB, BEAST_JOB = KURTH.id, LEGACY_KURTH_ID, 80, 93
ROLE_INIT, RECRUIT_BOOT, ROLE_END = 0x817AF800, 0x817AFE80, 0x817B0000
CHARM_CLASS, CHARM_CLASS_END = 0x817B0200, 0x817B0500
READ_ROSTER, UNIT_LOADED_SITE, MEMCPY = 0x80015DEC, 0x8003BD54, 0x800054F4
ENTRY_LEVEL = 12
ENTRY_HP = 52
ENTRY_GAUGE = 10
ENTRY_SKILLS = (41, 62, 69, 73)  # Vantage, Shade, Smite and Earth Blessing
ENTRY_BONUSES = (ENTRY_HP - 34, 11, -3, 8, 11, 19, 6, 11)  # Black Dragon class base HP is 34.
ELIXIR = "IID_ELIXIR"
ENTRY_ITEMS = ("IID_FE9P_FLYING_HUNTRING", "IID_FE9P_GUARDCHARM", ELIXIR, "IID_HPDROP")
GROWTHS = (95, 45, 15, 20, 35, 60, 25, 40)
STATE, OPTIONS, MENU, ROW = DATA, DATA + 0x40, DATA + 0x90, DATA + 0xB0
PROGRAM, TEXT, MENU_VTABLE = DATA + 0x120, DATA + 0x370, DATA + 0x500
ROBE_HP_CODE = DATA + 0x600
STAT_BOOST_COMMIT, ADD_STATS, SET_HP = 0x801942B4, 0x8003637C, 0x800374DC
ANGEL_ROBE = 130
NATIVE_MENU_VTABLE = 0x80280BBC
SELECT_KURTH, PREPARE, READY = 4, 0x71, 0x72
BEQ, BNE = 0x41820000, 0x40820000
ENDING_DIALOGUES = {"a": 0x7EBB, "b": 0x7EC6}
ENDING_ROSTER_RETURNS = (0x5A94, 0x7D30)  # C31's two UnitsPop calls before the farewell.
ENDING_PORTRAIT = 0x0C  # Offset in STATE, set during a private ending conversation.
ELLIPSIS = intel.ELLIPSIS
ENA_THANKS = bytes.fromhex("91bd8ed396b58142")  # 多谢您。
FAREWELL = (
    "上次，还有这次，都多谢了。",
    "伊娜的事，也多谢你。\n我该回去了。",
    "还能再见面吧？",
    "一定会的。",
)


@lru_cache(maxsize=1)
def stock_resources():
    disc = Gcz(rom.WIDE)
    try:
        index = {name: (offset, size) for name, offset, size in files(disc)}
        scene = disc.read(*index["Scripts/C31.cmb"])
        messages = decompress(disc.read(*index["Mess/c31.m"]))
        deployment = unpack(disc.read(*index["zmap/bmap31/dispos.cmp"]))["dispos_c.bin"]
        return scene, messages, deployment
    finally:
        disc.f.close()


def table_entries(raw):
    _, size, relocations, count = struct.unpack_from(">4I", raw)
    table = 32 + size + 4 * relocations
    names = table + 8 * count
    return {
        raw[names + index : raw.index(0, names + index)].decode("ascii"): 32 + offset
        for offset, index in struct.iter_unpack(">II", raw[table:names])
    }


def ending_dialogue(stock, variant):
    # Keep the other character beats and the travel wish. The cloaked guest
    # takes over the thanks that Ena would have carried to him.
    relay = (
        b"$w4\n"
        + bytes.fromhex("91e389e48cfc8d8e8ea293c193df89c1")
        + b"$w2"
        + bytes.fromhex("93b990ba8ed38142")
    )
    ena_reply = (
        b"$MC\x81c$MD"
        + ENA_THANKS
        + b"$w4"
        + bytes.fromhex("89e497e688ea92e896f7939e8142" if variant == "a" else "89e488ea92e896f7939e8142")
    )
    assert stock.count(relay) == stock.count(ena_reply) == 1
    close_nasir = b"$F0$FD" if variant == "a" else b""
    pages = tuple(map(encode_chinese, FAREWELL))
    return (
        stock.replace(relay, b"").replace(ena_reply, ELLIPSIS + ENA_THANKS)
        + close_nasir
        + b"$F1$FCL_KURTHNAGA|$F3$P"
        + pages[0]
        + b"$K"
        + b"$F1$P"
        + pages[1]
        + b"$K"
        + b"$F3$P"
        + pages[2]
        + b"$K"
        + b"$F1$P"
        + ELLIPSIS
        + pages[3]
        + b"$K$F1$FD"
    )


def story_buffers():
    _, messages, _ = stock_resources()
    stock = table_entries(messages)
    data = bytearray()
    names = {}

    def store(name, value):
        names[name] = STORY_DATA + len(data)
        data.extend(value + b"\0")

    entry = messages[stock["MS_31_EV_NAESALA"] :].split(b"\0", 1)[0].split(b"|$c1NAESALA|", 1)[0] + b"|"
    for speaker, reaction in (
        ("NASIR", ELLIPSIS + bytes.fromhex("90a5e68e8142")),
        ("ENA", b"$MC\x81c\x81c\x81I$MD"),
    ):
        store("key_" + speaker, ("MS_31_EV_KURTH_" + speaker).encode())
        store("line_" + speaker, entry + b"$c0" + speaker.encode() + b"|$s0" + reaction + b"$K")
    store("key_retreat", b"MDIE_KURTHNAGA")
    # The native defeat flow displays this page, then removes the unit from
    # the map through the same routine that handles scripted escapes.
    store("line_retreat", b"$R\x8f\xe3\x89\xba\x89\xef\x98b|$c0KURTHNAGA2|$s0" + ELLIPSIS + b"$K")
    for variant in ENDING_DIALOGUES:
        key = "MS_31_GED_GOL_" + variant
        store("key_" + variant, (key + "_KURTH").encode())
        store("line_" + variant, ending_dialogue(messages[stock[key] :].split(b"\0", 1)[0], variant))
    data.extend(bytes(-len(data) % 4))
    assert STORY_DATA + len(data) <= BASE
    return data, names


def ring_dispatch():
    stock = ring_eligibility()
    (site,) = (address for address, word in stock.items() if word == 0x2C000060)
    assert stock[site + 4] & 0xFFFF0000 == 0x40810000  # ble to the inventory scan
    return site, site + 4 + (stock[site + 4] & 0xFFFF)


def charm_class_dispatch(recruit_pid, item_id):
    """Admit the recruited beast to the existing charm and exhaustion rules."""
    from laguz_charm_bundle_lab import BASE as CHARM_BASE, bundle
    from laguz_charm_core_lab import build as charm_core

    native, _, _, entries = bundle(item_id)
    _, labels = charm_core(CHARM_BASE, item_id)
    finder_fallback = labels["class_fallback"]
    assert native[finder_fallback] == branch(finder_fallback, labels["none"])
    (fail,) = (
        address
        for address, instruction in native.items()
        if entries["eligible"] <= address < entries["eligible"] + 0x100
        and instruction == 0x3860FFFF
        and native.get(address + 4) == 0x4E800020
    )

    code = PPC(CHARM_CLASS, CHARM_CLASS_END)

    def check_class(fallback):
        code.cmp(0, BEAST_JOB)
        code.j(BNE, fallback)
        code.lwz(8, 3, 0x188)
        code.cmp(8, 0)
        code.j(BEQ, fallback)
        code.lwz(8, 8, 0)
        code.load_address(9, recruit_pid)
        code.cmpw(8, 9)
        code.j(BNE, fallback)

    code.label("find")
    check_class("no_charm")
    code.tail(labels["scan"])
    code.label("no_charm")
    code.tail(labels["none"])

    code.label("identity")
    # This return is shared by all rejected base identities, including null
    # units and human forms. Recheck both before looking at the extra job.
    code.cmp(3, 0)
    code.j(BEQ, "no_identity")
    code.lwz(0, 3, 0x1BC)
    code.andi(0, 0, 0x700)
    code.cmp(0, 0x300)
    code.j(BNE, "no_identity")
    code.lwz(8, 3, 0x18C)
    code.cmp(8, 0)
    code.j(BEQ, "no_identity")
    code.lhz(0, 8, 0x38)
    check_class("no_identity")
    code.li(3, 4)
    code.e(0x4E800020)
    code.label("no_identity")
    code.li(3, -1)
    code.e(0x4E800020)
    replacements = {
        site: (native[site], branch(site, code.labels[name]))
        for site, name in ((finder_fallback, "find"), (fail, "identity"))
    }
    return code.finish(), replacements


def buffers():
    scene, messages, deployment = stock_resources()
    strings_at = struct.unpack_from("<I", scene, 0x24)[0]
    first_key = scene.index(b"MS_31_DLG_TIBARN\0")
    no_key = scene.index(b"MS_31_DLG_NO\0")
    assert first_key == 0xEC3 and no_key - first_key == 0x34
    assert scene[0x4505:0x450A] == scene[0x3B96:0x3B9B]

    data = bytearray(END - DATA)
    _, names = story_buffers()
    cursor = TEXT

    def store(name, value):
        nonlocal cursor
        assert name not in names and cursor + len(value) < MENU_VTABLE
        names[name] = cursor
        data[cursor - DATA : cursor - DATA + len(value) + 1] = value + b"\0"
        cursor += len(value) + 1
        return names[name]

    for s in (
        "PID_KURTHNAGA",
        "MPID_KURTHNAGA",
        "FID_KURTHNAGA",
        "JID_BLACKDRAGON",
        "AID_KLTNAGE",
        "AID_DRAGON_2AS",
        *ENTRY_ITEMS,
        "MS_31_EV_KURTH_PREVIEW",
    ):
        store(s, s.encode("ascii"))
    stock = table_entries(messages)
    skip = messages[stock["MS_31_DLG_NO"] : stock["MS_31_DLG_NO"] + 4]
    assert skip == bytes.fromhex("95738ba9")
    store("label", skip + b"(???)")
    dialogue = messages[stock["MS_31_EV_NAESALA"] :].split(b"\0", 1)[0]
    assert dialogue.startswith(b"$R") and b"|$c1NAESALA|" in dialogue
    store("line", dialogue.split(b"|$c1NAESALA|", 1)[0] + b"|$c1KURTHNAGA2|$s1$MC\x81c\x81c$MD$K")

    # Reuse the native dialogue item and menu virtual tables, with one more row.
    for i in range(5):
        struct.pack_into(
            ">II", data, OPTIONS - DATA + i * 8, 0x80280B4C, names["label"] if i == SELECT_KURTH else 0
        )
        struct.pack_into(">I", data, OPTIONS - DATA + 0x28 + i * 4, OPTIONS + i * 8)
    struct.pack_into(">5I", data, MENU - DATA, OPTIONS + 0x28, MENU_VTABLE, 0, 0x00360065, 0x00100000)
    for offset in range(0, 0x80, 4):
        struct.pack_into(">I", data, MENU_VTABLE - DATA + offset, rom.u32(NATIVE_MENU_VTABLE + offset))

    # The native path builder consumes the same entry and destination as Naesala.
    group = table_entries(deployment)["bmap31_m_naesala_c"]
    original = deployment[group + 4 : group + 112]
    assert deployment[group : group + 4] == bytes.fromhex("01040101")
    assert original[92:96] == bytes((31, 49, 31, 45))
    data[ROW - DATA : ROW - DATA + 108] = original
    struct.pack_into(">II", data, ROW - DATA, names["PID_KURTHNAGA"], names["JID_BLACKDRAGON"])
    struct.pack_into(">II", data, ROW - DATA + 44, 0, 0)  # Naesala's personal skills
    for off in (76, 80, 84, 88):
        relative = struct.unpack_from(">I", original, off)[0] + 32
        key = deployment[relative : deployment.index(0, relative)].decode("ascii")
        struct.pack_into(">I", data, ROW - DATA + off, store(key, key.encode("ascii")))
    struct.pack_into(">BB", data, ROW - DATA + 96, ENTRY_LEVEL, 0)

    def number(value):
        return bytes((0x19, value)) if 0 <= value < 128 else b"\x1a" + struct.pack(">h", value)

    def addr(key):
        return b"\x1b" + struct.pack(">I", names[key])

    def string(key):
        offset = scene.index(key.encode("ascii") + b"\0", strings_at) - strings_at
        return b"\x1d" + struct.pack(">H", offset)

    def call(key, argc):
        return b"\x38" + string(key)[1:] + bytes((argc,))

    def action(key, *args):
        return b"".join(args) + call(key, len(args)) + b"\x20"

    var = b"\x01\x01"
    # Each stock scene has already saved the battle camera. Keep its reply
    # branches and audio cleanup, then use that camera at the end of our scene.
    hard_skip = b"\x20" + scene[0x4511:0x4519] + scene[0x4521:0x45A4] + scene[0x45AC:0x45C5]
    normal_skip = b"\x20" + scene[0x3BAA:0x3BC7] + scene[0x3BCF:0x3BD6]
    names["normal_program"] = PROGRAM + len(hard_skip) + 3
    script = hard_skip + b"\x3a" + struct.pack(">H", 2 + len(normal_skip)) + normal_skip
    script += scene[0x4615:0x461D]  # Mark native reinforcement deployment handled.
    script += scene[0x463B:0x4642]  # Quiet the map music.
    script += scene[0x464A:0x465B] + scene[0x4636:0x463B]  # Fade before leaving the speaker's focus.
    script += scene[0x465B:0x4683]  # Set the entrance camera and off-map movement direction.
    script += action("BMGetValue", number(PREPARE))
    script += action("Dispos", string("bmap31_m_naesala_c"))
    script += action("UnitMoveWait")
    script += b"\x07\x01" + addr("PID_KURTHNAGA") + call("UnitGetByPID", 1) + b"\x21\x20"
    script += action("WaitM", number(330))
    script += action("UnitTransform", var, number(0)) + action("UnitMoveWait")
    script += action("WaitM", number(260)) + action("TalkEvent", addr("MS_31_EV_KURTH_PREVIEW"))
    for speaker in ("NASIR", "ENA"):
        reply = action("TalkEvent", addr("key_" + speaker))
        script += string("PID_" + speaker) + call("UnitCheckLiveByPID", 1)
        script += b"\x3d" + struct.pack(">H", 2 + len(reply)) + reply
    script += action("UnitTransform", var, number(1)) + action("UnitMoveWait")
    for key in ENTRY_ITEMS:
        script += action("UnitAddItem", var, addr(key))
    script += action("BMGetValue", number(READY))
    script += action("UnitWalkDir", number(0)) + scene[0x478B:0x47AF]
    assert PROGRAM + len(script) < TEXT
    data[PROGRAM - DATA : PROGRAM - DATA + len(script)] = script
    return data, names, first_key


def role_registration(names):
    """Register the identity once. Save readers only track presentation."""
    c = PPC(ROLE_INIT, RECRUIT_BOOT)

    def record_pointer(reg, table, index):
        c.lwz(reg, 13, table)
        c.addi(reg, reg, (index - 1) * RECORD_SIZE)

    c.enter(first=30, size=32)
    for table in (PERSON_TABLE, JOB_TABLE):
        c.lwz(7, 13, table)
        c.cmp(7, 0)
        c.j(BEQ, "init_failure")
    record_pointer(31, PERSON_TABLE, PERSON_SLOT)
    c.lwz(7, 31, 0)
    c.cmp(7, 0)
    c.j(BEQ, "init_failure")
    c.load_address(9, names["PID_KURTHNAGA"])
    c.cmpw(7, 9)
    c.j(BEQ, "init_success")
    c.lwz(8, 7, 4)
    c.load_address(9, 0x44554D4D)  # PID_DUMM[Y5], unused by the stock scripts.
    c.cmpw(8, 9)
    c.j(BNE, "init_failure")
    c.lhz(8, 7, 8)
    c.cmp(8, 0x5935)
    c.j(BNE, "init_failure")
    c.mr(3, 31)
    record_pointer(4, PERSON_TABLE, LEGACY_PERSON_SLOT)
    c.li(5, RECORD_SIZE)
    c.call(MEMCPY)
    c.li(7, PERSON_SLOT)
    c.d(44, 7, 31, 0x18)  # The native unit writer saves this numeric identity.
    c.mr(5, 31)
    for off, key in (
        (0, "PID_KURTHNAGA"),
        (4, "MPID_KURTHNAGA"),
        (12, "FID_KURTHNAGA"),
        (HUMAN_AID, "AID_KLTNAGE"),
        (0x60, "AID_DRAGON_2AS"),
    ):
        c.load_address(7, names[key])
        c.stw(7, 5, off)
    c.lwz(8, 13, JOB_TABLE)
    c.lwz(7, 8, (HUMAN_JOB - 1) * RECORD_SIZE)
    c.stw(7, 5, 0x10)
    c.li(7, ENTRY_GAUGE)
    c.stb(7, 5, PERSON_START_GAUGE)
    stats = struct.pack(">8b8B", *ENTRY_BONUSES, *GROWTHS)
    for offset, value in enumerate(stats[:3], 0x1D):
        c.li(7, value)
        c.stb(7, 5, offset)
    for offset, (value,) in enumerate(struct.iter_unpack(">I", stats[3:15])):
        c.load_address(7, value)
        c.stw(7, 5, 0x20 + offset * 4)
    c.li(7, stats[-1])
    c.stb(7, 5, 0x2C)
    for off in range(0x40, 0x50, 4):
        first = (off - 0x40) * 8
        value = sum(1 << (skill - first) for skill in ENTRY_SKILLS if first <= skill < first + 32)
        c.load_address(7, value)
        c.stw(7, 5, off)
    record_pointer(8, JOB_TABLE, BEAST_JOB)
    c.load_address(7, ITEM_KEY)
    c.stw(7, 8, 0x14)
    c.lwz(7, 8, 0x1C)
    c.d(24, 7, 7, 0x10)
    c.stw(7, 8, 0x1C)
    c.li(7, 9)
    c.stb(7, 8, 0x42)
    c.label("init_success")
    c.li(3, 1)
    c.jmp("init_done")
    c.label("init_failure")
    c.li(3, 0)
    c.label("init_done")
    c.leave(first=30, size=32)

    # The shared reader resets presentation state, not the immutable records.
    # Two native ending pops preserve the private farewell across a cutscene.
    c.label("roster_presentation")
    c.load_address(8, STATE)
    c.li(0, 0)
    c.stw(0, 8, 8)
    c.stw(0, 8, ENDING_PORTRAIT)
    c.load_address(7, intel.ACTIVE)
    c.stw(0, 7, 0)
    c.lwz(7, 8, 4)
    c.cmp(7, 3)
    c.j(BNE, "reset_presentation")
    c.lwz(5, 8, 0)
    c.cmp(5, 0)
    c.j(BNE, "scene")
    c.load_address(5, intel.BIND)
    c.lwz(5, 5, 0)
    c.label("scene")
    c.cmp(5, 0)
    c.j(BEQ, "reset_presentation")
    c.lwz(7, 5, 4)
    c.load_address(4, 0x4333312E)
    c.cmpw(7, 4)
    c.j(BNE, "reset_presentation")
    c.lwz(6, 13, EVENT_VM)
    c.cmp(6, 0)
    c.j(BEQ, "reset_presentation")
    c.lwz(7, 6, 0x0C)
    c.sub(7, 7, 5)
    for pc in ENDING_ROSTER_RETURNS:
        c.cmp(7, pc)
        c.j(BEQ, "read_roster")
    c.label("reset_presentation")
    c.stw(0, 8, 0)
    c.stw(0, 8, 4)
    c.label("read_roster")
    c.e(0x9421FFE0)
    c.tail(READ_ROSTER + 4)

    # Native hydration already provides the complete unit. Observe its ID
    # solely to select the recruited model and the final chapter farewell.
    c.label("loaded_unit")
    c.lwz(5, 30, 0x188)
    c.lhz(0, 5, 0x18)
    c.cmp(0, PERSON_SLOT)
    c.j(BNE, "unit_done")
    c.load_address(8, STATE)
    c.li(0, 3)
    c.stw(0, 8, 4)
    c.stw(30, 8, 8)
    c.label("unit_done")
    c.mr(3, 30)
    c.tail(UNIT_LOADED_SITE + 4)

    sites = {
        READ_ROSTER: ("roster_presentation", 0x9421FFE0, False),
        UNIT_LOADED_SITE: ("loaded_unit", 0x7FC3F378, False),
    }
    for site, (_, original, _) in sites.items():
        assert rom.u32(site) == original
    boot = PPC(RECRUIT_BOOT, ROLE_END)
    boot.enter()
    boot.call(BREATH_INIT)
    boot.cmp(3, 1)
    boot.j(BNE, "done")
    boot.call(ROLE_INIT)
    boot.label("done")
    boot.leave()
    return (
        c.finish() | boot.finish(),
        {site: branch(site, c.labels[label], link) for site, (label, _, link) in sites.items()},
        {site: original for site, (_, original, _) in sites.items()},
    )


def build():
    from base_intel_replay import archive
    from support_replay_extras import ACTIVE as EXTRAS_ACTIVE, PLAYING as EXTRAS_PLAYING

    payload, names, first_key = buffers()
    story, _ = story_buffers()
    small_cloak = portrait.changes(portrait.SMALL)
    large_cloak = portrait.changes(portrait.LARGE)
    ending_cloak = RESERVATION_BASE + len(small_cloak)
    report_shade = portrait.changes(portrait.LARGE, shade=True)
    report_palette = ending_cloak + len(large_cloak)
    scene, messages, _ = stock_resources()
    report_template = table_entries(messages)["MS_31_INFO_04"]
    report = intel.report_text(messages[report_template:].split(b"\0", 1)[0])
    intel_words, intel_hook = intel.build(scene, report, rom)
    _, traveller_text = archive(recruitment=True)
    c = PPC(BASE, DATA)
    hooks, preimages = {}, {}

    def entry(site, *, link=False):
        hooks[site] = branch(site, c.pc, link)
        preimages[site] = rom.u32(site)

    def resume(site):
        c.e(preimages[site])
        c.tail(site + 4)

    def report_playing(register, yes, no):
        # An Extras replay has no chapter event. Its playback process holds
        # the exact raw report pointer until the dialogue closes.
        c.load_address(12, intel.ACTIVE)
        c.lwz(register, 12, 0)
        c.cmp(register, 1)
        c.j(BEQ, yes)
        c.load_address(12, EXTRAS_ACTIVE)
        c.lwz(register, 12, 0)
        c.cmp(register, 0)
        c.j(BEQ, no)
        c.lwz(register, register, EXTRAS_PLAYING)
        c.load_address(12, traveller_text)
        c.cmpw(register, 12)
        c.j(BEQ, yes)
        c.jmp(no)

    def person_pointer(reg):
        c.lwz(reg, 13, PERSON_TABLE)
        c.addi(reg, reg, (PERSON_SLOT - 1) * 100)

    def scene_pointer(next_label):
        c.lwz(5, 12, 0)
        c.cmp(5, 0)
        c.j(BNE, next_label)
        # A native resume skips the reinforcement menu. The C31 file loader
        # still publishes the script address for the normal and ending events.
        c.load_address(5, intel.BIND)
        c.lwz(5, 5, 0)
        c.label(next_label)

    entry(MENU_SITE, link=True)
    c.sub(10, 6, 3)
    c.cmp(10, 0x34)
    c.j(BNE, "native_menu")
    c.addi(10, 3, -first_key)
    c.lwz(9, 10, 0)
    c.load_address(8, 0x636D6200)
    c.cmpw(9, 8)
    c.j(BNE, "native_menu")
    c.lwz(9, 10, 4)
    c.load_address(8, 0x4333312E)
    c.cmpw(9, 8)
    c.j(BNE, "native_menu")
    c.load_address(12, STATE)
    c.stw(10, 12, 0)
    c.li(9, 0)
    c.stw(9, 12, 4)
    c.stw(9, 12, ENDING_PORTRAIT)
    c.load_address(12, OPTIONS)
    for i in range(4):
        c.stw(3 + i, 12, i * 8 + 4)
    c.enter()
    c.call(EVENT_PARENT)
    c.mr(4, 3)
    c.load_address(3, MENU)
    c.li(5, 0)
    c.call(MENU_SETUP)
    c.leave()
    c.label("native_menu")
    c.tail(MENU_NATIVE)

    entry(MAP_SET)
    c.cmp(3, 0)
    c.j(BNE, "native_set")
    c.cmp(4, SELECT_KURTH)
    c.j(BNE, "native_set")
    c.load_address(12, STATE)
    c.lwz(5, 12, 0)
    c.cmp(5, 0)
    c.j(BEQ, "native_set")
    c.lwz(6, 13, EVENT_VM)
    c.lwz(7, 6, 0x0C)
    c.sub(7, 7, 5)
    c.cmp(7, 0x4509)
    c.j(BEQ, "redirect")
    c.cmp(7, 0x3B9A)
    c.j(BNE, "native_set")
    c.load_address(7, names["normal_program"])
    c.jmp("redirect_choice")
    c.label("redirect")
    c.load_address(7, PROGRAM)
    c.label("redirect_choice")
    c.stw(7, 6, 0x0C)
    c.label("native_set")
    resume(MAP_SET)

    entry(MAP_VALUE)
    c.load_address(12, STATE)
    scene_pointer("map_scene")
    c.cmp(5, 0)
    c.j(BEQ, "native_value")
    c.lwz(6, 13, EVENT_VM)
    c.cmp(6, 0)
    c.j(BEQ, "native_value")
    c.lwz(7, 6, 0x0C)
    c.cmp(3, PREPARE)
    c.j(BEQ, "prepare")
    c.cmp(3, READY)
    c.j(BEQ, "ready")
    c.cmp(3, 0)
    c.j(BNE, "native_value")
    c.lwz(8, 12, 4)
    c.cmp(8, 3)
    c.j(BNE, "native_value")
    c.sub(7, 7, 5)
    c.cmp(7, 0x3C1B)
    c.j(BNE, "native_value")
    c.li(3, 3)  # Normal mode's later reinforcement scene can exit immediately.
    c.e(0x4E800020)
    c.label("native_value")
    resume(MAP_VALUE)

    # Special calls are reachable only from the new event's own bytecode.
    def private_call(fallback):
        c.load_address(8, PROGRAM)
        c.sub(7, 7, 8)
        c.li(8, TEXT - PROGRAM)
        c.cmpw(7, 8, unsigned=True)
        c.j(0x40800000, fallback)

    c.label("prepare")
    private_call("native_value")
    c.enter()
    person_pointer(3)
    c.lwz(3, 3, 0)
    c.load_address(8, names["PID_KURTHNAGA"])
    c.cmpw(3, 8)
    c.j(BNE, "prepare_done")
    c.load_address(12, STATE)
    c.li(7, 1)
    c.stw(7, 12, 4)
    c.label("prepare_done")
    c.li(3, 0)
    c.leave()

    c.label("ready")
    private_call("native_value")
    c.enter()
    c.load_address(3, names["PID_KURTHNAGA"])
    c.call(0x800163A0)
    c.cmp(3, 0)
    c.j(BEQ, "ready_end")
    # The story has already transformed him. Establish his playable gauge
    # from the same Person field used by native preparation and Band removal.
    c.lwz(7, 3, 0x188)
    c.lbz(7, 7, PERSON_START_GAUGE)
    c.stb(7, 3, 0x19C)
    c.load_address(12, STATE)
    c.stw(3, 12, 8)
    c.li(7, 3)
    c.stw(7, 12, 4)
    c.label("ready_end")
    c.li(3, 0)
    c.leave()

    entry(SPAWN_ROW)
    c.lwz(30, 29, 0)
    c.load_address(12, STATE)
    c.lwz(11, 12, 4)
    c.cmp(11, 1)
    c.j(BNE, "native_row")
    c.lwz(11, 30, 0)
    c.lwz(11, 11, 4)
    c.load_address(10, 0x4E414553)  # NAES[ALA]
    c.cmpw(11, 10)
    c.j(BNE, "native_row")
    c.load_address(30, ROW)
    c.stw(30, 29, 0)
    c.li(11, 2)
    c.stw(11, 12, 4)
    c.label("native_row")
    c.tail(SPAWN_ROW + 4)

    entry(LOOKUP)
    c.load_address(12, names["PID_KURTHNAGA"])
    c.cmpw(3, 12)
    c.j(BNE, "lookup_line")
    person_pointer(3)
    c.e(0x4E800020)
    c.label("lookup_line")
    c.load_address(12, intel.BIND)
    c.lwz(5, 12, 0)
    c.cmp(5, 0)
    c.j(BEQ, "lookup_reports")
    c.addi(5, 5, intel.TITLE_MARKER)
    c.cmpw(3, 5)
    c.j(BNE, "lookup_reports")
    c.lwz(5, 3, 0)
    c.load_address(12, 0x31353135)  # Native title marker starts with 1515.
    c.cmpw(5, 12)
    c.j(BNE, "lookup_reports")
    c.load_address(3, intel.TITLE)
    c.e(0x4E800020)
    c.label("lookup_reports")
    c.load_address(12, intel.TALK_KEY)
    c.cmpw(3, 12)
    c.j(BNE, "lookup_guest_name")
    c.load_address(3, intel.TALK)
    c.e(0x4E800020)
    c.label("lookup_guest_name")
    c.load_address(12, names["MPID_KURTHNAGA"])
    c.cmpw(3, 12)
    c.j(BEQ, "native_lookup")  # the recruited roster always uses the real name
    report_playing(5, "lookup_report_name", "lookup_recruitment")
    c.label("lookup_report_name")
    c.cmp(3, 0)
    c.j(BEQ, "native_lookup")
    c.mr(4, 3)
    c.load_address(6, intel.NATIVE_NAME)
    c.label("guest_name_byte")
    c.lbz(7, 4, 0)
    c.lbz(8, 6, 0)
    c.cmpw(7, 8)
    c.j(BNE, "lookup_recruitment")
    c.addi(4, 4, 1)
    c.addi(6, 6, 1)
    c.cmp(7, 0)
    c.j(BNE, "guest_name_byte")
    c.load_address(3, intel.GUEST_NAME)
    c.e(0x4E800020)
    c.label("lookup_recruitment")
    for key, line in [
        ("MS_31_EV_KURTH_PREVIEW", "line"),
        *((f"key_{suffix}", f"line_{suffix}") for suffix in ("NASIR", "ENA", "retreat", *ENDING_DIALOGUES)),
    ]:
        c.load_address(12, names[key])
        c.cmpw(3, 12)
        c.j(BNE, "after_" + key)
        c.load_address(3, names[line])
        c.e(0x4E800020)
        c.label("after_" + key)
    c.label("native_lookup")
    resume(LOOKUP)

    entry(DEFEAT_KEY)
    c.lwz(5, 3, 0)
    c.load_address(6, names["PID_KURTHNAGA"])
    c.cmpw(5, 6)
    c.j(BNE, "native_defeat_key")
    c.load_address(3, names["key_retreat"])
    c.e(0x4E800020)
    c.label("native_defeat_key")
    resume(DEFEAT_KEY)

    entry(TALK_EVENT)
    c.load_address(12, intel.ACTIVE)
    c.load_address(5, intel.TALK_KEY)
    c.cmpw(3, 5)
    c.j(BNE, "end_report")
    c.li(8, 1)
    c.stw(8, 12, 0)
    c.jmp("native_talk")
    c.label("end_report")
    c.load_address(5, intel.CLEAR_KEY)
    c.cmpw(3, 5)
    c.j(BNE, "recruitment_talk")
    c.li(3, 0)
    c.stw(3, 12, 0)
    c.e(0x4E800020)
    c.label("recruitment_talk")
    c.li(8, 0)
    c.stw(8, 12, 0)
    c.load_address(12, STATE)
    c.lwz(5, 12, 4)
    c.cmp(5, 3)
    c.j(BNE, "native_talk")
    c.li(8, 0)
    c.stw(8, 12, ENDING_PORTRAIT)
    scene_pointer("ending_scene")
    c.cmp(5, 0)
    c.j(BEQ, "native_talk")
    c.lwz(6, 13, EVENT_VM)
    c.cmp(6, 0)
    c.j(BEQ, "native_talk")
    c.lwz(7, 6, 0x0C)
    c.sub(7, 7, 5)
    for variant, pc in ENDING_DIALOGUES.items():
        c.cmp(7, pc)
        c.j(BNE, "after_ending_" + variant)
        c.li(8, 1)
        c.stw(8, 12, ENDING_PORTRAIT)
        c.load_address(3, names["key_" + variant])
        c.jmp("native_talk")
        c.label("after_ending_" + variant)
    c.label("native_talk")
    resume(TALK_EVENT)

    entry(portrait.LOAD)
    report_playing(5, "ending_portrait", "normal_portrait")
    c.label("normal_portrait")
    c.load_address(12, STATE)
    c.lwz(5, 12, 4)
    c.cmp(5, 2)
    c.j(0x41800000, "native_portrait")
    c.lwz(5, 3, 4)
    c.cmp(5, portrait.SIGNATURE[portrait.SMALL][4])
    c.j(BEQ, "entrance_portrait")
    c.lwz(5, 12, ENDING_PORTRAIT)
    c.cmp(5, 1)
    c.j(BNE, "native_portrait")
    for kind, target in ((portrait.LARGE, ending_cloak), (portrait.SMALL, RESERVATION_BASE)):
        c.label("entrance_portrait" if kind == portrait.SMALL else "ending_portrait")
        for offset, original in portrait.SIGNATURE[kind].items():
            c.lwz(5, 3, offset)
            c.load_address(6, original)
            c.cmpw(5, 6)
            c.j(BNE, "native_portrait")
        c.load_address(5, target)
        c.jmp("portrait_run")
    c.label("portrait_run")
    c.lwz(7, 5, 0)
    c.lwz(8, 5, 4)
    c.cmp(8, 0)
    c.j(BEQ, "report_palette")
    c.add(7, 3, 7)
    c.addi(5, 5, 8)
    c.label("portrait_byte")
    c.lbz(9, 5, 0)
    c.stb(9, 7, 0)
    c.addi(5, 5, 1)
    c.addi(7, 7, 1)
    c.addi(8, 8, -1)
    c.cmp(8, 0)
    c.j(BNE, "portrait_byte")
    c.addi(5, 5, 3)
    c.e(0x54A5003A)  # align the next run header to four bytes
    c.jmp("portrait_run")
    c.label("report_palette")
    c.load_address(6, report_palette - 8)
    c.cmpw(5, 6)
    c.j(BNE, "native_portrait")
    report_playing(6, "apply_report_palette", "native_portrait")
    c.label("apply_report_palette")
    c.addi(5, 5, 8)
    c.jmp("portrait_run")
    c.label("native_portrait")
    resume(portrait.LOAD)

    ring_entry = c.pc
    ring_site, scan = ring_dispatch()
    c.cmp(0, BEAST_JOB)
    c.j(BNE, "native_ring")
    c.lwz(9, 4, 0x1C)
    c.andi(9, 9, 0x10)  # The live black-dragon job is configured as flying.
    c.j(BEQ, "native_ring")
    c.li(8, FLYING)
    c.tail(scan)
    c.label("native_ring")
    c.cmp(0, 96)
    c.tail(ring_site + 4)

    # The native run-time menu has a fixed four-row frame. Give the private
    # five-row menu one more line of space without changing the stock menus.
    assert rom.u32(NATIVE_MENU_VTABLE + 0x54) == 0x80070FE4
    assert rom.u32(0x80070FE4) == 0x386000A0
    struct.pack_into(">I", payload, MENU_VTABLE - DATA + 0x54, c.pc)
    c.li(3, 0xC0)
    c.e(0x4E800020)

    assert preimages == {
        MENU_SITE: branch(MENU_SITE, MENU_NATIVE, True),
        MAP_SET: 0x3CA08033,
        MAP_VALUE: 0x3C808033,
        SPAWN_ROW: 0x83DD0000,
        LOOKUP: 0x28030000,
        TALK_EVENT: 0x9421FFF0,
        DEFEAT_KEY: 0x9421FFF0,
        portrait.LOAD: 0x907F0000,
    }
    words = c.finish()
    role_words, role_hooks, role_preimages = role_registration(names)
    words.update(role_words)
    hooks.update(role_hooks)
    preimages.update(role_preimages)
    assert STORY_DATA + len(story) <= intel.BASE
    words.update(intel_words)
    hooks[intel.NORMALIZE] = intel_hook
    preimages[intel.NORMALIZE] = rom.u32(intel.NORMALIZE)
    cloak = small_cloak + large_cloak + report_shade
    assert RESERVATION_BASE + len(cloak) <= STORY_DATA
    words.update(
        {RESERVATION_BASE + i * 4: word for i, (word,) in enumerate(struct.iter_unpack(">I", cloak))}
    )
    words.update({STORY_DATA + i * 4: word for i, (word,) in enumerate(struct.iter_unpack(">I", story))})
    words.update({DATA + i * 4: word for i, (word,) in enumerate(struct.iter_unpack(">I", payload))})

    # At this native map-item call, r3 is the unit and r31 is the consumed item.
    # After the native cap is applied, add just the permanent HP gained to
    # current HP so that the robe preserves any existing missing HP.
    robe = PPC(ROBE_HP_CODE, END)
    robe.lhz(0, 31, 0xE)
    robe.cmp(0, ANGEL_ROBE)
    robe.j(BNE, "native_boost")
    robe.lwz(7, 3, 0x188)
    robe.lwz(7, 7, 0)
    robe.load_address(8, names["PID_KURTHNAGA"])
    robe.cmpw(7, 8)
    robe.j(BNE, "native_boost")
    robe.enter(first=30)
    robe.mr(31, 3)
    robe.lbz(30, 31, 0x1AB)
    robe.x(954, 30, 30, 0)  # extsb
    robe.call(ADD_STATS)
    robe.lbz(4, 31, 0x1AB)
    robe.x(954, 4, 4, 0)  # extsb
    robe.sub(4, 4, 30)
    robe.cmp(4, 0)
    robe.j(0x40810000, "boost_done")  # ble
    robe.lbz(7, 31, 0x1A8)
    robe.cmp(7, 0)
    robe.j(BEQ, "boost_done")
    robe.add(4, 4, 7)
    robe.mr(3, 31)
    robe.call(SET_HP)
    robe.label("boost_done")
    robe.leave(first=30)
    robe.label("native_boost")
    robe.tail(ADD_STATS)
    robe_words = robe.finish()
    assert all(words[address] == 0 for address in robe_words)
    words.update(robe_words)
    preimages[STAT_BOOST_COMMIT] = branch(STAT_BOOST_COMMIT, ADD_STATS, True)
    assert rom.u32(STAT_BOOST_COMMIT) == preimages[STAT_BOOST_COMMIT]
    hooks[STAT_BOOST_COMMIT] = branch(STAT_BOOST_COMMIT, ROBE_HP_CODE, True)
    return words, hooks, preimages, (ring_site, branch(ring_site, ring_entry))
