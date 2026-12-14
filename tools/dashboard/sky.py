"""The weather drawn into the Home hero's sky (option A of the canvas's Hero x weather study).

The time and the text keep the hero's left column; the sky on the right shows the current condition at the
scene's scale. Each piece is a widget over the hero, shown and coloured by `update_sky`, so one picture
serves every condition: clouds, rain, snow and the bolt are A8 masks recoloured in code; the sun, its halo
and the fog are plain rounded boxes. Coordinates are in the hero (640 x 520); `images/render.py` draws the
masks from the same numbers that place them.
"""
import math
import random

HERO_W = 640

# Clouds like the old hero's: three domes on a rounded base. (cx, top of the base, width)
PUFFS = {'back': (560, 82, 176), 'front': (498, 116, 156), 'far': (608, 274, 66)}

SUN = {'clear': (556, 82, 46), 'part': (578, 70, 40)}  # (cx, cy, r); fog uses the clear sun without its halo
HALO = (556, 82, 78)

# Rain and snow fall right of the text column, beside its longest line and under it.
EDGE = (566, 156, 640, 232)
RIGHT = (462, 232, 640, 320)
BAND = (364, 250, 462, 330)  # snow only: between the text and the hills, clear of the roof
RAIN = (456, 150, 184, 190)  # mask origin and size
SNOW = (356, 150, 284, 196)
STREAK = 16

BOLT = (518, 148, 68, 124)
BOLT_PATH = 'M34 2 L4 66 H28 L12 120 L64 42 H38 L56 2 Z'  # in the bolt's own box

# Fog lies in the valley, in front of the hills and clear of Yoshi. (x, y, width); 18 px tall
FOG = [(0, 360, 80), (360, 344, 280), (400, 390, 240), (0, 410, 80), (380, 440, 200)]


def puff_box(name):
    """Where the cloud's mask sits: (x, y, width, height), cropped at the hero's right edge."""
    cx, cy, w = PUFFS[name]
    k = w / 180
    x, y = math.floor(cx - 90 * k) - 1, math.floor(cy - 64 * k) - 1
    return x, y, min(math.ceil(178 * k) + 3, HERO_W - x), math.ceil(102 * k) + 3


def puff_svg(name):
    cx, cy, w = PUFFS[name]
    x, y, bw, bh = puff_box(name)
    k = w / 180
    cx, cy = cx - x, cy - y
    domes = ''.join(f'<circle cx="{cx + dx * k:.2f}" cy="{cy + dy * k:.2f}" r="{r * k:.2f}"/>'
                    for dx, dy, r in [(-52, 0, 38), (-4, -14, 50), (52, 2, 36)])
    base = f'<rect x="{cx - 90 * k:.2f}" y="{cy:.2f}" width="{180 * k:.2f}" height="{38 * k:.2f}" rx="{19 * k:.2f}"/>'
    return bw, bh, f'<g fill="#000000">{domes}{base}</g>'


def _points(boxes, per_box, seed):
    rnd = random.Random(seed)
    return [(rnd.uniform(x0, x1), rnd.uniform(y0, y1)) for x0, y0, x1, y1 in boxes for _ in range(per_box)]


def rain_svg():
    ox, oy, w, h = RAIN
    d = ' '.join(f'M{x - ox:.0f} {y - oy:.0f} l-{STREAK * 0.3:.0f} {STREAK}' for x, y in _points([EDGE, RIGHT], 18, 3))
    return w, h, f'<path d="{d}" stroke="#000000" stroke-width="3" stroke-linecap="round" fill="none"/>'


def snow_svg():
    ox, oy, w, h = SNOW
    rnd = random.Random(7)
    dots = ''.join(f'<circle cx="{x - ox:.0f}" cy="{y - oy:.0f}" r="{rnd.choice([2, 2.5, 3])}"/>'
                   for x, y in _points([EDGE, RIGHT, BAND], 16, 5))
    return w, h, f'<g fill="#000000">{dots}</g>'


def bolt_svg():
    return BOLT[2], BOLT[3], f'<path d="{BOLT_PATH}" fill="#000000"/>'


MASKS = {'sky_puff_back': lambda: puff_svg('back'), 'sky_puff_front': lambda: puff_svg('front'),
         'sky_puff_far': lambda: puff_svg('far'), 'sky_rain': rain_svg, 'sky_snow': snow_svg, 'sky_bolt': bolt_svg}
