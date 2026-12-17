"""Yoshi, the golden retriever on the Home hero: each pose is a short loop of 2–3 frames (the design canvas's
Character — Golden boards). Frames share one 80 × 60 frame with the ground line at y = 56, so any frame
replaces another in place. images/render.py rasterises them; the dashboard plays them with an animimg.
"""
import math

COAT, SHADE, INK, MARK, TONGUE, WATER, BELLY = ('#E9CC93', '#D3AE6C', '#2B2219', '#5A6B61', '#E58C8C', '#3E7CB1',
                                               '#F4E2BC')
SHINE, PEE, WHITE = '#CFE3EE', '#5B9BD5', '#FFFEFA'  # the pee is blue, like water, rather than yellow
VIEWBOX = '-10 0 80 60'
SCALE = 1.6   # on the Home hero: 128 × 96 px, beside the door of the 3x house
AT = (232, 415)  # the frame's top-left corner on the hero, in hero units: by the door
NIGHT_DARKEN = 38  # after sunset Yoshi (and his hat) are recoloured black at this opacity, 0-255


def e(cx, cy, rx, ry, fill=COAT, rot=None):
    t = f' transform="rotate({rot} {cx} {cy})"' if rot is not None else ''
    return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{fill}"{t}/>'


def c(cx, cy, r, fill=COAT):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}"/>'


def r(x, y, w, h, fill=COAT):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{min(w, h) / 2}" fill="{fill}"/>'


def p(d, stroke=COAT, w=7):
    return (f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{w}" stroke-linecap="round" '
            f'stroke-linejoin="round"/>')


def group(transform, *parts):
    return [f'<g transform="{transform}">', *parts, '</g>']


def leg(points, fill=COAT, w=6, paw=(3.6, 2.6), toe=-1):
    """A leg through its joints (shoulder or hip, then elbow, knee or hock, ...) to the paw: the paw is an
    ellipse at the last point, `toe` units towards the head."""
    (x, y), *rest = points
    d = f'M{x:g} {y:g}' + ''.join(f' L{x:g} {y:g}' for x, y in rest)
    (px, py), (rx, ry) = points[-1], paw
    return [p(d, fill, w), e(round(px + toe, 2), round(py, 2), rx, ry, fill)]


def shift(points, dx, dy=0):
    return [(x + dx, y + dy) for x, y in points]


# Standing: the front leg nearly straight, the wrist a little back; the hind leg's hock angled back. Paws on the
# ground line (y = 56). The far legs are the near ones moved along the body, in the shade.
FORE = [(17, 37), (17.8, 49.5), (16.5, 53.4)]
FEET = 53.4  # where his paws meet the ground, in the frame's own units (top 0, 60 high)
HIND = [(50, 37), (54, 47.5), (51, 53.4)]


def far_legs(fore=FORE, hind=HIND):
    return [*leg(shift(hind, -6), SHADE), *leg(shift(fore, 6), SHADE)]


def near_legs(fore=FORE, hind=HIND):
    return [*leg(hind), *leg(fore)]


# Sitting: the front legs straight down to the wrist, the paws forward; the hind foot lies flat along the ground
# from the hock at the back of the haunch.
SIT_FORE, SIT_FORE_FAR = [(19, 38), (19.4, 50), (18, 53.4)], [(28, 39), (28.4, 50), (27, 53.4)]
SIT_HIND = [(49, 52), (50, 53.6), (37, 53.6)]


def sitting_body(tail, over=()):
    """`over`: what lies over the body and the top of the near front leg (a raincoat, the leg coming out under it)."""
    return [*group(f'rotate({tail} 46 46)', p('M46 46 C56 44 62 34 60 24')),
            *leg(SIT_FORE_FAR, SHADE, 7.5, (4, 2.6)), e(36, 42, 17, 14), e(40, 47, 9, 7, SHADE),
            *leg(SIT_HIND, COAT, 5.5, (4.2, 2.5), -1.5), e(22, 31, 10, 15), *leg(SIT_FORE, COAT, 7.5, (4, 2.6)), *over]


def standing_body(bounce=0):
    return [*far_legs(), *group(f'translate(0 {bounce})', e(34, 32, 20, 10), e(46, 33, 9, 8, SHADE)), *near_legs()]


# ------------------------------------------------------------------ the hooded raincoat (rain and snow)
# Awake, lying down and asleep have a twin in a hooded raincoat for wet days ('_rain') and one with snow lying on it
# ('_snow'): the same frames with the coat drawn over the back and chest, so timings, the frame and the ground line
# stay. The hood covers the head, the face showing through a dark-rimmed opening, the ear a bump in the hood.
RAINCOAT, RAINCOAT_SHADE, HEM, STRIP, SNOW, SNOW_SHADOW = ('#2F6B50', '#285C45', '#1F4A37', '#E4EBE1', '#FCFDFA',
                                                            '#D5DFE2')
COATS = ('rain', 'snow')


