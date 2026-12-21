"""Verify the shared fixes in both complete Tactical images, including disabled variants."""

from build_playtest_bundle import groups
from charm_loader_bootstrap import checksum, END
from charm_loader_seed import TAG_XOR
from tactical_disarm_image import TACTICAL_BASE, MAP_BUFFER_END
import chinese_dialogue as dialogue
import chinese_prompts as prompts
import extras_gallery
import marcia_blink


def check_full_profile(text):
    definitions, enabled = groups(text)
    from native_layout import check_layout
    check_layout(definitions, enabled)
    assert enabled.count(prompts.NAME) == 1
    assert definitions[prompts.NAME] == prompts.full_rows()
    common = "$FE09 - Tactical and Laguz infrastructure"
    modes = ("$FE09 - Black dragon recruitment OFF", "$FE09 - Black dragon recruitment ON")
    assert common in enabled and len(set(modes) & set(enabled)) == 1
    for module in (marcia_blink, extras_gallery):
        assert module.GROUP + " ON" in enabled and module.GROUP + " OFF" not in enabled
    result = {}
    for mode, base, limit in zip(modes, (0x816B6000, 0x81695000), (0x816E0000, 0x816EC000)):
        rows = definitions[common] + definitions[mode]
        image = {int(s[:10], 16): int(s.split(":")[2], 16) for s in rows}
        assert len(image) == len(rows)
        base = (image[0x800039F4] & 65535) << 16 | (image[0x800039F8] & 65535)
        crc = checksum(image.get(a, a ^ TAG_XOR) for a in range(base, END, 4))
        assert image[0x80004EE4] == 0x3CE00000 | (crc >> 16)
        assert image[0x80004EE8] == 0x60E70000 | (crc & 65535)
        # Decode the native activation list, including hooks for non-default modes.
        count = 0x817E3B78
        assert image[count] >> 16 == 0x38E0
        table = (image[count - 8] & 65535) << 16 | (image[count - 4] & 65535)
        end = table + 12 * (image[count] & 65535)
        assert marcia_blink.END <= table < end <= limit
        hooks = {image[a]: (image[a+4], image[a+8]) for a in range(table, end, 12)}
        assert len(hooks) == (end - table) // 12
        bank = prompts.BASE if mode == modes[1] else prompts.NO_RECRUIT_BASE
        for body, sites, before in (dialogue.extension(bank), marcia_blink.extension()):
            assert all(image.get(a, a ^ TAG_XOR) == v for a, v in body.items())
            assert all(hooks[a] == (before[a], v) for a, v in sites.items())
        assert all(image.get(a, a ^ TAG_XOR) == a ^ TAG_XOR for a in range(TACTICAL_BASE, MAP_BUFFER_END, 4))
        result[mode] = dict(checksum=hex(crc), table_end=hex(end))
    return result
