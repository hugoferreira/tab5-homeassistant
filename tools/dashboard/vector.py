"""The heroes of the other panes (Lights & TV, Power, Forecast, the TV), each a short list of shapes.

Each art piece is a list of shapes (rounded rectangles and circles, polygons, lines) that svg() turns into an
SVG; images/render.py rasterises it into a picture with transparent rounded corners, stored LZ4-compressed like
every other picture. Coordinates are the art's own pixels.
"""
import math
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .theme import FIXED

CIRCLE = 0x7FFF  # LV_RADIUS_CIRCLE


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float
    colour: int
    opa: int = 255
    radius: float = 0
    border: int = 0
    border_w: int = 0


def circle(cx, cy, r, colour=0, opa=255, border=0, border_w=0):
    """A disc, or a ring when only `border` is given."""
    return Rect(cx - r, cy - r, 2 * r, 2 * r, colour, opa if colour or not border else 0, CIRCLE, border, border_w)


@dataclass
class Poly:
    points: list
    colour: int
    opa: int = 255


@dataclass
class Lines:
    segments: list  # [((x1, y1), (x2, y2)), ...]
    colour: int
    width: float
    opa: int = 255


@dataclass
class Text:
    """Words in the panels' font (Outfit, as build.FONTS: size in pixels, weight), centred on (cx, cy) by their
    outline's bounds; drawn as the font's outlines, so they render alike on any machine."""
    text: str
    cx: float
    cy: float
    size: int
    colour: int
    weight: int = 400
    opa: int = 255


# ESPHome downloads the fonts it builds the panels' from: the same files draw the art's words
FONT_DIR = Path(__file__).resolve().parents[2] / '.esphome' / 'font'


@lru_cache(maxsize=None)
def _font(weight):
    from fontTools.ttLib import TTFont
    path = FONT_DIR / f'Outfit@{weight}@False@v1.ttf'
    if not path.exists():
        raise FileNotFoundError(f'{path}: compile the firmware once (make compile) for ESPHome to fetch the fonts')
    return TTFont(path)


