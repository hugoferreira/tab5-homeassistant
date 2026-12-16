"""Which preset a reading chooses on the Lights and Air panes: the main light's brightness and white tone, the
purifier's speed, and its Off button. The buttons are entities.LEVELS, TONES and FAN_SPEEDS, in that order; the
firmware checks the chosen one (dashboard-sources.yaml, panes.h) and the Tab M8 draws it checked (Dashboard)."""
from dashboard import entities
from .subset import Array

LEVELS: int = len(entities.LEVELS)
LIGHT_LEVELS: Array[float, LEVELS] = [float(v) for v in entities.LEVELS]           # percent
TONES: int = len(entities.TONES)
LIGHT_TONES: Array[float, TONES] = [float(v) for v in entities.TONES.values()]     # kelvin
SPEEDS: int = len(entities.FAN_SPEEDS)
FAN_SPEEDS: Array[float, SPEEDS] = [float(v) for v in entities.FAN_SPEEDS.values()]  # percent
NONE: int = -1  # no preset chosen
SPIN_MS: int = 2000  # the purifier's icon: its two frames (mask_fan, mask_fan_1) in turn, one a second


def level(brightness: float, known: bool) -> int:
    """The brightness preset nearest a light's brightness (Home Assistant's 0-255), or NONE without one (off)."""
    if not known:
        return NONE
    percent: float = brightness * 100.0 / 255.0
    best: int = 0
    for i in range(1, LEVELS):
        if abs(percent - LIGHT_LEVELS[i]) < abs(percent - LIGHT_LEVELS[best]):
            best = i
    return best


def tone(kelvin: float, known: bool) -> int:
    """The white-tone preset nearest a light's colour temperature in kelvin, or NONE without one."""
    if not known:
        return NONE
    best: int = 0
    for i in range(1, TONES):
        if abs(kelvin - LIGHT_TONES[i]) < abs(kelvin - LIGHT_TONES[best]):
            best = i
    return best


def speed(state: str, percent: float, known: bool) -> int:
    """The speed preset nearest the purifier's speed while it is on, or NONE."""
    if state != 'on' or not known:
        return NONE
    best: int = 0
    for i in range(1, SPEEDS):
        if abs(percent - FAN_SPEEDS[i]) < abs(percent - FAN_SPEEDS[best]):
            best = i
    return best


def fan_off(state: str) -> bool:
    """The Off button is chosen while the purifier is off."""
    return state == 'off'


def fan_spins(state: str) -> bool:
    """The purifier's icon on Home spins while it runs, and rests on its first frame otherwise."""
    return state == 'on'