def raincoat(body, haunch, box, strip, hem):
    """The coat over the body's ellipses `body` (cx, cy, rx, ry): a band `box` (x, y, w, h) clipped to them, darker
    over the `haunch` as the fur is, with a reflective strip and a dark hem at those heights."""
    shape = ''.join(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"/>' for cx, cy, rx, ry in body)
    x, y, w, h = box
    band = lambda top, height, fill: f'<rect x="{x}" y="{top}" width="{w}" height="{height}" fill="{fill}"/>'
    return [f'<clipPath id="coat">{shape}</clipPath>',
            '<clipPath id="coat_haunch"><ellipse cx="{}" cy="{}" rx="{}" ry="{}"/></clipPath>'.format(*haunch),
            '<g clip-path="url(#coat)">', band(y, h, RAINCOAT),
            f'<g clip-path="url(#coat_haunch)">{band(y, h, RAINCOAT_SHADE)}</g>',
            band(strip, 2, STRIP), band(hem, 2, HEM), '</g>']


def snow(cx, cy, rx, ry):  # a drift of snow, its shadow under it
    return [e(cx, cy, rx, ry, SNOW_SHADOW), e(cx, round(cy - 0.6, 2), round(rx - 0.3, 2), round(ry - 0.2, 2), SNOW)]


def drifts(coat, spots, dy=0):
    return [part for x, y, rx, ry in spots for part in snow(x, round(y + dy, 2), rx, ry)] if coat == 'snow' else []


def hood(coat, head, face, muzzle, ear, cap):
    """Over the head: the hood `head` (cx, cy, rx, ry), the face's opening `face` with its rim, the `muzzle` through
    it, the ear's bump `ear` (cx, cy, rx, ry, tilt) and, in snow, a cap of snow `cap` on top. The eyes go over it."""
    fx, fy, frx, fry = face
    return [e(*head, RAINCOAT),
            f'<ellipse cx="{fx}" cy="{fy}" rx="{frx}" ry="{fry}" fill="{COAT}" stroke="{HEM}" stroke-width="1.3"/>',
            e(*muzzle), e(*ear[:4], RAINCOAT_SHADE, rot=ear[4]), *drifts(coat, [cap])]


def awake(f, coat=None):  # sitting by the door, wagging
    face = [c(3.5, 16.5, 2.2, INK), c(15, 11, 1.5, INK), p('M6 22 Q9 24 12 22', INK, 1.2)]
    if not coat:
        return [*sitting_body([0, -25][f]), c(19, 14, 10), e(9, 18, 7, 5), e(24, 16, 4.5, 8, SHADE), *face]
    over = [*raincoat([(36, 42, 17, 14), (22, 31, 10, 15), (40, 47, 9, 7)], (40, 47, 9, 7), (11, 19, 52, 26), 33, 43),
            e(22, 25.6, 8.2, 2.6, HEM),
            *drifts(coat, [(30, 23, 2.6, 1.5), (35, 29.2, 4.2, 1.8), (42.5, 29.5, 4.4, 1.8), (49, 32, 3, 1.5)])]
    return [*sitting_body([0, -25][f], over), c(19, 14, 10),
            *hood(coat, (19.5, 13.5, 11, 11), (13, 15.2, 6.2, 7.2), (9, 18, 7, 5), (24.5, 9.5, 3.2, 4.6, 20),
                  (20.5, 3.7, 5.2, 1.8)), *face]


def asleep(f, coat=None):  # breathing, the Zz rising; in snow, the snow on his back rises with him
    lift = [0, 0.8, 0][f]
    zz = [[('M16 2 h6 l-6 7 h6', 1.6)],
          [('M16 2 h6 l-6 7 h6', 1.6), ('M26 -10 h8 l-8 9 h8', 1.9)],
          [('M17 0 h6 l-6 7 h6', 1.6), ('M27 -12 h8 l-8 9 h8', 1.9)]][f]
    body, haunch = (34, 20 - lift, 27, 12 + lift), (48, 17 - lift, 13, 10)
    over = [*raincoat([body, haunch], haunch, (21, -2, 42, 29), 17.5, 25), e(23.6, 19, 2.6, 8.4, HEM),
            *drifts(coat, [(26.5, 10, 4, 1.7), (35, 8.7, 5, 1.8), (44.5, 8.1, 4.6, 1.7), (53, 9.8, 3.6, 1.6)],
                    -2 * lift)] if coat else []
    head = ([e(11, 20, 11, 8.5), *hood(coat, (12, 19.5, 11.6, 9.2), (5.2, 21.2, 5.6, 6.2), (2, 24, 6.5, 4.2),
                                      (16.5, 12, 3, 4.2, 40), (12.5, 11.4, 4.8, 1.6))] if coat else
            [e(11, 20, 11, 8.5), e(2, 24, 6.5, 4.2), e(15, 21, 4.2, 7, SHADE, rot=-25)])
    return group('translate(0 23)',
                 e(*body), e(*haunch, SHADE), *over, p('M58 24 C64 31 52 36 38 33', w=6),
                 *leg([(52, 28), (54, 30.4), (40, 30.4)], SHADE, 5, (4, 2.3), -1.5),
                 r(-2, 26, 22, 7), e(-1, 30, 4, 2.6), *head,
                 c(-3.6, 23.4, 2, INK), p('M5 18 Q7.5 20.2 10 18', INK, 1.4), *[p(d, MARK, w) for d, w in zz])


def alert(f):  # ears up, one twitching; a bouncing "!"
    bang = [0, -1.5][f]
    return [*sitting_body(0),
            *group('rotate(-10 22 22)', c(19, 13, 10), e(9, 17, 7, 5), e(25, 9, 4, 7.5, SHADE, rot=[25, 40][f]),
                   c(3.5, 15.5, 2.2, INK), c(15, 10, 2, INK), c(15.6, 9.4, 0.6, '#FFFEFA'),
                   p('M7 21 Q9.5 22.5 12 21', INK, 1.2)),
            p(f'M1 {1.5 + bang} V{6.5 + bang}', MARK, 2.2), c(1, 10 + bang, 1.2, MARK)]


def lying(f, coat=None):  # head up, the tail thumping
    tail = ['M58 48 C66 50 65 53.5 55 53.5', 'M58 48 C65 44 68 47 64 52', 'M58 48 C66 50 65 53.5 55 53.5'][f]
    over = [*raincoat([(36, 46, 24, 10), (17, 40, 9, 11), (50, 45, 12, 9)], (50, 45, 12, 9), (7, 28, 56, 18), 39.5, 44),
            e(18, 36.6, 7.2, 2.3, HEM),
            *drifts(coat, [(29, 37.5, 4, 1.7), (38.5, 36.7, 5, 1.8), (48.5, 36.8, 4.4, 1.7), (56.5, 39.5, 2.6, 1.4)])
            ] if coat else []
    head = ([c(14, 26, 9.5), *hood(coat, (14.5, 25.5, 10.5, 10.5), (8.6, 27.6, 5.8, 6.8), (5, 29.5, 6.5, 4.6),
                                   (19.5, 18.5, 3, 4.4, 20), (15.5, 16.2, 5, 1.7))] if coat else
            [c(14, 26, 9.5), e(5, 29.5, 6.5, 4.6), e(20, 28, 4.2, 7.5, SHADE)])
    return [p(tail, w=5), *leg([(22, 46), (21, 50), (7, 50)], SHADE, 6, (3.6, 2.6), -1.5), e(36, 46, 24, 10),
            e(50, 45, 12, 9, SHADE), *leg([(54, 51.5), (55.5, 53.4), (42, 53.4)], COAT, 5.5, (4, 2.5), -1.5),
            e(17, 40, 9, 11), *over, *leg([(20, 47), (19, 53), (2, 53)], COAT, 6, (4, 2.8), -1.5),
            *group(f'rotate({[0, -6, 0][f]} 16 34)', *head,
                   c(-0.6, 28.4, 2.1, INK), c(10.5, 23.5, 1.5, INK), p('M3 33 Q5.5 34.8 8 33', INK, 1.2))]


def happy(f):  # standing, wagging and panting
    bounce, tongue = [0, -0.8, 0][f], [3.4, 4.4, 3.4][f]
    return [*group(f'rotate({[0, 18, -14][f]} 52 29)', p('M52 29 C60 24 63 15 59 7')), *standing_body(bounce),
            *group(f'translate(0 {bounce})', e(16, 29, 8, 10), c(13, 16, 10), e(3, 21, 7, 5),
                   e(18, 18, 4.5, 8, SHADE), e(1.5, 23.6 + tongue, 2.4, tongue, TONGUE), c(-2.5, 19.5, 2.2, INK),
                   c(9.5, 12.8, 1.5, INK), p('M-1 24.5 Q2.5 26.5 6 24', INK, 1.2))]


def sniffing(f, what='water'):  # nose down: to a drop of water (a leak), the ground at a pine's foot, or the pond
    bob = [0, 1.5][f]
    marks = [['M-8 44 q-1.5 -1.5 0 -3'], ['M-4.5 42 q-1.5 -1.5 0 -3', 'M-1 40 q-1.5 -1.5 0 -3']][f]
    fore = [(17, 39), (15.5, 47), (16.5, 53.4)]
    return [p('M52 30 C59 27 62 20 60 13'), *far_legs(fore), e(34, 32, 20, 10), e(46, 33, 9, 8, SHADE),
            *near_legs(fore), e(15, 36, 8, 8),
            *group(f'translate(0 {bob})', c(10, 41, 9), e(1.5, 47, 6.5, 4.5, rot=30), e(15, 41, 4.2, 7.5, SHADE, rot=-15),
                   c(-3, 50.5 - bob, 2, INK), c(6.5, 38.5, 1.4, INK)),
            *{'water': [f'<path d="M-6 47 C-6 47 -9 51 -9 52.5 a3 3 0 0 0 6 0 C-3 51 -6 47 -6 47 Z" fill="{WATER}"/>'],
              'ground': [],
              'pond': [ring(-4, 55, 3 + 3 * f, 0.9 + 0.6 * f), ring(-4, 55, 7 - 3 * f, 1.8 - 0.6 * f)]}[what],
            *[p(d, MARK, 1) for d in marks]]


def ring(cx, cy, rx, ry):  # a ripple on the water
    return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{SHINE}" stroke-width="0.9"/>'


# The play bow: the hind legs up from the paws to the hip, the hock back; the forearms flat from elbow to paw.
BOW_HIND = [(46, 31), (51, 44), (46.5, 53.4)]
BOW_FORE = [(20, 51), (17, 53), (-2, 53)]


def stretch(f):  # play bow, wagging
    sink = [0, 1.2, 0.6][f]
    return [*group(f'rotate({[0, -16, 14][f]} 52 27)', p('M52 27 C58 20 60 12 57 5')),
            *leg(BOW_HIND, SHADE), *leg(shift(BOW_FORE, 5, -3.5), SHADE, 5.5, (3.4, 2.4)),
            e(32, 36 + sink / 2, 21, 9, rot=-24), e(46, 30, 9, 8, SHADE), *leg(shift(BOW_HIND, 6)),
            *leg(BOW_FORE, COAT, 6, (4, 2.8), -1.5),
            *group(f'translate(0 {sink})', c(11, 40, 9.5), e(2, 44, 6.5, 4.6), e(16, 41, 4.2, 7.5, SHADE, rot=-10),
                   c(-3.6, 43, 2.1, INK), c(7.5, 37.5, 1.4, INK), p('M0 47.5 Q2.5 49.3 5 47.5', INK, 1.2))]


# ------------------------------------------------------------------ night: other sleeping spots and circling
def rot(deg, x, y, *parts):
    return group(f'rotate({deg} {x} {y})', *parts)


def mirror(parts):
    return group('translate(60 0) scale(-1 1)', *parts)


def belly_up(f):  # on its back, paws in the air; the belly rises, a hind then a front paw twitches
    rise, hind, front = [0, 0.8, 0][f], [0, 12, 0][f], [0, 0, -12][f]
    # up from the shoulder to the elbow, the forearm folded over towards the head with the paw hanging; the hind
    # leg up and back to the knee, the lower leg and paw folded forward towards the head
    fore = lambda x, deg, fill: rot(deg, x, 44, *leg([(x, 44), (x + 1, 34), (x - 6, 30)], fill, 5, (3.2, 2.4), -0.5))
    hind_leg = lambda x, deg, fill: rot(deg, x, 44, *leg([(x, 44), (x + 6, 35), (x + 1, 28)], fill, 5.5, (3.2, 2.4), -0.8))
    return [p('M54 49 C60 50 64 52 67 54', w=5),
            *fore(17, 14 + front, SHADE), *hind_leg(48, -14 + hind, SHADE),
            e(33, 48 - rise / 2, 22, 8 + rise / 2), e(33, 45 - rise, 13, 4 + rise / 2, BELLY),
            *fore(23, 24 + front, COAT), *hind_leg(42, -24 + hind, COAT),
            e(10, 54, 6.5, 2.6, SHADE), c(7, 48, 8.5), e(-1.5, 45, 5.5, 4, rot=-35),
            c(-5, 41.6, 1.9, INK), p('M4 49.5 Q6.5 47.8 9 49.5', INK, 1.2), e(-5.2, 49.2, 1.7, 3, TONGUE, rot=-12),
            p('M28 24 h4 l-4 5 h4', MARK, 1.3)]


def sprawl(f):  # flat on its side, legs out, paddling in a dream
    run = [0, 10, -10][f]
    fore = [(18, 50), (8, 51.5), (0, 50)]
    hind = [(46, 50), (55, 52), (64, 50.5)]
    return [p('M54 47 C60 47 64 49 68 49', w=5),
            *rot(run, 18, 49, *leg(shift(fore, 0, -3), SHADE, 5, (3.2, 2.4), -1)),
            *rot(-run, 46, 49, *leg(shift(hind, 0, -3), SHADE, 5, (3.2, 2.4), 1)),
            e(32, 45, 22, 9.5), e(46, 45, 9, 7.5, SHADE),
            *rot(-run, 18, 51, *leg(fore, COAT, 5.5, (3.4, 2.5), -1)), *rot(run, 46, 51, *leg(hind, COAT, 5.5, (3.4, 2.5), 1)),
            e(11, 50, 6, 3, SHADE), c(9, 45.5, 8), e(0, 48.5, 6, 4.2),
            c(-5, 48.3, 1.9, INK), p('M6 43 Q8.5 44.8 11 43', INK, 1.2),
            p('M24 27 h5 l-5 6 h5', MARK, 1.4) if f else p('M24 29 h4 l-4 5 h4', MARK, 1.2)]


def stand():
    return [*far_legs(), e(34, 32, 20, 10), e(46, 33, 9, 8, SHADE),
            p('M52 30 C58 30 62 34 64 40'), *near_legs(), e(16, 29, 8, 10),
            c(13, 17, 10), e(3, 21, 7, 5), e(18, 19, 4.5, 8, SHADE), c(-2.5, 19.5, 2.2, INK),
            c(9.5, 13.8, 1.5, INK), p('M-1 24.5 Q2.5 26.5 6 24', INK, 1.2)]


def curve_side():  # bent into a C: head swung back and down, nose to the floor looking for the spot
    return [p('M50 31 C57 25 57 17 53 12'), *far_legs(),
            e(33, 32, 19, 10, rot=-4), e(46, 32, 9, 8, SHADE), *near_legs(),
            e(18, 29, 8, 9), e(28, 27, 10, 6, rot=12),
            *rot(28, 41, 27, c(41, 27, 9), e(49.5, 30.5, 6.3, 4.4, rot=10), e(36, 29, 4.2, 7.5, SHADE, rot=12),
                 c(55.2, 31.8, 2, INK), c(44.5, 24, 1.4, INK))]


def front_view():  # facing out mid-turn, head tilted down to the floor
    return [p('M37 42 C45 38 47 31 45 26', w=6), e(30, 34, 10.5, 12.5), r(21.5, 37, 6, 18.5), r(32.5, 37, 6, 18.5),
            e(24.5, 55, 4, 2), e(35.5, 55, 4, 2),
            *rot(-8, 30, 22, e(19.5, 25, 4.5, 8.5, SHADE), e(40.5, 25, 4.5, 8.5, SHADE), c(30, 22, 10),
                 e(30, 29, 5.6, 4.6, BELLY), c(30, 31.5, 2, INK),
                 p('M25 21 q1.5 1.2 3 0', INK, 1.2), p('M32 21 q1.5 1.2 3 0', INK, 1.2))]


def rear_view():  # walking away mid-turn: rump, hind legs, tail up, the head down behind the back
    return [*rot(10, 30, 24, e(21.5, 25, 4.3, 7.5, SHADE), e(38.5, 25, 4.3, 7.5, SHADE), c(30, 23, 8.5)),
            e(30, 30, 11, 8.5, SHADE), *leg([(24.5, 38), (23.5, 48), (24.5, 54)], SHADE, 7, (4, 2)),
            *leg([(35.5, 38), (36.5, 48), (35.5, 54)], SHADE, 7, (4, 2)),
            e(30, 37, 12.5, 11.5), p('M30 31 C30 23 34 17 39 13')]


def circling(f):  # wakes, gets up, circles nose down looking for the spot, sinks into a bow
    return [lambda: lying(0), stand, curve_side, rear_view, lambda: mirror(curve_side()), front_view,
            lambda: stretch(0)][f]()


# ------------------------------------------------------------------ the wedding anniversary: running with a bouquet
STEM, LEAF, ROSE, ROSE_IN, BLOOM, RIBBON = '#6E9B4E', '#86B06E', '#F2A9BA', '#DE7F97', '#FFFEFA', '#EE9DB2'


def stems():
    """The bouquet's stems, held crosswise between the jaws: the cut ends stick out under the nose."""
    return [*[p(d, STEM, 1.3) for d in ('M9 21.5 L-8.5 23.5', 'M9 22.5 L-8 25.5', 'M8 21 L-7.5 20.5')],
            e(-5.5, 21.5, 2.6, 1.2, LEAF, rot=-10)]


def blooms(f):
    """The flowers, on the far side of the mouth against the cheek and chest; the ribbon's tails flutter."""
    flutter = [0, 2, 0, -2][f]
    return [e(10, 31, 3.6, 1.6, LEAF, rot=-30), e(19, 27, 3.4, 1.5, LEAF, rot=20), e(14, 34, 3, 1.4, LEAF, rot=60),
            c(9.5, 26.5, 3.8, ROSE), c(9.5, 26.5, 1.7, ROSE_IN), c(15, 29.5, 3.3, BLOOM), c(16.5, 24.5, 3.2, ROSE),
            c(16.5, 24.5, 1.4, ROSE_IN), c(12, 32.5, 2.6, ROSE), c(12, 32.5, 1.1, ROSE_IN),
            *[c(x, y, 0.9, BLOOM) for x, y in ((6.5, 31), (20, 30), (18.5, 32.5), (8, 33.5))],
            p(f'M6 23 C4 27 {2 + flutter} 30 {3 + flutter} 35', RIBBON, 1.6),
            p(f'M6.5 23 C7.5 27 {9 + flutter} 30 {8 + flutter} 36', RIBBON, 1.6), c(6.2, 22.8, 1.9, RIBBON)]


def limb(x, y, upper, lower, lengths, fill):
    """A leg from the hip or shoulder at (x, y): two segments at these angles from straight down, in degrees,
    positive towards the head (left); the paw at the end."""
    (l1, l2), a1, a2 = lengths, math.radians(upper), math.radians(upper + lower)
    kx, ky = x - l1 * math.sin(a1), y + l1 * math.cos(a1)
    px, py = kx - l2 * math.sin(a2), ky + l2 * math.cos(a2)
    return [p(f'M{x} {y} L{kx:.2f} {ky:.2f} L{px:.2f} {py:.2f}', fill, 6), e(round(px - 1, 2), round(py, 2), 3.6, 2.6, fill)]


# The gallop in four steps: stretched out in the air, the front paws land, gathered in the air, the hind paws push
# off. Per step: (front upper, front lower), (hind upper, hind lower), lift, tilt (degrees, positive nose up).
GALLOP = [((58, -10), (-38, -12), -3, 0),
          ((12, -4), (10, -64), 0, -3),
          ((-18, -48), (52, -34), -4, 2),
          ((34, -70), (22, -36), -1, 4)]
FRONT_LEG, HIND_LEG = (11, 12), (12, 11.5)


BALL, BALL_SEAM, KONG, KONG_SHINE = '#CFE04A', '#F6F8E4', '#222222', '#4C4C4C'


def ball(f=0):
    """A tennis ball in the mouth, the muzzle over its top and the open lower jaw under it."""
    return [c(-1, 24.6, 4.3, BALL), p('M-4.6 22.2 C-2.5 24 -2.5 26.2 -4.1 27.8', BALL_SEAM, 0.9),
            p('M2.4 21.6 C0.4 23.4 0.4 25.8 2 27.6', BALL_SEAM, 0.9)]


def knob(x, y):  # a bone's end: two knobs, one above the other
    return [c(x, y - 2.3, 2.7, KONG), c(x, y + 2.3, 2.7, KONG)]


def kong(f=0):
    """A big black rubber bone held across the mouth like a stick, between the muzzle and the chin: one end out in
    front, the other at the corner of the mouth."""
    return [p('M-5 23.8 L9.5 23.8', KONG, 4.2), *knob(-6, 23.8), *knob(10.5, 23.8), p('M-4 22.9 L8.5 22.9', KONG_SHINE, 0.9)]


def tongue(f):
    """Mouth open, the tongue out of its side, flapping back in the wind."""
    flap = [0, 14, 4, -8][f]
    return [e(6.5, 28, 2.4, 4.6, TONGUE, rot=28 + flap)]


# What he carries on a run: the anniversary's bouquet, a toy, or nothing with his tongue out. Per carry: what lies
# behind the head, what the muzzle closes over (a toy, so the jaws hold it), what lies between the muzzle and the
# lower jaw, the jaw and what lies over it, and what lies over the cheek.
nothing = lambda *f: []
HINGE = (9.5, 23.6)  # the corner of the mouth, where the lower jaw pivots
CHIN = e(4.5, 26.6, 5.5, 2.6)  # the lower jaw under a bone held across the mouth, running into the neck
OPEN_JAW = group(f'rotate(-16 {HINGE[0]} {HINGE[1]})', e(4.5, 24, 5.5, 2.4))  # the jaw closed, swung open on its hinge
CARRY = {
    'bouquet': (nothing, nothing, stems, lambda f: [e(4.5, 24, 5.5, 2.4)], blooms),
    'ball': (nothing, ball, nothing, lambda f: OPEN_JAW, nothing),
    'kong': (nothing, nothing, lambda: [CHIN, *kong()], nothing, nothing),
    'tongue': (nothing, nothing, nothing, lambda f: [*tongue(f), e(4, 25, 5.5, 2.4, rot=10)], nothing),
}


def running(f, carry='bouquet'):  # galloping, something in the mouth
    far, held, under, jaw, over = CARRY[carry]
    (fu, fl), (hu, hl), lift, tilt = GALLOP[f]
    shoulder, hip = (17, 33 + lift), (47, 33 + lift)
    return group(f'rotate({tilt} 34 32)',
                 p(f'M52 {30 + lift} C57 {28 - lift} 61 {25 + [0, 2, 0, -2][f]} 64 {22 + lift}', w=6),
                 # the far legs a little behind the near ones in the stride, in the shade
                 *limb(*hip, hu - 14, hl, HIND_LEG, SHADE), *limb(*shoulder, fu - 14, fl, FRONT_LEG, SHADE),
                 e(34, 31 + lift, 21, 9.5, rot=-3),
                 *limb(*hip, hu, hl, HIND_LEG, COAT), *limb(*shoulder, fu, fl, FRONT_LEG, COAT),
                 *group(f'translate(0 {lift})', e(47.5, 32, 9, 8, SHADE), e(17.5, 33, 6.5, 7.5),
                        e(15, 27, 8, 9.5), *far(), c(13, 15, 10), *held(), e(3, 19.5, 7, 4.2), *under(), *jaw(f),
                        e(19.5, 16.5, 4.5, 8, SHADE, rot=[28, 36, 28, 20][f]), c(-2.5, 18, 2.2, INK),
                        c(9.5, 11.8, 1.5, INK), *over(f)))


# ------------------------------------------------------------------ outings: walking, at a pine, by the pond
# The walk in four steps. Each leg's paw moves back along the ground for two steps, then swings forward lifted;
# the near front and far hind legs move together, the other pair half a stride later. Per phase: (dx, lift).
STRIDE = [(-3.5, 0), (0, 0), (3.5, 0), (0, 3)]


def walk_fore(phase, dx=0):
    sx, lift = STRIDE[phase]
    return [(17 + dx, 37), (17.8 + dx + sx / 2 + (2 if lift else 0), 49.5 - lift), (16.5 + dx + sx, 53.4 - lift)]


def walk_hind(phase, dx=0):
    sx, lift = STRIDE[phase]
    return [(50 + dx, 37), (54 + dx + sx * 0.6 + (1.5 if lift else 0), 47.5 - lift * 0.6), (51 + dx + sx, 53.4 - lift)]


def walking(f):  # trotting along, head up, the tail waving
    bob = [0, -0.6, 0, -0.6][f]
    near, far = f, (f + 2) % 4
    return [*group(f'rotate({[6, -4, 6, -4][f]} 52 29)', p('M52 29 C59 26 63 19 61 12')),
            *leg(walk_hind(near, -6), SHADE), *leg(walk_fore(far, 6), SHADE),
            *group(f'translate(0 {bob})', e(34, 32, 20, 10), e(46, 33, 9, 8, SHADE)),
            *leg(walk_hind(far)), *leg(walk_fore(near)),
            *group(f'translate(0 {bob})', e(16, 29, 8, 10), c(13, 17, 10), e(3, 21, 7, 5),
                   e(18, 19, 4.5, 8, SHADE, rot=[4, -4, 4, -4][f]), c(-2.5, 19.5, 2.2, INK),
                   c(9.5, 13.8, 1.5, INK), p('M-1 24.5 Q2.5 26.5 6 24', INK, 1.2))]


def peeing(f):  # the near hind leg lifted towards the tree behind him, a stream, a puddle at its foot
    stream = [None, 'M55 41 C61 38 65 41 67.5 48', 'M55 41 C61 37.5 65.5 40 68 47'][f]
    lifted = [(49, 36), (58, 31), (65, 33)]
    return [*group('rotate(-10 52 29)', p('M52 29 C59 24 62 16 58 9')), *far_legs(),
            e(34, 32, 20, 10), e(46, 33, 9, 8, SHADE),
            *([p(stream, PEE, 1.5), e(66.5, 55.6, 3 + f, 0.9, PEE)] if stream else []),
            *leg(lifted, COAT, 6, (3.4, 2.4), 1), *leg(FORE),
            e(16, 29, 8, 10), c(13, 17, 10), e(3, 21, 7, 5), e(18, 19, 4.5, 8, SHADE),
            c(-2.5, 19.5, 2.2, INK), p('M8 13.6 q1.5 1.2 3 0', INK, 1.2), p('M-1 24.5 Q2.5 26.5 6 24', INK, 1.2)]


def watching(f):  # sitting by the door, the head turned out to follow butterflies: looking left, up, or right
    dx, up, tilt = [(-2.2, 0, -8), (0, -1.2, 0), (2.2, 0, 10)][f]
    return [*sitting_body(-10),
            *rot(tilt, 20, 22, e(11, 17, 4.3, 9, SHADE, rot=14), c(20, 13, 10), e(30.5, 17.5, 4.1, 8.8, SHADE, rot=-18),
                 e(20 + dx, 20 + up / 2, 6.2, 5.2), c(20 + dx, 18 + up / 2, 2.2, INK),
                 p(f'M17 {23.5 + up / 2} Q{20 + dx} {25.5 + up / 2} 23 {23.5 + up / 2}', INK, 1.1),
                 c(16.2 + dx, 11.5 + up, 1.6, INK), c(23.8 + dx, 11.5 + up, 1.6, INK),
                 c(16.6 + dx, 11 + up, 0.5, WHITE), c(24.2 + dx, 11 + up, 0.5, WHITE))]



# ------------------------------------------------------------------ play and grooming at home
GRASS = '#86B06E'


def on_back(rise=0, fore_deg=(14, 24), hind_deg=(-14, -24), tongue=True):
    """On his back, as belly up: the legs up and folded, the head upside down on the ground. Degrees turn the far
    and near legs about the shoulder and the hip."""
    fore = lambda x, deg, fill: rot(deg, x, 44, *leg([(x, 44), (x + 1, 34), (x - 6, 30)], fill, 5, (3.2, 2.4), -0.5))
    hind_leg = lambda x, deg, fill: rot(deg, x, 44, *leg([(x, 44), (x + 6, 35), (x + 1, 28)], fill, 5.5, (3.2, 2.4), -0.8))
    return [p('M54 49 C60 50 64 52 67 54', w=5),
            *fore(17, fore_deg[0], SHADE), *hind_leg(48, hind_deg[0], SHADE),
            e(33, 48 - rise / 2, 22, 8 + rise / 2), e(33, 45 - rise, 13, 4 + rise / 2, BELLY),
            *fore(23, fore_deg[1], COAT), *hind_leg(42, hind_deg[1], COAT),
            e(10, 54, 6.5, 2.6, SHADE), c(7, 48, 8.5), e(-1.5, 45, 5.5, 4, rot=-35),
            c(-5, 41.6, 1.9, INK), p('M4 49.5 Q6.5 47.8 9 49.5', INK, 1.2),
            *([e(-5.2, 49.2, 1.7, 3, TONGUE, rot=-12)] if tongue else [])]


def rolling(f):  # on his back in the grass, rocking from shoulder to shoulder, the legs kicking; blades flying
    tilt, fore, hind = [(-5, (4, 30), (-30, -8)), (0, (24, 8), (-6, -34)), (5, (4, 30), (-30, -8)),
                        (0, (24, 8), (-6, -34))][f]
    blades = [[(-6, 50, -40), (62, 48, 30)], [(2, 46, -20), (58, 44, 25), (30, 38, 70)],
              [(-4, 47, -60), (66, 50, 50)], [(6, 44, -30), (52, 42, 15)]][f]
    return [*rot(tilt, 33, 50, *group(f'translate(0 {-abs(tilt) / 2.5:g})', *on_back(0.6 if f % 2 else 0, fore, hind))),
            *[p(f'M{x} {y} l{2.4 * math.cos(math.radians(a)):.2f} {-2.4 * math.sin(math.radians(a)):.2f}', GRASS, 1.2)
              for x, y, a in blades]]


def scratching(f):  # sitting, the near hind leg up: thigh forward to the knee, the shin up to the paw behind the ear
    paw = [(33, 22.5), (34, 19.5)][f]
    knee = [(27.5, 39), (28, 38)][f]
    joints = [(43, 46), knee, paw]
    return [*group('rotate(-8 46 46)', p('M46 46 C56 44 62 34 60 24')),
            *leg(SIT_FORE_FAR, SHADE, 7.5, (4, 2.6)), e(36, 42, 17, 14),
            e(22, 31, 10, 15), *leg(SIT_FORE, COAT, 7.5, (4, 2.6)),
            *rot(16, 22, 24, c(19, 15, 10), e(9, 19, 7, 5), e(25, 14, 4.5, 8, SHADE, rot=[40, 52][f]),
                 c(3.5, 17.5, 2.2, INK), p('M13 12.5 q2 1.4 4 0', INK, 1.3), p('M6 23 Q9 24.5 12 23', INK, 1.2)),
            # the leg rimmed in shade so it reads against the body; the haunch covers the hip as it does standing
            *leg(joints, SHADE, 8, (4.2, 3.4), 0), *leg(joints, COAT, 6, (3.4, 2.6), 0), e(43.5, 46.5, 8.5, 7.5, SHADE),
            *[p(d, MARK, 1) for d in (['M38 15 l2 -2', 'M40 19 l2.5 0'] if f else ['M39 18 l2.2 -1.4'])]]


DROPS = [[(-8, 12), (-4, 4), (28, 12), (40, 16), (60, 20), (66, 30)],
         [(-9, 22), (2, 2), (22, 6), (48, 12), (64, 24), (-6, 34)],
         [(-6, 8), (10, 0), (34, 10), (54, 14), (68, 28), (-10, 28)]]


def drop(x, y, deg):  # a drop flung off the coat, its streak pointing back at him
    return [e(x, y, 1.1, 1.6, WATER, rot=deg)]


def shaking(f):  # standing four-square, shaking off water head to tail: the head blurs round, ears flung, drops
    twist = [-8, 0, 8][f]
    head = [
        # turned left and up: the far ear flung up, the near one out behind
        [c(13, 17, 10), e(3, 21, 7, 5), e(19, 8, 3.8, 7.5, SHADE, rot=50), e(23, 16, 4.2, 8, SHADE, rot=70),
         c(-2.5, 19.5, 2.2, INK), p('M8 13 q1.5 1.2 3 0', INK, 1.2), p('M-1 24.5 Q2.5 26.5 6 24', INK, 1.2)],
        # facing out mid-shake: both ears straight out to the sides
        [e(1.5, 17, 7.5, 3.8, SHADE, rot=-10), e(24.5, 17, 7.5, 3.8, SHADE, rot=10), c(13, 18, 10),
         e(13, 24.5, 5.4, 4.4, BELLY), c(13, 23, 1.9, INK), p('M8.5 16 q1.5 1.2 3 0', INK, 1.2),
         p('M14.5 16 q1.5 1.2 3 0', INK, 1.2)],
        # turned right: the back of the head, the ears flung the other way
        [e(4, 10, 3.8, 7.5, SHADE, rot=-60), c(13, 17, 10), e(23, 21, 6.5, 4.6), e(9, 18, 4.3, 7.5, SHADE, rot=-20),
         c(28.6, 19.6, 2, INK), p('M16 13 q1.5 1.2 3 0', INK, 1.2), p('M20 24 Q23.5 26 27 23.5', INK, 1.2)],
    ][f]
    arcs = [['M-6 14 q-3 5 0 10', 'M40 18 q3 4 0 8'], ['M-2 10 q-3 6 0 13', 'M28 10 q3 6 0 13', 'M58 22 q3 4 0 8'],
            ['M-6 14 q-3 5 0 10', 'M40 18 q3 4 0 8']][f]
    return [*group(f'rotate({[24, -18, 30][f]} 52 29)', p('M52 29 C60 24 63 15 59 7')),
            *far_legs(), *rot(twist / 3, 34, 32, e(34, 32, 20.5, 10.5), e(46, 33, 9, 8, SHADE)),
            *near_legs(), e(16, 29, 8, 10), *rot(twist, 16, 26, *head),
            *[p(d, MARK, 1) for d in arcs], *[q for x, y in DROPS[f] for q in drop(x, y, 30 if x > 30 else -30)]]


def stretch_leg(f):  # the back stretch after the bow: chest forward, head up, a hind leg pushed out straight behind
    toe = [(61, 50.5), (66.5, 49.5)][f]
    knee = [(55, 44.5), (58.5, 43.5)][f]
    return [p('M52 31 C58 30 63 29 67 27', w=6),
            *leg(shift(HIND, -4), SHADE), *leg([(21, 37), (17, 47), (12.5, 53.4)], SHADE),
            e(33, 33, 20, 9.5, rot=4), e(46, 34.5, 9, 8, SHADE),
            *leg([(49, 37), knee, toe], COAT, 6, (3.4, 2.4), 1.2), *leg([(16, 37), (12, 47), (7, 53.4)]),
            e(15, 30, 8, 9.5, rot=20), c(10, 18, 10), e(0, 21, 7, 4.8, rot=-8), e(15, 20, 4.5, 8, SHADE, rot=12),
            c(-5.4, 19.4, 2.2, INK), p('M5 13.5 q1.5 1.2 3 0', INK, 1.2), p('M-3 24.5 Q0 26 3 24', INK, 1.2)]


def curl():  # spinning after his tail: bent into a C, the head swung round to the rump, jaws open at the tail
    return [p('M51 30 C58 30 62 23 60 14'), *far_legs(),
            e(33, 32, 19, 10, rot=-4), e(46, 32, 9, 8, SHADE), *near_legs(),
            e(18, 29, 8, 9), e(29, 25, 10, 6, rot=20),
            c(40, 20, 9), e(48.5, 20.5, 6, 3.6), e(48, 24.5, 5, 2.2, rot=14), e(50.5, 23, 2, 1.3, TONGUE),
            e(35, 22, 4.2, 7.5, SHADE, rot=-14), c(54, 19.5, 2, INK), c(43.5, 16.5, 1.4, INK)]


def chasing_tail(f):  # round and round: the C, from behind, the C the other way, from the front
    return [curl, rear_view, lambda: mirror(curl()), front_view][f]()


def barking(f):  # reared up on the hind legs, front paws up, head up at a squirrel in a tree; a bark each step
    jaw = [0, 18][f]
    return [*group(f'rotate({[10, -10][f]} 50 40)', p('M50 40 C58 40 62 34 61 26')),
            *leg([(48, 40), (53, 47), (49, 53.4)], SHADE), *leg([(28, 21), (20, 20), (15, 13)], SHADE, 5.5, (3.2, 2.4), -0.5),
            e(36, 30, 18, 9.5, rot=55), e(45, 39, 8, 8, SHADE), *leg([(44, 40), (49, 47), (45, 53.4)]),
            e(26, 19, 7.5, 9, rot=20), *leg([(25, 22), (16, 24), (11, 18)], COAT, 5.5, (3.2, 2.4), -0.5),
            c(21, 10, 9), *rot(-jaw, 18, 13, e(12.5, 13, 5.5, 2.2)), e(12, 9, 6.5, 4, rot=-25),
            e(25.5, 12, 4.3, 7.5, SHADE, rot=-10), c(6.6, 6.6, 2.1, INK), c(17, 6.5, 1.4, INK),
            *([p('M3 12 q-3 2 -3 5', MARK, 1.2), p('M1 7 q-4 0 -5 3', MARK, 1.2)] if f else [])]


def pounce(f=0):  # at a toy on the grass, from the play bow: in the air, the front paws reaching, the hind legs trailing
    return group('rotate(-8 34 30)',
                 p('M52 28 C58 26 62 22 66 20', w=6),
                 *limb(47, 30, -50, 12, HIND_LEG, SHADE), *limb(17, 30, 48, 14, FRONT_LEG, SHADE),
                 e(34, 28, 21, 9.5), e(47.5, 29, 9, 8, SHADE),
                 *limb(47, 30, -60, 16, HIND_LEG, COAT), *limb(17, 30, 56, 10, FRONT_LEG, COAT),
                 e(16, 24, 8, 9.5), c(12, 13, 10), e(2, 17, 7, 4.6), e(18, 14, 4.5, 8, SHADE, rot=50),
                 c(-3.5, 16, 2.2, INK), c(8.5, 10, 1.6, INK), c(9, 9.5, 0.5, WHITE))


def pinning(f=0):  # landed on the toy: front paws pinning it, chest down, rump up, tail going
    return [*group('rotate(14 52 27)', p('M52 27 C58 20 60 12 57 5')),
            *leg(BOW_HIND, SHADE), e(32, 36, 21, 9, rot=-24), e(46, 30, 9, 8, SHADE), *leg(shift(BOW_HIND, 6)),
            *leg([(20, 48), (12, 51), (4, 52)], SHADE, 5.5, (3.4, 2.4), -1),
            *leg([(20, 51), (11, 53), (1, 51.6)], COAT, 6, (4, 2.8), -0.5),
            c(13, 39, 9.5), e(4, 43, 6.5, 4.6), e(18, 40, 4.2, 7.5, SHADE, rot=-10),
            c(-1.6, 42, 2.1, INK), c(9.5, 36.5, 1.4, INK), p('M2 46.5 Q4.5 48.3 7 46.5', INK, 1.2)]

# ------------------------------------------------------------------ round the house: galloping towards us and away
PAD = '#C29A5B'  # a paw's sole, seen from behind
# Running away, a gallop's four beats: (bob, tilt in degrees, near hind paw lifted, far one lifted, ears flung): a
# paw planted on the left, all four in the air, planted on the right, landing.
BEATS = [(0, -5, 0, 9, 10), (-4, 0, 7, 7, -25), (0, 5, 9, 0, 10), (1.5, 0, 0, 0, 25)]


def running_front(f):  # towards us, as a retriever runs at you: head low in its ruff, drop ears, a front paw curled up
    bob, tilt = [0, -3, 0, 1][f], [-3, 0, 3, 0][f]
    near, far = [(0, 1), (1, 1), (1, 0), (0, 0)][f]  # the front paws: planted, or curled up
    flap = [6, -16, 6, 14][f]  # the ears' tips: lifted off the cheeks in the air, down on landing
    hind_up = [(1, 0), (1, 1), (0, 1), (0, 0)][f]

    def front(x, lifted, side):
        if not lifted:  # planted, reaching a little out
            return leg([(x, 39), (x + side * 0.6, 47), (x + side * 0.9, 54)], COAT, 6.5, (4, 2.6))
        # lifted: the forearm forward and up towards us, the paw hanging from the curled wrist
        return [*leg([(x, 39), (x + side * 0.4, 44)], COAT, 7, (0, 0)), e(x + side * 0.4, 46.5, 4, 3.2)]

    hind = lambda x, up: leg([(x, 44), (x, 50 - 2 * up), (x, 54 - 4 * up)], SHADE, 5.5, (3.4, 2))
    return group(f'translate(0 {bob}) rotate({tilt} 30 54)',
                 e(30, 30, 13, 8, SHADE),  # the back, behind the shoulders
                 *hind(26.5, hind_up[0]), *hind(33.5, hind_up[1]),  # close together, behind the chest
                 e(21.5, 33, 5, 7, SHADE), e(38.5, 33, 5, 7, SHADE),  # the shoulders
                 e(30, 35, 10, 10.5), e(30, 34, 6, 8, BELLY),  # the chest and its pale ruff
                 *front(25.5, near, -1), *front(34.5, far, 1),
                 *rot(-flap, 22, 15, e(21, 23, 4.4, 8.5, SHADE, rot=10)),  # drop ears, hinged at the top of the head
                 *rot(flap, 38, 15, e(39, 23, 4.4, 8.5, SHADE, rot=-10)),
                 c(30, 20, 9.5), e(30, 26.5, 5.8, 4.6, BELLY),  # the head, the muzzle
                 e(30, 30.5, 3.4, 2.4, INK), e(30, 31.6, 2.2, 1.9, TONGUE),  # mouth open, the tongue
                 e(30, 25, 2.3, 1.8, INK),  # the nose
                 c(26, 18.5, 1.5, INK), c(34, 18.5, 1.5, INK), c(25.6, 18, 0.45, WHITE), c(33.6, 18, 0.45, WHITE))


def running_away(f):  # galloping away: the rump, the hind legs kicking back in turn, soles up, the tail wagging
    bob, tilt, near, far, ear = BEATS[f]
    fore = 3 if f == 1 else 0

    def hind(x, lift, out):
        sole = (x + out * 0.5, 54 - lift)
        return [*leg([(x, 41), (x + out, 48 - lift * 0.5), sole], COAT, 7, (4.2, 2.4)),
                *([e(sole[0], sole[1] - 0.6, 3, 1.8, PAD)] if lift else [])]

    return group(f'translate(0 {bob}) rotate({tilt} 30 54)',
                 e(21, 22 - ear * 0.08, 4.3, 7.5, SHADE, rot=20 - ear), e(39, 22 - ear * 0.08, 4.3, 7.5, SHADE, rot=ear - 20),
                 c(30, 22, 8.5), e(30, 30, 11.5, 8.5, SHADE),  # the back of the head over the shoulders
                 *leg([(23, 34), (21, 44), (21.5, 53.4 - fore)], SHADE, 5.5, (3.4, 2)),  # the front legs, beyond
                 *leg([(37, 34), (39, 44), (38.5, 53.4 - fore)], SHADE, 5.5, (3.4, 2)),
                 e(30, 37, 12.5, 11), *hind(24.5, near, -1.5), *hind(35.5, far, 1.5),  # the rump
                 *rot([-14, 0, 14, 0][f], 31, 30, p('M31 30 C35 24 41 21 43 14', w=6)))  # the tail, up to one side


# pose: (draw, frames, playback order, ms per step). Stylised, so slow: about half a second a step. Yoshi faces left;
# a pose he also plays facing right has a mirrored twin named with BACK (see FACING).
POSES = {
    'awake': (awake, 2, [0, 1], 500),
    'asleep': (asleep, 3, [0, 1, 2, 1], 700),
    'alert': (alert, 2, [0, 1], 450),
    'lying': (lying, 3, [0, 1, 2, 2], 500),
    'happy': (happy, 3, [0, 1, 0, 2], 400),
    'sniffing': (sniffing, 2, [0, 1], 500),
    'stretch': (stretch, 3, [0, 1, 2, 1], 500),
    'bellyup': (belly_up, 3, [0, 1, 0, 2], 600),
    'sprawl': (sprawl, 3, [0, 1, 0, 2], 500),
    'circling': (circling, 7, [0, 1, 2, 3, 4, 5, 2, 3, 4, 5, 2, 3, 6], 450),  # played once, then a sleeping spot
    # Runs and walks: scene.h steps their frames with his movement (festive.ANNIVERSARY_TICKS), so ms here is only
    # what the step works out to. 'running' carries the anniversary's bouquet; the others are play.
    'running': (running, 4, [0, 1, 2, 3], 160),
    'running_ball': (lambda f: running(f, 'ball'), 4, [0, 1, 2, 3], 160),
    'running_kong': (lambda f: running(f, 'kong'), 4, [0, 1, 2, 3], 160),
    'running_tongue': (lambda f: running(f, 'tongue'), 4, [0, 1, 2, 3], 160),
    'walking': (walking, 4, [0, 1, 2, 3], 160),
    # Round the house (yoshi.yaml `laps`): towards us down the side of the house, and away up the other side.
    'running_front': (running_front, 4, [0, 1, 2, 3], 160),
    'running_away': (running_away, 4, [0, 1, 2, 3], 160),
    # Outings: at the pine's foot (he faces it, on his right, then turns his back to it) and at the pond's edge.
    'sniff_pine': (lambda f: mirror(sniffing(f, 'ground')), 2, [0, 1], 500),
    'peeing': (peeing, 3, [0, 1, 2, 1, 2, 1, 2], 450),
    'sniff_pond': (lambda f: mirror(sniffing(f, 'pond')), 2, [0, 1], 500),
    'watching': (watching, 3, [1, 0, 1, 2], 700),  # scene.h picks the frame by where the butterflies are
    # Play and grooming (PR 20): rolling in the grass, scratching, shaking off, the back stretch, the tail chase,
    # barking up the pine (he faces it, on his right), the pounce (stepped: crouch, leap, landed).
    'rolling': (rolling, 4, [0, 1, 2, 3], 300),
    'scratching': (scratching, 2, [0, 1], 130),
    'shaking': (shaking, 3, [0, 1, 2, 1], 110),
    'stretch_leg': (stretch_leg, 2, [0, 1, 1, 1], 500),
    'chasing_tail': (chasing_tail, 4, [0, 1, 2, 3], 150),
    'barking': (lambda f: mirror(barking(f)), 2, [0, 1], 300),
    'pounce': (pounce, 1, [0], 160),
    'pinning': (pinning, 1, [0], 500),
}
# In the hooded raincoat, plain ('_rain') or with snow on it ('_snow'): awake, lying down and asleep.
POSES.update({f'{name}_{coat}': ((lambda draw, coat: lambda f: draw(f, coat))(POSES[name][0], coat), *POSES[name][1:])
              for name in ('awake', 'lying', 'asleep') for coat in COATS})
BACK = '_back'
STEPPED = ('running', 'walking', 'watching', 'pounce')  # scene.h steps these poses' frames itself
FACING = ['asleep', 'asleep_rain', 'asleep_snow', 'bellyup', 'sprawl', 'circling', 'running', 'running_ball',
          'running_kong', 'running_tongue', 'walking']
POSES.update({name + BACK: ((lambda draw: lambda f: mirror(draw(f)))(POSES[name][0]), *POSES[name][1:])
              for name in FACING})


def svg(pose, frame, k=1):
    """One frame at SCALE, times k (full screen: sky.FULL_K)."""
    w, h = round(80 * SCALE * k), round(60 * SCALE * k)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{VIEWBOX}">'
            + ''.join(POSES[pose][0](frame)) + '</svg>')


