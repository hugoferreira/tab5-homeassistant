"""Scenarios over the logic modules, in the subset so that they run in Python and, transpiled, in C++ and Java:
test_transpile.py compares the three traces."""
from dashboard import festive_logic as F
from dashboard import sky_logic as K
from dashboard import yoshi_logic as Y
from dashboard.subset import Array, array, struct

TRACE: int = 400000


@struct
class Trace:
    n: int = 0
    v: Array[float, TRACE] = array(TRACE)


def put(t: Trace, x: float) -> None:
    if t.n < TRACE:
        t.v[t.n] = x
        t.n += 1


def festive(t: Trace) -> None:
    for y in range(2024, 2030):
        for m in range(1, 13):
            for d in range(1, 32):
                put(t, float(F.festivity_on(y, m, d, F.NONE)))
    put(t, float(F.festivity_on(2026, 3, 3, F.BIRTHDAY)))
    for fest in range(10):
        put(t, float(F.layers(fest, False)))
        put(t, float(F.layers(fest, True)))
    f: F.Fireworks = F.Fireworks()
    for minute in range(0, 24 * 60, 7):
        for fest in range(10):
            F.firework_rate(f, fest, minute, False)
            put(t, float(f.slots * 100 + f.pause))
    F.firework_rate(f, F.NYE, 23 * 60 + 56, False)
    for tick in range(300):
        F.fireworks_tick(f, tick % 2)
        for i in range(F.BURSTS):
            b: F.Burst = f.bursts[i]
            put(t, b.x)
            put(t, b.y)
            put(t, float(b.age))
            put(t, float(b.colour))
            put(t, F.spark_angle(b, 3))
    for age in range(F.BURST_LIFE + 1):
        put(t, F.burst_radius(age))
        put(t, F.burst_fall(age))
        put(t, float(F.burst_opacity(age)))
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


def yoshi_put(t: Trace, y: Y.Yoshi) -> None:
    put(t, y.x)
    put(t, y.y)
    put(t, float(y.pose))
    put(t, float(y.frame))
    put(t, float(y.state))
    put(t, float(y.activity))
    put(t, float(y.toy))
    put(t, float(y.squirrel.phase * 10 + y.bird.phase))
    put(t, y.squirrel.x + y.bird.y)
    put(t, y.flutter.x[0] + y.flutter.y[2] if y.flutter.on else -1.0)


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
    yoshi_run(t, y, 400, True, False, False, False)  # up
    Y.set_sky(y, True, True, False, False, False)
    yoshi_run(t, y, 50, True, False, False, False)
    Y.set_sky(y, True, False, False, False, False)  # the rain stops
    yoshi_run(t, y, 200, True, False, False, False)
    y.pending = 0
    yoshi_run(t, y, 5, True, False, False, False)
    Y.set_animating(y, False)  # off screen: the trip ends
    yoshi_put(t, y)
    Y.set_animating(y, True)
    Y.elapse(y, 40 * 60000)  # an activity of his own, due
    yoshi_run(t, y, 2000, True, False, False, False)
    put(t, 1.0 if Y.in_bed(23 * 60) else 0.0)
    put(t, 1.0 if Y.in_bed(12 * 60) else 0.0)


def sky(t: Trace) -> None:
    for i in range(K.WEATHERS):
        put(t, float(K.sky_of(K.WEATHER_STATES[i])))
    put(t, float(K.sky_of("unknown")))
    put(t, float(K.sky_of("")))
    for s in range(K.SKIES):
        for night in range(2):
            n: bool = night == 1
            put(t, float(K.layers(s, n, True)))
            put(t, float(K.layers(s, n, False)))
            put(t, float(K.cloud_back(s, n)))
            put(t, float(K.cloud_front(s, n)))
            put(t, float(K.cloud_front_opa(s)))
            put(t, float(K.shade(s, n)))
            put(t, float(K.shade_opa(s, n)))
            put(t, 1.0 if K.part_sun(s) else 0.0)
            put(t, 1.0 if K.wet(s) else 0.0)
    for h in range(0, 20000):
        put(t, float(K.moon_phase(600000000 + h * 7919)))  # seconds since NEW_MOON: 2019 to 2024, every 2.2 h
