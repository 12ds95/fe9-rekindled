"""Plan GFEJ01 sword issue from its actual opening and reinforcement rows."""

from collections import defaultdict
from functools import lru_cache
import struct

from fe9_boss_audit import DIFFICULTIES, Gcz, files, metadata
from hunting_ring_deployment_audit import inspect
from laguz_transform_lab import rom
from patch_ppc import PPC

FIRST, LATE_FIRST, LAST = 14, 21, 31  # displayed chapter 13, chapter 20, Endgame
SILVER_OPENING, SILVER_DROP = 25, 26  # displayed chapter 24 and 25
SILVER_OPENING_FOLD = 2
TABLE = 0x817D8500
TABLE_END = 0x817D8700  # Knife visual dispatch starts here.
ENTRY, ENTRY_END = 0x817D8300, 0x817D8400
GAME = 0x8032E788


def deployment_bucket(pid, chapter, unit, salt):
    x, y = unit["spawn_xy"]
    tx, ty = unit["destination_xy"]
    key = pid * 3 + chapter * 11 + x * 13 + y * 7 + tx * 5 + ty * 9 + unit["level"] * 3
    bucket = key ^ (key >> 5) ^ (key >> 11) ^ salt
    if chapter == SILVER_OPENING:
        bucket ^= key >> SILVER_OPENING_FOLD
    return bucket & 31


def native_profiles():
    disc = Gcz(rom.WIDE)
    try:
        raw = next(disc.read(offset, size) for name, offset, size in files(disc) if name == "FE8Data.bin")
    finally:
        disc.f.close()
    sections, ref, _ = metadata(raw)
    return [
        {
            ref(pos): (i + 1, ref(pos + order), frozenset(ref(pos + off) for off in traits))
            for i in range(struct.unpack_from(">I", raw, sections[key])[0])
            for pos in (sections[key] + 4 + i * stride,)
        }
        for key, stride, order, traits in (
            ("PersonData", 84, 16, (28, 32, 36)),
            ("JobData", 100, 20, (24, 28, 32, 36, 40)),
        )
    ]