# Where a hat sits on Yoshi's head in each pose: (x, y) of the top of the head in the frame's coordinates and a
# tilt in degrees (clockwise). None: no hat (belly up, circling, on the move). A mirrored pose's comes from its twin's.
HAT = {'awake': (19, 4.5, 12), 'asleep': (12, 35, -8), 'alert': (17, 3.5, -8), 'lying': (14, 16.8, 10),
       'happy': (13, 6.2, 10), 'sniffing': (9, 32.5, -30), 'stretch': (10, 31, -14), 'bellyup': None,
       'sprawl': (5, 38.5, -50), 'circling': None, 'running': None, 'running_ball': None, 'running_kong': None,
       'running_tongue': None, 'walking': None, 'running_front': None, 'running_away': None,
       'sniff_pine': (51, 32.5, 30), 'peeing': (13, 7.2, 10),
       'sniff_pond': (51, 32.5, 30), 'watching': (20, 3.5, 0), 'rolling': None, 'scratching': (21, 4.5, 26),
       'shaking': None, 'stretch_leg': (10, 8, -6), 'chasing_tail': None, 'barking': None, 'pounce': None,
       'pinning': (13, 29.5, -14)}
HAT.update({f'{name}_{coat}': HAT[name] for name in ('awake', 'lying', 'asleep') for coat in COATS})  # on the hood
HAT.update({name + BACK: HAT[name] and (60 - HAT[name][0], HAT[name][1], -HAT[name][2]) for name in FACING})