def _text_path(t):
    """An SVG path of `t`'s outlines, laid out by the font's advances and kerning-free, centred on (cx, cy)."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    font = _font(t.weight)
    glyphs, cmap, hmtx = font.getGlyphSet(), font.getBestCmap(), font['hmtx']
    k = t.size / font['head'].unitsPerEm
    names, x, placed = [cmap[ord(ch)] for ch in t.text], 0, []
    for name in names:
        placed.append((name, x))
        x += hmtx[name][0]
    bounds = BoundsPen(glyphs)
    for name, gx in placed:
        glyphs[name].draw(TransformPen(bounds, (1, 0, 0, 1, gx, 0)))
    x0, y0, x1, y1 = bounds.bounds
    # font units, y up, to pixels, y down, centred
    tx, ty = t.cx - (x0 + x1) / 2 * k, t.cy + (y0 + y1) / 2 * k
    pen = SVGPathPen(glyphs, ntos=lambda v: f'{v:.2f}')
    for name, gx in placed:
        glyphs[name].draw(TransformPen(pen, (k, 0, 0, -k, tx + gx * k, ty)))
    return pen.getCommands()


@dataclass
class Art:
    name: str
    w: int
    h: int
    shapes: list
    radius: int = 32
    corners: str = 'all'  # 'all', 'left' or 'none': which corners are rounded off
    background: int = None  # drawn first, as a rounded rectangle over the whole art
    extra: list = field(default_factory=list)


# ------------------------------------------------------------------ geometry helpers
def cubic(p0, p1, p2, p3, n=12):
    """Points of a cubic Bezier after p0, p0 excluded."""
    out = []
    for i in range(1, n + 1):
        t = i / n
        u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def quad(p0, p1, p2, n=6):
    return cubic(p0, (p0[0] + 2 / 3 * (p1[0] - p0[0]), p0[1] + 2 / 3 * (p1[1] - p0[1])),
                 (p2[0] + 2 / 3 * (p1[0] - p2[0]), p2[1] + 2 / 3 * (p1[1] - p2[1])), p2, n)


def polyline(points):
    return list(zip(points, points[1:]))


def scaled(shape, dx, dy, s):
    """A copy of a shape moved by (dx, dy) after scaling by s about the origin."""
    t = lambda p: (dx + s * p[0], dy + s * p[1])
    if isinstance(shape, Rect):
        r = shape.radius if shape.radius == CIRCLE else shape.radius * s
        return Rect(dx + s * shape.x, dy + s * shape.y, s * shape.w, s * shape.h, shape.colour, shape.opa, r,
                    shape.border, shape.border_w)
    if isinstance(shape, Poly):
        return Poly([t(p) for p in shape.points], shape.colour, shape.opa)
    return Lines([(t(a), t(b)) for a, b in shape.segments], shape.colour, shape.width * s, shape.opa)


# ------------------------------------------------------------------ the art
def lights(h=520):
    """The lamp hangs from the top; its light reaches the bottom, however tall the hero is drawn."""
    dome = [(460, 96)] + cubic((460, 96), (460, 70), (480, 56), (505, 56)) + cubic((505, 56), (530, 56), (550, 70), (550, 96))
    k = (h - 96) / (520 - 96)  # the light's slopes, kept: it widens in proportion as it falls further
    return Art('lights_hero', 640, h, background=0x2B2219, shapes=[
        Poly([(470, 96), (470 - 170 * k, h), (640, h), (640, 96 + 54 * k), (540, 96)], 0xF0C75E, 18),  # wide, faint
        Poly([(490, 96), (490 - 100 * k, h), (640, h), (640, 96 + 374 * k), (520, 96)], 0xF0C75E, 20),  # its core
        Rect(502, 0, 6, 58, 0x6B5A44),                                                     # the flex
        Poly(dome, 0xE9A23B),                                                              # the shade
        Rect(485, 90, 40, 16, 0xFFF1C9, radius=8),                                         # the bulb
    ])


def power():
    def pylon(x, top):  # a lattice tower: legs, two cross-bars and the mast, the ground at y 514
        return [((x - 50, 514), (x, top)), ((x, top), (x + 50, 514)), ((x - 32, 474), (x + 32, 474)),
                ((x - 20, 444), (x + 20, 444)), ((x, top), (x, top - 20))]
    wire = [(90, 396)] + cubic((90, 396), (190, 374), (260, 424), (360, 404), 16)
    lines = pylon(90, 404) + polyline(wire) + [((300, 514), (340, 428)), ((340, 428), (380, 514)),
                                               ((314, 484), (366, 484)), ((324, 458), (356, 458)),
                                               ((340, 428), (340, 412))]
    return Art('power_hero', 460, 520, background=0x1C2B25, shapes=[
        circle(380, 80, 150, 0x24382F),
        Poly([(392, 26), (330, 132), (378, 132), (352, 220), (436, 100), (386, 100), (420, 26)], 0xF0C75E),
        Lines(lines, 0x3A5246, 3),
    ])


def forecast():
    small = [circle(196, 196, 24, 0x8FA6BB), circle(232, 186, 32, 0x8FA6BB), circle(268, 198, 22, 0x8FA6BB),
             Rect(172, 196, 118, 26, 0x8FA6BB, radius=13),
             Lines([((200, 236), (194, 252)), ((226, 236), (220, 252)), ((252, 236), (246, 252)),
                    ((212, 262), (206, 278)), ((238, 262), (232, 278))], 0x7DB2E0, 4, 204)]
    symbol = [
        circle(350, 96, 44, 0xF0C75E),
        circle(300, 134, 34, 0xC9D6E2), circle(348, 122, 44, 0xC9D6E2), circle(398, 138, 30, 0xC9D6E2),
        Rect(266, 134, 162, 34, 0xC9D6E2, radius=17),
        *[scaled(s, 200, -16, 0.85) for s in small],
    ]
    # The symbol's top and right edges (the sun's top, the small cloud's rain) 36 px from the card's, as the
    # temperature is from its top and left: measured on the rendered picture, 52 and 13 px before this move.
    return Art('forecast_hero', 460, 520, background=0x24435C, shapes=[scaled(s, -23, -16, 1) for s in symbol])


def purifier(w=380, h=236):
    """The purifier's card on Air & Comfort: the purifier in its rings at the top right, the card's own colour
    elsewhere, under its words and buttons. The rings run off the card, as they did across the old band."""
    cx, cy = w - 76, 78
    return Art('purifier_art', w, h, background=0x1F4F53, shapes=[
        circle(cx, cy, 104, border=0x2E6E73, border_w=2), circle(cx, cy, 76, border=0x2E6E73, border_w=2),
        circle(cx, cy, 48, 0x2A6266),
        Rect(cx - 21, cy - 33, 42, 66, 0xF2FAF9, radius=14),
        *[Rect(cx - 13, cy - 24 + 8 * i, 26, 4, 0x9CC5C3, radius=2) for i in range(3)],
        circle(cx, cy + 17, 5, 0x1F4F53),
    ])


def tv():
    hill = ([(6, 90)] + cubic((6, 90), (50, 60), (90, 100), (130, 74), 10) + cubic((130, 74), (160, 56), (180, 70), (194, 64), 8)
            + [(194, 104)] + quad((194, 104), (194, 114), (184, 114)) + [(16, 114)] + quad((16, 114), (6, 114), (6, 104)))
    return Art('tv_art', 200, 140, corners='none', radius=0, background=0x1F2A3A, shapes=[
        Rect(2, 2, 196, 116, 0x2D3B52, radius=14, border=0x4A5B78, border_w=4),
        Poly(hill, 0x3E5A7E),
        circle(150, 38, 14, 0xF0C75E),
        Rect(80, 122, 40, 8, 0x4A5B78, radius=4),
    ])


SUN_W, SUN_H, SUN_PAD = 188, 80, 4  # the Forecast's sun gauge: its band, and the curve's inset at the top and bottom


def over(colour, share, under):
    """A fixed colour at `share` over another, as one solid colour."""
    a, b = int(FIXED[colour][1:], 16), int(FIXED[under][1:], 16)
    return sum(round(((a >> s) & 255) * share + ((b >> s) & 255) * (1 - share)) << s for s in (16, 8, 0))


def sun_curve():
    """The sun's height through the day, two days wide: one day spans the band, so sliding the picture sideways
    (forecast_logic.sun) puts its peak at noon. Drawn in the daylight colour; the night is dimmed over it."""
    span = SUN_H - 2 * SUN_PAD
    y = lambda x: SUN_PAD + (1 - math.cos(2 * math.pi * (x - SUN_W / 2) / SUN_W)) / 2 * span
    points = [(i / 2, y(i / 2)) for i in range(4 * SUN_W + 1)]
    return Art('sun_curve', 2 * SUN_W, SUN_H, corners='none',
               shapes=[Lines(list(zip(points, points[1:])), over('sky_text', 0.85, 'sky_chip'), 3)])


DIAL, DIAL_RING, DIAL_INNER, DIAL_HEAD = 140, 56, 32, 9  # the wind's compass: its pictures' size (the letters on the
# ring fit inside), the ticks' and the needle's outer radius, where the needle stops short of the speed in the middle,
# the arrowhead's sides


def _on_dial(angle, radius):
    """A point `radius` from the dial's centre at a compass angle (degrees, north up, clockwise)."""
    a, c = math.radians(angle), DIAL / 2
    return c + radius * math.sin(a), c - radius * math.cos(a)


