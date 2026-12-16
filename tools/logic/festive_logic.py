"""Festivities' behaviour: which day it is, which layers show, and the motion of fireworks, lanterns, bats and petals.
Written in the subset (subset.py): transpile.py emits it for the firmware (generated/logic/festive_logic.h, which
packages/scene.h applies to its widgets) and for the Android panel. Positions are hero units, as in festive.py.
"""
import math

from dashboard import festive
from . import text_logic as text
from .subset import Array, array, rnd, struct

# Festivities, in festive.NAMES order (the firmware's Fest enum).
NONE: int = festive.NAMES.index('none')
NYE: int = festive.NAMES.index('nye')
NEWYEAR: int = festive.NAMES.index('newyear')
SAOJOAO: int = festive.NAMES.index('saojoao')
EASTER: int = festive.NAMES.index('easter')
HALLOWEEN: int = festive.NAMES.index('halloween')
BONFIRE: int = festive.NAMES.index('bonfire')
VALENTINE: int = festive.NAMES.index('valentine')
BIRTHDAY: int = festive.NAMES.index('birthday')
ANNIVERSARY: int = festive.NAMES.index('anniversary')

FESTIVITIES: int = len(festive.NAMES)
FEST_NAMES: Array[str, FESTIVITIES] = festive.NAMES

# The festive layers: layers() sets bit i for LAYER_NAMES[i], the widgets fest_<name> on Tab5 and saver.py's layers on
# the Tab M8. The first SKY_LAYERS are in the sky, behind the landscape; the rest in front of it.
_LAYERS = ['fireworks', 'lanterns', 'bats', 'saojoao', 'easter', 'halloween', 'bonfire', 'valentine', 'newyear',
           'confetti', 'birthday', 'petals']
LAYERS: int = len(_LAYERS)
LAYER_NAMES: Array[str, LAYERS] = _LAYERS
SKY_LAYERS: int = 3
L_FIREWORKS: int = 1 << _LAYERS.index('fireworks')
L_LANTERNS: int = 1 << _LAYERS.index('lanterns')
L_BATS: int = 1 << _LAYERS.index('bats')
L_SAOJOAO: int = 1 << _LAYERS.index('saojoao')
L_EASTER: int = 1 << _LAYERS.index('easter')
L_HALLOWEEN: int = 1 << _LAYERS.index('halloween')
L_BONFIRE: int = 1 << _LAYERS.index('bonfire')
L_VALENTINE: int = 1 << _LAYERS.index('valentine')
L_NEWYEAR: int = 1 << _LAYERS.index('newyear')
L_CONFETTI: int = 1 << _LAYERS.index('confetti')
L_BIRTHDAY: int = 1 << _LAYERS.index('birthday')
L_PETALS: int = 1 << _LAYERS.index('petals')

TICK_MS: int = festive.TICK_MS  # the motion's tick
TWINKLE_MS: int = 800           # the Christmas lights swap their two sets this often
BULB_DIM: int = 110             # 0-255: a bulb of the set that is off
BURSTS: int = festive.FIREWORKS
BURST_LIFE: int = 18  # ticks
BURST_R: int = festive.BURST_R
SPARKS: int = festive.SPARKS
SPARK: int = festive.SPARK  # a spark's size
SPARK_FALL: int = festive.SPARK_FALL
ZONES: int = len(festive.BURST_ZONES)
BURST_ZONES: Array[int, 2, ZONES, 4] = [festive.burst_zones(st) for st in festive.sky.STAGES]  # [view][zone]
COLOURS: int = len(festive.FIREWORK_COLOURS)
FIREWORK_COLOURS: Array[int, COLOURS] = festive.FIREWORK_COLOURS
LANTERNS: int = festive.LANTERNS
LANTERN_RISE_LOW: int = festive.LANTERN_RISE[0]
LANTERN_RISE_HIGH: int = festive.LANTERN_RISE[1]
BATS: int = festive.BATS
PETALS: int = festive.PETALS
ANNIVERSARY_TICKS: int = festive.ANNIVERSARY_TICKS
DRIFTS: int = max(festive.LANTERNS, festive.BATS, festive.PETALS)  # room for the most of them


# ------------------------------------------------------------------ the calendar
def is_easter(y: int, m: int, d: int) -> bool:
    """Easter Sunday by the anonymous Gregorian algorithm, and the Monday after."""
    a: int = y % 19
    b: int = y // 100
    c: int = y % 100
    h: int = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    l: int = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    q: int = (a + 11 * h + 22 * l) // 451
    em: int = (h + l - 7 * q + 114) // 31
    ed: int = (h + l - 7 * q + 114) % 31 + 1
    if m == em and d == ed:
        return True
    if em == 3 and ed == 31:
        return m == 4 and d == 1
    return m == em and d == ed + 1


