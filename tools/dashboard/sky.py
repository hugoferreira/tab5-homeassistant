"""The weather drawn into the Home hero's sky (option A of the canvas's Hero x weather study).

The time and the text keep the hero's left column; the sky on the right shows the current condition at the
scene's scale. Each piece is a widget over the hero, shown and coloured by `update_sky`, so one picture
serves every condition: clouds, rain, snow, the bolt and the snow on the roof and pines are A8 masks
recoloured in code; the sun, its halo, the fog, the puddles and the cover over the stars are plain boxes. Coordinates are in the hero (640 x 520); `images/render.py` draws the
masks from the same numbers that place them.
"""
import math
import random

HERO_W = 640

# Pines: far ones small on the back hill, the others on the front hill behind the house: (x, base, half width, height).
FAR_PINES = [(30, 368, 10, 36), (404, 382, 10, 36), (436, 382, 8, 28), (606, 348, 10, 38)]
MID_PINES = [(520, 444, 26, 128), (588, 428, 20, 100)]
PINES = FAR_PINES + MID_PINES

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


# A cloudy night hides the stars (drawn at y <= 302 in the night hero) under sky-coloured boxes, down to y 304, above
# the tallest pine (y 310). The roof and the chimney rise above that line, so around them the cover is a mask that
# stops just clear of the roof's dark edge: STAR_ROOF (x, y, width, height); above it plain boxes.
STAR_COVER = 304
STAR_ROOF = (60, 226, 300, 78)
NIGHT_SKY = 0x13233A

# Snow on the roof (the house is drawn at 3x from (90, 222)): the ridge line's centre and the chimney's cap.
RIDGE = [(72, 372), (210, 252), (348, 372)]
CHIMNEY_CAP = (255, 268, 45, 12)
ROOF_SNOW = (44, 228, 328, 172)  # mask origin and size

# Puddles on the ground near the pines while it rains: (x, y, width, height).
PUDDLES = [(452, 476, 76, 15), (546, 466, 58, 13), (596, 490, 42, 11), (396, 498, 50, 11)]


def roof_snow_svg():
    ox, oy, w, h = ROOF_SNOW
    pts = [(x - ox, y - oy) for x, y in RIDGE]
    line = ' L'.join(f'{x} {y}' for x, y in pts)
    (lx, ly), (ax, ay), (rx, ry) = pts
    # Keep only what lies above the ridge's centre line, 4 px down: the roof's dark edge shows under the snow.
    clip = f'{lx - 15} {ly + 17} {ax} {ay + 4} {rx + 15} {ry + 17} {rx + 15} 0 {lx - 15} 0'
    lumps = []
    for (x0, y0), (x1, y1) in [(pts[0], pts[1]), (pts[1], pts[2])]:
        for k in range(1, 8):  # scallops hanging over the roof's edge, the dark edge showing between them
            t = k / 8
            lumps.append(f'<circle cx="{x0 + (x1 - x0) * t:.1f}" cy="{y0 + (y1 - y0) * t + 3:.1f}" r="{6 + (k % 3 == 1)}"/>')
    cx, cy, cw, ch = CHIMNEY_CAP
    return w, h, (f'<clipPath id="roof"><polygon points="{clip}"/></clipPath><g fill="#000000">'
                  f'<path d="M{line}" stroke="#000000" stroke-width="30" stroke-linejoin="round" stroke-linecap="round" '
                  f'fill="none" clip-path="url(#roof)"/>{"".join(lumps)}'
                  f'<rect x="{cx - ox}" y="{cy - oy}" width="{cw}" height="{ch}" rx="{ch / 2}"/></g>')


def pine_snow_box(i):
    x, base, w, h = PINES[i]
    return x - w, base - h - 2, 2 * w, round(h * 0.72) + 4


def pine_snow_svg(i):
    """A cap on the tip and a band lower down, both with scalloped lower edges."""
    x, base, w, h = PINES[i]
    ox, oy, bw, bh = pine_snow_box(i)
    x, top = x - ox, base - h - oy
    a, y1 = w * 0.4, top + h * 0.4
    b, y2 = w * 0.66, top + h * 0.66
    cap = (f'M{x} {top - 1} L{x + a:.1f} {y1:.1f} Q{x + a / 2:.1f} {y1 + h * 0.1:.1f} {x} {y1 - h * 0.01:.1f} '
           f'Q{x - a / 2:.1f} {y1 + h * 0.1:.1f} {x - a:.1f} {y1:.1f} Z')
    band = (f'M{x - b * 0.86:.1f} {y2 - h * 0.08:.1f} L{x + b * 0.86:.1f} {y2 - h * 0.08:.1f} L{x + b:.1f} {y2:.1f} '
            f'Q{x + b / 2:.1f} {y2 + h * 0.08:.1f} {x} {y2:.1f} Q{x - b / 2:.1f} {y2 + h * 0.08:.1f} {x - b:.1f} {y2:.1f} Z')
    return bw, bh, f'<path d="{cap}{" " + band if h > 60 else ""}" fill="#000000"/>'  # small pines: the cap alone


def star_roof_svg():
    """The sky around the roof's peak and the chimney, down to STAR_COVER: one polygon traced round them."""
    ox, oy, w, h = STAR_ROOF
    (lx, ly), (ax, ay), (rx, ry) = RIDGE
    k = (ly - ay) / (ax - lx)  # the slope's rise per pixel
    apex = ay - 10.6 / math.cos(math.atan(k))  # just clear of the roof's dark edge (10.5 px), measured upright
    half = (STAR_COVER - apex) / k  # the roof's half width where the cover ends
    cx, cy, cw, _ = CHIMNEY_CAP
    left, right, top = cx - 2, cx + cw + 2, cy - 2  # the chimney with a 2 px margin
    pts = [(ox, oy), (ox + w, oy), (ox + w, STAR_COVER), (right, STAR_COVER), (right, top), (left, top),
           (left, apex + (left - ax) * k), (ax, apex), (ax - half, STAR_COVER), (ox, STAR_COVER)]
    d = 'M' + ' L'.join(f'{x - ox:.1f} {y - oy:.1f}' for x, y in pts) + ' Z'
    return w, h, f'<path d="{d}" fill="#000000"/>'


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
         'sky_puff_far': lambda: puff_svg('far'), 'sky_rain': rain_svg, 'sky_snow': snow_svg, 'sky_bolt': bolt_svg,
         'sky_roof_snow': roof_snow_svg,
         'sky_star_roof': star_roof_svg,
         **{f'sky_pine_snow_{i}': (lambda i=i: pine_snow_svg(i)) for i in range(len(PINES))}}