# ------------------------------------------------------------------ how he moves (scene.h; where and when: yoshi.yaml)
# He walks WALK_STEP and runs festive.RUN_STEP a step (one frame, every festive.ANNIVERSARY_TICKS ticks of 80 ms):
# a quarter of a stride, so the feet keep pace. Zoomies are ZOOM times a run.
WALK_STEP = 5.6
ZOOM = 1.5

# Butterflies (the watch and the chase): small masks, each its own colour, the wings beating between two frames.
BUTTERFLIES = 3
BUTTERFLY = (18, 14)
BUTTERFLY_COLOURS = [0xF4D35E, 0xFFFEFA, 0xF29E4C]
BUTTERFLY_MS, BUTTERFLY_MS_STEP = 220, 40  # a butterfly's two wing frames take this long, each one slower


def butterfly_svg(frame):
    w, h = BUTTERFLY
    fore, hind = [('M9 7 C6 0 1 0 1 4 C1 7 5 8 9 7', 'M9 7.5 C5 8 2 11 3.5 13 C5 14 8 11 9 8'),
                  ('M9 7 C8 2 6 2 5.5 5 C5.5 7 7.5 7.5 9 7', 'M9 7.5 C7 8 5.5 10.5 6.5 12 C7.5 12.5 8.6 10 9 8')][frame]
    wings = f'<path d="{fore} Z"/><path d="{hind} Z"/>'
    return w, h, (f'<g fill="#000000">{wings}<g transform="translate({w} 0) scale(-1 1)">{wings}</g>'
                  f'<ellipse cx="9" cy="8" rx="1.1" ry="4.5"/></g>'
                  '<path d="M8.6 3.8 L7 1 M9.4 3.8 L11 1" stroke="#000000" stroke-width="0.7" fill="none"/>')


