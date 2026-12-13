"""Build read-only playback from the dialogue calls in native base reports."""

from collections import Counter
from functools import lru_cache
import re
import struct

import black_dragon_base_intel as traveller_intel
from fe9_boss_audit import Gcz, files, metadata
from laguz_transform_lab import rom

BASE, END = 0x816C4000, 0x816DD000
MODE = 3
# The paired endings follow a choice in the native event script.
CHOICES = {
    (13, "MS_13_INFO_01"): ((0, 1), (0, 2)),
    (17, "MS_17_INFO_05"): ((0, 1), (0, 2)),
    (21, "MS_21_INFO_02"): ((0, 1), (0, 2)),
    (26, "MS_26_INFO_05_A"): ((0, 1), (0, 2), (3,)),
}
CHOICE_START, CHOICE_PAUSE, CHOICE_RESUME = b"$SD", b"$N$UB$H", b"$SE"
SCRIPT_OWNED = re.compile(rb"\$(?:S[DE]|N|UB|H)")


def string(raw, offset):
    return raw[offset : raw.index(0, offset)]


def messages(raw):
    _, size, relocations, count = struct.unpack_from(">4I", raw)
    table = 32 + size + 4 * relocations
    names = table + 8 * count
    return {
        string(raw, names + name): string(raw, 32 + offset)
        for offset, name in struct.iter_unpack(">II", raw[table:names])
    }


def base_events(scene):
    strings, directory = struct.unpack_from("<2I", scene, 0x24)
    talk = scene.find(b"TalkEvent\0", strings, directory)
    if talk < 0:
        return
    invocation = re.compile(
        rb"(?:\x1d(..)|\x1c(.))\x38" + re.escape(struct.pack(">HB", talk - strings, 1)), re.S
    )
    offsets = []
    for (offset,) in struct.iter_unpack("<I", scene[directory : len(scene) & ~3]):
        if not offset:
            break
        offsets.append(offset)
    for descriptor, end in zip(offsets, (*offsets[1:], len(scene)), strict=True):
        if scene[descriptor + 12] != 14:
            continue
        start = struct.unpack_from("<I", scene, descriptor + 4)[0]
        title = struct.unpack_from("<H", scene, descriptor + 22)[0]
        keys = tuple(
            string(scene, strings + int.from_bytes(wide or short, "big"))
            for wide, short in invocation.findall(scene[start:end])
        )
        assert keys and all(b"INFO" in key for key in keys), (title, keys)
        yield string(scene, strings + title), keys


def replay_text(key, text, *, has_choice):
    # The chapter event opens the choice menu and resumes the suspended talk.
    # In the archive the branch has already been selected by the replay row.
    if has_choice and text.startswith(CHOICE_START):
        assert text.endswith(b"$K" + CHOICE_PAUSE), key
        text = text.removeprefix(CHOICE_START).removesuffix(CHOICE_PAUSE)
    elif has_choice:
        text = text.removeprefix(CHOICE_RESUME)
    assert not SCRIPT_OWNED.search(text), (key, "unhandled chapter-owned dialogue control")
    return text


@lru_cache(maxsize=1)
def native_catalog():
    from support_replay import resource

    disc = Gcz(rom.WIDE)
    try:
        directory = {name: (offset, size) for name, offset, size in files(disc)}
        common = messages(resource("common.m"))
        database = resource("FE8Data.bin")
        sections, _, _ = metadata(database)
        chapter_table = sections["ChapterData"] + 4
        assert sections["GroupData"] - chapter_table == 44 * 0x5C
        chapters = []
        for number in range(9, 32):
            scene = disc.read(*directory[f"Scripts/C{number:02d}.cmb"])
            events = tuple(base_events(scene))
            if not events:
                continue
            (title,) = struct.unpack_from(">I", database, chapter_table + number * 0x5C)
            label = string(database, 32 + title).split(b"\x81\x40", 1)[0]
            story = messages(resource(f"c{number:02d}.m"))
            titles = Counter(title for title, _ in events)
            rows = []
            for index, (title, keys) in enumerate(events, start=1):
                name = common.get(title) or story[title]
                if titles[title] > 1:
                    name += f" {index}".encode()
                choices = CHOICES.get((number, keys[0].decode()))
                selections = choices or (tuple(range(len(keys))),)
                for variant, sequence in enumerate(selections, start=1):
                    if len(selections) > 1:
                        title_text = name + f" {variant}".encode()
                    else:
                        title_text = name
                    bodies = []
                    for i in sequence:
                        text = replay_text(keys[i], story[keys[i]], has_choice=choices is not None)
                        assert text and b"$K" in text, keys[i]
                        if bodies and not re.match(rb"^(?:\$=[0-9]+)?\$R", text):
                            bodies[-1] += b"\n" + text
                        else:
                            bodies.append(text)
                    rows.append((title_text, tuple(keys[i] for i in sequence), tuple(bodies)))
            chapters.append((label, tuple(rows)))
        return tuple(chapters)
    finally:
        disc.f.close()


@lru_cache(maxsize=2)
def catalog(*, recruitment=False):
    chapters = native_catalog()
    if not recruitment:
        return chapters
    from fe9_text import encode_chinese
    from support_replay import resource

    title, rows = chapters[-1]
    template = messages(resource("c31.m"))[b"MS_31_INFO_04"]
    traveller = (
        encode_chinese(traveller_intel.REPORT_TITLE),
        (traveller_intel.REPORT_KEY,),
        (traveller_intel.report_text(template),),
    )
    return (*chapters[:-1], (title, (*rows, traveller)))


@lru_cache(maxsize=2)
def archive(recruitment=False):
    chapters = catalog(recruitment=recruitment)
    data = bytearray(8 * len(chapters))
    strings = {}

    def append(value):
        address = BASE + len(data)
        data.extend(value)
        data.extend(bytes(-len(data) % 4))
        return address

    def address(value):
        if value not in strings:
            strings[value] = append(value + b"\0")
        return strings[value]

    traveller = None
    for index, (label, records) in enumerate(chapters):
        rows = []
        for name, keys, bodies in records:
            first, *rest = [address(body) for body in bodies]
            if keys == (traveller_intel.REPORT_KEY,):
                traveller = first
            following = append(struct.pack(f">{len(rest) + 1}I", *rest, 0)) if rest else 0
            rows.append(append(struct.pack(">3I", address(name), first, following)))
        table = append(struct.pack(f">{len(rows) + 1}I", *rows, 0))
        struct.pack_into(">2I", data, 8 * index, address(label), table)
    assert BASE + len(data) <= END, hex(BASE + len(data))
    assert bool(traveller) == recruitment
    return {BASE + 4 * i: word for i, (word,) in enumerate(struct.iter_unpack(">I", data))}, traveller
