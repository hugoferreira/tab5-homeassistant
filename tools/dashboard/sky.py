"""The weather drawn into the Home hero's sky (option A of the canvas's Hero x weather study).

The time and the text keep the hero's left column; the sky on the right shows the current condition at the
scene's scale. Each piece is a widget over the hero, shown and coloured by `update_sky`, so one picture
serves every condition: clouds, rain, snow, the bolt and the snow on the roof and pines are A8 masks
recoloured in code; the sky, the stars, the sun, its halo, the fog and the puddles are plain boxes. Coordinates are in the hero (640 x 520); `images/render.py` draws the
masks from the same numbers that place them.

The scene is drawn twice: in the Home hero, and full screen as the screensaver. A Stage (bottom of the sky's part)
says how: the full-screen stage is 720 / 520 of the hero's scale and wider, so the landscape, the weather and the
festivities go on to the right. Positions stay in hero units on both; Stage.px turns them into pixels.
"""
import math
import random
from dataclasses import dataclass

HERO_W = 640

# Pines: far ones small on the back hill, the others on the front hill behind the house: (x, base, half width, height).
FAR_PINES = [(30, 368, 10, 36), (404, 382, 10, 36), (436, 382, 8, 28), (606, 348, 10, 38)]
MID_PINES = [(520, 444, 26, 128), (588, 428, 20, 100)]
PINES = FAR_PINES + MID_PINES

# Clouds like the old hero's: three domes on a rounded base. (cx, top of the base, width)
PUFFS = {'back': (560, 82, 176), 'front': (498, 116, 156), 'far': (608, 274, 66)}

SUN = {'clear': (556, 82, 46), 'part': (578, 70, 40)}  # (cx, cy, r); fog uses the clear sun without its halo
HALO = (556, 82, 78)

# Rain and snow fall in two layers. The far one hangs in the sky right of the text column, behind the landscape:
# small, thin and faint. The near one falls in front of the landscape, from below the text down to the ground, right
# of the house: larger, longer and opaque, with splashes on the ground while it rains. Each layer scatters its drops
# on a jittered grid, so they spread evenly without lining up, and thins them out towards its edges.
EDGE = (566, 156, 640, 232)  # beside the text's longest line; scene.h's TEXT_RIGHT stops the text short of it
TEXT_RIGHT = EDGE[0] - 10    # the weather text stops short of the rain beside it (scene.h, the Tab M8's Saver)
WEATHER_GAP = 36             # the condition and forecast lines start this far right of the temperature
CLOCK_OPA = 90               # the clock's opacity over the sky, in percent
WEATHER_OPA = 75             # the temperature's, condition's and forecast line's
SUN_COLOUR, HALO_OPA = 0xF0C75E, 14  # the sun's discs, and the halo's opacity over them (percent)
RIGHT = (462, 232, 640, 344)  # under the text, down to the hills
FAR = (456, 140, 380)         # mask origin and bottom; it reaches the stage's right edge
NEAR = (380, 226, 520)
SLANT = 0.3                   # streaks lean left by this much per unit of fall


@dataclass(frozen=True)
class Fall:
    cell: tuple     # (width, height) of a grid cell, one drop in each that survives
    keep: float     # share of the cells that get a drop, before the edges thin them out
    size: tuple     # rain: streak length; snow: dot radius (min, max)
    width: tuple    # rain: streak width at its foot (min, max)
    opacity: tuple  # (min, max), 0-1
    seed: int


RAIN_FAR = Fall((16, 20), 0.8, (9, 14), (1.5, 2.1), (0.4, 0.7), 11)
RAIN_NEAR = Fall((30, 44), 0.75, (20, 30), (2.6, 3.4), (0.7, 1.0), 12)
SNOW_FAR = Fall((15, 17), 0.75, (1.1, 1.9), (0, 0), (0.45, 0.8), 13)
SNOW_NEAR = Fall((28, 34), 0.6, (2.4, 3.6), (0, 0), (0.85, 1.0), 14)
CRYSTAL = (4.5, 6)  # six-armed flakes among the near snow: radius (min, max), one cell in CRYSTAL_EVERY
CRYSTAL_EVERY = 12
BOLT = (518, 148, 68, 124)
BOLT_PATH = 'M34 2 L4 66 H28 L12 120 L64 42 H38 L56 2 Z'  # in the bolt's own box

