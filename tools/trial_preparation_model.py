"""Offline size and recovery model for Trial Maps. No card or Dolphin I/O.

Inputs are normalized, trusted preparations. The game would still need native
item/skill legality checks and map-specific start-square checks before applying.
"""
from dataclasses import dataclass, field
import struct
import zlib


MAPS = range(0x5B, 0x61)
PAGE_SIZE = 8192
HEADER = struct.Struct('>4sBBBBIIIIII')
CHECK = struct.Struct('>I')
MAGIC = b'TPR1'
# Reserve space for the memory-card file comment, outside the record.
START = 64
END = PAGE_SIZE - CHECK.size


@dataclass(frozen=True)
class Origin:
    slot: int
    edition: int
    clear_generation: int
    clear_crc: int
    rules_crc: int  # Includes forge definitions and the active skill rules.


@dataclass(frozen=True)
class Team:
    # One row per playable PID. Eight native four-byte items and 16 skill bytes.
    members: dict[str, bytes]
    convoy: bytes


@dataclass(frozen=True)
class Record:
    sequence: int
    team: Team
    # Native starting squares only. Omitted maps use native deployment.
    formations: dict[int, dict[str, tuple[int, int]]]
    # Changed trial-only preferences. Indices 32+ refer to the sorted roster.
    preferences: dict[int, int] = field(default_factory=dict)


def _baseline(team):
    names = sorted(team.members)
    if not 1 <= len(names) <= 64 or len(team.convoy) != 800:
        raise ValueError('Unsupported roster or convoy size')
    data = bytearray(team.convoy)
    for name in names:
        row = team.members[name]
        if len(row) != 48 or not name.startswith('PID_') or '\0' in name:
            raise ValueError('Invalid member')
        data += name.encode('ascii') + b'\0' + row
    return names, zlib.crc32(data)


def encode(origin, base, record):
    """Store final replacements relative to the freshly initialized trial."""
    names, fingerprint = _baseline(base)
    team = record.team
    if _baseline(team)[0] != names or not record.formations.keys() <= set(MAPS):
        raise ValueError('Wrong roster or map')
    if not 1 <= origin.slot <= 6 or origin.edition not in (1, 2) or not 0 < record.sequence <= 0xFFFFFFFF:
        raise ValueError('Invalid origin or sequence')
    changed = [i for i, name in enumerate(names) if team.members[name] != base.members[name]]
    slots = [i for i in range(0, 800, 4) if team.convoy[i:i+4] != base.convoy[i:i+4]]
    data = bytearray(START)
    data += HEADER.pack(MAGIC, origin.slot, origin.edition, len(changed), len(slots),
                        origin.clear_generation, origin.clear_crc, origin.rules_crc,
                        fingerprint, record.sequence, len(names))
    for i in changed:
        data.append(i)
        data += team.members[names[i]]
    for i in slots:
        data.append(i // 4)
        data += team.convoy[i:i+4]
    for chapter in MAPS:
        layout = record.formations.get(chapter)
        if layout is None:
            data.append(0)
            continue
        if not layout or not layout.keys() <= team.members.keys() or len(set(layout.values())) != len(layout):
            raise ValueError('Invalid deployment')
        data.append(len(layout))
        for name, (x, y) in sorted(layout.items()):
            if not 0 <= x < 64 or not 0 <= y < 64:
                raise ValueError('Invalid coordinates')
            data.extend((names.index(name), x, y))
    if not record.preferences.keys() <= set(range(32 + len(names))):
        raise ValueError('Unknown option or personal animation index')
    data.append(len(record.preferences))
    for key, value in sorted(record.preferences.items()):
        data.extend((key, value))
    if len(data) > END:
        raise ValueError('Page overflow')
    data += bytes(END - len(data))
    data += CHECK.pack(zlib.crc32(data[START:]))
    return bytes(data)


def _intact(page):
    return (len(page) == PAGE_SIZE
            and zlib.crc32(page[START:END]) == CHECK.unpack_from(page, END)[0])


def recover(origin, base, pages):
    """Ignore torn pages, never silently fall back past an incompatible save."""
    if len(pages) != 2:
        raise ValueError('Expected two pages')
    valid = [p for p in pages if _intact(p)]
    if not valid:
        raise ValueError('No intact preparation')
    if any(p[START:START+4] != MAGIC for p in valid):
        raise ValueError('Unknown version')
    sequences = [HEADER.unpack_from(p, START)[-2] for p in valid]
    if len(set(sequences)) != len(valid) and valid[0][START:] != valid[1][START:]:
        raise ValueError('Conflicting sequence')
    page = valid[sequences.index(max(sequences))]
    _, slot, edition, units, items, gen, crc, rules, fingerprint, seq, count = HEADER.unpack_from(page, START)
    names, expected = _baseline(base)
    if (Origin(slot, edition, gen, crc, rules) != origin or fingerprint != expected
            or count != len(names) or units > count or items > 200):
        raise ValueError('Incompatible preparation')
    members = base.members.copy()
    convoy = bytearray(base.convoy)
    pos = START + HEADER.size

    def index(limit):
        nonlocal pos
        value = page[pos]
        pos += 1
        if value >= limit:
            raise ValueError('Invalid index')
        return value

    for _ in range(units):
        name = names[index(count)]
        members[name] = page[pos:pos+48]
        pos += 48
    for _ in range(items):
        offset = index(200) * 4
        convoy[offset:offset+4] = page[pos:pos+4]
        pos += 4
    formations = {}
    for chapter in MAPS:
        size = index(count+1)
        if size:
            layout = {}
            for _ in range(size):
                name = names[index(count)]
                layout[name] = (index(64), index(64))
            formations[chapter] = layout
    preferences = {}
    for _ in range(index(33 + count)):
        key = index(32 + count)
        preferences[key] = index(256)
    record = Record(seq, Team(members, bytes(convoy)), formations, preferences)
    if encode(origin, base, record)[START:] != page[START:]:
        raise ValueError('Non-canonical or duplicate changes')
    return record
