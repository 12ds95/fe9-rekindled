"""Read the addresses already reserved by a profile."""

import re

TAG = 0x4C475A31


def addresses(path):
    return {int(address, 16) for address in re.findall(r"(?mi)^0x([0-9a-f]+):", path.read_text())}