def festivity_on(y: int, m: int, d: int, celebration: int) -> int:
    """The day's festivity. `celebration`: the household's that day (BIRTHDAY or ANNIVERSARY), which wins, or NONE."""
    if celebration != NONE:
        return celebration
    if m == 12 and d == 31:
        return NYE
    if m == 1 and d == 1:
        return NEWYEAR
    if m == 6 and (d == 23 or d == 24):
        return SAOJOAO
    if is_easter(y, m, d):
        return EASTER
    if m == 10 and d == 31:
        return HALLOWEEN
    if m == 11 and d == 5:
        return BONFIRE
    if m == 2 and d == 14:
        return VALENTINE
    return NONE


def bulb_opa(bulb: int, phase: bool) -> int:
    """A Christmas bulb's opacity, 0-255: the even bulbs light in one phase, the odd in the other."""
    return 255 if (bulb % 2 == 0) == phase else BULB_DIM


def xmas_on(m: int, d: int) -> bool:
    """The Christmas lights: all December until the 30th."""
    return m == 12 and d <= 30


def layers(fest: int, night: bool) -> int:
    """The festive layers that show (L_ bits): the sky's after dark, the land's all day."""
    out: int = 0
    if night and (fest == NYE or fest == NEWYEAR or fest == BONFIRE):
        out = out | L_FIREWORKS
    if night and fest == SAOJOAO:
        out = out | L_LANTERNS
    if night and fest == HALLOWEEN:
        out = out | L_BATS
    if fest == SAOJOAO:
        out = out | L_SAOJOAO
    if fest == EASTER:
        out = out | L_EASTER
    if fest == HALLOWEEN:
        out = out | L_HALLOWEEN
    if night and fest == BONFIRE:
        out = out | L_BONFIRE
    if fest == VALENTINE or fest == ANNIVERSARY:
        out = out | L_VALENTINE
    if fest == NEWYEAR:
        out = out | L_NEWYEAR
    if fest == NEWYEAR or fest == BIRTHDAY:
        out = out | L_CONFETTI
    if fest == BIRTHDAY:
        out = out | L_BIRTHDAY
    if fest == ANNIVERSARY:
        out = out | L_PETALS
    return out


# ------------------------------------------------------------------ the household's celebrations
# Their dates are personal, so they are not in the repository: Tab5's `celebrations` secret (secrets.yaml) lists them
# as "birthday 2020-03-14 Rex; anniversary 2015-09-05 Wedding". Both panels read it with parse_celebrations; `year` is
# of the birth or the wedding, and `key`, the name in lower case with _ for anything else, is what the debug override
# takes, as it takes a festivity's name.
CELEBRATIONS: int = 16
DIGITS: str = '0123456789'
LETTERS: str = 'abcdefghijklmnopqrstuvwxyz'
BIRTHDAY_SIGN: str = 'Birthday'  # the sign for a birthday set by debug: nobody's


@struct
class Celebrations:
    count: int = 0
    month: Array[int, CELEBRATIONS] = array(CELEBRATIONS, int)
    day: Array[int, CELEBRATIONS] = array(CELEBRATIONS, int)
    year: Array[int, CELEBRATIONS] = array(CELEBRATIONS, int)
    kind: Array[int, CELEBRATIONS] = array(CELEBRATIONS, int)  # BIRTHDAY or ANNIVERSARY
    name: Array[str, CELEBRATIONS] = array(CELEBRATIONS, str)
    key: Array[str, CELEBRATIONS] = array(CELEBRATIONS, str)
    skipped: int = 0         # entries that could not be read, or past CELEBRATIONS
    bad: str = ''            # the first of them, for the host to log
    fest_override: int = -1  # debug: a festivity, and the celebration it is, or -1 to follow the calendar
    celebration_override: int = -1
    # today, from today()
    fest: int = 0
    celebration: int = -1


def blank(c: str) -> bool:
    return c == ' '


def trim(s: str) -> str:
    """Without the spaces at either end."""
    start: int = 0
    end: int = len(s)
    while start < end and blank(s[start:start + 1]):
        start += 1
    while end > start and blank(s[end - 1:end]):
        end -= 1
    return s[start:end]


def word_end(s: str) -> int:
    """Where the first word of `s` ends: at a space, or the end."""
    for i in range(len(s)):
        if blank(s[i:i + 1]):
            return i
    return len(s)


def number(s: str) -> int:
    """A whole number of up to six digits, or -1."""
    if len(s) == 0 or len(s) > 6:
        return -1
    out: int = 0
    for i in range(len(s)):
        k: int = DIGITS.find(s[i:i + 1])
        if k < 0:
            return -1
        out = out * 10 + k
    return out