@lru_cache(maxsize=1)
def plan():
    # Keep the runtime eligibility policy authoritative.
    from ranged_swords import (
        DEPLOYMENT_SALT,
        ENEMY_CARRIER,
        REPLACEMENT_BUCKETS,
        SWORDS,
        class_and_person_policy,
    )

    people, jobs = native_profiles()
    job_policy, person_policy = class_and_person_policy()
    payload = inspect(tuple(range(FIRST, LAST + 1)))["groups"]
    candidates_by_chapter = defaultdict(list)
    blocked = defaultdict(set)
    for group in payload:
        chapter = int(group["file"].split("/")[1][4:])
        difficulty = group["member"][7]
        for unit in group["units"]:
            if unit["faction"] != 1 or unit["pid"] not in people:
                continue
            pid, default_job, personal = people[unit["pid"]]
            if person_policy[pid] != ENEMY_CARRIER:
                continue
            jid, ranks, intrinsic = jobs[unit["job"] or default_job]
            skills = personal | intrinsic | set(unit["skills"])
            if skills & {"SID_BOSS", "SID_IMMORTAL"}:
                continue
            slots = [
                (tier, index)
                for tier, sword in enumerate(SWORDS)
                for index, key in enumerate(unit["items"][:4])
                if key == sword.source
            ]
            if not slots:
                continue
            tier, slot = max(slots, key=lambda entry: entry[0])
            bucket = deployment_bucket(pid, chapter, unit, DEPLOYMENT_SALT)
            drops = unit["native_drop_slots"]
            single = job_policy[jid] == 1
            if not ranks or ranks[0] == "-" or (not single and slot in drops):
                blocked[chapter, difficulty].add(bucket)
                continue
            candidates_by_chapter[chapter, difficulty].append(
                dict(
                    group=group["group"],
                    bucket=bucket,
                    tier=tier,
                    unit=unit,
                    can_drop=single and not drops,
                    native_drop=single and drops == [slot],
                )
            )

    output = {}
    for chapter in range(FIRST, LAST + 1):
        if chapter in (FIRST, LATE_FIRST):
            # Keep the prior late-campaign rewards independent of the new earlier drops.
            totals = {mode: [0, 0] for mode in DIFFICULTIES}
        for difficulty in DIFFICULTIES:
            key = chapter, difficulty
            rows = [r for r in candidates_by_chapter[key] if r["bucket"] not in blocked[key]]
            grouped = defaultdict(list)
            by_bucket = defaultdict(list)
            early_groups = defaultdict(list)
            for row in rows:
                group = row["group"]
                grouped[group].append(row)
                by_bucket[row["bucket"]].append(row)
                section = group.split("_", 2)[1]
                phase = (
                    "reinforcement"
                    if section.startswith("z")
                    else section
                    if section == "first"
                    else "event"
                )
                early_groups[phase].append(row)
            selected = set()
            if chapter in (SILVER_OPENING, SILVER_DROP):
                # Reserve a slot inside the normal opening quota for the
                # native silver-sword carrier. The two maps supply different
                # acquisition routes in every difficulty.
                silver = [
                    r
                    for r in grouped[f"bmap{chapter}_first_{difficulty}"]
                    if r["tier"] == 2
                    and r["can_drop"] == (chapter == SILVER_DROP)
                    and not r["native_drop"]
                    and len(by_bucket[r["bucket"]]) == 1
                ]
                assert len(silver) == 1, (chapter, difficulty)
                selected.add(silver[0]["bucket"])
            coverage = early_groups if chapter < LATE_FIRST else grouped
            for entries in coverage.values():
                # Earlier chapters share a quota across waves of the same type.
                quota = max(1, (len(entries) + 2) // 4)
                while sum(r["bucket"] in selected for r in entries) < quota:
                    choices = [r for r in entries if r["bucket"] not in selected]
                    choice = min(
                        choices,
                        key=lambda r: (
                            len(by_bucket[r["bucket"]]),
                            chapter < LATE_FIRST and r["bucket"] >= REPLACEMENT_BUCKETS,
                            -r["tier"],
                            not (r["can_drop"] or r["native_drop"]),
                            r["bucket"],
                        ),
                    )
                    selected.add(choice["bucket"])
            issued = [r for r in rows if r["bucket"] in selected]
            candidates = defaultdict(list)
            for row in issued:
                if row["can_drop"]:
                    candidates[row["bucket"]].append(row)
            forecast = totals[difficulty]
            forecast[0] += sum(r["can_drop"] or r["native_drop"] for r in issued)
            native_drops = sum(r["native_drop"] for r in issued)
            forecast[1] += native_drops
            # Keep a defeat drop in chapter 21 where the opening carriers permit one.
            wanted = (2 * forecast[0] + 3) // 5
            if chapter == 22 and not native_drops:
                wanted = max(wanted, forecast[1] + 1)
            drop = set()
            if chapter == SILVER_DROP:
                drop.add(silver[0]["bucket"])
                forecast[1] += 1
            for bucket, matched in sorted(
                candidates.items(),
                key=lambda item: (len(item[1]), -max(r["tier"] for r in item[1]), item[0]),
            ):
                # About two fifths of eligible sword-only carriers across the campaign.
                if forecast[1] >= wanted:
                    break
                if bucket in drop:
                    continue
                drop.add(bucket)
                forecast[1] += len(matched)
            output[key] = (
                sum(1 << n for n in selected),
                sum(1 << n for n in drop),
                [
                    dict(r, drops=r["native_drop"] or (r["can_drop"] and r["bucket"] in drop))
                    for r in issued
                ],
                grouped,
            )
    return output


def build():
    data = {}
    for i, (chosen, drops, _, _) in enumerate(plan().values()):
        data[TABLE + 8 * i] = chosen
        data[TABLE + 8 * i + 4] = drops
    assert max(data) < TABLE_END
    c = PPC(ENTRY, ENTRY_END)
    c.cmp(7, FIRST)
    c.j(0x41800000, "done")
    c.cmp(7, LAST)
    c.j(0x41810000, "reject")
    c.load_address(10, GAME)
    c.lbz(5, 10, 0xA6)
    c.cmp(5, len(DIFFICULTIES))
    c.j(0x40800000, "done")
    c.addi(11, 7, -FIRST)
    c.d(7, 11, 11, len(DIFFICULTIES))
    c.add(11, 11, 5)
    c.slwi(11, 11, 3)
    c.load_address(5, TABLE)
    c.add(11, 5, 11)
    c.lwz(0, 11, 0)
    c.x(536, 0, 0, 8)  # srw r0,r0,r8
    c.andi(0, 0, 1)
    c.j(0x41820000, "reject")
    c.lwz(0, 11, 4)
    c.x(536, 0, 0, 8)
    c.andi(0, 0, 1)
    c.li(8, 3)  # selected, steal-only unless the original sword dropped
    c.j(0x41820000, "done")
    c.li(8, 0)  # selected and may drop under the normal sword-only rule
    c.jmp("done")
    c.label("reject")
    c.li(8, 31)
    c.label("done")
    c.e(0x4E800020)
    return {**data, **c.finish()}
