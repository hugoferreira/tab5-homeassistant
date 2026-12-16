"""Festivities on the Home hero, each shown on its days by update_festivity (dashboard-state.yaml):

- New Year's Eve (31 Dec): Yoshi's party hat; fireworks after dark, sparse from 21:00, a volley from 23:55.
- New Year's Day (1 Jan): the party hat, confetti on the grass and a sign with the year; fireworks until 00:30.
- São João (23-24 Jun): bunting from the chimney to the front pines; paper lanterns rising behind the hills at night.
- Easter (Sunday and Monday): coloured eggs hidden in the grass.
- Halloween (31 Oct): a pumpkin by the door (lit at night), orange windows, bats across the night sky, a witch's hat.
- Bonfire Night (5 Nov): a bonfire on the hill and fireworks, from dusk to 23:00.
- Valentine's Day (14 Feb): hearts in the windows.
- A birthday (secrets.yaml, `celebrations`): Yoshi's party hat, balloons by the house, confetti and a sign with the
  name and age.
- A wedding anniversary (the same list): Yoshi runs to and fro with a bouquet, petals drift down, hearts in the windows.

Coordinates are in the hero (640 x 520), like sky.py; what depends on the stage's width (sky.Stage) takes the stage. images/render.py draws the masks and sprites listed at
the bottom; the rest are LVGL boxes and lines. Sky pieces (fireworks, lanterns, bats) sit behind the landscape.
"""
import math

from . import sky

# In this order in the firmware's Fest enum (dashboard-scene.h, generated), and the names debug_festivity takes.
# The last two are the household's celebrations, listed in secrets.yaml and read at boot (scene.h).
NAMES = ['none', 'nye', 'newyear', 'saojoao', 'easter', 'halloween', 'bonfire', 'valentine', 'birthday', 'anniversary']
HATS = {'nye': 'party', 'newyear': 'party', 'halloween': 'witch', 'birthday': 'party'}  # Yoshi's hat on those days
WALL = {'day': 0xFFFEFA, 'night': 0xCFC9B4}  # the house's wall, for the bars of Halloween's orange windows

# ------------------------------------------------------------------ fireworks (behind the landscape)
FIREWORKS = 6          # burst slots; the volley uses all of them, an ordinary night two or three
SPARKS = 12
SPARK = 4
SPARK_FALL = 10       # how far the sparks drop as a burst fades
BURST_R = 40           # final radius of a burst, px
BURST_ZONES = [(440, 36, 620, 220), (60, 250, 620, 320)]  # clear of the clock and the text


def burst_zones(st):  # as far right as the stage goes
    return [(x0, y0, st.right - 20 if x1 == 620 else x1, y1) for x0, y0, x1, y1 in BURST_ZONES]
FIREWORK_COLOURS = [0xF0C75E, 0xE5484D, 0x4C8DD6, 0x46A758, 0xE38FD8, 0xFFFEFA]

# ------------------------------------------------------------------ São João
BUNTING_COLOURS = [0xE5484D, 0x46A758, 0xF0C75E, 0x4C8DD6, 0xFFFEFA]
FLAG = (10, 12)        # a triangle hanging from the wire
FLAG_STEP = 14
LANTERNS = 7
LANTERN = (16, 22)     # the sprite, glow included
LANTERN_RISE = (300, 352)  # they start behind the hills, between these heights


def _sag(a, b, sag, steps):
    """Points of a wire hung from a to b, sagging `sag` px at the middle."""
    (x0, y0), (x1, y1) = a, b
    return [(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + sag * 4 * t * (1 - t)) for t in (k / steps for k in range(steps + 1))]