# Fog lies in the valley, in front of the hills and clear of Yoshi. (x, y, width); 18 px tall
FOG = [(0, 360, 80), (360, 344, 280), (400, 390, 240), (0, 410, 80), (380, 440, 200)]


# The hero is composed in layers, back to front: the sky's colour and its stars, the weather in the sky, the
# landscape (hills, pines and the house, one picture for day and one for night), then what lies on the land (fog,
# snow on the roof and pines, puddles) and Yoshi. The landscape starts at the chimney's top.
LAND_Y = 236
SKY = {'day': 0x22523D, 'night': 0x13233A}

# Colours the panel gives the weather (dashboard-scene.h), by day and by night. Clouds come in four greys: pale
# when it is only cloudy, darker for rain and darkest for a storm. Rain, snow and storms also tint the sky and the
# landscape: (colour, opacity 0-255) mixed over them.
TINTS = {
    'day': dict(pale=0xE3ECE0, mid=0xC9D5CC, dark=0xA9B7AE, heavy=0x7E8C85, rain=0x9FC3E6, fog=0xE3ECE0,
                snow_cover=0xFFFEFA, puddle=0x9FC3E6),
    'night': dict(pale=0x3A4D66, mid=0x30425A, dark=0x27384E, heavy=0x26364A, rain=0x6F8FB5, fog=0xC9D2D8,
                  snow_cover=0xC9D2D8, puddle=0x4E6E96),
}
SHADES = {  # weather -> {time of day: (colour, opacity)}
    'rain': {'day': (0x4A5A63, 97), 'night': (0x050B14, 77)},
    'snow': {'day': (0xE6EDF0, 31), 'night': (0xC9D2D8, 20)},
    'storm': {'day': (0x1E2830, 122), 'night': (0x000000, 102)},
}
SNOWFLAKES, BOLT_COLOUR = 0xFFFEFA, 0xF0C75E
OPACITY = dict(far_cloud=166, fog_cloud=217, rain=191, snow=230)  # 0-255
STAR_COVER_H = 304  # the stars lie above this line

# Night stars: small discs, hidden by clouds. (x, y, diameter, opacity 0-255)
def _stars(count, width, seed=7):
    rnd = random.Random(seed)
    stars = [(round(rnd.uniform(10, width - 10)), round(rnd.uniform(8, 300)), rnd.choice([1.2, 1.6, 2.2, 1.2, 1.2]),
              round(rnd.uniform(0.45, 1) * 255)) for _ in range(count)]
    return [(x, y, max(2, round(2 * r)), opa) for x, y, r, opa in stars]


STARS = _stars(70, HERO_W)

# Snow on the roof (the house is drawn at 3x from (90, 222)): the ridge line's centre and the chimney's cap.
RIDGE = [(72, 372), (210, 252), (348, 372)]
# The house's wall: left, right and its foot on the ground, hero units. images/render.py draws the house from it at 3x;
# Yoshi is hidden behind it when he goes round the back (yoshi_logic.hidden_from).
HOUSE = (90, 330, 474)
CHIMNEY_CAP = (255, 268, 45, 12)
ROOF_SNOW = (44, 228, 328, 172)  # mask origin and size

# Puddles on the ground near the pines while it rains: (x, y, width, height).
PUDDLES = [(452, 476, 76, 15), (546, 466, 58, 13), (596, 490, 42, 11), (396, 498, 50, 11)]


# ------------------------------------------------------------------ stages: the hero, and full screen
# Full screen keeps the hero's height (520 units over 720 px) and is 1280 px wide: 924 units instead of 640. What lies
# right of x = 640 exists only there: a far ridge behind the hills, the hills going on, more pines, a pond, more cloud,
# rain and snow over the wider sky.
FULL_K = 720 / 520
FULL_W = 1280 / FULL_K