def dial_face():
    """The compass's ticks, every ten degrees, longer every thirty, clear of the four points' letters."""
    soft = int(FIXED['sky_soft'][1:], 16)
    ticks = [(_on_dial(a, DIAL_RING - (5 if a % 30 else 8)), _on_dial(a, DIAL_RING))
             for a in range(0, 360, 10) if a % 90 not in (0, 10, 80)]
    return Art('dial_face', DIAL, DIAL, corners='none', shapes=[
        Lines(ticks, soft, 2, 115),
        *[Text(p, *_on_dial(a, DIAL_RING - 2), 16, soft) for p, a in (('N', 0), ('E', 90), ('S', 180), ('W', 270))],
    ])


def wind_needle():
    """The needle for a wind from the north: the dot where it comes from, through the middle to the arrowhead where it
    goes. forecast_logic.dial turns it to the bearing."""
    colour = int(FIXED['sky_text'][1:], 16)
    tip = _on_dial(180, DIAL_RING)
    return Art('wind_needle', DIAL, DIAL, corners='none', shapes=[
        circle(DIAL / 2, DIAL / 2 - DIAL_RING, 5, colour),
        Lines([(_on_dial(0, DIAL_RING), _on_dial(0, DIAL_INNER)), (_on_dial(180, DIAL_INNER), tip)], colour, 3),
        Lines([(_on_dial(168, DIAL_RING - DIAL_HEAD), tip), (tip, _on_dial(192, DIAL_RING - DIAL_HEAD))], colour, 3),
    ])