def bunting():
    """(wires, flags): wires as point lists, flags as (x, y, colour) of each triangle's top-left corner."""
    chimney = (sky.CHIMNEY_CAP[0] + sky.CHIMNEY_CAP[2] - 4, sky.CHIMNEY_CAP[1] + 6)
    near, far = sky.MID_PINES
    tip = lambda x, base, w, h: (x, base - h + 24)
    wires = [_sag(chimney, tip(*near), 26, 24), _sag(tip(*near), tip(*far), 10, 8)]
    flags = []
    for wire in wires:
        length = sum(math.dist(p, q) for p, q in zip(wire, wire[1:]))
        n = int(length // FLAG_STEP)
        for k in range(1, n):
            target, walked = k * FLAG_STEP, 0.0
            for p, q in zip(wire, wire[1:]):
                d = math.dist(p, q)
                if walked + d >= target:
                    t = (target - walked) / d
                    x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                    flags.append((round(x - FLAG[0] / 2), round(y), BUNTING_COLOURS[len(flags) % len(BUNTING_COLOURS)]))
                    break
                walked += d
    return [[(round(x), round(y)) for x, y in w] for w in wires], flags


# ------------------------------------------------------------------ Easter
EGGS = [(452, 468), (500, 490), (562, 478), (606, 500), (382, 496), (118, 498)]
FULL_EGGS = [(836, 486), (888, 476)]  # full screen: two more by the far pines
EGG = (14, 18)
EGG_COLOURS = [0xF2A7C3, 0x9FD3E6, 0xF7DD72, 0xA8D98A, 0xC6A7F0, 0xF4B183]

# ------------------------------------------------------------------ Halloween
PUMPKIN = (34, 30)
PUMPKIN_AT = (126, 446)          # left of the door, on the ground line (474)
WINDOWS = [(114, 384), (264, 384)]  # the house's two windows, 42 px square, bars at their middle
WINDOW = 42
BATS = 3
BAT = (28, 14)

# ------------------------------------------------------------------ Bonfire Night
BONFIRE = (44, 48)
BONFIRE_AT = (396, 430)

# ------------------------------------------------------------------ New Year's Day
CONFETTI_COLOURS = [0xF0C75E, 0xE5484D, 0x4C8DD6, 0x46A758, 0xE38FD8]


def eggs(st):
    return EGGS + (FULL_EGGS if st.w > sky.HERO_W else [])


def confetti(st):
    """(x, y, w, h, colour) pieces lying on the grass, clear of Yoshi, the path and the pond."""
    import random
    rnd = random.Random(2027)
    out = []
    pond = sky.POND
    while len(out) < round(34 * st.w / sky.HERO_W):
        x, y = rnd.uniform(10, st.right - 10), rnd.uniform(452, 508)
        if 150 < x < 380 or (abs(x - pond[0]) < pond[2] + 6 and y > pond[1] - pond[3] - 6):  # the path, Yoshi, the pond
            continue
        w, h = rnd.choice([(5, 3), (3, 5), (4, 4)])
        out.append((round(x), round(y), w, h, CONFETTI_COLOURS[len(out) % len(CONFETTI_COLOURS)]))
    return out


SIGN = (176, 340, 68, 30)   # a little board above the door with the year

# ------------------------------------------------------------------ Valentine's Day
HEART = (22, 20)

# ------------------------------------------------------------------ birthdays
BALLOONS = (72, 140)
BALLOONS_AT = (12, 334)       # left of the house, the strings tied at the ground line (474)
BIRTHDAY_SIGN = (146, 340, 128, 30)  # wider than the year's: a name and an age, centred on the door
BIRTHDAY_SIGN_COLOUR = 0x4C8DD6

# ------------------------------------------------------------------ the wedding anniversary
PETALS = 8             # drifting down over the whole scene, in front of the land
PETAL = (13, 9)
PETAL_COLOURS = [0xF2A9BA, 0xFFFEFA, 0xEE9DB2]
RUN = (110, 500)       # Yoshi runs between these x (the frame's left edge), clear of the pond full screen
RUN_STEP = 20          # hero units a step: about a quarter of his stride per frame, so the feet keep pace with the ground
# The scene's motion ticks every TICK_MS (scene.yaml's interval, Festive.java's timer). The anniversary moves petals,
# Yoshi and his gallop's frame together, one step every ANNIVERSARY_TICKS ticks, so the screen redraws once a step:
# moving each on its own timer redrew most of the screen 12-14 times a second (60-73 % CPU).
TICK_MS = 80
ANNIVERSARY_TICKS = 2

# ------------------------------------------------------------------ Yoshi's hats
HAT = (22, 28)


# ------------------------------------------------------------------ pictures (render.py)
def flag_svg():
    w, h = FLAG
    return w, h, f'<path d="M0 0 H{w} L{w / 2} {h} Z" fill="#000000"/>'


def heart_svg():
    w, h = HEART
    return w, h, ('<path d="M11 19 C4 13.5 1 10 1 6.2 C1 3 3.5 1 6.3 1 C8.4 1 10 2.2 11 4 C12 2.2 13.6 1 15.7 1 '
                  'C18.5 1 21 3 21 6.2 C21 10 18 13.5 11 19 Z" fill="#000000"/>')


def petal_svg():
    w, h = PETAL
    return w, h, '<path d="M1 4 C2 0.5 7 0 9.5 2.5 C8 6 4 7 1 4 Z" fill="#000000" transform="scale(1.3)"/>'


def balloons_svg():
    w, h = BALLOONS
    knot = (30, 115)

    def balloon(cx, cy, fill, shine):
        return (f'<path d="M{knot[0]} {knot[1]} Q{(cx + knot[0]) / 2 + 4} {cy + 50} {cx} {cy + 19}" fill="none" '
                'stroke="#F3EFE2" stroke-width="0.9" opacity="0.8"/>'
                f'<path d="M{cx - 2.5} {cy + 21} L{cx + 2.5} {cy + 21} L{cx} {cy + 17.5} Z" fill="{fill}"/>'
                f'<ellipse cx="{cx}" cy="{cy}" rx="14" ry="18" fill="{fill}"/>'
                f'<ellipse cx="{cx - 5}" cy="{cy - 7}" rx="3.2" ry="5.5" fill="{shine}" opacity="0.55" '
                f'transform="rotate(25 {cx - 5} {cy - 7})"/>')
    body = balloon(15, 36, '#4C8DD6', '#CFE2F7') + balloon(45, 30, '#F0C75E', '#FFF4CC') + balloon(29, 19, '#E5484D', '#FAD0D1')
    return w, h, f'<g transform="scale(1.2)">{body}</g>'  # drawn on a 60 x 116 grid


def bat_svg(frame):
    w, h = BAT
    wing = ['M14 7 C10 1 5 1 1 4 C4 5 5 7 4 10 C7 8 9 9 10 11 C11 9 12 8 14 9',
            'M14 7 C10 10 5 12 1 12 C4 10 5 9 5 7 C8 8 10 8 11 7 C12 7 13 7 14 8'][frame]
    mirror = f'<g transform="translate({w} 0) scale(-1 1)"><path d="{wing}" fill="#000000"/></g>'
    return w, h, f'<path d="{wing}" fill="#000000"/>{mirror}<ellipse cx="14" cy="8" rx="2.6" ry="3.4" fill="#000000"/>'


def lantern_svg():
    w, h = LANTERN
    return w, h, (f'<ellipse cx="{w / 2}" cy="{h / 2}" rx="{w / 2}" ry="{h / 2}" fill="#F0A040" opacity="0.28"/>'
                  '<path d="M4 6 Q8 2 12 6 L11 16 Q8 18 5 16 Z" fill="#F08A2E"/>'
                  '<path d="M6 7 Q8 5 10 7 L9.5 14 Q8 15 6.5 14 Z" fill="#FFD27A"/>'
                  '<rect x="6" y="16" width="4" height="2" rx="1" fill="#7A3E12"/>')


def pumpkin_svg(lit):
    w, h = PUMPKIN
    face = '#FFD27A' if lit else '#4A2A0E'
    return w, h, ('<rect x="15.5" y="1" width="3.5" height="6" rx="1.5" fill="#4E6B2E"/>'
                  '<ellipse cx="9" cy="18" rx="8.5" ry="10.5" fill="#D86A1E"/>'
                  '<ellipse cx="25" cy="18" rx="8.5" ry="10.5" fill="#D86A1E"/>'
                  '<ellipse cx="17" cy="18" rx="10" ry="11.5" fill="#EE7F2A"/>'
                  f'<path d="M9 14 L13 17 L9 18 Z M25 14 L21 17 L25 18 Z" fill="{face}"/>'
                  f'<path d="M9 21 Q17 28 25 21 L22 22 L20.5 24 L18.5 22.5 L17 24.5 L15.5 22.5 L13.5 24 L12 22 Z" fill="{face}"/>')


def bonfire_svg(frame):
    w, h = BONFIRE
    tall = [0, 3][frame]
    return w, h, (f'<path d="M22 {4 + tall} C30 14 36 20 34 30 C33 38 27 42 22 42 C16 42 10 38 10 30 C9 22 16 16 22 {4 + tall} Z" fill="#E5571E"/>'
                  f'<path d="M22 {14 + tall} C27 21 30 26 29 32 C28 37 25 40 22 40 C19 40 15 37 15 32 C15 27 18 22 22 {14 + tall} Z" fill="#F0A040"/>'
                  f'<path d="M22 {24 + tall} C25 28 26 31 25.5 34 C25 37 23.5 38.5 22 38.5 C20.5 38.5 18.5 37 18.5 34 C18.5 31 20 28 22 {24 + tall} Z" fill="#FFD27A"/>'
                  '<rect x="6" y="40" width="32" height="5" rx="2.5" fill="#5A3A1E" transform="rotate(-10 22 42)"/>'
                  '<rect x="6" y="40" width="32" height="5" rx="2.5" fill="#6B4626" transform="rotate(12 22 42)"/>')


def party_hat_svg():
    w, h = HAT
    return w, h, ('<path d="M2 27 L11 4 L20 27 Z" fill="#4C8DD6"/>'
                  '<path d="M5.5 18 L16.5 18 L18 22 L4 22 Z M8.6 10 L13.4 10 L14.8 14 L7.2 14 Z" fill="#F0C75E"/>'
                  '<circle cx="11" cy="4" r="3.2" fill="#E5484D"/>')


def witch_hat_svg():
    w, h = HAT
    return w, h, ('<ellipse cx="11" cy="25" rx="11" ry="3" fill="#1C1A24"/>'
                  '<path d="M4 25 L9 8 C10 4 13 1 18 2 C15 4 14 7 15 10 L18 25 Z" fill="#26222F"/>'
                  '<path d="M6.5 19 L16.4 19 L17.3 22 L5.6 22 Z" fill="#EE7F2A"/>')


MASKS = {'fest_flag': flag_svg, 'fest_heart': heart_svg, 'fest_petal': petal_svg,
         'fest_bat_0': lambda: bat_svg(0), 'fest_bat_1': lambda: bat_svg(1)}
SPRITES = {'fest_lantern': lantern_svg, 'fest_pumpkin': lambda: pumpkin_svg(False),
           'fest_pumpkin_lit': lambda: pumpkin_svg(True), 'fest_bonfire_0': lambda: bonfire_svg(0),
           'fest_bonfire_1': lambda: bonfire_svg(1), 'fest_hat_party': party_hat_svg, 'fest_hat_witch': witch_hat_svg,
           'fest_balloons': balloons_svg}
