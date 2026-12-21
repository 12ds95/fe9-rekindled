"""Check that each confirmed mastery hit reached the expected receiver effect."""

import argparse
from pathlib import Path

FULL_RECEIVER = 0x80112380
FULL_CRITICAL_EFFECT = 0x801128D0
MAP_RECEIVER = 0x80098998
RECEIVER_SITES = {
    "full": (FULL_RECEIVER, FULL_CRITICAL_EFFECT),
    "map": (MAP_RECEIVER,),
}


def profile_receiver_events(rows):
    """Convert profile rows with PC, r3, r4, …, r31, LR into receiver events."""
    for row in rows:
        if row[0] == FULL_RECEIVER:
            yield FULL_RECEIVER, row[2]
        elif row[0] == FULL_CRITICAL_EFFECT:
            yield FULL_CRITICAL_EFFECT, None
        elif row[0] == MAP_RECEIVER:
            yield MAP_RECEIVER, row[-2]


def require_receiver_hits(mode, events, critical):
    """Check the ordered receiver sequence for the confirmed damaging hits."""
    if mode not in RECEIVER_SITES:
        raise ValueError(f"Unknown battle mode: {mode}")
    critical = tuple(critical)
    if not critical:
        raise ValueError("Expected at least one confirmed damaging hit")
    observed = list(events)
    if not any(site == RECEIVER_SITES[mode][0] for site, _ in observed):
        raise ValueError(f"No {mode} receiver dispatch samples")

    expected = []
    for is_critical in critical:
        if mode == "full":
            expected.append((FULL_RECEIVER, int(is_critical)))
            if is_critical:
                expected.append((FULL_CRITICAL_EFFECT, None))
        else:
            expected.append((MAP_RECEIVER, 0x51 if is_critical else 0x50))
    if observed != expected:
        raise ValueError(f"{mode} receiver sequence {observed!r} differs from {expected!r}")


def log_receiver_events(lines, mode, case=None):
    """Read actual EVENT rows from a single battle or a named CASE in a log."""
    matched = 0
    active = case is None
    has_case_header = False
    for line in lines:
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "CASE":
            has_case_header = True
            active = (case is None or fields[1] == case) and fields[2] == mode
            matched += int(active)
            if matched > 1:
                raise ValueError("More than one matching battle in the log")
        elif active and fields[0] == "EVENT":
            site = int(fields[2], 16)
            if site == FULL_RECEIVER:
                yield site, int(fields[4], 16)
            elif site == FULL_CRITICAL_EFFECT:
                yield site, None
            elif site == MAP_RECEIVER:
                result = next((item[7:] for item in fields if item.startswith("result=")), None)
                if result is None:
                    raise ValueError(f"Missing map receiver result at {site:#x}")
                yield site, int(result, 16)
    if (case is not None or has_case_header) and matched != 1:
        raise ValueError(f"No matching {mode} battle for {case or 'the requested mode'}")


