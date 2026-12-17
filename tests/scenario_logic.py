"""Scenarios over the logic modules, in the subset so that they run in Python and, transpiled, in C++ and Java:
test_transpile.py compares the three traces."""
from logic import alerts_logic as A
from logic import comfort_logic as C
from logic import controls_logic as L
from logic import forecast_logic as O
from logic import festive_logic as F
from logic import journeys_logic as J
from logic import panel_logic as P
from logic import power_logic as W
from logic import sky_logic as K
from logic import text_logic as X
from logic import tube_logic as T
from logic import yoshi_logic as Y
from logic.subset import Array, array, struct

TRACE: int = 720000
TEXTS: int = 120000
# What a trace entry is: each language prints a float with enough digits to compare within a tolerance, an int
# exactly, and a str as it is.
FLOAT: int = 0
INT: int = 1
TEXT: int = 2


@struct
class Words:
    """str fields and a str array, for the strings scenario."""
    last: str = ''
    seen: Array[str, 4] = array(4, str)
    count: int = 0


WORDS: Array[str, 3] = ['Due', 'min', 'Leave in']
STATES: Array[str, 4] = ['on', 'off', 'unavailable', 'unknown']  # Home Assistant's
ACCENTED: str = 'Café · São João'  # past ASCII: len() and find() count code points


@struct
class Trace:
    n: int = 0
    kind: Array[int, TRACE] = array(TRACE, int)
    f: Array[float, TRACE] = array(TRACE)
    i: Array[int, TRACE] = array(TRACE, int)  # an INT, or a TEXT's index in s
    texts: int = 0
    s: Array[str, TEXTS] = array(TEXTS, str)


def put(t: Trace, x: float) -> None:
    if t.n < TRACE:
        t.kind[t.n] = FLOAT
        t.f[t.n] = x
        t.n += 1


def put_int(t: Trace, x: int) -> None:
    if t.n < TRACE:
        t.kind[t.n] = INT
        t.i[t.n] = x
        t.n += 1


def put_bool(t: Trace, b: bool) -> None:
    put_int(t, 1 if b else 0)


def put_str(t: Trace, text: str) -> None:
    if t.n < TRACE and t.texts < TEXTS:
        t.kind[t.n] = TEXT
        t.i[t.n] = t.texts
        t.s[t.texts] = text
        t.texts += 1
        t.n += 1


def festive(t: Trace) -> None:
    for y in range(2024, 2030):
        for m in range(1, 13):
            for d in range(1, 32):
                put_int(t, F.festivity_on(y, m, d, F.NONE))
    put_int(t, F.festivity_on(2026, 3, 3, F.BIRTHDAY))
    for fest in range(10):
        put_int(t, F.layers(fest, False))
        put_int(t, F.layers(fest, True))
    f: F.Fireworks = F.Fireworks()
    for minute in range(0, 24 * 60, 7):
        for fest in range(10):
            F.firework_rate(f, fest, minute, False)
            put_int(t, f.slots)
            put_int(t, f.pause)
    F.firework_rate(f, F.NYE, 23 * 60 + 56, False)
    for tick in range(300):
        F.fireworks_tick(f, tick % 2)
        for i in range(F.BURSTS):
            b: F.Burst = f.bursts[i]
            put(t, b.x)
            put(t, b.y)
            put_int(t, b.age)
            put_int(t, b.colour)
            put(t, F.spark_angle(b, 3))
    for age in range(F.BURST_LIFE + 1):
        put(t, F.burst_radius(age))
        put(t, F.burst_fall(age))
        put_int(t, F.burst_opacity(age))
    lanterns: F.Drift = F.Drift()
    bats: F.Drift = F.Drift()
    petals: F.Drift = F.Drift()
    for tick in range(400):
        F.lanterns_tick(lanterns, 924)
        F.bats_tick(bats, 640)
        F.petals_tick(petals, 924)
        for i in range(F.DRIFTS):
            put(t, lanterns.sx[i])
            put(t, lanterns.sy[i])
            put(t, bats.sx[i])
            put(t, petals.sy[i])
    # Debugging: three slots at any hour. The bursts past them, live from the volley, die out and stay free.
    F.firework_rate(f, F.NONE, 12 * 60, True)
    put_int(t, f.slots)
    for tick in range(2 * F.BURST_LIFE):
        F.fireworks_tick(f, 0)
        for i in range(F.BURSTS):
            put_bool(t, f.bursts[i].live)
            put_int(t, f.bursts[i].age)
    for m in range(11, 13):
        for d in range(28, 32):
            put_bool(t, F.xmas_on(m, d))


def yoshi_put(t: Trace, y: Y.Yoshi) -> None:
    put(t, y.x)
    put(t, y.y)
    put(t, y.scale)
    put(t, Y.visible_from(y))
    put(t, Y.visible_to(y))
    put_int(t, y.pose)
    put_int(t, y.frame)
    put_int(t, y.state)
    put_int(t, y.activity)
    put_int(t, y.toy)
    put_int(t, y.squirrel.phase)
    put_int(t, y.bird.phase)
    put(t, y.squirrel.x)
    put(t, y.bird.y)
    put_bool(t, y.flutter.on)
    if y.flutter.on:
        put(t, y.flutter.x[0])
        put(t, y.flutter.y[2])


def yoshi_run(t: Trace, y: Y.Yoshi, steps: int, home: bool, bed: bool, leak: bool, door: bool) -> None:
    """`steps` steps of 160 ms, sensing every five seconds as the panels do."""
    for i in range(steps):
        Y.elapse(y, 160)
        if i % 31 == 0:
            Y.sense(y, home, bed, leak, door, True)
        Y.step(y)
        yoshi_put(t, y)


