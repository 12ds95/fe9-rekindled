"""Build-only enemy charm grant at native deployment construction, never on load.
One audited ordinary carrier per chapter in chapters 12, 15 and 28.
No asset edits, replenishment, overwrite of inventory, or replacement of drops.
"""

from laguz_transform_lab import rom, branch
from laguz_status_labels_lab import Code

SITE = 0x8003E154
NATIVE = 0x8003B048
ENTRY = 0x817E5000
DATA = 0x817E5600
CROW_SELECTOR = 0x817E4EC8
CHAPTER = 0x8032E798
GROUND_MAP = 22  # player chapter 21
GROUND_CARRIER = "PID_ENA"
GROUND_JOB = "JID_REDDRAGON/F"
GROUND_TILE = (10, 16)
RANULF_GUARD_FLAG = 0x80003AA8
RANULF_ENTRY = 0x817E4F94
RANULF_MAP = 24  # player chapter 23
RANULF_TILE = (53, 11)
RANULF = "PID_LAY"
BEORCGUARD = "IID_VSHUMAN"


def build(hunting=False, *, flying_ring=False):
    assert rom.u32(SITE) == branch(SITE, NATIVE, True)
    for a, w in {
        0x8003E150: 0x7F83E378,
        0x8003DE60: 0x889D000B,
        0x8003DE68: 0x88BD000C,
        0x80105628: 0x987C0009,
        0x8010561C: 0x987C000A,
        0x8003DF54: 0x881D000A,
    }.items():
        assert rom.u32(a) == w, hex(a)
    strings = {}
    words = {}
    at = DATA
    keys = [
        "IID_FE9P_GUARDCHARM",
        "PID_16_LIBERATION",
        "JID_BEAST_T",
        "PID_ACTORMANQUE_D",
        "JID_REDDRAGON",
        "PID_K_ZAKO",
        "JID_CROW",
    ]
    if hunting:
        keys += ["IID_FE9P_HUNTRING", "IID_FE9P_LETHE_HUNTRING", "PID_LETHE"]
        keys += [GROUND_CARRIER, GROUND_JOB] if flying_ring else ["PID_DAYNE_MAG", "PID_DAYNE_SAG"]
        keys.append("PID_MORDY")
    crow_ring = "IID_FE9P_HUNTRING"
    if flying_ring:
        from hunting_ring_items import FLYING_KEY

        assert hunting
        assert rom.u32(RANULF_GUARD_FLAG) == 0
        crow_ring = FLYING_KEY
        keys.extend((crow_ring, RANULF, BEORCGUARD))
    for s in keys:
        strings[s] = at
        b = s.encode() + b"\0"
        b += bytes((-len(b)) % 4)
        for i in range(0, len(b), 4):
            words[at + i] = int.from_bytes(b[i : i + 4], "big")
        at += len(b)
    c = Code(ENTRY, DATA)
    e = c.e

    def call(a):
        e(branch(c.pc, a, True))

    def const(r, v):
        e(0x3C000000 | r << 21 | v >> 16)
        e(0x60000000 | r << 21 | r << 16 | (v & 65535))

    def lookup(s):
        const(3, strings[s])
        call(0x8000D330)

    for w in (
        0x9421FFC0,
        0x7C0802A6,
        0x90010044,
        0x93E1003C,
        0x93C10038,
        0x93A10034,
        0x93810030,
        0x7C7F1B78,
        0x7FBEEB78,
    ):
        e(w)
    # r31=unit; r30=caller's descriptor(r29). r29/r28 saved for local use.
    if hunting:
        e(0x38000000)
        e(0x90010014)  # One friendly grant pass per constructor.
        const(3, CHAPTER)
        e(0x88030000)
        chapters = [
            (10, "hunt_lethe"),
            (11, "hunt_join"),
            (19, "hunt_crow"),
            (GROUND_MAP if flying_ring else 24, "hunt_ground"),
        ]
        if flying_ring:
            chapters.append((RANULF_MAP, "ranulf"))
        for chapter, label in chapters:
            e(0x28000000 | chapter)
            c.j(0x41820000, label)
        # The comparisons above leave the chapter in r0.
        e(0x889E0009)
        e(0x28040001)
        c.j(0x40820000, "done")
    else:
        e(0x881E0009)
        e(0x28000001)
        c.j(0x40820000, "done")
        const(3, CHAPTER)
        e(0x88030000)
    e(0x2800000D)
    c.j(0x41820000, "crow_charm")
    e(0x28000010)
    c.j(0x41820000, "tiger")
    e(0x2800001E)
    c.j(0x40820000, "done")
    e(0xA01E000B)
    e(0x28000807)
    c.j(0x40820000, "done")
    lookup("PID_ACTORMANQUE_D")
    e(0x809F0188)
    e(0x7C032000)
    c.j(0x40820000, "done")
    lookup("JID_REDDRAGON")
    c.j(0x48000000, "job")
    c.label("tiger")
    e(0xA01E000B)
    e(0x28000701)
    c.j(0x40820000, "done")
    lookup("PID_16_LIBERATION")
    e(0x809F0188)
    e(0x7C032000)
    c.j(0x40820000, "done")
    lookup("JID_BEAST_T")
    c.label("job")
    e(0x809F018C)
    e(0x7C032000)
    c.j(0x40820000, "done")
    if hunting:
        const(3, strings["IID_FE9P_GUARDCHARM"])
        e(0x90610018)
        e(0x38000001)
        e(0x9001001C)
        c.j(0x48000000, "item_lookup")
        c.label("hunt_lethe")
        e(0x881E0009)
        e(0x28000003)
        c.j(0x40820000, "done")
        e(0xA01E000D)
        e(0x28001612)
        c.j(0x41820000, "hunt_lethe_position")
        e(0x28001912)
        c.j(0x40820000, "done")
        c.label("hunt_lethe_position")
        lookup("PID_LETHE")
        e(0x809F0188)
        e(0x7C032000)
        c.j(0x40820000, "done")
        const(3, strings["IID_FE9P_LETHE_HUNTRING"])
        e(0x38000000)
        c.j(0x48000000, "hunt_item")
        c.label("hunt_join")
        # C11 opening InstantDispos creates new roster5 objects, independent of
        # the preceding chapter's partner actors. No coordinate assumption.
        e(0x809F0190)
        e(0x28040000)
        c.j(0x41820000, "done")
        e(0x88040008)
        e(0x28000005)
        c.j(0x40820000, "done")
        lookup("PID_LETHE")
        e(0x809F0188)
        e(0x7C032000)
        c.j(0x40820000, "done")
        const(3, strings["IID_FE9P_LETHE_HUNTRING"])
        e(0x38000000)
        c.j(0x48000000, "hunt_item")
        c.label("hunt_crow")
        e(0x881E0009)
        e(0x28000001)
        c.j(0x40820000, "done")
        e(0xA01E000D)
        e(0x28000C0A)
        c.j(0x40820000, "done")
        lookup("PID_K_ZAKO")
        e(0x809F0188)
        e(0x7C032000)
        c.j(0x40820000, "done")
        e(0x809F018C)
        e(0xA0040038)
        e(0x28000055)
        c.j(0x40820000, "done")  # JID_BIRD_C=85
        const(3, strings[crow_ring])
        e(0x38000001)
        c.j(0x48000000, "hunt_item")
        c.label("hunt_ground")
        e(0x881E0009)
        e(0x28000001)
        c.j(0x40820000, "done")
        if flying_ring:
            # Only the enemy battle deployment, including on routes with a
            # separately constructed cutscene actor at the same coordinates.
            e(0xA01E000D)
            e(0x28000000 | int.from_bytes(bytes(GROUND_TILE), "big"))
            c.j(0x40820000, "done")
            lookup(GROUND_CARRIER)
            e(0x809F0188)
            e(0x7C032000)
            c.j(0x40820000, "done")
            lookup(GROUND_JOB)
            e(0x809F018C)
            e(0x7C032000)
            c.j(0x40820000, "done")
        else:
            e(0xA01E000D)
            e(0x2800250E)
            c.j(0x40820000, "done")
            lookup("PID_DAYNE_MAG")
            e(0x809F0188)
            e(0x7C032000)
            c.j(0x41820000, "hunt_ground_yes")
            lookup("PID_DAYNE_SAG")
            e(0x809F0188)
            e(0x7C032000)
            c.j(0x40820000, "done")
            c.label("hunt_ground_yes")
        const(3, strings["IID_FE9P_HUNTRING"])
        e(0x38000000)
        c.label("hunt_item")
        e(0x90610018)
        e(0x9001001C)
        c.label("item_lookup")
        call(0x8000D330)
    else:
        lookup("IID_FE9P_GUARDCHARM")
    e(0x2C030000)
    c.j(0x41820000, "done")
    e(0x7C7C1B78)
    e(0x3BA00000)
    c.label("scan")
    e(0x7FE3FB78)
    e(0x7FA4EB78)
    call(0x80036EC0)
    e(0x80030000)
    e(0x7C00E000)
    c.j(0x41820000, "done")
    e(0x3BBD0001)
    e(0x2C1D0008)
    c.j(0x41800000, "scan")
    e(0x7FE3FB78)
    call(0x80092CCC)
    e(0x7C7D1B78)
    e(0x38610020)
    call(0x8001BF18)
    e(0x38610020)
    if hunting:
        e(0x80810018)
    else:
        const(4, strings["IID_FE9P_GUARDCHARM"])
    call(0x8001CCF0)
    if hunting:
        e(0x8001001C)
        e(0x28000000)
        c.j(0x41820000, "add")
    e(0x2C1D0000)
    c.j(0x40820000, "add")
    e(0x88010025)
    e(0x60000040)
    e(0x98010025)
    c.label("add")
    e(0x7FE3FB78)
    e(0x38810020)
    call(0x80093020)
    e(0x38610020)
    e(0x3880FFFF)
    call(0x8001BDA4)
    c.label("done")
    if hunting:
        e(0x80010014)
        e(0x28000000)
        c.j(0x40820000, "return")
        e(0x38000001)
        e(0x90010014)
        const(3, CHAPTER)
        e(0x88030000)
        e(0x2800000B)
        c.j(0x41820000, "join_charm")
        e(0x2800000A)
        c.j(0x40820000, "return")
        e(0x881E0009)
        e(0x28000003)
        c.j(0x40820000, "return")
        lookup("PID_LETHE")
        e(0x809F0188)
        e(0x7C032000)
        c.j(0x41820000, "friendly_lethe")
        lookup("PID_MORDY")
        e(0x809F0188)
        e(0x7C032000)
        c.j(0x40820000, "return")
        e(0xA01E000D)
        e(0x28001712)
        c.j(0x41820000, "friendly_charm")
        e(0x28001812)
        c.j(0x40820000, "return")
        c.j(0x48000000, "friendly_charm")
        c.label("friendly_lethe")
        e(0xA01E000D)
        e(0x28001612)
        c.j(0x41820000, "friendly_charm")
        e(0x28001912)
        c.j(0x40820000, "return")
        c.j(0x48000000, "friendly_charm")
        c.label("join_charm")
        e(0x809F0190)
        e(0x28040000)
        c.j(0x41820000, "return")
        e(0x88040008)
        e(0x28000005)
        c.j(0x40820000, "return")
        lookup("PID_LETHE")
        e(0x809F0188)
        e(0x7C032000)
        c.j(0x41820000, "friendly_charm")
        lookup("PID_MORDY")
        e(0x809F0188)
        e(0x7C032000)
        c.j(0x40820000, "return")
        c.label("friendly_charm")
        const(3, strings["IID_FE9P_GUARDCHARM"])
        e(0x90610018)
        e(0x38000000)
        e(0x9001001C)
        e(branch(c.pc, c.labels["item_lookup"]))
        c.label("return")
    for w in (
        0x7FE3FB78,
        0x83810030,
        0x83A10034,
        0x83C10038,
        0x83E1003C,
        0x80010044,
        0x7C0803A6,
        0x38210040,
    ):
        e(w)
    e(branch(c.pc, NATIVE))  # Preserve original call/return and its return value.
    c.labels["crow_charm"] = CROW_SELECTOR
    if flying_ring:
        c.labels["ranulf"] = RANULF_ENTRY
    words.update(c.finish())

    # Deployment coordinates, raw level and original drop flag distinguish
    # the audited rows even if difficulty increases the displayed level.
    # Each selected crow is a highest-level non-boss and supports a new drop.
    main = c
    c = Code(CROW_SELECTOR, 0x817E4F80)
    e = c.e
    e(0xA01E000B)  # lhz r0, spawn x/y(r30)
    e(0x28000B0B)
    c.j(0x41820000, "level_four")  # N
    e(0x28001C24)
    c.j(0x41820000, "level_four")  # M
    e(0x28000E11)
    c.j(0x40820000, "reject")  # H
    e(0x881E000A)
    e(0x28000005)
    c.j(0x41820000, "match")
    c.j(0x48000000, "reject")
    c.label("level_four")
    e(0x881E000A)
    e(0x28000004)
    c.j(0x40820000, "reject")
    c.label("match")
    # A coin or other marked drop distinguishes same-level rows in the
    # other difficulties. Check the descriptor, before item-drop fallbacks.
    e(0x38800008)
    e(0x387E0030)
    c.label("drop_flags")
    e(0x88030000)
    e(0x70000001)
    c.j(0x40820000, "reject")
    e(0x38630001)
    e(0x3484FFFF)
    c.j(0x40820000, "drop_flags")
    lookup("PID_K_ZAKO")
    e(0x809F0188)
    e(0x7C032000)
    c.j(0x40820000, "reject")
    lookup("JID_CROW")
    e(branch(c.pc, main.labels["job"]))
    c.label("reject")
    e(branch(c.pc, main.labels["done"]))
    selector = c.finish()
    assert not words.keys() & selector.keys()
    words.update(selector)
    if flying_ring:
        # C24 opening InstantDispos(bmap24_m01_c) creates the permanent
        # blue unit. Other chapters and later roster reuse bypass this grant.
        c = Code(RANULF_ENTRY, ENTRY)
        e = c.e
        const(3, RANULF_GUARD_FLAG)
        e(0x80030000)
        e(0x28000001)
        c.j(0x40820000, "reject")
        e(0x881E0009)
        e(0x28000000)
        c.j(0x40820000, "reject")  # blue deployment
        e(0xA01E000D)
        e(0x28000000 | int.from_bytes(bytes(RANULF_TILE), "big"))
        c.j(0x40820000, "reject")
        lookup(RANULF)
        e(0x809F0188)
        e(0x7C032000)
        c.j(0x40820000, "reject")
        e(0x809F018C)
        e(0xA0040038)
        e(0x2800004E)
        c.j(0x40820000, "reject")  # JID_BEAST_C
        const(3, strings[BEORCGUARD])
        e(0x38000000)
        e(branch(c.pc, main.labels["hunt_item"]))
        c.label("reject")
        e(branch(c.pc, main.labels["done"]))
        words.update(c.finish())
    assert at <= 0x817E5700, "Distribution strings collide with ring initializer"
    return words, {SITE: branch(SITE, ENTRY, True)}, {SITE: rom.u32(SITE)}
