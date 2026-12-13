"""Build the tested Laguz combination; never install or alter saves/configuration."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def groups(text):
    result, enabled = {}, []
    section = name = None
    for line in text.splitlines():
        if line.startswith("["):
            section, name = line, None
        elif line.startswith("$") and section == "[OnFrame]":
            name = line
            if name in result:
                raise ValueError("Duplicate patch group: " + name)
            result[name] = []
        elif line.startswith("$") and section == "[OnFrame_Enabled]":
            enabled.append(line)
        elif section == "[OnFrame]" and name and line.startswith("0x"):
            result[name].append(line)
    return result, enabled


def build():
    from build_half_candidate import emit as half
    from laguz_healing_lab import emit as healing
    from charm_independent_loader import emit as charm
    from build_help_clip_lab import build as help_clip

    half(localized=True)
    healing(2)
    charm(shop=True, distribution=True, hunting=True)
    base = ROOT / "patches"
    definitions, enabled = groups((base / "GFEJ01.ini").read_text())
    for option in ("Laguz battle HUD", "Portrait scissor"):
        enabled = [n.replace(option + " OFF", option + " ON") for n in enabled]
    sources = ["laguz-half-combined-lab2.ini", "laguz-healing-lab1.ini", "hunting-ring-loader-lab0.ini"]
    for text in [*((base / "experimental" / p).read_text() for p in sources), help_clip()[0]]:
        additions, selected = groups(text)
        names = {
            "$FE9 Lab manual half Chinese v3": "$FE09 - Laguz manual transformation",
            "$FE9 Lab human healing x2": "$FE09 - Laguz human healing ON",
            "$FE9 Lab human healing OFF": "$FE09 - Laguz human healing OFF",
            "$FE9 Lab Hunting Ring and charm192 loader v0": "$FE09 - Laguz charm and exhaustion",
            "$FE9 Lab help window scissor correction": "$FE09 - Help window scissor",
        }
        selected = [names.get(n, n) for n in selected]
        additions = {names.get(n, n): lines for n, lines in additions.items()}
        assert not definitions.keys() & additions.keys()
        definitions.update(additions)
        enabled.extend(selected or [n for n in additions if not n.endswith(" OFF")])
    # Check effective writes, not mutually exclusive OFF alternatives.
    writes = {}
    for name in enabled:
        for line in definitions[name]:
            address = int(line.split(":")[0], 16)
            if address in writes and writes[address][0] != line:
                raise ValueError(f"Conflicting write {address:08x}: {writes[address][1]} / {name}")
            writes[address] = (line, name)
    text = "# Playtest bundle: cold boot only; do not merge with earlier lab loaders.\n"
    text += "# Saves containing items190–192 require this extension. Keep pre-extension saves.\n[OnFrame]\n"
    text += "".join(n + "\n" + "\n".join(lines) + "\n" for n, lines in definitions.items())
    text += "[OnFrame_Enabled]\n" + "\n".join(enabled) + "\n"
    out = base / "playtest"
    out.mkdir(exist_ok=True)
    (out / "GFEJ01.ini").write_text(text)
    manifest = {
        "version": (ROOT / "VERSION").read_text().strip(),
        "target": "GFEJ01 Chinese baked widescreen v1.0.0",
        "profile": "Laguz playtest; not final distribution",
        "enabled": enabled,
        "effective_write_count": len(writes),
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "cold_boot_required": True,
        "rollback": "Restore pre-extension save and previous configuration together; never remove items190–192 support on an extended save. Hunting Ring OFF only disables the effect.",
        "pending": [
            "natural chapter12 shop progression and chapter15/28 carrier encounter",
            "natural Hunting Ring chapter9/18/23 supply, personal binding in all base menus and AI Canto",
            "vanilla save export",
            "extended playthrough regression",
        ],
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest
