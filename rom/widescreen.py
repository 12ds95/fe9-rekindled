"""One verified table drives the reference DOL and the proposed OnFrame writes."""

import hashlib
import json
import struct
from pathlib import Path

TABLE = json.loads(Path(__file__).with_name("wide_v1.0.0_patch.json").read_text(encoding="utf-8"))


def verify_source(path):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != TABLE["source_sha256"]:
        raise ValueError(f"Expected unmodified GFEJ01 Chinese V1.2 GCZ, got SHA-256 {actual}")


def words():
    result = {}
    for row in TABLE["patches"]:
        address = int(row["address"], 16)
        if address in result or address % 4 or row["old_word"] == row["word"]:
            raise ValueError(f"Invalid widescreen entry at {address:#x}")
        result[address] = row
    if len(result) != 87:
        raise ValueError("Incomplete widescreen table")
    return result


def overlay(data, dol_offset, file_offset):
    if dol_offset != TABLE["dol_offset"]:
        raise ValueError("Unexpected main.dol position")
    view = bytearray(data)
    for address, row in words().items():
        offset = file_offset(address)
        if (
            dol_offset + offset != row["disc_offset"]
            or struct.unpack_from(">I", view, offset)[0] != row["old_word"]
        ):
            raise ValueError(f"Unexpected original word or offset at {address:#x}")
        struct.pack_into(">I", view, offset, row["word"])
    return bytes(view)


def onframe():
    return [
        f"0x{addr:08X}:dword:0x{row['word']:08X}:0x{row['old_word']:08X}" for addr, row in words().items()
    ]


GROUP = "$FE09 - Native widescreen base ON"


def compose(reference):
    """Use the unmodified disc at runtime. Preserve every existing group's order."""
    _, definitions = reference.split("[OnFrame]\n")
    body, enabled = definitions.split("[OnFrame_Enabled]\n")
    if GROUP in definitions or not body.startswith("$") or not enabled.startswith("$"):
        raise ValueError("Expected a single unextended OnFrame profile")
    return (
        "[Video_Settings]\nSuggestedAspectRatio = 1\n[OnFrame]\n"
        + GROUP + "\n" + "\n".join(onframe()) + "\n"
        + body + "[OnFrame_Enabled]\n" + GROUP + "\n" + enabled
    )