FULL_FAR_PINES = [(668, 350, 9, 34), (712, 346, 11, 42), (742, 345, 8, 30), (868, 326, 10, 38), (902, 330, 8, 30)]
FULL_MID_PINES = [(694, 450, 22, 104), (782, 474, 30, 150), (850, 448, 22, 110), (906, 462, 18, 86)]
# Each mask's clouds: the hero's back and front clouds and one more each; the far clouds sit higher, above the ridge.
FULL_PUFFS = {'back': (PUFFS['back'], (820, 62, 150)), 'front': (PUFFS['front'], (748, 140, 128)),
              'far': ((612, 226, 66), (846, 198, 58))}
FULL_PUDDLES = [(800, 490, 54, 12), (880, 502, 40, 10)]
POND = (716, 497, 52, 10)  # full screen only: (cx, cy, rx, ry), in front of the near pines


@dataclass(frozen=True)
class Stage:
    name: str
    suffix: str   # on the ids of its widgets and pictures: '' for the hero
    k: float      # pixels per hero unit
    w: float      # width in hero units (the height is always 520)
    radius: int   # the sky's corners, px
    land_y: int   # where the landscape picture starts, in hero units
    far_pines: tuple
    mid_pines: tuple
    puffs: dict   # name -> ((cx, top of the base, width), ...), one mask a name
    puddles: tuple
    stars: tuple

    def px(self, v):
        return round(v * self.k)

    def box(self, x, y, w, h):
        """The pixels that cover a box given in hero units: (x, y, w, h). The hero's are its own."""
        x0, y0 = math.floor(x * self.k + 1e-6), math.floor(y * self.k + 1e-6)
        return x0, y0, math.ceil((x + w) * self.k - 1e-6) - x0, math.ceil((y + h) * self.k - 1e-6) - y0

    @property
    def pines(self):
        return self.far_pines + self.mid_pines

    @property
    def right(self):
        """The right edge in hero units, as a whole number."""
        return round(self.w)

    @property
    def fog(self):  # bands that reach the hero's right edge go on to this stage's
        return tuple((x, y, self.right - x if x + w >= HERO_W else w) for x, y, w in FOG)

    def fall_box(self, layer):
        """A rain or snow layer's mask: (x, y, width, height) in hero units, out to the stage's right edge."""
        x, y, bottom = FAR if layer == 'far' else NEAR
        return x, y, self.right - x, bottom - y


CARD = Stage('card', '', 1, HERO_W, 32, LAND_Y, tuple(FAR_PINES), tuple(MID_PINES),
             {n: (p,) for n, p in PUFFS.items()}, tuple(PUDDLES), tuple(STARS))
FULL = Stage('full', '_fs', FULL_K, FULL_W, 0, LAND_Y, tuple(FAR_PINES + FULL_FAR_PINES),
             tuple(MID_PINES + FULL_MID_PINES), FULL_PUFFS,
             tuple(PUDDLES + FULL_PUDDLES), tuple(_stars(round(len(STARS) * FULL_W / HERO_W), FULL_W)))
STAGES = (CARD, FULL)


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


def pine_snow_box(pine):
    x, base, w, h = pine
    return x - w, base - h - 2, 2 * w, round(h * 0.72) + 4


def pine_snow_svg(pine):
    """A cap on the tip and a band lower down, both with scalloped lower edges."""
    x, base, w, h = pine
    ox, oy, bw, bh = pine_snow_box(pine)
    x, top = x - ox, base - h - oy
    a, y1 = w * 0.4, top + h * 0.4
    b, y2 = w * 0.66, top + h * 0.66
    cap = (f'M{x} {top - 1} L{x + a:.1f} {y1:.1f} Q{x + a / 2:.1f} {y1 + h * 0.1:.1f} {x} {y1 - h * 0.01:.1f} '
           f'Q{x - a / 2:.1f} {y1 + h * 0.1:.1f} {x - a:.1f} {y1:.1f} Z')
    band = (f'M{x - b * 0.86:.1f} {y2 - h * 0.08:.1f} L{x + b * 0.86:.1f} {y2 - h * 0.08:.1f} L{x + b:.1f} {y2:.1f} '
            f'Q{x + b / 2:.1f} {y2 + h * 0.08:.1f} {x} {y2:.1f} Q{x - b / 2:.1f} {y2 + h * 0.08:.1f} {x - b:.1f} {y2:.1f} Z')
    return bw, bh, f'<path d="{cap}{" " + band if h > 60 else ""}" fill="#000000"/>'  # small pines: the cap alone


