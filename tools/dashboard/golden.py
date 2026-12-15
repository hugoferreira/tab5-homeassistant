"""Yoshi, the golden retriever on the Home hero: each pose is a short loop of 2–3 frames (the design canvas's
Character — Golden boards). Frames share one 80 × 60 frame with the ground line at y = 56, so any frame
replaces another in place. images/render.py rasterises them; the dashboard plays them with an animimg.
"""
import math

COAT, SHADE, INK, MARK, TONGUE, WATER, BELLY = ('#E9CC93', '#D3AE6C', '#2B2219', '#5A6B61', '#E58C8C', '#3E7CB1',
                                               '#F4E2BC')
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


def sitting_body(tail):
    return [*group(f'rotate({tail} 46 46)', p('M46 46 C56 44 62 34 60 24')),
            e(36, 42, 17, 14), e(40, 47, 9, 7, SHADE), e(22, 31, 10, 15), r(15, 36, 8, 20), r(24, 37, 8, 19, SHADE)]


def standing_body(bounce=0):
    return [r(42, 36, 6, 20, SHADE), r(20, 36, 6, 20, SHADE),
            *group(f'translate(0 {bounce})', e(34, 32, 20, 10), e(46, 33, 9, 8, SHADE)),
            r(48, 36, 6, 20), r(14, 36, 6, 20)]


def awake(f):  # sitting by the door, wagging
    return [*sitting_body([0, -25][f]),
            c(19, 14, 10), e(9, 18, 7, 5), e(24, 16, 4.5, 8, SHADE), c(3.5, 16.5, 2.2, INK), c(15, 11, 1.5, INK),
            p('M6 22 Q9 24 12 22', INK, 1.2)]


def asleep(f):  # breathing, the Zz rising
    lift = [0, 0.8, 0][f]
    zz = [[('M16 2 h6 l-6 7 h6', 1.6)],
          [('M16 2 h6 l-6 7 h6', 1.6), ('M26 -10 h8 l-8 9 h8', 1.9)],
          [('M17 0 h6 l-6 7 h6', 1.6), ('M27 -12 h8 l-8 9 h8', 1.9)]][f]
    return group('translate(0 23)',
                 e(34, 20 - lift, 27, 12 + lift), e(48, 17 - lift, 13, 10, SHADE), p('M58 24 C64 31 52 36 38 33', w=6),
                 r(-2, 26, 22, 7), e(11, 20, 11, 8.5), e(2, 24, 6.5, 4.2), e(15, 21, 4.2, 7, SHADE, rot=-25),
                 c(-3.6, 23.4, 2, INK), p('M5 18 Q7.5 20.2 10 18', INK, 1.4), *[p(d, MARK, w) for d, w in zz])


def alert(f):  # ears up, one twitching; a bouncing "!"
    bang = [0, -1.5][f]
    return [*sitting_body(0),
            *group('rotate(-10 22 22)', c(19, 13, 10), e(9, 17, 7, 5), e(25, 9, 4, 7.5, SHADE, rot=[25, 40][f]),
                   c(3.5, 15.5, 2.2, INK), c(15, 10, 2, INK), c(15.6, 9.4, 0.6, '#FFFEFA'),
                   p('M7 21 Q9.5 22.5 12 21', INK, 1.2)),
            p(f'M1 {1.5 + bang} V{6.5 + bang}', MARK, 2.2), c(1, 10 + bang, 1.2, MARK)]


def lying(f):  # head up, the tail thumping
    tail = ['M58 48 C66 50 65 53.5 55 53.5', 'M58 48 C65 44 68 47 64 52', 'M58 48 C66 50 65 53.5 55 53.5'][f]
    return [p(tail, w=5), e(36, 46, 24, 10), e(50, 45, 12, 9, SHADE), r(-1, 50, 24, 6), r(4, 47, 20, 6, SHADE),
            e(17, 40, 9, 11),
            *group(f'rotate({[0, -6, 0][f]} 16 34)', c(14, 26, 9.5), e(5, 29.5, 6.5, 4.6), e(20, 28, 4.2, 7.5, SHADE),
                   c(-0.6, 28.4, 2.1, INK), c(10.5, 23.5, 1.5, INK), p('M3 33 Q5.5 34.8 8 33', INK, 1.2))]


def happy(f):  # standing, wagging and panting
    bounce, tongue = [0, -0.8, 0][f], [3.4, 4.4, 3.4][f]
    return [*group(f'rotate({[0, 18, -14][f]} 52 29)', p('M52 29 C60 24 63 15 59 7')), *standing_body(bounce),
            *group(f'translate(0 {bounce})', e(16, 29, 8, 10), c(13, 16, 10), e(3, 21, 7, 5),
                   e(18, 18, 4.5, 8, SHADE), e(1.5, 23.6 + tongue, 2.4, tongue, TONGUE), c(-2.5, 19.5, 2.2, INK),
                   c(9.5, 12.8, 1.5, INK), p('M-1 24.5 Q2.5 26.5 6 24', INK, 1.2))]


def sniffing(f):  # nose to a drop of water
    bob = [0, 1.5][f]
    marks = [['M-8 44 q-1.5 -1.5 0 -3'], ['M-4.5 42 q-1.5 -1.5 0 -3', 'M-1 40 q-1.5 -1.5 0 -3']][f]
    return [p('M52 30 C59 27 62 20 60 13'),
            r(42, 36, 6, 20, SHADE), r(20, 38, 6, 18, SHADE), e(34, 32, 20, 10), e(46, 33, 9, 8, SHADE),
            r(48, 36, 6, 20), r(14, 38, 6, 18), e(15, 36, 8, 8),
            *group(f'translate(0 {bob})', c(10, 41, 9), e(1.5, 47, 6.5, 4.5, rot=30), e(15, 41, 4.2, 7.5, SHADE, rot=-15),
                   c(-3, 50.5 - bob, 2, INK), c(6.5, 38.5, 1.4, INK)),
            f'<path d="M-6 47 C-6 47 -9 51 -9 52.5 a3 3 0 0 0 6 0 C-3 51 -6 47 -6 47 Z" fill="{WATER}"/>',
            *[p(d, MARK, 1) for d in marks]]


def stretch(f):  # play bow, wagging
    sink = [0, 1.2, 0.6][f]
    return [*group(f'rotate({[0, -16, 14][f]} 52 27)', p('M52 27 C58 20 60 12 57 5')),
            r(44, 30, 6, 26, SHADE), e(32, 36 + sink / 2, 21, 9, rot=-24), e(46, 30, 9, 8, SHADE), r(50, 30, 6, 26),
            r(-4, 50, 24, 6), r(2, 46.5, 18, 5.5, SHADE),
            *group(f'translate(0 {sink})', c(11, 40, 9.5), e(2, 44, 6.5, 4.6), e(16, 41, 4.2, 7.5, SHADE, rot=-10),
                   c(-3.6, 43, 2.1, INK), c(7.5, 37.5, 1.4, INK), p('M0 47.5 Q2.5 49.3 5 47.5', INK, 1.2))]


# ------------------------------------------------------------------ night: other sleeping spots and circling
def rot(deg, x, y, *parts):
    return group(f'rotate({deg} {x} {y})', *parts)


def mirror(parts):
    return group('translate(60 0) scale(-1 1)', *parts)


def belly_up(f):  # on its back, paws in the air; the belly rises, a hind then a front paw twitches
    rise, hind, front = [0, 0.8, 0][f], [0, 12, 0][f], [0, 0, -12][f]
    leg = lambda x, y, deg, fill: rot(deg, x, y + 14, r(x - 2.5, y, 5, 15, fill), c(x, y + 1, 3.4, fill))
    return [p('M54 49 C60 50 64 52 67 54', w=5),
            *leg(17, 30, 18 + front, SHADE), *leg(48, 30, -18 + hind, SHADE),
            e(33, 48 - rise / 2, 22, 8 + rise / 2), e(33, 45 - rise, 13, 4 + rise / 2, BELLY),
            *leg(22, 31, 28 + front, COAT), *leg(43, 31, -28 + hind, COAT),
            e(10, 54, 6.5, 2.6, SHADE), c(7, 48, 8.5), e(-1.5, 45, 5.5, 4, rot=-35),
            c(-5, 41.6, 1.9, INK), p('M4 49.5 Q6.5 47.8 9 49.5', INK, 1.2), e(-5.2, 49.2, 1.7, 3, TONGUE, rot=-12),
            p('M28 24 h4 l-4 5 h4', MARK, 1.3)]


def sprawl(f):  # flat on its side, legs out, paddling in a dream
    run = [0, 10, -10][f]
    return [p('M54 47 C60 47 64 49 68 49', w=5),
            *rot(run, 18, 49, r(-2, 47, 22, 5, SHADE)), *rot(-run, 46, 49, r(44, 47, 22, 5, SHADE)),
            e(32, 45, 22, 9.5), e(46, 45, 9, 7.5, SHADE),
            *rot(-run, 18, 51, r(0, 50.5, 20, 5)), *rot(run, 46, 51, r(43, 50.5, 22, 5)),
            e(11, 50, 6, 3, SHADE), c(9, 45.5, 8), e(0, 48.5, 6, 4.2),
            c(-5, 48.3, 1.9, INK), p('M6 43 Q8.5 44.8 11 43', INK, 1.2),
            p('M24 27 h5 l-5 6 h5', MARK, 1.4) if f else p('M24 29 h4 l-4 5 h4', MARK, 1.2)]


def stand():
    return [r(42, 36, 6, 20, SHADE), r(20, 36, 6, 20, SHADE), e(34, 32, 20, 10), e(46, 33, 9, 8, SHADE),
            p('M52 30 C58 30 62 34 64 40'), r(48, 36, 6, 20), r(14, 36, 6, 20), e(16, 29, 8, 10),
            c(13, 17, 10), e(3, 21, 7, 5), e(18, 19, 4.5, 8, SHADE), c(-2.5, 19.5, 2.2, INK),
            c(9.5, 13.8, 1.5, INK), p('M-1 24.5 Q2.5 26.5 6 24', INK, 1.2)]


def curve_side():  # bent into a C: head swung back and down, nose to the floor looking for the spot
    return [p('M50 31 C57 25 57 17 53 12'), r(42, 36, 6, 20, SHADE), r(20, 36, 6, 20, SHADE),
            e(33, 32, 19, 10, rot=-4), e(46, 32, 9, 8, SHADE), r(48, 36, 6, 20), r(14, 36, 6, 20),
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
            e(30, 30, 11, 8.5, SHADE), r(21, 36, 7, 20, SHADE), r(32, 36, 7, 20, SHADE),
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


def running(f):  # galloping, the bouquet in the mouth
    (fu, fl), (hu, hl), lift, tilt = GALLOP[f]
    shoulder, hip = (17, 33 + lift), (47, 33 + lift)
    return group(f'rotate({tilt} 34 32)',
                 p(f'M52 {30 + lift} C57 {28 - lift} 61 {25 + [0, 2, 0, -2][f]} 64 {22 + lift}', w=6),
                 # the far legs a little behind the near ones in the stride, in the shade
                 *limb(*hip, hu - 14, hl, HIND_LEG, SHADE), *limb(*shoulder, fu - 14, fl, FRONT_LEG, SHADE),
                 e(34, 31 + lift, 21, 9.5, rot=-3),
                 *limb(*hip, hu, hl, HIND_LEG, COAT), *limb(*shoulder, fu, fl, FRONT_LEG, COAT),
                 *group(f'translate(0 {lift})', e(47.5, 32, 9, 8, SHADE), e(17.5, 33, 6.5, 7.5),
                        e(15, 27, 8, 9.5), c(13, 15, 10), e(3, 19.5, 7, 4.2), *stems(), e(4.5, 24, 5.5, 2.4),
                        e(19.5, 16.5, 4.5, 8, SHADE, rot=[28, 36, 28, 20][f]), c(-2.5, 18, 2.2, INK),
                        c(9.5, 11.8, 1.5, INK), *blooms(f)))


# pose: (draw, frames, playback order, ms per step). Stylised, so slow: about half a second a step.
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
    # The anniversary, running left and back to the right; scene.h steps the frames with his run
    # (festive.ANNIVERSARY_TICKS), so ms here is only what the step works out to.
    'running': (running, 4, [0, 1, 2, 3], 160),
    'running_back': (lambda f: mirror(running(f)), 4, [0, 1, 2, 3], 160),
}
# At night Yoshi sleeps in one of these, picked at random (weights), and every so often circles to a new one.
NIGHT_SPOTS = {'asleep': 5, 'sprawl': 3, 'bellyup': 2}


def svg(pose, frame, k=1):
    """One frame at SCALE, times k (full screen: sky.FULL_K)."""
    w, h = round(80 * SCALE * k), round(60 * SCALE * k)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{VIEWBOX}">'
            + ''.join(POSES[pose][0](frame)) + '</svg>')


# Where a hat sits on Yoshi's head in each pose: (x, y) of the top of the head in the frame's coordinates and a
# tilt in degrees (clockwise). None: no hat (belly up, circling).
HAT = {'awake': (19, 4.5, 12), 'asleep': (12, 35, -8), 'alert': (17, 3.5, -8), 'lying': (14, 16.8, 10),
       'happy': (13, 6.2, 10), 'sniffing': (9, 32.5, -30), 'stretch': (10, 31, -14), 'bellyup': None,
       'sprawl': (5, 38.5, -50), 'circling': None, 'running': None, 'running_back': None}