def yoshi(t: Trace) -> None:
    y: Y.Yoshi = Y.Yoshi()
    Y.set_view(y, False, 640)
    Y.set_sky(y, False, False, False, False, False)
    Y.set_animating(y, True)
    Y.elapse(y, 70000)  # settled
    yoshi_run(t, y, 300, True, False, False, False)
    for full in range(2):
        Y.set_view(y, full == 1, 640 + 284 * full)
        for a in range(Y.ACTIVITIES):
            y.pending = a
            yoshi_run(t, y, 700, True, False, False, False)
    yoshi_run(t, y, 200, False, False, False, False)  # nobody home
    yoshi_run(t, y, 300, True, False, False, False)  # an arrival
    yoshi_run(t, y, 100, True, False, True, False)  # a leak
    yoshi_run(t, y, 100, True, False, False, True)  # the door
    yoshi_run(t, y, 600, True, True, False, False)  # bed
    Y.elapse(y, 50 * 60000)
    yoshi_run(t, y, 400, True, True, False, False)  # another spot
    y.pending = -2
    yoshi_run(t, y, 300, True, True, False, False)
    Y.set_sky(y, True, False, True, False, False)  # snow in the night: the snowy raincoat
    yoshi_run(t, y, 50, True, True, False, False)
    yoshi_run(t, y, 400, True, False, False, False)  # up
    Y.set_sky(y, True, True, False, False, False)
    yoshi_run(t, y, 50, True, False, False, False)
    Y.set_sky(y, True, False, False, False, False)  # the rain stops
    yoshi_run(t, y, 200, True, False, False, False)
    y.pending = 0
    yoshi_run(t, y, 40, True, False, False, False)
    Y.set_sky(y, False, True, False, False, False)  # rain by day, mid-outing: the raincoat, and he walks back
    yoshi_run(t, y, 200, True, False, False, False)
    Y.elapse(y, 40 * 60000)  # an activity due in the rain: none starts
    yoshi_run(t, y, 100, True, False, False, False)
    Y.set_sky(y, False, False, False, False, False)
    y.pending = 0
    yoshi_run(t, y, 5, True, False, False, False)
    Y.set_animating(y, False)  # off screen: the trip ends
    yoshi_put(t, y)
    Y.set_animating(y, True)
    Y.elapse(y, 40 * 60000)  # an activity of his own, due
    yoshi_run(t, y, 2000, True, False, False, False)
    put_bool(t, Y.in_bed(23 * 60))
    put_bool(t, Y.in_bed(12 * 60))


def sky(t: Trace) -> None:
    for i in range(K.WEATHERS):
        put_int(t, K.sky_of(K.WEATHER_STATES[i]))
    put_int(t, K.sky_of("unknown"))
    put_int(t, K.sky_of(""))
    for s in range(K.SKIES):
        for night in range(2):
            n: bool = night == 1
            put_int(t, K.layers(s, n, True))
            put_int(t, K.layers(s, n, False))
            put_int(t, K.cloud_back(s, n))
            put_int(t, K.cloud_front(s, n))
            put_int(t, K.cloud_front_opa(s))
            put_int(t, K.shade(s, n))
            put_int(t, K.shade_opa(s, n))
            put_bool(t, K.part_sun(s))
            put_bool(t, K.wet(s))
    for h in range(0, 20000):
        put_int(t, K.moon_phase(600000000 + h * 7919))  # seconds since NEW_MOON: 2019 to 2024, every 2.2 h


def panel(t: Trace) -> None:
    for i in range(P.THEMES):
        put_int(t, P.theme_of(P.THEME_NAMES[i]))
    put_int(t, P.theme_of("Sepia"))
    put_int(t, P.screensaver_of("Never"))
    sun: int = P.SUN_UNKNOWN
    for i in range(6):  # the last real sun holds through unavailable and unknown
        state: str = P.SUN_ABOVE if i == 1 else P.SUN_BELOW if i == 3 else STATES[(i + 2) % 4]
        sun = P.sun_of(sun, state)
        put_int(t, sun)
    for i in range(P.SCREENSAVERS):
        put_int(t, P.screensaver_of(P.SCREENSAVER_NAMES[i]))
        for m in range(0, 40):
            put_bool(t, P.screensaver_due(i, m * 60000 - 1))
    for hour in range(24):
        for known in range(2):
            for below in range(2):
                put_bool(t, P.night(known == 1, below == 1, hour))
                for dawn in range(2):
                    for secs in range(-3600, 14 * 3600, 1800):
                        put_bool(t, P.asleep_by_schedule(hour, dawn == 1, secs, known == 1, below == 1))
    for theme in range(P.THEMES):
        for sleeping in range(2):
            for n in range(2):
                put_bool(t, P.dark(theme, sleeping == 1, n == 1))
    s: P.Sleep = P.Sleep()
    for step in range(200):
        asleep: bool = (step // 17) % 3 == 1
        if step % 23 == 5:
            s.on = not s.on  # a choice by hand
        put_bool(t, P.schedule_sleep(s, asleep))
        put_bool(t, s.on)
        put_int(t, s.scheduled)
    m: P.Mute = P.Mute()
    for step in range(120):
        if step % 13 == 4:
            m.on = not m.on  # muted or unmuted by hand
        put_bool(t, P.sleep_mute(m, (step // 9) % 2 == 1))
        put_bool(t, m.on)
        put_bool(t, m.by_sleep)
    r: P.Rotation = P.Rotation()
    page: int = 3
    for step in range(400):
        idle: int = (step % 150) * 20000
        to: int = P.rotate(r, step < 300, idle, page, 1 if step < 200 else -1)
        if to >= 0:
            page = to
        put_int(t, to)
        put_int(t, page)
        put_bool(t, r.began)
        put_int(t, r.phase)
    for hour in range(24):
        put_bool(t, P.night_by_clock(hour))
    for n in range(2):
        for used in range(2):
            for asleep in range(2):
                put_int(t, P.brightness_level(n == 1, used == 1, asleep == 1))


def minutes(n: int) -> str:
    if n <= 0:
        return WORDS[0]
    return str(n) + ' ' + WORDS[1]


def bound(n: int) -> int:
    """A range bound the loop's body changes: Python reads it once."""
    for i in range(n):
        n += 1
    return n


def strings(t: Trace) -> None:
    w: Words = Words()
    for n in range(-2, 40, 3):
        text: str = minutes(n)
        put_text(t, text)
        put_bool(t, text.startswith('1'))
        put_bool(t, text == w.last)
        w.seen[w.count % 4] = text
        w.count += 1
        w.last = WORDS[2] + ' ' + text
    for i in range(4):
        put_text(t, w.seen[i])
    put_text(t, w.last)
    put_int(t, bound(3))
    put_int(t, bound(0))
    # Past ASCII, and find()'s edges: a negative start counts from the end, one past the end finds nothing.
    put_text(t, ACCENTED)
    for start in range(-20, 20, 3):
        put_int(t, ACCENTED.find('o', start))
        put_int(t, ACCENTED.find('', start))
        put_int(t, ACCENTED.find('ã', start))
    put_int(t, ACCENTED.find('', len(ACCENTED)))
    put_int(t, ACCENTED.find('', len(ACCENTED) + 1))
    put_int(t, ''.find(''))
    put_bool(t, ACCENTED.startswith('Caf'))
    put_bool(t, ACCENTED.startswith('Café ·'))
    # Slices by code points, Python's bounds: negative from the end, past it clamped, empty when they cross.
    for a in range(-18, 18, 5):
        for b in range(-18, 18, 4):
            put_str(t, ACCENTED[a:b])
        put_str(t, ACCENTED[a:])
        put_str(t, ACCENTED[:a])
    put_str(t, ''[0:3])


def put_text(t: Trace, text: str) -> None:
    """A string as it is, and how len() and find() see it."""
    put_str(t, text)
    put_int(t, len(text))
    put_int(t, text.find('1'))
    put_int(t, text.find(' min'))
    put_int(t, text.find('e', 3))
    put_int(t, text.find('·'))


def tube_put(t: Trace, tube: T.Tube) -> None:
    put_text(t, tube.header)
    put_int(t, tube.header_fill)
    put_int(t, tube.header_ink)
    for k in range(2):
        v: T.View = tube.views[k]
        if k == 1 and not tube.more:
            continue
        put_int(t, v.card)
        put_int(t, v.catching)
        put_bool(t, v.twin)
        put_int(t, v.bar_w)
        put_int(t, v.bar_radius)
        put_int(t, v.colour)
        put_text(t, v.name)
        put_text(t, v.station)
        for d in range(2):
            put_text(t, v.dir_text[d])
            put_int(t, v.dir_fill[d])
            put_int(t, v.dir_ink[d])
            put_bool(t, v.dir_struck[d])
        for r in range(T.ROWS):
            row: T.Row = v.rows[r]
            put_int(t, row.train)
            put_int(t, row.fill)
            put_int(t, row.dest_ink)
            put_int(t, row.note_ink)
            put_int(t, row.mins_ink)
            put_bool(t, row.due)
            put_text(t, row.dest)
            put_text(t, row.note)
            put_str(t, row.mins)
            put_str(t, row.unit)
    for l in range(T.LINES):
        put_int(t, tube.chip_ink[l])
        put_int(t, tube.layer_opa[l])
    for i in range(T.CARDS):
        put_int(t, tube.dot_fill[i])
        put_int(t, tube.dot_h[i])
    for i in range(T.MARKERS):
        m: T.Marker = tube.markers[i]
        put_bool(t, m.shown)
        if not m.shown:
            continue
        put_int(t, m.x)
        put_int(t, m.y)
        put_int(t, m.w)
        put_int(t, m.h)
        put(t, m.angle)
        put_str(t, m.text)
        put_int(t, m.border)
        put_int(t, m.fill)
        put_int(t, m.ink)
        put_bool(t, m.badge)
        put_bool(t, m.catching)
        put_bool(t, m.faded)
        put_int(t, m.arrow_x)
        put_int(t, m.arrow_y)
        for c in range(3):
            put(t, m.chevron_x[c])
            put(t, m.chevron_y[c])


def tube_feed(tube: T.Tube) -> None:
    """Trains for every card: ties, gone and late ones, the same vehicle twice, and every way TfL says where."""
    T.clear(tube)
    for c in range(T.CARDS):
        line: int = T.CARD_LINE[c]
        stop: str = T.STOP_KEYS[T.CARD_STOP[c]]
        names: int = T.STATION_N[line]
        for k in range(7):
            where: str = 'Approaching nowhere'
            if names > 0:
                a: str = T.STATION_NAMES[line][(k + c) % names]
                b: str = T.STATION_NAMES[line][(k + c + 1) % names]
                if k == 0:
                    where = 'at ' + a
                elif k == 1:
                    where = 'between ' + a + ' and ' + b
                elif k == 2:
                    where = 'Left ' + a  # TfL's capitals: lowered by tube_logic for the map
                elif k == 3:
                    where = 'at platform'
                elif k == 4:
                    where = 'departed ' + b
                elif k == 5:
                    where = 'between ' + a + ' and nowhere'
            T.add(tube, stop, T.LINE_KEYS[line], T.CARD_DIR[c], 'To ' + str(k), where,
                  'v' + str(k % 4) if k != 6 else '', k * 170 - 40 + (60 if k == 3 else 0))
        T.add(tube, stop, T.LINE_KEYS[line], T.CARD_DIR[c], 'Tie', 'At Platform', 'tie', 290)
    T.add(tube, 'nowhere', T.LINE_KEYS[0], 'W', 'Lost', '', '', 60)
    T.add(tube, T.STOP_KEYS[0], 'nowhere', 'W', 'Lost', '', '', 60)
    T.add(tube, T.STOP_KEYS[0], T.LINE_KEYS[0], '', 'Lost', '', '', 60)


def tube(t: Trace) -> None:
    tube: T.Tube = T.Tube()
    T.setup(tube)
    T.update(tube, 0)
    tube_put(t, tube)  # waiting
    tube_feed(tube)
    put_int(t, tube.n)
    T.received(tube, 9 * 60 + 5)
    for age in range(-20, 420, 37):
        for c in range(T.CARDS):
            T.pick(tube, c)
            T.update(tube, age)
            tube_put(t, tube)
    T.pick(tube, 0)
    for step in range(T.STOPS + 2):  # the station button, round to the first stop
        T.next_stop(tube)
        for half in range(3):
            T.set_direction(tube, half)
            T.update(tube, 60)
            tube_put(t, tube)
    for line in range(T.LINES):
        T.toggle_line(tube, line)
        T.update(tube, 60)
        tube_put(t, tube)
    T.toggle_line(tube, 0)
    T.next_card(tube, -1)  # wraps to the last card
    T.next_card(tube, -T.CARDS - 1)
    T.update(tube, 60)
    tube_put(t, tube)
    T.show(tube, T.STALE_S)  # still fresh
    put_bool(t, tube.received)
    T.show(tube, T.STALE_S + 1)  # stale: dropped
    T.update(tube, 0)
    tube_put(t, tube)
    T.received(tube, 12 * 60)  # nothing listed
    T.update(tube, 0)
    tube_put(t, tube)
    for i in range(T.TRAINS + 2):
        put_bool(t, T.add(tube, T.STOP_KEYS[0], T.LINE_KEYS[0], 'W', 'Full', '', '', i))
    tube_edges(t, tube)


def tube_edges(t: Trace, tube: T.Tube) -> None:
    """Taps out of range, the station button on every card, and a map with more trains than markers: one at each
    station of each line for each stop it serves (the far end of a path among them), one for a stop off its line's
    map, and one between stations nobody knows. (The cards are read through the views: the transpiler finds a
    struct by its bare name, and journeys_logic has a Card too.)"""
    T.pick(tube, -1)
    T.pick(tube, T.CARDS)
    T.toggle_line(tube, -1)
    T.toggle_line(tube, T.LINES)
    put_int(t, tube.active)
    for l in range(T.LINES):
        if not tube.line_on[l]:
            T.toggle_line(tube, l)
    for c in range(T.CARDS):
        T.pick(tube, c)
        T.next_stop(tube)
        T.update(tube, 60)
        put_str(t, tube.views[0].station)
        put_str(t, tube.views[0].dir_text[0])
    T.clear(tube)
    for s in range(T.STOPS):
        for l in range(T.LINES):
            if T.STOP_ALONG[s][l] < 0 and tube.n == 0:
                T.add(tube, T.STOP_KEYS[s], T.LINE_KEYS[l], 'W', 'Elsewhere', 'At Platform', 'x', 50)
    T.add(tube, T.STOP_KEYS[0], T.LINE_KEYS[0], 'W', 'Lost', 'Between X and Y', 'y', 50)
    for l in range(T.LINES):
        for s in range(T.STOPS):
            if T.STOP_SERVES[s][l]:
                for k in range(T.STATION_N[l]):
                    T.add(tube, T.STOP_KEYS[s], T.LINE_KEYS[l], T.LINE_AXIS[l][k % 2], 'Station ' + str(k),
                          'At ' + T.STATION_NAMES[l][k], 'l' + str(l) + 's' + str(s) + 'k' + str(k), 30 + 20 * k)
    put_int(t, tube.n)
    T.received(tube, -1)
    for c in range(T.CARDS):
        T.pick(tube, c)
        T.update(tube, 10)
        tube_put(t, tube)


def journeys_put(t: Trace, j: J.Journeys) -> None:
    put_text(t, j.header)
    put_int(t, j.header_fill)
    put_int(t, j.header_ink)
    put_text(t, J.directions(j))
    for p in range(J.PEOPLE):
        c: J.Card = j.cards[p]
        put_text(t, c.subtitle)
        for k in range(2):
            put_int(t, c.dir_fill[k])
            put_int(t, c.dir_ink[k])
        put(t, c.scale)
        for r in range(J.PERSON_ROWS[p]):
            row: J.RowView = c.rows[r]
            put_int(t, row.option)
            put_int(t, row.name_ink)
            put_bool(t, row.fastest)
            put_int(t, row.fill)
            put_int(t, row.note_ink)
            put_text(t, row.name)
            put_text(t, row.note)
            put_text(t, row.caption)
            put_str(t, row.total)
            put_str(t, row.unit)
            put_text(t, row.arrive)
            for i in range(J.SEGS):
                v: J.SegView = row.segs[i]
                put_bool(t, v.shown)
                if not v.shown:
                    continue
                put_int(t, v.x)
                put_int(t, v.w)
                put_int(t, v.y)
                put_int(t, v.h)
                put_int(t, v.radius)
                put_int(t, v.fill)
                put_bool(t, v.walk)
                put_int(t, v.rgb)
                put_text(t, v.text)
                put_text(t, v.caption)
                put_int(t, v.caption_ink)


def journeys_feed(j: J.Journeys, p: int, d: str, variant: int) -> None:
    """Person p's update: a drive's stretches with every level of traffic, or transit trips with ties, a long trip
    folded into the bar, walks, unknown lines and a trip over an hour."""
    J.begin(j, p, d, 'Place ' + str(p), 'Street' if variant % 2 == 0 else '', 8 * 60 + 50 if variant < 3 else -1)
    if J.PERSON_DRIVE[p]:
        drive: int = J.option(j, p, d, 'via roads', '', '', False)
        for k in range(6):
            usual: int = 0 if k == 5 else 4 + k
            J.segment(j, p, drive, 'road', 4 + k + (k * variant) % 5 + (3 if k == 2 else 0), usual, 'Road ' + str(k))
        return
    for n in range(J.PERSON_ROWS[p] + 1):
        o: int = J.option(j, p, d, 'Trip ' + str(n), 'note ' + str(n), 'Caption', n == 1)
        J.segment(j, p, o, 'walk', 4, 0, '')
        J.segment(j, p, o, 'ride', 13 + 9 * ((n + variant) % 3), 0, J.LINE_KEYS[n % J.LINES])
        if n == 2:
            for k in range(J.SEGS + 3):
                J.segment(j, p, o, 'ride' if k % 2 == 0 else 'gap', 2 + k % 4, 0, 'nowhere')
        if n == 1 and variant == 2:
            J.segment(j, p, o, 'ride', 55, 0, J.LINE_KEYS[0])
        J.segment(j, p, o, 'walk', 3, 0, '')


def journeys(t: Trace) -> None:
    j: J.Journeys = J.Journeys()
    J.update(j)
    journeys_put(t, j)  # nothing yet, no clock
    J.tick(j, 9 * 60, 40)
    put_bool(t, J.tick(j, 9 * 60, 40))
    for p in range(J.PEOPLE):
        journeys_feed(j, p, J.WORK, 0)
    put_int(t, J.option(j, -1, J.WORK, 'Nobody', '', '', False))
    put_int(t, J.person_of('nobody'))
    for variant in range(4):
        for p in range(J.PEOPLE):
            journeys_feed(j, p, J.WORK, variant)
            j.people[p].age = 30 * variant - 20
        J.update(j)
        journeys_put(t, j)
    for p in range(J.PEOPLE):
        J.set_direction(j, p, 1)  # Home: no answer for it yet
    J.update(j)
    journeys_put(t, j)
    if J.PEOPLE > 0:
        journeys_feed(j, 0, J.HOME, 1)
        J.set_direction(j, 0, 0)  # back to the time of day's own: no override
        put_text(t, j.people[0].chosen)
    J.tick(j, 12 * 60 + 5, 40)  # noon: Home by the time of day, and the overrides lapse
    J.update(j)
    journeys_put(t, j)
    J.tick(j, 23 * 60 + 50, 40)  # an arrival past midnight
    for p in range(J.PEOPLE):
        journeys_feed(j, p, J.HOME, 0)
        j.people[p].age = J.PERSON_STALE_S[p] + 61 * p
    J.update(j)
    journeys_put(t, j)  # stale
    J.show(j)
    J.update(j)
    journeys_put(t, j)  # dropped
    journeys_edges(t)


def journeys_edges(t: Trace) -> None:
    """A pane without a clock: calls for nobody, a tap before the time is known, a drive quicker than usual, and a
    trip of a long ride among one-minute walks past SEGS, whose minimum widths overflow the bar however it shrinks."""
    j: J.Journeys = J.Journeys()
    J.begin(j, -1, J.WORK, 'Nobody', '', -1)
    J.begin(j, J.PEOPLE, J.WORK, 'Nobody', '', -1)
    J.set_direction(j, -1, 1)
    J.forget(j, -1)
    for p in range(J.PEOPLE):
        put_int(t, J.person_of(J.PERSON_KEYS[p]))
        J.set_direction(j, p, 1)
    put_text(t, J.directions(j))
    for p in range(J.PEOPLE):
        J.begin(j, p, J.direction(j, p), 'Place', '', -1)
        o: int = J.option(j, p, J.direction(j, p), 'Long way', '', '', False)
        if J.PERSON_DRIVE[p]:
            for k in range(3):
                J.segment(j, p, o, 'road', 5 + k, 6 + k, 'Road ' + str(k))
        else:
            J.segment(j, p, o, 'cable', 2, 0, '')  # a kind nobody knows: a gap
            J.segment(j, p, o, 'ride', 150, 0, J.LINE_KEYS[0])
            for k in range(J.SEGS + 2):
                J.segment(j, p, o, 'walk', 1, 0, '')
            J.segment(j, p, o, 'ride', 30, 0, 'nowhere')  # folded into the last, and longer: it takes its look
    J.update(j)
    journeys_put(t, j)  # "Leaving now", without the time
    for p in range(J.PEOPLE):  # a drive of one long stretch among short ones: each short one needs LEAST_ROAD_W
        if J.PERSON_DRIVE[p]:
            J.begin(j, p, J.direction(j, p), 'Place', '', -1)
            road: int = J.option(j, p, J.direction(j, p), 'Long drive', '', '', False)
            for k in range(J.SEGS):
                J.segment(j, p, road, 'road', 150 if k == 4 else 1, 150 if k == 4 else 1, 'Road ' + str(k))
    J.update(j)
    journeys_put(t, j)
    if J.PEOPLE > 0:
        J.forget(j, 0)
        J.update(j)
        journeys_put(t, j)


def alerts_put(t: Trace, a: A.Alerts) -> None:
    put_bool(t, A.someone_home(a))
    put_bool(t, A.leaking(a))
    put_bool(t, A.watched_open(a))
    put_text(t, a.banner)
    put_int(t, a.count)
    put_text(t, a.count_text)
    for i in range(A.CONTACTS):
        c: A.Contact = a.contacts[i]
        put_text(t, c.text)
        put_text(t, c.when)
        put_int(t, c.fill)
        put_int(t, c.ink)
        put_int(t, c.mark)
        put_bool(t, c.open)
        put_int(t, c.leaf)
    for i in range(A.LEAKS):
        k: A.Leak = a.leaks[i]
        put_text(t, k.text)
        put_int(t, k.fill)
        put_int(t, k.ink)
        put_int(t, k.marker)
        put_int(t, k.marker_ink)
    for i in range(A.BATTERIES):
        b: A.Battery = a.batteries[i]
        put_text(t, b.text)
        put_int(t, b.fill)
        put_int(t, b.ink)
    for i in range(A.PRESENCE):
        p: A.Presence = a.presence[i]
        put_text(t, p.label)
        put_text(t, p.text)
        put_text(t, p.when)
        put_int(t, p.fill)
        put_int(t, p.ink)
        put_int(t, p.minutes)
        put_int(t, p.label_ink)
        put_int(t, p.tile)
        put_int(t, p.tile_edge)
        put_int(t, p.tile_border)
        put_int(t, p.badge_fill)
        put_int(t, p.badge_border)
        put_int(t, p.person_ink)
        put_bool(t, p.glow)


def alerts(t: Trace) -> None:
    put_int(t, A.CONTACTS)
    put_int(t, A.LEAKS)
    put_int(t, A.BATTERIES)
    put_int(t, A.PRESENCE)
    a: A.Alerts = A.Alerts()
    A.update(a)
    alerts_put(t, a)  # nothing heard yet
    for step in range(12):
        a.today = 20000 + step // 4  # midnight passes twice
        a.minute = (step * 397) % 1440
        for i in range(A.CONTACTS):
            a.contacts[i].state = STATES[(step + i) % 4]
            changed(a.contacts[i].changed, -1 if (step + i) % 5 == 0 else a.today - (step + i) % 3, step * 91 + i,
                    step + i + 1, step % 12 + 1)
        for i in range(A.LEAKS):
            a.leaks[i].state = STATES[(step // 2 + i) % 4] if step < 8 else 'off'
        for i in range(A.BATTERIES):
            a.batteries[i].known = (step + i) % 3 != 0
            a.batteries[i].level = A.BATTERY_LOW[i] - 3.5 + step * 0.75
        for i in range(A.PRESENCE):
            a.presence[i].known = (step + i) % 4 != 3
            a.presence[i].on = (step + i) % 2 == 0
            changed(a.presence[i].changed, -1 if step == 0 else a.today - step % 3, (step * 613 + i * 7) % 1440,
                    9 - step % 9, 12 - step % 12)
        A.update(a)
        alerts_put(t, a)
    for i in range(A.CONTACTS):
        a.contacts[i].state = 'off'
    for i in range(A.LEAKS):
        a.leaks[i].state = 'off'
    for i in range(A.BATTERIES):
        a.batteries[i].level = 100.0
    A.update(a)
    alerts_put(t, a)  # all well
    for mins in range(-1, 200, 7):
        put_text(t, A.duration(mins))


def changed(c: A.Change, day: int, minute: int, mday: int, month: int) -> None:
    c.day = day
    c.minute = minute
    c.mday = mday
    c.month = month


def text(t: Trace) -> None:
    for i in range(-7, 8):
        put_int(t, X.round_half(float(i) / 2))
        put_int(t, X.round_half(float(i) / 2 + 0.25))
    for minute in range(-1500, 3000, 97):
        put_text(t, X.clock(minute))
    for n in range(0, 120, 7):
        put_text(t, X.two(n))
        put_text(t, X.no_update(n * 31))
    for month in range(-1, 14):
        put_text(t, X.date(month * 2 + 1, month))
        put_text(t, X.date_line(month - 2, month * 2 + 1, month))
    for i in range(-30, 31, 3):
        put_str(t, X.tenths(float(i) / 8.0))
        put_str(t, X.percent(float(i) * 3.71))
        put_str(t, X.humidity(float(i) * 3.71, i % 2 == 0))
        put_str(t, X.hundredths(float(i) * 0.0371))
        put_str(t, X.degrees(float(i) / 8.0, i % 5 != 0, i % 2 == 0))
        put_str(t, X.brightness(float(i) * 4.25 + 127.5, i % 7 != 0))
        put_str(t, X.level(i + 30))
        put_str(t, X.fan(STATES[(i + 30) % 4], float(i) * 1.5 + 45.0, i % 3 != 0, i % 2 == 0))
    for i in range(4):
        put_str(t, X.lower(STATES[i] + ' ' + ACCENTED + ' AZaz@[`{'))
        put_str(t, X.readable(STATES[i]))
        put_str(t, X.state_text(STATES[i], True))
        put_str(t, X.state_text(STATES[i], False))
    put_str(t, X.readable('not_home'))
    put_str(t, X.readable('élan-vital'))
    put_str(t, X.state_text('', True))
    put_str(t, X.fan('on', 45.5, True, True))
    for i in range(4):
        put_bool(t, X.media_active(STATES[i]))
    put_bool(t, X.media_active(X.MEDIA_STATES[0]))
    put_bool(t, X.media_active(X.MEDIA_STATES[1]))
    for i in range(4):
        put_bool(t, X.media_active(STATES[i]))
    put_bool(t, X.media_active('playing'))
    put_bool(t, X.media_active('paused'))
    for i in range(-3, 9):
        put_str(t, X.kelvin(float(i) * 612.5 + 0.5, i % 4 != 0))


def controls(t: Trace) -> None:
    for i in range(-2, 60):
        put_int(t, L.level(float(i) * 4.5, i % 9 != 0))
        put_int(t, L.tone(float(i) * 80.0 + 1500.0, i % 7 != 0))
        put_int(t, L.speed(STATES[(i + 8) % 4], float(i) * 1.9, i % 5 != 0))
    for i in range(4):
        put_bool(t, L.fan_off(STATES[i]))
        put_bool(t, L.fan_spins(STATES[i]))


def power_put(t: Trace, pw: W.Power) -> None:
    put_text(t, pw.total)
    for i in range(W.PLUGS):
        p: W.Plug = pw.plugs[i]
        put_text(t, p.value)
        put_int(t, p.bar)
        put_int(t, p.ink)
        put_int(t, p.chip)
        put_int(t, p.icon)


def power(t: Trace) -> None:
    hs: W.History = W.History()
    for step in range(6):
        for i in range(W.HOURS):
            hs.kwh[i] = float((i * 37 + step * 11) % 23) * 0.07 - (0.05 if i == step else 0.0)
            hs.known[i] = (i + step) % 7 != 0 and step != 3
        hs.first = (step * 5) % 24
        W.history(hs)
        put_str(t, hs.total)
        put_str(t, hs.title)
        for i in range(W.HOURS):
            put_int(t, hs.bar[i])
        for k in range(W.TICKS):
            put_str(t, hs.tick[k])
    pw: W.Power = W.Power()
    W.update(pw)
    power_put(t, pw)  # nothing heard yet
    for step in range(10):
        for i in range(W.PLUGS):
            p: W.Plug = pw.plugs[i]
            p.known = (step + i) % 4 != 0
            p.watts = float((step * 37 + i * 11) % 120) / 4.0 - 0.5
            p.state = STATES[(step + i) % 4]
            p.relay = '' if (step + i) % 5 == 0 else 'switch.relay_' + str((step + i) % 3)  # some share a relay
        W.update(pw)
        power_put(t, pw)
        for i in range(-1, W.PLUGS + 1):
            put_bool(t, W.locked(pw, i))
            for twice in range(2):
                did: int = W.tap(pw, i, twice == 1)
                put_int(t, did)
                if did == W.CONFIRM:
                    put_text(t, pw.title)
                    put_text(t, pw.body)
                    put_text(t, pw.ok)
                    put_int(t, pw.ok_ink)
        for i in range(-1, W.PLUGS + 1):
            put_text(t, W.toggle(pw, i))
        power_put(t, pw)


# ------------------------------------------------------------------ the forecast and the weather's words
def forecast_put(t: Trace, f: O.Forecast) -> None:
    for i in range(O.HOURS):
        r: O.HourRow = f.hour[i]
        put_str(t, r.time)
        put_int(t, r.icon)
        put_str(t, r.temp)
        put_int(t, r.bar)
        put_str(t, r.rain)
    for i in range(O.DAYS):
        d: O.DayRow = f.day[i]
        put_str(t, d.day)
        put_int(t, d.icon)
        put_str(t, d.rain)
        put_str(t, d.low)
        put_str(t, d.high)
        put_int(t, d.x)
        put_int(t, d.width)
    put_str(t, f.summary)
    put_str(t, f.rain_chip)
    put_str(t, f.rain_note)
    put_str(t, f.home_line)
    put_str(t, f.rain_caption)
    put_str(t, f.updated)
    put_int(t, f.marker)
    put_bool(t, f.marker_shown)


def forecast_feed(f: O.Forecast, variant: int) -> None:
    """Hours from before now into tomorrow, days from yesterday, rain as a chance or in mm, the sun known or not."""
    f.now = -1 if variant == 5 else 600 + variant * 37
    f.percent = variant % 2 == 0
    f.day_percent = variant % 3 == 0
    f.sunrise = -1 if variant == 3 else 420 + variant
    f.sunset = -1 if variant == 3 else 1140 - variant
    f.current = float(variant * 3) - 2.37
    f.current_known = variant != 4
    f.hour_count = 0 if variant == 6 else O.RAW_HOURS - variant % 3
    for i in range(f.hour_count):
        h: O.Hour = f.hours[i]
        h.minute = 540 + i * 60 + (variant % 2) * 30
        h.condition = O.STATE_NAMES[(i + variant) % O.STATES] if i != 3 else 'unusual-sky'
        h.temp = float(i * 7 % 11) - 3.5 + float(variant) / 4.0
        h.temp_known = i != 5
        h.rain = float((i * 13 + variant * 7) % 70) + 0.17 if f.percent else float((i * 3 + variant) % 9) / 10.0 + 0.013
        h.rain_known = i != 7
    f.day_count = 0 if variant == 7 else O.RAW_DAYS - variant % 2
    for i in range(f.day_count):
        d: O.Day = f.days[i]
        d.offset = i - (1 if variant % 2 == 1 else 0)
        d.weekday = (i + variant) % 7
        d.condition = O.STATE_NAMES[(i * 2 + variant) % O.STATES]
        d.low = float((i * 5 + variant) % 9) - 2.0
        d.high = d.low + float((i * 3 + variant) % 7) + 0.37
        d.known = i != 2 or variant == 0
        d.rain = float((i * 17 + variant) % 90) + 0.21 if f.day_percent else float(i % 4) * 1.3 + 0.011
        d.rain_known = i != 4


def gauges(t: Trace) -> None:
    d: O.Dial = O.Dial()
    for i in range(0, 48):
        O.dial(d, float(i) * 1.7, i % 5 != 0, 'km/h' if i % 3 != 0 else '', float(i) * 37.5 - 200.0, i % 7 != 0,
               float(i) * 2.3, i % 4 == 0)
        put_bool(t, d.shown)
        put_str(t, d.speed)
        put_str(t, d.unit)
        put_str(t, d.below)
        put_int(t, d.rotation)
    a: O.Sun = O.Sun()
    for i in range(0, 40):
        rise: int = -1 if i % 9 == 0 else 360 + i * 7
        O.sun(a, rise, 1000 + i * 5, (i * 97) % 1500 - 30, 188 + i, 34 + i * 3)
        put_bool(t, a.shown)
        put_str(t, a.title)
        put_str(t, a.time)
        put_str(t, a.other)
        put_int(t, a.horizon)
        put_int(t, a.dot_x)
        put_int(t, a.dot_y)
        put_int(t, a.curve_x)


def forecast(t: Trace) -> None:
    for i in range(O.STATES):
        for n in range(2):
            put_int(t, O.icon(O.STATE_NAMES[i], n == 1))
        put_str(t, O.condition(O.STATE_NAMES[i], True))
    for i in range(4):
        put_str(t, O.condition(STATES[i], i != 3))
        put_int(t, O.icon(STATES[i], False))
    put_str(t, O.condition('dust-storm', True))
    f: O.Forecast = O.Forecast()
    O.update(f)
    forecast_put(t, f)  # nothing heard
    for variant in range(8):
        forecast_feed(f, variant)
        O.update(f)
        forecast_put(t, f)


def comfort(t: Trace) -> None:
    for step in range(6):
        h: C.History = C.History()
        h.measure = C.PM if step % 2 == 0 else C.CO2
        h.first = (step * 7) % 24
        for i in range(C.HOURS):
            h.value[i] = float((i * 13 + step * 5) % 17) * (1.3 if h.measure == C.PM else 97.0)
            h.known[i] = (i + step) % 5 != 0 and step != 4
        C.history(h)
        put_str(t, h.peak)
        for i in range(C.HOURS):
            put_int(t, h.bar[i])
        for k in range(C.TICKS):
            put_str(t, h.tick[k])
    a: C.Air = C.Air()
    for m in range(C.MEASURES):
        a.measure = m
        for i in range(-2, 60):
            a.value = float(i) * (0.837 if m == C.PM else 31.73)
            a.known = i >= 0
            C.grade(a)
            put_str(t, a.reading)
            put_str(t, a.word)
            put_int(t, a.fill)
            put_int(t, a.ink)
        put_int(t, C.measure_of(C.MEASURE_KEYS[m]))
    put_int(t, C.measure_of('radon'))
    for i in range(-10, 220):  # the room card's arc, every tenth of a degree from 14 to 37 °C, and unknown
        put_int(t, C.temperature_arc(14.0 + float(i) * 0.1, i >= 0))


# ------------------------------------------------------------------ the household's celebrations
SECRET: str = ('birthday 2020-03-14 Rex; anniversary 2015-09-05 Our Wedding!;  ; nonsense; birthday 2020-13-01 X; '
               'birthday 1990-02-30 São  João ; anniversary 12-01-01; birthday 2001-1-2 Ann-Marie;birthday 2024-12-31 Eve; '
               'birthday 2020-1x-01 Digit; birthday 2020--01 Empty; birthday 1234567-01-01 Long')


def celebrations(t: Trace) -> None:
    c: F.Celebrations = F.Celebrations()
    F.parse_celebrations(c, SECRET)
    put_int(t, c.count)
    put_int(t, c.skipped)
    put_str(t, c.bad)
    for i in range(c.count):
        put_int(t, c.month[i])
        put_int(t, c.day[i])
        put_int(t, c.year[i])
        put_int(t, c.kind[i])
        put_str(t, c.name[i])
        put_str(t, c.key[i])
    for m in range(1, 13):
        for d in range(1, 32, 2):
            F.today(c, True, 2026, m, d)
            put_int(t, c.fest)
            put_int(t, c.celebration)
    for y in range(2019, 2023):
        F.today(c, True, y, 3, 14)
        put_str(t, F.birthday_sign(c, True, y))
        put_str(t, F.birthday_sign(c, False, y))
    F.today(c, False, 0, 0, 0)
    put_int(t, c.fest)
    for k in range(6):
        name: str = 'rex' if k == 0 else 'our_wedding' if k == 1 else 'halloween' if k == 2 else 'birthday' \
            if k == 3 else 'ann_marie' if k == 4 else 'nobody'
        F.override(c, name)
        F.today(c, True, 2026, 7, 7)
        put_int(t, c.fest)
        put_int(t, c.celebration)
        put_str(t, F.birthday_sign(c, True, 2026))
    F.parse_celebrations(c, '')
    put_int(t, c.count)
    for i in range(40):
        put_int(t, F.bulb_opa(i, i % 3 == 0))


# ------------------------------------------------------------------ what the hosts draw of Yoshi
def visitors(t: Trace) -> None:
    y: Y.Yoshi = Y.Yoshi()
    Y.set_view(y, True, 924)
    Y.set_sky(y, False, False, False, False, False)
    Y.set_animating(y, True)
    Y.elapse(y, 70000)
    for a in range(Y.ACTIVITIES):
        y.pending = a
        for i in range(400):
            Y.elapse(y, 160)
            if i % 31 == 0:
                Y.sense(y, True, False, False, False, True)
            Y.step(y)
            if i % 9 == 0:
                put(t, y.scale)
                put(t, Y.visible_from(y))
                put(t, Y.visible_to(y))
                put_int(t, Y.toy(y))
                if y.toy >= 0:
                    put(t, Y.toy_x(y))
                    put(t, Y.toy_y(y))
                if y.flutter.on:
                    for b in range(Y.BUTTERFLIES):
                        put(t, Y.butterfly_x(y, b))
                        put(t, Y.butterfly_y(y, b))
                if y.squirrel.phase != Y.C_OFF:
                    put(t, Y.squirrel_x(y))
                    put(t, Y.squirrel_y(y))
                if y.bird.phase != Y.C_OFF:
                    put(t, Y.bird_x(y))
                    put(t, Y.bird_y(y))
    for fest in range(-1, Y.FESTIVITIES + 1):
        for pose in range(-1, Y.POSE_COUNT):
            put_int(t, Y.hat(fest, pose))
    for pose in range(-1, Y.POSE_COUNT + 1):
        put_int(t, Y.hat_deg(pose))
    for pose in range(Y.POSE_COUNT):
        put(t, Y.hat_x(y, pose))
        put(t, Y.hat_y(y, pose))
    for k in range(5):
        name: str = 'spot' if k == 0 else 'play' if k == 1 else Y.ACTIVITY_NAMES[0] if k == 2 else 'nothing' \
            if k == 3 else 'pla'
        y.pending = -1
        Y.debug_outing(y, name)
        put_int(t, y.pending)
    Y.elapse(y, -5)
    Y.elapse(y, 2000000000)
    put_int(t, y.pose_ms)
    yoshi_edges(t)


def yoshi_edges(t: Trace) -> None:
    """What the runs above do not reach: refused calls, the anniversary's one-leg walk and looping run, arriving off
    screen, visitors sent off at once, a squirrel left waiting, and a spot full screen only once the hero shows."""
    y: Y.Yoshi = Y.Yoshi()
    Y.set_view(y, False, 640)
    Y.set_sky(y, False, False, False, False, False)
    Y.set_animating(y, True)
    Y.elapse(y, 70000)
    Y.set_pose(y, -1)
    Y.set_pose(y, Y.POSE_COUNT)
    Y.start_activity(y, -1)
    Y.on_event(y, -1)
    put_int(t, Y.sense_ms(-1))
    put_bool(t, Y.moving(y))
    Y.debug_outing(y, 'pounce')  # a group that is not the first activities
    put_int(t, y.pending)
    yoshi_run(t, y, 200, True, False, False, False)
    put_bool(t, Y.moving(y))
    y.pending = -2  # a new spot by day: nothing to go to
    yoshi_run(t, y, 3, True, False, False, False)
    y.fest = Y.FEST_ANNIVERSARY  # one leg to its place, then its run, round and round
    yoshi_run(t, y, 600, True, False, False, False)
    Y.set_animating(y, False)  # off screen mid-loop: the run stops where he is
    yoshi_put(t, y)
    Y.step(y)  # off screen: no step
    y.fest = 0
    Y.sense(y, True, False, True, False, True)  # a leak, off screen: there at once
    yoshi_put(t, y)
    Y.sense(y, True, False, False, False, True)
    y.fest = Y.FEST_ANNIVERSARY  # its place at once, and its run waits for the screen
    Y.sense(y, True, False, False, False, True)
    yoshi_put(t, y)
    y.fest = 0
    Y.set_animating(y, True)
    yoshi_run(t, y, 100, True, False, False, False)
    for k in range(2):  # visitors in the air when the screen goes: they go at once
        Y.debug_outing(y, 'watch' if k == 0 else 'squirrel')
        yoshi_run(t, y, 12, True, False, False, False)
        Y.set_animating(y, False)
        yoshi_put(t, y)
        Y.set_animating(y, True)
    # A trip under way when a refresh finds the scene hidden (the hosts say so through set_animating, which ends it
    # first; this is the refresh's own guard).
    Y.debug_outing(y, 'roll')
    Y.step(y)
    y.animating = False
    Y.sense(y, True, False, False, False, True)
    yoshi_put(t, y)
    Y.set_animating(y, True)
    # The squirrel waiting at the pine while he is far off, then peeking from the branches: both stay.
    y.squirrel.phase = Y.C_THERE
    y.squirrel.leaving = False
    y.squirrel.x = y.x + 64.0 + 400.0
    Y.step(y)
    put_int(t, y.squirrel.phase)
    y.squirrel.phase = Y.C_GONE
    Y.step(y)
    put_int(t, y.squirrel.phase)
    y.squirrel.phase = Y.C_OFF
    # In bed full screen at a spot only full screen has, then the hero: he sleeps by the door.
    Y.set_view(y, True, 924)
    yoshi_run(t, y, 40, True, True, False, False)
    for i in range(40):
        if not Y.SPOT_FULL[y.spot]:
            Y.new_night_spot(y)
    yoshi_run(t, y, 300, True, True, False, False)
    Y.set_view(y, False, 640)
    yoshi_run(t, y, 300, True, True, False, False)