def key_of(name: str) -> str:
    """The name in lower case, a run of anything but ASCII letters and digits as one _, none at either end."""
    out: str = ''
    gap: bool = False
    low: str = text.lower(name)
    for i in range(len(low)):
        ch: str = low[i:i + 1]
        if LETTERS.find(ch) >= 0 or DIGITS.find(ch) >= 0:
            if gap and out != '':
                out = out + '_'
            out = out + ch
            gap = False
        else:
            gap = True
    return out


def add_celebration(c: Celebrations, entry: str) -> bool:
    """One entry, "birthday 2020-03-14 Rex": false when it cannot be read or there is no room."""
    kind: str = entry[:word_end(entry)]
    rest: str = trim(entry[len(kind):])
    date: str = rest[:word_end(rest)]
    name: str = trim(rest[len(date):])
    first: int = date.find('-')
    second: int = date.find('-', first + 1) if first >= 0 else -1
    if first < 0 or second < 0 or name == '' or c.count >= CELEBRATIONS:
        return False
    year: int = number(date[:first])
    month: int = number(date[first + 1:second])
    day: int = number(date[second + 1:])
    fest: int = BIRTHDAY if kind == 'birthday' else ANNIVERSARY if kind == 'anniversary' else NONE
    if fest == NONE or year < 0 or month < 1 or month > 12 or day < 1 or day > 31:
        return False
    i: int = c.count
    c.month[i] = month
    c.day[i] = day
    c.year[i] = year
    c.kind[i] = fest
    c.name[i] = name
    c.key[i] = key_of(name)
    c.count += 1
    return True


def parse_celebrations(c: Celebrations, secret: str) -> None:
    """The `celebrations` secret, entries apart by ;. What cannot be read is skipped and counted."""
    c.count = 0
    c.skipped = 0
    c.bad = ''
    start: int = 0
    while start <= len(secret):
        end: int = secret.find(';', start)
        if end < 0:
            end = len(secret)
        entry: str = trim(secret[start:end])
        start = end + 1
        if entry != '' and not add_celebration(c, entry):
            if c.skipped == 0:
                c.bad = entry
            c.skipped += 1


def celebration_on(c: Celebrations, m: int, d: int) -> int:
    """The household's celebration on a date (the first listed), or -1."""
    for i in range(c.count):
        if c.month[i] == m and c.day[i] == d:
            return i
    return -1


def override(c: Celebrations, name: str) -> None:
    """Debug: a festivity's name or a celebration's key shows that day; anything else follows the calendar again.
    "birthday" and "anniversary" alone name nobody: the birthday sign then reads "Birthday"."""
    c.fest_override = -1
    c.celebration_override = -1
    for i in range(c.count):
        if name == c.key[i]:
            c.fest_override = c.kind[i]
            c.celebration_override = i
            return
    for i in range(FESTIVITIES):
        if name == FEST_NAMES[i]:
            c.fest_override = i


def today(c: Celebrations, valid: bool, y: int, m: int, d: int) -> None:
    """Today's festivity and celebration (c.fest, c.celebration): the debug override's, a celebration, which wins
    over a festivity on the same day, or the calendar's. `valid`: the date is known."""
    if c.fest_override >= 0:
        c.fest = c.fest_override
        c.celebration = c.celebration_override
        return
    c.celebration = celebration_on(c, m, d) if valid else -1
    c.fest = NONE
    if valid:
        c.fest = festivity_on(y, m, d, c.kind[c.celebration] if c.celebration >= 0 else NONE)


def birthday_sign(c: Celebrations, valid: bool, y: int) -> str:
    """The birthday sign for today's celebration: the name, and the age when the year is known."""
    if c.celebration < 0:
        return BIRTHDAY_SIGN
    age: int = y - c.year[c.celebration] if valid else 0
    return c.name[c.celebration] + ' ' + str(age) if age > 0 else c.name[c.celebration]


# ------------------------------------------------------------------ fireworks
@struct
class Burst:
    age: int = 0
    wait: int = 0
    live: bool = False
    colour: int = 0
    spin: float = 0.0
    x: float = 0.0  # the centre, hero units
    y: float = 0.0


@struct
class Fireworks:
    slots: int = 0  # how many bursts may be in the air
    pause: int = 40  # how long a slot rests between bursts, ticks
    bursts: Array[Burst, BURSTS] = array(BURSTS, Burst)


def firework_rate(f: Fireworks, fest: int, minute: int, debug: bool) -> None:
    """Sparse on New Year's Eve from 21:00, a volley from 23:55 to 00:10, sparse again until 00:30; Bonfire Night
    until 23:00; three while debugging. `minute`: of the day, local."""
    f.slots = 0
    f.pause = 40
    if debug:
        f.slots = 3
    elif fest == NYE and minute >= 23 * 60 + 55:
        f.slots = BURSTS
        f.pause = 6
    elif fest == NYE and minute >= 21 * 60:
        f.slots = 2
    elif fest == NEWYEAR and minute < 10:
        f.slots = BURSTS
        f.pause = 6
    elif fest == NEWYEAR and minute < 30:
        f.slots = 2
    elif fest == BONFIRE and minute < 23 * 60:
        f.slots = 3


