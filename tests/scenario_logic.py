"""Scenarios over the logic modules, in the subset so that they run in Python and, transpiled, in C++ and Java:
test_transpile.py compares the three traces."""
from dashboard import festive_logic as F
from dashboard.subset import Array, array, struct

TRACE: int = 20000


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
