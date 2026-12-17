"""Air quality on the Air & Comfort cards: a room's reading in its unit and its grade, a word on a coloured chip.
Written in the subset (subset.py): transpile.py emits it for the firmware (generated/logic/comfort_logic.h, which
packages/panes.h applies) and for the Android panel. The measures are house.QUALITY's, a room's `quality.key`.
"""
import math

from dashboard import house
from . import text_logic as text
from . import theme_logic as theme
from .subset import Array, struct

MEASURES: int = len(house.QUALITY)
MEASURE_KEYS: Array[str, MEASURES] = list(house.QUALITY)
PM: int = house.QUALITY.index('pm')
CO2: int = house.QUALITY.index('co2')
PM_UNIT: str = ' µg/m³'
CO2_UNIT: str = ' ppm'
# PM2.5 against the US EPA 2024 AQI breakpoints, µg/m³; CO2 against common indoor guidance, ppm.
PM_CLEAN: float = 9.0
PM_MODERATE: float = 35.4
CO2_GOOD: int = 800
CO2_FAIR: int = 1000
CO2_STUFFY: int = 1500
NONE: str = '--'
# The room card's arc (house.yaml home.temperature, °C): it runs from TEMP_LOW up to hot, cold, ok and hot at fixed
# points along it, where its picture (images/render.py temp_ring) turns from blue to orange to red. So the picture
# does not change with the temperatures; only where a reading lands on it does.
TEMP_COLD: float = float(house.HOUSE['home']['temperature']['cold'])
TEMP_OK: float = float(house.HOUSE['home']['temperature']['ok'])
TEMP_HOT: float = float(house.HOUSE['home']['temperature']['hot'])
TEMP_LOW: float = TEMP_COLD - (TEMP_OK - TEMP_COLD)
TEMP_ARC: int = 1000           # the arc's range: 0 to TEMP_ARC
TEMP_COLD_AT: int = 333        # where cold, ok and hot fall on it; blue up to cold, orange at ok, red at hot
TEMP_OK_AT: int = 667


@struct
class Air:
    """A reading and what its card shows."""
    measure: int = 0
    value: float = 0.0
    known: bool = False
    reading: str = NONE      # "12.3 µg/m³", "640 ppm"
    word: str = NONE         # the grade: "Clean", "Moderate", "Poor"; "Good", "Fair", "Stuffy", "Poor"
    fill: int = theme.NEUTRAL
    ink: int = theme.MUTED


def measure_of(key: str) -> int:
    for i in range(MEASURES):
        if key == MEASURE_KEYS[i]:
            return i
    return -1


def level(a: Air, word: str, fill: int, ink: int) -> None:
    a.word = word
    a.fill = fill
    a.ink = ink


def grade(a: Air) -> None:
    """a.reading and the grade from a.value."""
    x: float = a.value
    if not a.known:
        a.reading = NONE
        level(a, NONE, theme.NEUTRAL, theme.MUTED)
    elif a.measure == PM:
        a.reading = text.tenths(x) + PM_UNIT
        if x <= PM_CLEAN:
            level(a, 'Clean', theme.SAGE, theme.ACCENT_INK)
        elif x <= PM_MODERATE:
            level(a, 'Moderate', theme.WARM_CHIP, theme.WARM_INK)
        else:
            level(a, 'Poor', theme.OPEN_CHIP, theme.OPEN_INK)
    else:
        a.reading = str(text.round_half(x)) + CO2_UNIT
        if x < float(CO2_GOOD):
            level(a, 'Good', theme.SAGE, theme.ACCENT_INK)
        elif x < float(CO2_FAIR):
            level(a, 'Fair', theme.WARM_CHIP, theme.WARM_INK)
        else:
            level(a, 'Stuffy' if x < float(CO2_STUFFY) else 'Poor', theme.OPEN_CHIP, theme.OPEN_INK)


def arc_between(x: float, a: float, b: float, at_a: int, at_b: int) -> int:
    return at_a + int(math.floor((x - a) / (b - a) * (at_b - at_a) + 0.5))


def temperature_arc(x: float, known: bool) -> int:
    """How far round the room card's arc a temperature reaches, 0 to TEMP_ARC: TEMP_LOW or less (or unknown) none,
    cold TEMP_COLD_AT, ok TEMP_OK_AT, hot or more all of it; straight between."""
    if not known or x <= TEMP_LOW:
        return 0
    if x <= TEMP_COLD:
        return arc_between(x, TEMP_LOW, TEMP_COLD, 0, TEMP_COLD_AT)
    if x <= TEMP_OK:
        return arc_between(x, TEMP_COLD, TEMP_OK, TEMP_COLD_AT, TEMP_OK_AT)
    if x < TEMP_HOT:
        return arc_between(x, TEMP_OK, TEMP_HOT, TEMP_OK_AT, TEMP_ARC)
    return TEMP_ARC
