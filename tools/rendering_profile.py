"""Recreate optional rendering definitions for the reference profile."""

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def preserve_tactical_rendering(generated, previous_definitions, previous_enabled, recruitment):
    """Rebuild the installed guest rendering groups against the new Tactical image."""
    rendering = (
        "$FE09 - Full battle effect redraw (lab2)",
        "$FE09 - Particle FIFO color packing (lab0)",
        "$FE09 - Full battle 30 FPS (lab2)",
    )
    if not previous_definitions.keys() & set(rendering):
        return generated

    from build_battle_redraw_cold import (
        AURA_SWITCH,
        FIMBULVETR_SWITCH,
        SOFT_SWITCH,
        SWITCH,
        WIND_SWITCH,
        generate,
    )
    from color_packing import add_color_packing
    from guest_battle_pipeline_marker import COLD_GROUP as PREWARM
    from guest_full_battle_30 import GROUP as DIVIDER, STEM as DIVIDER_STEM
    from guest_particle_fifo import GROUP as COLOR
    from black_dragon_profile import generate as add_recruitment

    if SWITCH in previous_definitions:
        if recruitment is None:
            generated, _ = add_recruitment(generated, switch=False)
        scopes = {
            key: name in previous_enabled if name in previous_definitions else None
            for key, name in (
                ("prewarm", "$" + PREWARM),
                ("forblaze", SOFT_SWITCH),
                ("tornado", WIND_SWITCH),
                ("aura", AURA_SWITCH),
                ("fimbulvetr", FIMBULVETR_SWITCH),
            )
        }
        # Lab43 replaced the recruitment ON image alone. On those installations
        # the redraw entry is exclusive to OFF despite the global switch.
        from build_battle_redraw_cold import ENTRY, RECRUIT_OFF

        off_only = any(
            row.startswith(f"0x{ENTRY:08X}:") for row in previous_definitions.get(RECRUIT_OFF, ())
        )
        generated, _ = generate(
            generated, enabled=SWITCH in previous_enabled, redraw_with_recruitment=not off_only, **scopes
        )
        if off_only:
            # Keep the order used by update_switchable for the legacy OFF image.
            from build_playtest_bundle import groups

            rows = groups(generated)[0][RECRUIT_OFF]
            order = {row.partition(":")[0]: i for i, row in enumerate(previous_definitions[RECRUIT_OFF])}
            ordered = sorted(rows, key=lambda row: order.get(row.partition(":")[0], len(order)))
            generated = generated.replace(
                "\n".join([RECRUIT_OFF, *rows, ""]), "\n".join([RECRUIT_OFF, *ordered, ""]), 1
            )

    if "$" + COLOR in previous_definitions:
        generated = add_color_packing(generated)
        if "$" + COLOR not in previous_enabled:
            header = "[OnFrame_Enabled]\n"
            generated = generated.replace(f"{header}${COLOR}\n", header, 1)

    divider = "$" + DIVIDER
    if divider in previous_definitions:
        source = (ROOT / "patches/experimental" / f"{DIVIDER_STEM}.ini").read_text()
        payload = source.split("[OnFrame]\n", 1)[1].split("\n[", 1)[0].strip()
        generated = generated.replace("[OnFrame]\n", f"[OnFrame]\n{payload}\n\n", 1)
        if divider in previous_enabled:
            generated = generated.replace("[OnFrame_Enabled]\n", f"[OnFrame_Enabled]\n{divider}\n", 1)
    return generated
