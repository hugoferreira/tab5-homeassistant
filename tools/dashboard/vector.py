"""The heroes of the other panes (Lights & TV, Power, Forecast, the purifier, the TV), each a short list of shapes.

Each art piece is a list of shapes (rounded rectangles and circles, polygons, lines) that svg() turns into an
SVG; images/render.py rasterises it into a picture with transparent rounded corners, stored LZ4-compressed like
every other picture. Coordinates are the art's own pixels.
"""
from dataclasses import dataclass, field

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
def lights():
    dome = [(460, 96)] + cubic((460, 96), (460, 70), (480, 56), (505, 56)) + cubic((505, 56), (530, 56), (550, 70), (550, 96))
    return Art('lights_hero', 640, 520, background=0x2B2219, shapes=[
        Poly([(470, 96), (300, 520), (640, 520), (640, 150), (540, 96)], 0xF0C75E, 18),   # the light, wide and faint
        Poly([(490, 96), (390, 520), (640, 520), (640, 470), (520, 96)], 0xF0C75E, 20),   # and its core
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


def purifier(height=196):
    return Art('purifier_art', 300, height, corners='left', background=0x1F4F53, shapes=[
        circle(110, 98, 151, border=0x2E6E73, border_w=2), circle(110, 98, 111, border=0x2E6E73, border_w=2),
        circle(110, 98, 70, 0x2A6266),
        Rect(78, 48, 64, 100, 0xF2FAF9, radius=20),
        *[Rect(90, y, 40, 6, 0x9CC5C3, radius=3) for y in (62, 74, 86)],
        circle(110, 124, 8, 0x1F4F53),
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


ARTS = {a.name: a for a in (lights(), power(), forecast(), purifier(), tv())}
# The pane each is shown on: a home without that pane does not carry its picture.
PANE_OF = dict(lights_hero='lights', power_hero='power', forecast_hero='forecast', purifier_art='air', tv_art='lights')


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
        elif isinstance(s, Poly):
            pts = ' '.join(f'{x:.1f},{y:.1f}' for x, y in s.points)
            out.append(f'<polygon points="{pts}" fill="{_hex(s.colour)}" fill-opacity="{s.opa / 255:.3f}"/>')
        else:
            d = ' '.join(f'M{a[0]:.1f} {a[1]:.1f} L{b[0]:.1f} {b[1]:.1f}' for a, b in s.segments)
            out.append(f'<path d="{d}" stroke="{_hex(s.colour)}" stroke-width="{s.width}" stroke-opacity="{s.opa / 255:.3f}" '
                       f'stroke-linecap="round" fill="none"/>')
    body = ''.join(out)
    if art.corners != 'none':
        r = art.radius
        if art.corners == 'all':
            clip = f'<rect width="{art.w}" height="{art.h}" rx="{r}"/>'
        else:
            clip = f'<path d="M{r} 0 H{art.w} V{art.h} H{r} A{r} {r} 0 0 1 0 {art.h - r} V{r} A{r} {r} 0 0 1 {r} 0 Z"/>'
        body = f'<clipPath id="c">{clip}</clipPath><g clip-path="url(#c)">{body}</g>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{art.w}" height="{art.h}" viewBox="0 0 {art.w} {art.h}">{body}</svg>'