MASKS = {'scene_butterfly_0': lambda: butterfly_svg(0), 'scene_butterfly_1': lambda: butterfly_svg(1)}


# ------------------------------------------------------------------ visitors: a squirrel up the pine, a bird on the lawn, a toy
# Colour sprites, drawn in Yoshi's units (golden.SCALE to the hero unit) so they match him in size. Each returns
# (w, h, svg body) in hero units.
SQUIRREL_COAT, SQUIRREL_TAIL, SQUIRREL_BELLY = '#B5652B', '#C97B3F', '#EBCFA6'
BIRD, BIRD_BEAK, BIRD_WING = '#3A3129', '#E8A33A', '#55493E'
SQUIRREL, BIRD_BOX, TOY_BOX = (18, 18), (14, 10), {'ball': (10, 10), 'kong': (24, 10)}
BIRD_K = SCALE * 1.4  # a blackbird is a quarter of his length


def scaled(box, *parts, k=SCALE):
    w, h = box
    return round(w * k), round(h * k), ''.join(group(f'scale({k})', *parts))


def squirrel_svg(frame):
    """Running left (frames 0, 1) or up a trunk, head first (2, 3): the run's two steps turned a quarter round."""
    stretch = frame % 2
    hind, fore = [((5.2, 12.6), (11.5, 12.8)), ((7.4, 12.8), (9.4, 12.6))][stretch]
    body = [p(f'M5 10.5 C1 {10 - stretch} 0.5 3 3.5 2.5 C6 2 7 4.5 5.5 6', SQUIRREL_TAIL, 3.6),
            e(*hind, 2, 1.2, SQUIRREL_COAT), e(*fore, 1.6, 1, SQUIRREL_COAT),
            e(8.5, 10, 4.4, 2.9 - stretch * 0.3, SQUIRREL_COAT), e(9, 11.4, 3, 1.2, SQUIRREL_BELLY),
            c(12.6, 8.2, 2.3, SQUIRREL_COAT), e(12.1, 5.8, 0.7, 1.3, SQUIRREL_COAT), e(14.6, 8.8, 1.2, 0.9, SQUIRREL_COAT),
            c(13.3, 7.7, 0.5, INK), c(15.6, 8.6, 0.4, INK)]
    body = group('translate(1.5 1)', *body)
    body = rot(-90, 9, 9, *body) if frame >= 2 else group(f'translate({SQUIRREL[0]} 0) scale(-1 1)', *body)
    return scaled(SQUIRREL, *body)