ARTS = {a.name: a for a in (lights(), power(), forecast(), purifier(), tv(), sun_curve(), dial_face(), wind_needle())}
# Art that can be drawn at another size, for a screen where its box grows (ui.fit): its shapes at (w, h).
SIZED = {'lights_hero': lambda w, h: lights(h) if w == 640 else None,
         'purifier_art': lambda w, h: purifier(w, h)}
VARIANTS = {}  # name: Art, each size some screen asked for (sized); the Tab M8's export renders them


def sized(name, w, h):
    """The art `name` at w x h: its own name at its own size, else a variant's (`name_WxH`), drawn from its shapes."""
    art = ARTS[name]
    if (w, h) == (art.w, art.h):
        return name
    drawn = SIZED[name](w, h) if name in SIZED else None
    if drawn is None:
        raise ValueError(f'{name} is drawn {art.w} x {art.h} and cannot be drawn {w} x {h} (vector.SIZED)')
    variant = f'{name}_{w}x{h}'  # images/render.py does not draw it: the screen's build does (variant)
    VARIANTS[variant] = Art(variant, w, h, drawn.shapes, drawn.radius, drawn.corners, drawn.background, drawn.extra)
    return variant


def variant(key):
    """The Art a picture key (`img_name_WxH`) names, if it is a variant sized() drew, else None."""
    return VARIANTS.get(key[4:]) if key.startswith('img_') else None
# The pane each is shown on: a home without that pane does not carry its picture.
PANE_OF = dict(lights_hero='lights', power_hero='power', forecast_hero='forecast', purifier_art='air', tv_art='lights',
               sun_curve='forecast', dial_face='forecast', wind_needle='forecast')


# ------------------------------------------------------------------ outputs
def _hex(c):
    return f'#{c:06X}'


def svg(art):
    """The art as an SVG: images/render.py rasterises it into the picture the panel shows."""
    out = []
    shapes = ([Rect(0, 0, art.w, art.h, art.background)] if art.background is not None else []) + art.shapes
    for s in shapes:
        if isinstance(s, Rect):
            r = min(s.w, s.h) / 2 if s.radius == CIRCLE else min(s.radius, s.w / 2, s.h / 2)
            if s.opa:
                out.append(f'<rect x="{s.x}" y="{s.y}" width="{s.w}" height="{s.h}" rx="{r}" fill="{_hex(s.colour)}" '
                           f'fill-opacity="{s.opa / 255:.3f}"/>')
            if s.border_w:
                b = s.border_w
                out.append(f'<rect x="{s.x + b / 2}" y="{s.y + b / 2}" width="{s.w - b}" height="{s.h - b}" '
                           f'rx="{max(0, r - b / 2)}" fill="none" stroke="{_hex(s.border)}" stroke-width="{b}"/>')
        elif isinstance(s, Text):
            out.append(f'<path d="{_text_path(s)}" fill="{_hex(s.colour)}" fill-opacity="{s.opa / 255:.3f}"/>')
        elif isinstance(s, Poly):
            pts = ' '.join(f'{x:.1f},{y:.1f}' for x, y in s.points)
            out.append(f'<polygon points="{pts}" fill="{_hex(s.colour)}" fill-opacity="{s.opa / 255:.3f}"/>')
        else:
            # one path where the segments join end to end, so a line is stroked once along its length
            d, end = [], None
            for a, b in s.segments:
                d.append((f'L{b[0]:.2f} {b[1]:.2f}' if a == end else f'M{a[0]:.2f} {a[1]:.2f} L{b[0]:.2f} {b[1]:.2f}'))
                end = b
            out.append(f'<path d="{" ".join(d)}" stroke="{_hex(s.colour)}" stroke-width="{s.width}" '
                       f'stroke-opacity="{s.opa / 255:.3f}" stroke-linecap="round" stroke-linejoin="round" fill="none"/>')
    body = ''.join(out)
    if art.corners != 'none':
        r = art.radius
        if art.corners == 'all':
            clip = f'<rect width="{art.w}" height="{art.h}" rx="{r}"/>'
        else:
            clip = f'<path d="M{r} 0 H{art.w} V{art.h} H{r} A{r} {r} 0 0 1 0 {art.h - r} V{r} A{r} {r} 0 0 1 {r} 0 Z"/>'
        body = f'<clipPath id="c">{clip}</clipPath><g clip-path="url(#c)">{body}</g>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{art.w}" height="{art.h}" viewBox="0 0 {art.w} {art.h}">{body}</svg>'