def _one_puff_box(puff, right):
    cx, cy, w = puff
    k = w / 180
    x, y = math.floor(cx - 90 * k) - 1, math.floor(cy - 64 * k) - 1
    return x, y, min(math.ceil(178 * k) + 3, right - x), math.ceil(102 * k) + 3


def puff_box(st, name):
    """Where the cloud's mask sits: (x, y, width, height), cropped at the stage's right edge. Full screen has two
    clouds in each mask."""
    boxes = [_one_puff_box(p, st.right) for p in st.puffs[name]]
    x, y = min(b[0] for b in boxes), min(b[1] for b in boxes)
    return x, y, max(b[0] + b[2] for b in boxes) - x, max(b[1] + b[3] for b in boxes) - y


def puff_svg(st, name):
    x, y, bw, bh = puff_box(st, name)
    shapes = ''
    for cx, cy, w in st.puffs[name]:
        k = w / 180
        cx, cy = cx - x, cy - y
        shapes += ''.join(f'<circle cx="{cx + dx * k:.2f}" cy="{cy + dy * k:.2f}" r="{r * k:.2f}"/>'
                          for dx, dy, r in [(-52, 0, 38), (-4, -14, 50), (52, 2, 36)])
        shapes += f'<rect x="{cx - 90 * k:.2f}" y="{cy:.2f}" width="{180 * k:.2f}" height="{38 * k:.2f}" rx="{19 * k:.2f}"/>'
    return bw, bh, f'<g fill="#000000">{shapes}</g>'


