"""Add particle color packing to a generated definition set."""

from pathlib import Path
from build_playtest_bundle import groups

ROOT = Path(__file__).resolve().parents[1]
PARTICLE = ROOT / "patches/experimental/guest-particle-fifo-lab0.ini"


def add_color_packing(text):
    definitions, _ = groups(text)
    [(name, rows)] = groups(PARTICLE.read_text())[0].items()
    addresses = {row.split(":")[0] for row in rows}
    for group, existing in definitions.items():
        if group == name or addresses.intersection(row.split(":")[0] for row in existing):
            raise ValueError(f"Particle color packing conflicts with {group}")
    definitions_header = "[OnFrame]\n"
    enabled_header = "[OnFrame_Enabled]\n"
    assert text.count(definitions_header) == text.count(enabled_header) == 1
    text = text.replace(definitions_header, definitions_header + "\n".join((name, *rows, "")), 1)
    return text.replace(enabled_header, enabled_header + name + "\n", 1)