def fireworks_tick(f: Fireworks, view: int) -> None:
    """Every 80 ms: each burst ages and fades; a free slot waits, then bursts somewhere in the view's zones."""
    for i in range(BURSTS):
        b: Burst = f.bursts[i]
        if b.live:
            b.age += 1
            if b.age >= BURST_LIFE:
                b.live = False
                b.wait = f.pause // 2 + rnd(f.pause)
        elif i < f.slots:
            b.wait -= 1
            if b.wait <= 0:
                z: int = rnd(ZONES)
                x0: int = BURST_ZONES[view][z][0]
                y0: int = BURST_ZONES[view][z][1]
                b.x = float(x0 + rnd(BURST_ZONES[view][z][2] - x0))
                b.y = float(y0 + rnd(BURST_ZONES[view][z][3] - y0))
                b.age = 0
                b.wait = 0
                b.live = True
                b.colour = FIREWORK_COLOURS[rnd(COLOURS)]
                b.spin = float(rnd(628)) / 100


def burst_radius(age: int) -> float:
    """How far the sparks are from the centre, hero units: fast, then slowing."""
    t: float = float(age) / BURST_LIFE
    return BURST_R * (1 - (1 - t) * (1 - t))


def burst_fall(age: int) -> float:
    """How far the sparks have dropped, hero units."""
    t: float = float(age) / BURST_LIFE
    return SPARK_FALL * t * t


def burst_opacity(age: int) -> int:
    """0-255: full, then fading over the last 45 %."""
    t: float = float(age) / BURST_LIFE
    if t < 0.55:
        return 255
    return int(255 * (1 - t) / 0.45)


def spark_angle(b: Burst, k: int) -> float:
    return 6.2832 * k / SPARKS + b.spin


# ------------------------------------------------------------------ lanterns, bats, petals
@struct
class Drift:
    """Things drifting across the sky or the scene: where each is (x, y) and where it shows (sx, sy), hero units."""
    tick: int = 0
    started: bool = False
    x: Array[float, DRIFTS] = array(DRIFTS)
    y: Array[float, DRIFTS] = array(DRIFTS)
    sx: Array[float, DRIFTS] = array(DRIFTS)
    sy: Array[float, DRIFTS] = array(DRIFTS)


def lanterns_tick(m: Drift, width: int) -> None:
    """Rising slowly behind the hills, swaying; back to the hills past the top. `width`: the view's, hero units."""
    m.tick += 1
    for i in range(LANTERNS):
        if not m.started:
            m.x[i] = float(40 + rnd(width - 80))
            m.y[i] = float(20 + rnd(330))
        m.y[i] -= 0.35
        if m.y[i] < -30:
            m.x[i] = float(40 + rnd(width - 80))
            m.y[i] = float(LANTERN_RISE_LOW + rnd(LANTERN_RISE_HIGH - LANTERN_RISE_LOW))
        m.sx[i] = m.x[i] + 6 * math.sin(m.tick * 0.02 + i)
        m.sy[i] = m.y[i]
    m.started = True


def bats_tick(m: Drift, width: int) -> None:
    """Crossing right to left at random heights, bobbing. y holds each bat's height."""
    m.tick += 1
    for i in range(BATS):
        if not m.started:
            m.x[i] = float(width + 60 + 170 * i)
            m.y[i] = float(30 + rnd(170))
        m.x[i] -= 2.2
        if m.x[i] < -40:
            m.x[i] = float(width + 20 + rnd(300))
            m.y[i] = float(30 + rnd(170))
        m.sx[i] = m.x[i]
        m.sy[i] = m.y[i] + 8 * math.sin(m.tick * 0.12 + i * 2)
    m.started = True


def petals_tick(m: Drift, width: int) -> None:
    """Every ANNIVERSARY_TICKS ticks: drifting down and to the left, fluttering; back to the top past the grass."""
    m.tick += 1
    for i in range(PETALS):
        if not m.started:
            m.x[i] = float(rnd(width + 120))
            m.y[i] = float(rnd(500))
        m.y[i] += (0.9 + 0.1 * (i % 4)) * ANNIVERSARY_TICKS
        m.x[i] -= 0.5 * ANNIVERSARY_TICKS
        if m.y[i] > 515:
            m.x[i] = float(40 + rnd(width + 80))
            m.y[i] = -10.0
        m.sx[i] = m.x[i] + 7 * math.sin(m.tick * 0.07 * ANNIVERSARY_TICKS + i * 1.7)
        m.sy[i] = m.y[i]
    m.started = True