def _ramp(d, width):
    """0 at an edge, 1 from `width` inside it, smooth between."""
    t = min(max(d / width, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def _far_weight(x, y, right):
    """How much of the far layer reaches (x, y): right of the text, under the clouds, fading at the edges."""
    column = EDGE[0] if y < EDGE[3] else RIGHT[0]
    return _ramp(x - column, 18) * _ramp(y - FAR[1], 30) * _ramp(right - x, 6)


def _near_weight(x, y, right):
    """The near layer: right of the house, from under the text to the ground, thinning out at the top and left."""
    return _ramp(x - NEAR[0], 70) * _ramp(y - NEAR[1], 60) * _ramp(NEAR[2] - 6 - y, 10) * _ramp(right - x, 6)


def _scatter(fall, box, weight, right):
    """One point a grid cell, jittered inside it, kept with the cell's chance times the weight there:
    (x, y, rnd) with the cell's own random source for its size and opacity. Cells are seeded by their place, so the
    hero and full screen share the drops they both cover."""
    x0, y0, w, h = box
    cw, ch = fall.cell
    out = []
    for i in range(math.floor(x0 / cw), math.ceil((x0 + w) / cw)):
        for j in range(math.floor(y0 / ch), math.ceil((y0 + h) / ch)):
            rnd = random.Random((fall.seed * 7919 + i) * 7919 + j)
            x, y = (i + rnd.uniform(0.1, 0.9)) * cw, (j + rnd.uniform(0.1, 0.9)) * ch
            if x0 <= x < x0 + w and y0 <= y < y0 + h and rnd.random() < fall.keep * weight(x, y, right):
                out.append((x, y, rnd))
    return out


def _streak(x, y, length, width):
    """A raindrop's streak from its tip at (x, y), leaning left, widening to a round foot."""
    fx, fy = x - SLANT * length, y + length
    r = width / 2
    return f'M{x:.1f} {y:.1f} L{fx + r:.1f} {fy:.1f} A{r:.2f} {r:.2f} 0 0 1 {fx - r:.1f} {fy:.1f} Z'


def _splash(x, y, w):
    """Two small strokes thrown up where a drop hits the ground."""
    return (f'M{x - w:.1f} {y:.1f} q{-w * 0.3:.1f} {-w * 0.5:.1f} {-w * 0.7:.1f} {-w * 0.9:.1f} '
            f'M{x + w:.1f} {y:.1f} q{w * 0.3:.1f} {-w * 0.5:.1f} {w * 0.7:.1f} {-w * 0.9:.1f}')


def _crystal(x, y, r):
    """A six-armed flake: arms with a pair of short branches each."""
    d = ''
    for k in range(6):
        a = math.pi / 3 * k + math.pi / 6
        ux, uy = math.cos(a), math.sin(a)
        d += f'M{x:.1f} {y:.1f} l{ux * r:.2f} {uy * r:.2f} '
        bx, by, b = x + ux * r * 0.55, y + uy * r * 0.55, r * 0.35
        for s_ in (-1, 1):
            ba = a + s_ * math.pi / 4
            d += f'M{bx:.2f} {by:.2f} l{math.cos(ba) * b:.2f} {math.sin(ba) * b:.2f} '
    return d


def rain_svg(st, layer):
    ox, oy, w, h = box = st.fall_box(layer)
    fall, weight = (RAIN_FAR, _far_weight) if layer == 'far' else (RAIN_NEAR, _near_weight)
    by_opacity = {}
    splashes = ''
    for x, y, rnd in _scatter(fall, box, weight, st.right):
        length, width = rnd.uniform(*fall.size), rnd.uniform(*fall.width)
        if layer == 'near' and y + length > NEAR[2] - 30:  # a drop near the ground ends in a splash
            length = max(6.0, NEAR[2] - 32 - y)
            splashes += _splash(x - SLANT * length - ox, y + length + 14 - oy, rnd.uniform(3, 4.5))
        opa = round(rnd.uniform(*fall.opacity), 1)
        by_opacity.setdefault(opa, []).append(_streak(x - ox, y - oy, length, width))
    body = ''.join(f'<path d="{" ".join(d)}" fill="#000000" fill-opacity="{opa}"/>' for opa, d in sorted(by_opacity.items()))
    if splashes:
        body += f'<path d="{splashes}" stroke="#000000" stroke-opacity="0.8" stroke-width="1.6" stroke-linecap="round" fill="none"/>'
    return w, h, body


def snow_svg(st, layer):
    ox, oy, w, h = box = st.fall_box(layer)
    fall, weight = (SNOW_FAR, _far_weight) if layer == 'far' else (SNOW_NEAR, _near_weight)
    dots, crystals = {}, ''
    for n, (x, y, rnd) in enumerate(_scatter(fall, box, weight, st.right)):
        if layer == 'near' and rnd.randrange(CRYSTAL_EVERY) == 0:
            crystals += _crystal(x - ox, y - oy, rnd.uniform(*CRYSTAL))
            continue
        opa = round(rnd.uniform(*fall.opacity), 1)
        dots.setdefault(opa, []).append(f'<circle cx="{x - ox:.1f}" cy="{y - oy:.1f}" r="{rnd.uniform(*fall.size):.2f}"/>')
    body = ''.join(f'<g fill="#000000" fill-opacity="{opa}">{"".join(c)}</g>' for opa, c in sorted(dots.items()))
    if crystals:
        body += f'<path d="{crystals}" stroke="#000000" stroke-width="1.4" stroke-linecap="round" fill="none"/>'
    return w, h, body


def bolt_svg():
    return BOLT[2], BOLT[3], f'<path d="{BOLT_PATH}" fill="#000000"/>'


def masks(st):
    """The sky's masks on a stage: name -> ((x, y) of the mask in hero units, make), make() -> (w, h, svg body)."""
    out = {f'sky_puff_{n}': (puff_box(st, n)[:2], lambda n=n: puff_svg(st, n)) for n in ('back', 'front', 'far')}
    for layer, suffix in (('far', ''), ('near', '_near')):
        out[f'sky_rain{suffix}'] = (st.fall_box(layer)[:2], lambda layer=layer: rain_svg(st, layer))
        out[f'sky_snow{suffix}'] = (st.fall_box(layer)[:2], lambda layer=layer: snow_svg(st, layer))
    out.update({'sky_bolt': (BOLT[:2], bolt_svg), 'sky_roof_snow': (ROOF_SNOW[:2], roof_snow_svg)})
    out.update({f'sky_pine_snow_{i}': (pine_snow_box(p)[:2], lambda p=p: pine_snow_svg(p)) for i, p in enumerate(st.pines)})
    return out


MASKS = {name: make for name, (_, make) in masks(CARD).items()}  # the hero's, by picture name


# ------------------------------------------------------------------ Christmas lights (1-30 December)
# Strings of bulbs hang under the roofline and swag across the two front pines, each with a star on top.
# Wires are LVGL lines, bulbs small glowing discs that twinkle in two alternating sets.
XMAS_COLOURS = [0xE5484D, 0xF0C75E, 0x46A758, 0x4C8DD6]
XMAS_WIRE = 0x1A1A1A
XMAS_WIRE_OPA = 70                 # percent, as are the wires of São João's bunting
XMAS_GLOW, XMAS_GLOW_OPA = 10, 60  # a Christmas bulb's glow: its shadow's width and opacity (percent)
BULB = 6


def _along(a, b, t, drop=0.0):
    """The point a fraction t from a to b, dropped `drop` px along the slope's inner normal."""
    (x0, y0), (x1, y1) = a, b
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    nx, ny = -dy / length, dx / length
    if ny < 0:  # point the normal down, into the house
        nx, ny = -nx, -ny
    return x0 + dx * t + nx * drop, y0 + dy * t + ny * drop


def _swag(points, segments):
    """A wire hung from hooks at `points`: (wire polyline, bulb centres), a bulb at the lowest point of each sag."""
    wire, bulbs = [], []
    for a, b in zip(points, points[1:]):
        for k in range(segments):
            p, q = _along(a, b, k / segments), _along(a, b, (k + 1) / segments)
            mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + 5)
            wire += [p, mid]
            bulbs.append((mid[0], mid[1] + BULB / 2))
    wire.append(points[-1])
    return wire, bulbs


def _roof():
    (lx, ly), apex, (rx, ry) = RIDGE
    hooks = [_along((lx, ly), apex, 0.04, 12), _along((lx, ly), apex, 1.0, 12)]
    left = _swag([hooks[0], (apex[0], apex[1] + 14)], 8)
    right = _swag([(apex[0], apex[1] + 14), _along(apex, (rx, ry), 0.96, 12)], 8)
    return [left[0], right[0]], left[1] + right[1]


def _pine(x, base, w, h):
    top = base - h
    wires, bulbs = [], []
    for f, tilt in [(0.34, 6), (0.58, 8), (0.82, 10)]:
        half = w * f
        a, b = (x - half + 2, top + h * f - tilt / 2), (x + half - 2, top + h * f + tilt / 2)
        n = max(2, round(2 * half / 13))
        wire, lit = _swag([a, b], n)
        wires.append(wire)
        bulbs += lit
    return wires, bulbs, (x, top - 2)


def xmas():
    """(wires, bulbs, stars) in hero coordinates; bulbs are (x, y, colour)."""
    wires, centres = _roof()
    stars = []
    for pine in MID_PINES:
        w, b, star = _pine(*pine)
        wires += w
        centres += b
        stars.append(star)
    bulbs = [(round(x), round(y), XMAS_COLOURS[i % len(XMAS_COLOURS)]) for i, (x, y) in enumerate(centres)]
    return [[(round(x), round(y)) for x, y in wire] for wire in wires], bulbs, stars


STAR = 16


def star_svg():
    c, r1, r2 = STAR / 2, STAR / 2, STAR / 5
    pts = ' '.join(f'{c + (r1 if k % 2 == 0 else r2) * math.sin(k * math.pi / 5):.2f},'
                   f'{c - (r1 if k % 2 == 0 else r2) * math.cos(k * math.pi / 5):.2f}' for k in range(10))
    return STAR, STAR, f'<polygon points="{pts}" fill="#000000"/>'


MASKS['xmas_star'] = star_svg