def require_full_astra(lines, critical):
    """Validate the native Swordmaster combo, never a generic result-3 hit.

    800cf2b8..800cf2e8 passes literal 3 to the receiver. The actual
    result and pending HP change are scene+21c and scene+224. Require
    both reads at dispatch and the independent HP callback in that frame.
    """
    import ast

    lines = list(lines)
    critical = tuple(critical)
    expected = []
    data = [line.split(' ', 1)[1] for line in lines if line.startswith('TIMELINE ')]
    if len(data) != 1 or not critical:
        raise ValueError('Expected one combat timeline and nonempty hits')
    timeline = ast.literal_eval(data[0])
    marked = False
    for i, (op, _, delta) in enumerate(timeline):
        if op == 55:
            if marked:
                raise ValueError('Duplicate Astra marker')
            marked = True
        if op not in (9, 21):
            continue
        if delta >= 0 or i+1 == len(timeline) or timeline[i+1][0] not in (80, 81):
            raise ValueError('Expected an ordered sequence of damaging hits')
        expected.append((op, marked, delta, timeline[i+1][0] == 81))
        marked = False
    indices = [i for i, row in enumerate(expected) if row[1]]
    if (marked or not 2 <= len(indices) <= 5 or
            indices != list(range(indices[0], indices[-1]+1)) or
            len({expected[i][0] for i in indices}) != 1 or
            tuple(row[3] for row in expected) != critical):
        raise ValueError('Astra timeline, side or critical sequence differs')
    records = [s.split() for s in lines if s.startswith('EVENT ')]
    stars = [int(r[1]) for r in records if int(r[2], 16) == 0x80052EEC and r[-1] == 'EID_K_SP_SSTAR']
    if len(stars) != 1:
        raise ValueError('Expected one native Swordmaster effect')
    hp = 0x801946B0
    trace = iter(r for r in records if int(r[2], 16) in (*RECEIVER_SITES['full'], hp))

    def take(pc):
        r = next(trace, None)
        if not r or int(r[2], 16) != pc:
            raise ValueError(f'Missing or out of order event {pc:#x}')
        return r

    previous = -1
    for _, combo, delta, crit in expected:
        row = take(FULL_RECEIVER)
        frame = int(row[1])
        if frame <= previous or int(row[4], 16) != (3 if combo else int(crit)):
            raise ValueError('Unexpected receiver frame or parameter')
        previous = frame
        if combo:
            if (frame <= stars[0] or row[6] != 'lr=0x800cf2d8' or
                    len(row) < 9 or len(row[8]) != 24 or
                    int(row[8][:8], 16) != int(crit) or
                    int(row[8][-8:], 16) != delta & 0xffffffff):
                raise ValueError('Missing native Astra result, damage or call site')
        elif crit:
            if int(take(FULL_CRITICAL_EFFECT)[1]) != frame:
                raise ValueError('Missing ordinary critical effect in the hit frame')
        update = take(hp)
        if (int(update[1]) != frame or int(update[4], 16) != delta & 0xffffffff or
                (combo and update[6] != 'lr=0x800cf2ec')):
            raise ValueError('Astra HP callback mismatch')
    # A surviving defender and a broken two-use blade leave one empty
    # animation slot. 800cf318..328 explicitly passes r4=0, r5=0 to the
    # opposite HP bar. It must have no receiver dispatch and no damage.
    if len(indices) == 3 and not any(op in (11, 23) for op, _, _ in timeline):
        idle = take(hp)
        if (idle[6] != 'lr=0x800cf32c' or int(idle[4], 16) != 0 or
                int(idle[8], 16) != 0 or int(idle[1]) <= previous or idle[3] == update[3]):
            raise ValueError('Invalid empty animation slot')
    if next(trace, None) is not None:
        raise ValueError('Extra receiver or HP event')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--mode", choices=RECEIVER_SITES, required=True)
    parser.add_argument("--case", help="combatant label in a log with CASE headers")
    parser.add_argument("--hits", nargs="+", choices=("normal", "critical"), required=True)
    parser.add_argument("--swordmaster-astra", action="store_true",
                        help="require a complete native full-animation Astra trace")
    args = parser.parse_args()
    try:
        with args.log.open() as stream:
            hits = [hit == "critical" for hit in args.hits]
            if args.swordmaster_astra:
                if args.mode != "full" or args.case is not None:
                    raise ValueError("Astra requires a single full-animation log")
                lines = list(stream)
                list(log_receiver_events(lines, args.mode))
                require_full_astra(lines, hits)
            else:
                require_receiver_hits(args.mode, log_receiver_events(stream, args.mode, args.case), hits)
    except (IndexError, OSError, ValueError) as error:
        parser.exit(1, f"{args.log}: receiver check failed: {error}\n")
    print(f"{args.log}: verified {len(args.hits)} {args.mode} receiver dispatches")


if __name__ == "__main__":
    main()
