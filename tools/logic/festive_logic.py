"""Festivities' behaviour: which day it is, which layers show, and the motion of fireworks, lanterns, bats and petals.
Written in the subset (subset.py): transpile.py emits it for the firmware (generated/logic/festive_logic.h, which
packages/scene.h applies to its widgets) and for the Android panel. Positions are hero units, as in festive.py.
"""
import math

from dashboard import festive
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

# The festive layers, as bits of layers().
L_FIREWORKS: int = 1
L_LANTERNS: int = 2
L_BATS: int = 4
L_SAOJOAO: int = 8
L_EASTER: int = 16
L_HALLOWEEN: int = 32
L_BONFIRE: int = 64
L_VALENTINE: int = 128
L_NEWYEAR: int = 256
L_CONFETTI: int = 512
L_BIRTHDAY: int = 1024
L_PETALS: int = 2048

BURSTS: int = festive.FIREWORKS
BURST_LIFE: int = 18  # ticks of 80 ms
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
