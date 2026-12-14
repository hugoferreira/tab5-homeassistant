"""Illustrations drawn on the panel from a short list of shapes instead of stored as pictures.

Each art piece is a list of shapes (rounded rectangles and circles, polygons, lines). The same list becomes
C++ tables that LVGL draws at runtime (dashboard-art.h, see draw()) and an SVG that images/render.py turns into
a preview, so the panel and the previews can't drift apart. A 640 x 520 hero costs about a kilobyte this way,
against 650 KB as a picture. Coordinates are the art's own pixels.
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


def _area(points):
    return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1])) / 2


def triangulate(points):
    """Ear clipping for a simple polygon (no holes): a list of triangles."""
    pts = [p for i, p in enumerate(points) if p != points[i - 1]]
    if _area(pts) < 0:
        pts = pts[::-1]  # counter-clockwise in y-down screen space means positive area here

    def inside(p, a, b, c):
        def side(p1, p2, p3):
            return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
        d1, d2, d3 = side(p, a, b), side(p, b, c), side(p, c, a)
        return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))

    tris = []
    idx = list(range(len(pts)))
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 0:
                continue  # reflex corner
            if any(inside(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((a, b, c))
            idx.pop(k)
            break
        else:
            raise ValueError('polygon could not be triangulated')
    tris.append(tuple(pts[i] for i in idx))
    return tris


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
    return Art('forecast_hero', 460, 520, background=0x24435C, shapes=[
        circle(350, 96, 44, 0xF0C75E),
        circle(300, 134, 34, 0xC9D6E2), circle(348, 122, 44, 0xC9D6E2), circle(398, 138, 30, 0xC9D6E2),
        Rect(266, 134, 162, 34, 0xC9D6E2, radius=17),
        *[scaled(s, 200, -16, 0.85) for s in small],
    ])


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
# The pane each is drawn on: a home without that pane has no widget to attach it to.
PANE_OF = dict(lights_hero='lights', power_hero='power', forecast_hero='forecast', purifier_art='air', tv_art='lights')


# ------------------------------------------------------------------ outputs
def _hex(c):
    return f'#{c:06X}'


def svg(art):
    """The art as an SVG, the way the panel draws it (render.py makes previews from it)."""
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


def header():
    """dashboard-art.h: the shape tables and the LVGL draw callback."""
    lines = []
    for art in ARTS.values():
        shapes = ([Rect(0, 0, art.w, art.h, art.background, radius=art.radius if art.corners == 'all' else 0)]
                  if art.background is not None else []) + art.shapes
        entries = []
        for i, s in enumerate(shapes):
            name = f'{art.name}_{i}'
            if isinstance(s, Rect):
                v = [s.x, s.y, s.w, s.h]
                entries.append((name, 'RECT', s.colour, s.opa, s.radius, s.border, s.border_w, 1, v))
            elif isinstance(s, Poly):
                v = [c for tri in triangulate(s.points) for p in tri for c in p]
                entries.append((name, 'TRIS', s.colour, s.opa, 0, 0, 0, len(v) // 6, v))
            else:
                v = [c for a, b in s.segments for p in (a, b) for c in p]
                entries.append((name, 'LINES', s.colour, s.opa, 0, 0, round(s.width), len(v) // 4, v))
        for name, *_, v in entries:
            lines.append(f'inline constexpr int16_t {name}[] = {{{", ".join(str(round(c)) for c in v)}}};')
        lines.append(f'inline constexpr Shape {art.name}_shapes[] = {{')
        for name, kind, colour, opa, radius, border, bw, n, _ in entries:
            radius = 'LV_RADIUS_CIRCLE' if radius == CIRCLE else round(radius)
            lines.append(f'    {{{kind}, 0x{colour:06X}, {opa}, {radius}, 0x{border:06X}, {bw}, {n}, {name}}},')
        lines.append('};')
        corners = {'all': 'ALL', 'left': 'LEFT', 'none': 'NONE'}[art.corners]
        lines.append(f'inline constexpr Art {art.name} = {{{art.radius}, {corners}, '
                     f'sizeof({art.name}_shapes) / sizeof(Shape), {art.name}_shapes}};')
    tables = '\n'.join(lines)
    return f'''#pragma once
// {GENERATED}
// Illustrations drawn from shapes (tools/dashboard/vector.py): attach() hooks a table to an LVGL object.
#include "lvgl.h"

namespace tab5_art {{

enum Kind : uint8_t {{ RECT, TRIS, LINES }};
enum Corners : uint8_t {{ NONE, ALL, LEFT }};
// RECT: x, y, w, h (width = border); TRIS: n triangles of 3 points; LINES: n segments of 2 points.
struct Shape {{
  Kind kind;
  uint32_t colour;
  uint8_t opa;
  int16_t radius;
  uint32_t border;
  uint8_t width;
  uint16_t count;
  const int16_t *v;
}};
struct Art {{
  int16_t radius;
  Corners corners;
  uint16_t count;
  const Shape *shapes;
}};

{tables}

inline void draw(lv_event_t *event) {{
  const auto *art = static_cast<const Art *>(lv_event_get_user_data(event));
  lv_obj_t *obj = lv_event_get_target_obj(event);
  lv_layer_t *layer = lv_event_get_layer(event);
  lv_area_t box;
  lv_obj_get_coords(obj, &box);
  const int32_t ox = box.x1, oy = box.y1;
  for (uint16_t i = 0; i < art->count; i++) {{
    const Shape &s = art->shapes[i];
    if (s.kind == RECT) {{
      lv_draw_rect_dsc_t d;
      lv_draw_rect_dsc_init(&d);
      d.bg_color = lv_color_hex(s.colour);
      d.bg_opa = s.opa;
      d.radius = s.radius;
      d.border_color = lv_color_hex(s.border);
      d.border_width = s.width;
      d.border_opa = s.width ? LV_OPA_COVER : LV_OPA_TRANSP;
      lv_area_t a = {{ox + s.v[0], oy + s.v[1], ox + s.v[0] + s.v[2] - 1, oy + s.v[1] + s.v[3] - 1}};
      lv_draw_rect(layer, &d, &a);
    }} else if (s.kind == TRIS) {{
      lv_draw_triangle_dsc_t d;
      lv_draw_triangle_dsc_init(&d);
      d.color = lv_color_hex(s.colour);
      d.opa = s.opa;
      for (uint16_t t = 0; t < s.count; t++) {{
        const int16_t *p = s.v + 6 * t;
        for (int k = 0; k < 3; k++) {{
          d.p[k].x = ox + p[2 * k];
          d.p[k].y = oy + p[2 * k + 1];
        }}
        lv_draw_triangle(layer, &d);
      }}
    }} else {{
      lv_draw_line_dsc_t d;
      lv_draw_line_dsc_init(&d);
      d.color = lv_color_hex(s.colour);
      d.opa = s.opa;
      d.width = s.width;
      d.round_start = 1;
      d.round_end = 1;
      for (uint16_t t = 0; t < s.count; t++) {{
        const int16_t *p = s.v + 4 * t;
        d.p1.x = ox + p[0];
        d.p1.y = oy + p[1];
        d.p2.x = ox + p[2];
        d.p2.y = oy + p[3];
        lv_draw_line(layer, &d);
      }}
    }}
  }}
  if (art->corners == NONE) return;
  // Round the corners off over anything that crossed them: a border of the page's colour whose inner edge is
  // the art's rounded outline. Sides without rounded corners are pushed outside the object, where it is clipped.
  const int32_t r = art->radius, b = 2 * r;
  lv_draw_rect_dsc_t d;
  lv_draw_rect_dsc_init(&d);
  d.bg_opa = LV_OPA_TRANSP;
  d.radius = r + b;
  d.border_width = b;
  d.border_color = lv_obj_get_style_bg_color(lv_obj_get_screen(obj), LV_PART_MAIN);
  d.border_opa = LV_OPA_COVER;
  lv_area_t a = {{box.x1 - b, box.y1 - b, box.x2 + b, box.y2 + b}};
  if (art->corners == LEFT) a.x2 += 2 * (r + b);
  lv_draw_rect(layer, &d, &a);
}}

inline void attach(lv_obj_t *obj, const Art &art) {{
  lv_obj_add_event_cb(obj, draw, LV_EVENT_DRAW_MAIN, const_cast<Art *>(&art));
}}

}}  // namespace tab5_art
'''


GENERATED = 'Generated by tools/lay_out_panes.py: edit tools/dashboard/vector.py, not this file.'
