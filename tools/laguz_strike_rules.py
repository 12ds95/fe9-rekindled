"""Balance values and record layout shared by the Strike patch and its audit."""

from dataclasses import dataclass

GATES = (60, 135)
BONUSES = (0, 3, 6)
ROYAL_PROGRESS = GATES[-1] - 2
MAGIC = b"STK1"
SIZE = 16
HISTORY_WEIGHTS = (3, 2, 4)  # battles, kills, divisor
NATURAL_IDS = (62, 64, 66, 69, 70, 72, 74, 188, 189)


@dataclass(frozen=True)
class Profile:
    name: str
    pid: str
    id: int
    initial: int
    chapter: int


PROFILES = (
    Profile("Lethe", "PID_LETHE", 61, 0, 11),
    Profile("Mordecai", "PID_MORDY", 62, 0, 11),
    Profile("Muarim", "PID_MWARIM", 31, 18, 17),
    Profile("Janaff", "PID_JANAFF", 66, 26, 19),
    Profile("Ulki", "PID_VULCI", 65, 28, 19),
    Profile("Ranulf", "PID_LAY", 63, 50, 24),
    Profile("Ena", "PID_ENA", 49, 45, 30),
    Profile("Nasir", "PID_NASIR", 58, 45, 30),
    Profile("Giffca", "PID_GIFFCA", 60, ROYAL_PROGRESS, 31),
    Profile("Tibarn", "PID_TIBARN", 64, ROYAL_PROGRESS, 31),
    Profile("Naesala", "PID_NAESALA", 67, ROYAL_PROGRESS, 31),
)
KURTH = Profile("Kurthnaga", "PID_KURTHNAGA", 55, GATES[0], 31)
LEGACY_KURTH_ID, KURTH_BREATH_ID = 56, 202


def legacy_progress(profile, battles, kills):
    battle_weight, kill_weight, divisor = HISTORY_WEIGHTS
    history = (battles * battle_weight + min(kills, battles) * kill_weight) // divisor
    return min(GATES[-1], profile.initial + history)
