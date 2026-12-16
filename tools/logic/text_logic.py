"""Words and numbers the panes write alike: a time of day, a date and Home's date line, two digits, a whole number,
tenths or hundredths from a reading, a temperature, a percentage, a light's brightness, the purifier's state, a Home
Assistant state in words, ASCII lower case, and the header a stale pane shows. Written in the subset (subset.py): transpile.py emits it for the firmware
(generated/logic/text_logic.h) and for the Android panel; the pane modules call it.
"""
import math

from .subset import Array

SEPARATOR: str = ' · '
MIN: str = 'min'
HOUR: str = 'h'
NO_TIME: str = '--:--'
NONE: str = '--'
DEGREE: str = '°'
HUMIDITY: str = ' humidity'  # after Home's reading
NO_UPDATE: str = 'No update for '
DAY_MINUTES: int = 24 * 60
MONTHS: Array[str, 12] = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
MONTH_NAMES: Array[str, 12] = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September',
                               'October', 'November', 'December']
WEEKDAYS: Array[str, 7] = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']  # 0 Monday
WEEKDAYS_SHORT: Array[str, 7] = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
UNAVAILABLE: str = 'Unavailable'
OFFLINE: str = 'Offline'
# A media player's states that play/pause acts on; the controls are disabled in any other (the automation and the
# Tab M8 skip the command too: entities.COMMANDS).
MEDIA_STATES: Array[str, 2] = ['playing', 'paused']
UPPER: str = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
LOWER: str = 'abcdefghijklmnopqrstuvwxyz'


def round_half(x: float) -> int:
    """The nearest whole number, halves up: as a pixel or a reading is rounded on both panels."""
    return int(math.floor(x + 0.5))


def two(n: int) -> str:
    """At least two digits: 5 is 05."""
    return ('0' if n < 10 else '') + str(n)


def clock(minute: int) -> str:
    """HH:MM of a minute of the day, wrapped into the day: 1500 is 01:00."""
    m: int = minute % DAY_MINUTES
    return two(m // 60) + ':' + two(m % 60)


def date(day: int, month: int) -> str:
    """A day of the month and its month: "3 Dec"."""
    return str(day) + ' ' + MONTHS[min(11, max(0, month - 1))]


def no_update(seconds: int) -> str:
    """The header of a pane whose data is `seconds` old: "No update for 3 min"."""
    return NO_UPDATE + str(seconds // 60) + ' ' + MIN


def tenths(x: float) -> str:
    """One decimal, halves up: 0.25 is "0.3", -1.04 is "-1.0"."""
    n: int = round_half(abs(x) * 10.0)
    return ('-' if x < 0.0 and n > 0 else '') + str(n // 10) + '.' + str(n % 10)


def hundredths(x: float) -> str:
    """Two decimals, halves up: 1.005 is "1.01" (as near as a float holds it), -0.004 is "0.00"."""
    n: int = round_half(abs(x) * 100.0)
    return ('-' if x < 0.0 and n > 0 else '') + str(n // 100) + '.' + two(n % 100)


def degrees(x: float, known: bool, in_tenths: bool) -> str:
    """A temperature: "21.5°" in tenths, "-3°" whole, never "-0°"; "--°" without a reading."""
    if not known:
        return NONE + DEGREE
    return (tenths(x) if in_tenths else str(round_half(x))) + DEGREE


def percent(x: float) -> str:
    """A whole percentage: "45%"."""
    return str(round_half(x)) + '%'


def level(n: int) -> str:
    """A setting's percentage, as the Status dialog's brightness levels show it: "45 %"."""
    return str(n) + ' %'


def brightness(x: float, known: bool) -> str:
    """A light's brightness from Home Assistant's 0-255: "45%"; "--" while it has none (off, or unknown)."""
    return percent(x * 100.0 / 255.0) if known else NONE


def kelvin(x: float, known: bool) -> str:
    """A colour temperature: "3100 K"; "--" without one."""
    return str(round_half(x)) + ' K' if known else NONE


def humidity(x: float, known: bool) -> str:
    """A relative humidity: "45%", or "--" without a reading."""
    return percent(x) if known else NONE


def date_line(weekday: int, day: int, month: int) -> str:
    """Home's date: "Wednesday, 3 December". weekday: 0 Monday ... 6 Sunday."""
    return WEEKDAYS[min(6, max(0, weekday))] + ', ' + str(day) + ' ' + MONTH_NAMES[min(11, max(0, month - 1))]


def lower(s: str) -> str:
    """ASCII letters in lower case, anything else as it is, so every panel lowers text alike."""
    out: str = ''
    for i in range(len(s)):
        c: str = s[i:i + 1]
        k: int = UPPER.find(c)
        out = out + (LOWER[k:k + 1] if k >= 0 else c)
    return out


def readable(state: str) -> str:
    """A Home Assistant state as words: its first ASCII letter in upper case, `_` and `-` as spaces: "Not home"."""
    out: str = ''
    for i in range(len(state)):
        c: str = state[i:i + 1]
        if c == '_' or c == '-':
            c = ' '
        k: int = LOWER.find(c)
        out = out + (UPPER[k:k + 1] if i == 0 and k >= 0 else c)
    return out


def available(state: str) -> bool:
    """A Home Assistant state with a value: not empty, unknown or unavailable."""
    return state != '' and state != 'unknown' and state != 'unavailable'


def switchable(state: str) -> bool:
    """A light or purifier that its controls act on: on or off (not unavailable or unknown)."""
    return state == 'on' or state == 'off'


def media_active(state: str) -> bool:
    """A media player that play/pause acts on: playing or paused (MEDIA_STATES)."""
    return state == MEDIA_STATES[0] or state == MEDIA_STATES[1]


def state_text(state: str, online: bool) -> str:
    """A device's state in words; without one, "Unavailable", or "Offline" while Home Assistant is away."""
    if available(state):
        return readable(state)
    return UNAVAILABLE if online else OFFLINE


def fan(state: str, speed: float, known: bool, online: bool) -> str:
    """The purifier: "On · 45%" while on at a known speed, otherwise its state in words (state_text)."""
    if state == 'on' and known:
        return readable(state) + SEPARATOR + percent(speed)
    return state_text(state, online)