def bird_svg(frame):
    """A blackbird facing left: hopping head up (0), pecking (1), flying (2, 3: wings up, down)."""
    head = [(3.6, 4.2), (2.6, 6.8), (3.4, 4.6), (3.4, 4.6)][frame]
    beak = f'M{head[0] - 1.6} {head[1]} l-2.2 {0.8 if frame == 1 else 0.3} l2.2 0.9 Z'
    wing = [None, None, 'M6 5.5 L10 0.5 L9 6 Z', 'M6 6 L10 10 L9 5.5 Z'][frame]
    legs = [] if frame >= 2 else [p('M6 8.5 L5.5 10 M7.5 8.5 L7.8 10', BIRD, 0.6)]
    return scaled(BIRD_BOX, k=BIRD_K, *group('translate(2 0)', *legs, p('M8.5 6 L11.8 4.2', BIRD, 1.6), e(6.6, 6.2, 3.4, 2.3, BIRD),
                  c(*head, 1.9, BIRD), f'<path d="{beak}" fill="{BIRD_BEAK}"/>', c(head[0] - 0.5, head[1] - 0.4, 0.4, WHITE),
                  *([f'<path d="{wing}" fill="{BIRD_WING}"/>'] if wing else [])))


def toy_svg(toy):
    """A toy lying on the grass, as he carries it: the tennis ball, or the Kong bone on its side."""
    if toy == 'ball':
        return scaled(TOY_BOX[toy], *group('translate(6 -19.6)', *ball()))
    return scaled(TOY_BOX[toy], *group('translate(10 -18.8)', *kong()))


SPRITES = {**{f'scene_squirrel_{f}': (lambda f=f: squirrel_svg(f)) for f in range(4)},
           **{f'scene_bird_{f}': (lambda f=f: bird_svg(f)) for f in range(4)},
           **{f'scene_toy_{t}': (lambda t=t: toy_svg(t)) for t in TOY_BOX}}
