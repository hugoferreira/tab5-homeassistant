"""Yoshi's behaviour: the state machine of yoshi.yaml (behaviour.py checks it and works out its tables), his trips, the
visitors and his night spots. Written in the subset (subset.py): transpile.py emits it for the firmware
(generated/logic/yoshi_logic.h, which packages/scene.h draws) and for the Android panel.

He is in the first state whose sense holds, resting at its place in its pose; a state that becomes current interrupts
what he was doing. From an idle state he goes on an activity every so often. Getting somewhere and an activity are
scripts (the STEP_ tables), played as a trip a step at a time while the scene is on screen; off screen a trip jumps to
its end. Positions are hero units, his frame's top-left corner. Time comes in as elapsed milliseconds (elapse), so the
timers count down and no clock wraps.
"""
import math

from dashboard import behaviour, festive, golden, sky
from dashboard.house import HOUSE
from .subset import Array, array, make, rnd, struct

# ------------------------------------------------------------------ the tables (yoshi.yaml, golden.py)
_poses = list(golden.POSES)
_places = behaviour.places()
_place_ids = list(_places)
_spots = behaviour.spots()
_visitors = behaviour.visitors()
_visitor_ids = list(_visitors)
_acts = behaviour.activities()
_states = behaviour.states()


def _flatten():
    """Every script's steps in one table, and where each script starts in it and how long it is."""
    steps, scripts = [], {}

    def script(key, script_steps):
        scripts[key] = (len(steps), len(script_steps))
        for op, pose, arg, n, face in script_steps:
            p = behaviour.SPECIAL_POSES.get(pose, _poses.index(pose) if pose in _poses else -1) if pose else -1
            a = _visitor_ids.index(arg) if op in ('visit', 'leave') else _place_ids.index(arg) if arg else 0
            steps.append((behaviour.OPS.index(op), p, a, n, behaviour.FACES[face]))

    for name, (script_steps, _, _) in _acts.items():
        script(name, script_steps)
    for name, st in _states.items():
        script(name + '.arrive', st['arrive'])
        script(name + '.do', st['do'])
    return steps, scripts


_steps, _scripts = _flatten()

OP_WALK: int = behaviour.OPS.index('walk')
OP_RUN: int = behaviour.OPS.index('run')
OP_ZOOM: int = behaviour.OPS.index('zoom')
OP_LEAP: int = behaviour.OPS.index('leap')  # the moves are the ops up to here
OP_HOLD: int = behaviour.OPS.index('hold')
OP_VISIT: int = behaviour.OPS.index('visit')
OP_LEAVE: int = behaviour.OPS.index('leave')
FACE_LEFT: int = -1
FACE_RIGHT: int = 1
FACE_RANDOM: int = 2
FACE_NIGHT: int = 3
POSE_NONE: int = -1
POSE_REST: int = behaviour.SPECIAL_POSES['rest']
POSE_NIGHT: int = behaviour.SPECIAL_POSES['night']
NEED_DAY: int = behaviour.NEEDS['day']
NEED_DRY: int = behaviour.NEEDS['dry']
NEED_FULL: int = behaviour.NEEDS['full']
GO_WALK: int = behaviour.GO.index('walk')
GO_JUMP: int = behaviour.GO.index('jump')
GO_SCRIPT: int = behaviour.GO.index('script')
S_ALWAYS: int = behaviour.SENSES.index('always')
S_LEAK: int = behaviour.SENSES.index('leak')
S_ENTRANCE_OPEN: int = behaviour.SENSES.index('entrance_open')
S_ARRIVED: int = behaviour.SENSES.index('arrived')
S_WOKE: int = behaviour.SENSES.index('woke')
S_IN_BED: int = behaviour.SENSES.index('in_bed')
S_ANNIVERSARY: int = behaviour.SENSES.index('anniversary')
S_HOME: int = behaviour.SENSES.index('home')

POSE_COUNT: int = len(_poses)  # in golden.POSES order, as both panels number their frames
POSE_TWIN: Array[int, POSE_COUNT] = [_poses.index(p + golden.BACK) if p + golden.BACK in golden.POSES else -1
                                     for p in _poses]
POSE_STEPPED: Array[bool, POSE_COUNT] = [p.startswith(golden.STEPPED) for p in _poses]
POSE_WALKING: int = _poses.index('walking')
POSE_ASLEEP: int = _poses.index('asleep')
# What he wears on a wet day (yoshi.yaml `coats`, in order): the first whose weather holds. A pose with a twin in the
# coat plays in it (POSE_COAT, -1 for none); a coat without outings holds off activities while he wears it.
_coats = behaviour.coats()
COATS: int = len(_coats)
COAT_NONE: int = -1
WEATHER_RAIN: int = behaviour.WEATHERS['rain']
WEATHER_SNOW: int = behaviour.WEATHERS['snow']
WEATHER_STORM: int = behaviour.WEATHERS['storm']
WEATHER_FOG: int = behaviour.WEATHERS['fog']
COAT_WEATHER: Array[int, COATS] = [sum(behaviour.WEATHERS[w] for w in weather) for weather, _ in _coats.values()]
COAT_OUTINGS: Array[bool, COATS] = [outings for _, outings in _coats.values()]
POSE_COAT: Array[int, COATS, POSE_COUNT] = [[_poses.index(behaviour.coat_poses(c)[p]) if p in behaviour.coat_poses(c) else -1
                                              for p in _poses] for c in _coats]
COAT_NAMES: Array[str, COATS] = list(_coats)

PLACES: int = len(_place_ids)
PLACE_HERE: int = _place_ids.index('here')
PLACE_SPOT: int = _place_ids.index('spot')
PLACE_DOOR: int = _place_ids.index('door')
PLACE_X: Array[int, PLACES] = [v[0] for v in _places.values()]
PLACE_Y: Array[int, PLACES] = [v[1] for v in _places.values()]
PLACE_RIGHT: Array[int, PLACES] = [v[2] for v in _places.values()]
PLACE_Y2: Array[int, PLACES] = [v[3] for v in _places.values()]
PLACE_FULL: Array[bool, PLACES] = [v[4] for v in _places.values()]  # full screen only: the door's in the hero
PLACE_BOX: Array[bool, PLACES] = [v[5] for v in _places.values()]  # anywhere from (x, y) to (width - right, y2)
PLACE_SCALE: Array[int, PLACES] = [round(v[6] * 100) for v in _places.values()]  # how big he is there, percent
# His frame, hero units: it scales about the middle of his paws (PIVOT_X, FEET_Y), so they stay on the ground. The
# house's wall hides what of him is across it once his paws are above its foot (behind_house, visible_from).
FRAME_W: int = behaviour.FRAME_W
PIVOT_X: float = float(behaviour.PIVOT_X)
FEET_Y: float = float(behaviour.FEET_Y)
HOUSE_LEFT: int = sky.HOUSE[0]
HOUSE_RIGHT: int = sky.HOUSE[1]
HOUSE_FOOT: int = sky.HOUSE[2]

SPOTS: int = len(_spots)
SPOT_X: Array[int, SPOTS] = [s[0] for s in _spots]
SPOT_Y: Array[int, SPOTS] = [s[1] for s in _spots]
SPOT_FULL: Array[bool, SPOTS] = [s[2] for s in _spots]
NIGHT_POSE_COUNT: int = sum(behaviour.SPEC['night_poses'].values())
NIGHT_POSES: Array[int, NIGHT_POSE_COUNT] = [_poses.index(p) for p, w in behaviour.SPEC['night_poses'].items()
                                             for _ in range(w)]  # repeated by weight

VISITORS: int = len(_visitor_ids)
V_BUTTERFLIES: int = _visitor_ids.index('butterflies')
V_BUTTERFLIES_CHASED: int = _visitor_ids.index('butterflies_chased')
V_SQUIRREL: int = _visitor_ids.index('squirrel')
V_BIRD: int = _visitor_ids.index('bird')
V_FROM_X: Array[int, VISITORS] = [v[0] for v in _visitors.values()]
V_FROM_Y: Array[int, VISITORS] = [v[1] for v in _visitors.values()]
V_X: Array[int, VISITORS] = [v[2] for v in _visitors.values()]
V_Y: Array[int, VISITORS] = [v[3] for v in _visitors.values()]
V_UP_X: Array[int, VISITORS] = [v[4] for v in _visitors.values()]
V_UP_Y: Array[int, VISITORS] = [v[5] for v in _visitors.values()]
V_FLEES_AT: Array[int, VISITORS] = [v[6] for v in _visitors.values()]

STEPS: int = len(_steps)
STEP_OP: Array[int, STEPS] = [s[0] for s in _steps]
STEP_POSE: Array[int, STEPS] = [s[1] for s in _steps]
STEP_ARG: Array[int, STEPS] = [s[2] for s in _steps]  # a place or a visitor
STEP_N: Array[int, STEPS] = [s[3] for s in _steps]
STEP_FACE: Array[int, STEPS] = [s[4] for s in _steps]
MAX_SCRIPT: int = behaviour.max_script()

ACTIVITIES: int = len(_acts)
ACT_FIRST: Array[int, ACTIVITIES] = [_scripts[n][0] for n in _acts]
ACT_COUNT: Array[int, ACTIVITIES] = [_scripts[n][1] for n in _acts]
ACT_WEIGHT: Array[int, ACTIVITIES] = [round(w * 10) for _, w, _ in _acts.values()]  # tenths
ACT_NEEDS: Array[int, ACTIVITIES] = [sum(behaviour.NEEDS[x] for x in needs) for _, _, needs in _acts.values()]
EVENT_RAIN_STOPPED: int = list(_acts).index(behaviour.SPEC['events']['rain_stopped']) \
    if 'rain_stopped' in behaviour.SPEC.get('events', {}) else -1

STATES: int = len(_states)
STATE_WHEN: Array[int, STATES] = [behaviour.SENSES.index(st['when']) for st in _states.values()]
STATE_FOR_MS: Array[int, STATES] = [st['for_s'] * 1000 for st in _states.values()]
STATE_AT: Array[int, STATES] = [_place_ids.index(st['at']) for st in _states.values()]
STATE_POSE: Array[int, STATES] = [behaviour.SPECIAL_POSES.get(st['pose'], _poses.index(st['pose'])
                                  if st['pose'] in _poses else -1) for st in _states.values()]
STATE_GO: Array[int, STATES] = [behaviour.GO.index(st['go']) for st in _states.values()]
STATE_ARRIVE_FIRST: Array[int, STATES] = [_scripts[n + '.arrive'][0] for n in _states]
STATE_ARRIVE_COUNT: Array[int, STATES] = [_scripts[n + '.arrive'][1] for n in _states]
STATE_ACT_FIRST: Array[int, STATES] = [_scripts[n + '.do'][0] for n in _states]
STATE_ACT_COUNT: Array[int, STATES] = [_scripts[n + '.do'][1] for n in _states]
STATE_LOOP: Array[bool, STATES] = [st['loop'] for st in _states.values()]
STATE_IDLE: Array[bool, STATES] = [st['idle'] for st in _states.values()]

IDLE_MIN_MS: int = behaviour.SPEC['idle_every'][0] * 60000
IDLE_MAX_MS: int = behaviour.SPEC['idle_every'][1] * 60000
SHUFFLE_MIN_MS: int = 15 * 60000  # in bed he moves to another spot every 15 to 45 minutes
SHUFFLE_SPREAD_MS: int = 30 * 60000
SETTLE_MS: int = 60000  # no greeting for what the senses say at start
HOME_X: int = golden.AT[0]
HOME_Y: int = golden.AT[1]
WALK_STEP: float = float(golden.WALK_STEP)
RUN_STEP: float = float(festive.RUN_STEP)
ZOOM: float = float(golden.ZOOM)
BUTTERFLIES: int = golden.BUTTERFLIES
BUTTERFLY_W: int = golden.BUTTERFLY[0]
BUTTERFLY_H: int = golden.BUTTERFLY[1]
SQUIRREL_W: int = round(golden.SQUIRREL[0] * golden.SCALE)  # its picture, hero units
BIRD_W: int = round(golden.BIRD_BOX[0] * golden.BIRD_K)
# The toys are the visitors toy_<name>, in golden.TOY_BOX's order, which both panels' pictures follow.
_toys = [v for v in _visitor_ids if v.startswith('toy_')]
assert [v.removeprefix('toy_') for v in _toys] == list(golden.TOY_BOX), 'yoshi.yaml lists the toys as golden.TOY_BOX does'
TOYS: int = len(_toys)
TOY_NAMES: Array[str, TOYS] = list(golden.TOY_BOX)
TOY_FIRST: int = _visitor_ids.index(_toys[0])
# His hats: which a festivity puts on him (festive.HATS), and where it sits in each pose (golden.HAT: the top of his
# head from the frame's corner, and the tilt), its picture's bottom centre HAT_LIFT units below that.
_hats = sorted(set(festive.HATS.values()))
HATS: int = len(_hats)
HAT_NAMES: Array[str, HATS] = _hats
FESTIVITIES: int = len(festive.NAMES)
FEST_HAT: Array[int, FESTIVITIES] = [_hats.index(festive.HATS[n]) if n in festive.HATS else -1
                                            for n in festive.NAMES]
_hat = lambda name: golden.HAT[name] and (round((golden.HAT[name][0] + 10) * golden.SCALE),
                                          round(golden.HAT[name][1] * golden.SCALE), golden.HAT[name][2])
POSE_HAT: Array[bool, POSE_COUNT] = [bool(golden.HAT[p]) for p in _poses]
POSE_HAT_X: Array[int, POSE_COUNT] = [_hat(p)[0] if golden.HAT[p] else 0 for p in _poses]
POSE_HAT_Y: Array[int, POSE_COUNT] = [_hat(p)[1] if golden.HAT[p] else 0 for p in _poses]
POSE_HAT_DEG: Array[int, POSE_COUNT] = [_hat(p)[2] if golden.HAT[p] else 0 for p in _poses]
HAT_LIFT: int = 3
ACTIVITY_NAMES: Array[str, len(_acts)] = list(_acts)
STATE_NAMES: Array[str, len(_states)] = list(_states)
SENSE_MS: int = 5000             # the hosts read the senses again this often while the scene shows
ELAPSE_MAX_MS: int = 3600000     # elapse() counts at most an hour at a time
BEDTIME: int = HOUSE['scene']['bedtime_min']  # minutes after midnight
WAKE: int = HOUSE['scene']['wake_min']

FEST_ANNIVERSARY: int = festive.NAMES.index('anniversary')

C_OFF: int = 0  # a critter's phases
C_COMING: int = 1
C_THERE: int = 2
C_FLEEING: int = 3
C_GONE: int = 4


# ------------------------------------------------------------------ state
@struct
class Leg:
    op: int = 0
    pose: int = -1
    x: float = 0.0
    y: float = 0.0
    steps: int = 0
    face: int = 0
    visitor: int = 0
    scale: float = 1.0


@struct
class Flutter:
    """The butterflies: around him, or ahead of him when chased; off to the top right when they leave."""
    on: bool = False
    leaving: bool = False
    chased: bool = False
    tick: int = 0
    x: Array[float, BUTTERFLIES] = array(BUTTERFLIES)
    y: Array[float, BUTTERFLIES] = array(BUTTERFLIES)


@struct
class Critter:
    """The squirrel or the bird: its phase (C_), where it is and which of its four frames shows."""
    phase: int = 0
    tick: int = 0
    frame: int = 0
    x: float = 0.0
    y: float = 0.0
    leaving: bool = False


@struct
class Yoshi:
    x: float = float(HOME_X)
    y: float = float(HOME_Y)
    facing: int = -1           # -1 left, 1 right
    pose: int = -1             # in golden.POSES order, the twin already chosen; -1 before the first refresh
    asked: int = -1            # the pose set_pose was last given, before the coat and the twin
    coat: int = COAT_NONE      # what the weather has him wear: a coat in COAT_NAMES, or COAT_NONE
    frame: int = 0             # a stepped pose's frame, in its playback order
    pose_ms: int = 0           # how long the pose has played, for the hosts' frame timing
    state: int = -1
    arrived: bool = False      # at the state's place
    acted: bool = False        # its script played
    activity: int = -1         # while one plays
    legs: Array[Leg, MAX_SCRIPT] = array(MAX_SCRIPT, Leg)
    count: int = 0             # the trip: its legs, the one under way and its steps so far
    at: int = 0
    steps: int = 0
    loop: bool = False
    # the senses, as last refreshed
    home: bool = False
    in_bed: bool = False
    leak: bool = False
    entrance_open: bool = False
    known: bool = False
    was_home: bool = False
    was_in_bed: bool = True
    # the scene
    animating: bool = False    # on screen and the panel awake, so things move
    full: bool = False         # full screen, else the Home hero
    width: int = 640           # the view's width, hero units
    night: bool = False
    dry: bool = True
    wet: bool = False
    fest: int = 0              # festive_logic's festivity
    # tonight
    spot: int = 0
    night_pose: int = -1
    night_facing: int = -1
    night_script: bool = False
    # timers, counting down
    settle_ms: int = SETTLE_MS
    arrived_ms: int = 0
    woke_ms: int = 0
    idle_ms: int = 0
    idle_scheduled: bool = False
    shuffle_ms: int = 0
    pending: int = -1          # debug: an activity to start once on screen; -2 a new night spot
    px: float = 0.0            # place(): where it resolved to, and how big he is there
    py: float = 0.0
    ps: float = 1.0
    scale: float = 1.0         # how big he is: smaller further off (PLACE_SCALE), about his paws
    flutter: Flutter = make(Flutter)
    squirrel: Critter = make(Critter)
    bird: Critter = make(Critter)
    toy: int = -1              # the visitor lying on the grass, or -1


# ------------------------------------------------------------------ places and poses
def in_bed(minute: int) -> bool:
    """From bedtime to waking by the clock (house.yaml: scene), whatever the sun does. `minute`: of the day."""
    if BEDTIME > WAKE:
        return minute >= BEDTIME or minute < WAKE
    return minute >= BEDTIME and minute < WAKE


def spot_of(y: Yoshi) -> int:
    """Tonight's spot; one full screen only is the door's while the hero shows."""
    if SPOT_FULL[y.spot] and not y.full:
        return 0
    return y.spot


def place(y: Yoshi, id: int) -> None:
    """A place into (px, py) and his size there (ps): here, tonight's spot, a fixed place, or somewhere at random in
    a box."""
    if id == PLACE_HERE:
        y.px = y.x
        y.py = y.y
        y.ps = y.scale
        return
    y.ps = 1.0
    if id == PLACE_SPOT:
        s: int = spot_of(y)
        y.px = float(SPOT_X[s])
        y.py = float(SPOT_Y[s])
        return
    p: int = id
    if PLACE_FULL[id] and not y.full:
        p = PLACE_DOOR
    y.ps = PLACE_SCALE[p] / 100.0
    if not PLACE_BOX[p]:
        y.px = float(PLACE_X[p])
        y.py = float(PLACE_Y[p])
        return
    x2: int = max(PLACE_X[p] + 1, y.width - PLACE_RIGHT[p])
    y.px = float(PLACE_X[p] + rnd(x2 - PLACE_X[p]))
    y.py = float(PLACE_Y[p] + rnd(max(1, PLACE_Y2[p] - PLACE_Y[p] + 1)))


def pose_of(y: Yoshi, pose: int) -> int:
    """The pose a step or state names: REST is the state's own, NIGHT tonight's."""
    p: int = pose
    if p == POSE_REST:
        p = STATE_POSE[y.state] if y.state >= 0 else POSE_NONE
    if p == POSE_NIGHT:
        p = y.night_pose if y.night_pose >= 0 else POSE_ASLEEP
    return p


def set_pose(y: Yoshi, pose: int) -> None:
    """Plays a pose, in the weather's coat and facing his way when it has those twins, unless it is already
    playing."""
    if pose < 0 or pose >= POSE_COUNT:
        return
    y.asked = pose
    p: int = pose
    if y.coat != COAT_NONE and POSE_COAT[y.coat][p] >= 0:
        p = POSE_COAT[y.coat][p]
    if y.facing > 0 and POSE_TWIN[p] >= 0:
        p = POSE_TWIN[p]
    if p == y.pose:
        return
    y.pose = p
    y.pose_ms = 0
    y.frame = 0


def at_place(y: Yoshi) -> bool:
    return abs(y.x - y.px) < 0.5 and abs(y.y - y.py) < 0.5


# ------------------------------------------------------------------ visitors
def start_critter(c: Critter, x: float, y: float) -> None:
    c.phase = C_COMING
    c.tick = 0
    c.x = x
    c.y = y
    c.leaving = False


def visitor_in(y: Yoshi, v: int) -> None:
    if v == V_BUTTERFLIES or v == V_BUTTERFLIES_CHASED:
        f: Flutter = y.flutter
        f.on = True
        f.leaving = False
        f.chased = v == V_BUTTERFLIES_CHASED
        f.tick = 0
        for i in range(BUTTERFLIES):
            f.x[i] = float(y.width + 20 + 40 * i)
            f.y[i] = float(260 + 40 * i)
    elif v == V_SQUIRREL:  # from beyond the right edge, whichever view
        start_critter(y.squirrel, float(max(V_FROM_X[v], y.width + 20)), float(V_FROM_Y[v]))
    elif v == V_BIRD:
        start_critter(y.bird, float(V_FROM_X[v]), float(V_FROM_Y[v]))
    else:  # a toy, lying where it lies
        y.toy = v


def visitor_out(y: Yoshi, v: int, now: bool) -> None:
    """Away: at once (off screen, or the trip cut short), else in their own way."""
    if v == V_BUTTERFLIES or v == V_BUTTERFLIES_CHASED:
        if not y.flutter.on:
            return
        y.flutter.leaving = True
        if now:
            y.flutter.on = False
    elif v == V_SQUIRREL or v == V_BIRD:
        c: Critter = y.squirrel if v == V_SQUIRREL else y.bird
        if c.phase == C_OFF:
            return
        if now:
            c.phase = C_OFF
        else:
            c.leaving = True
    elif y.toy == v:
        y.toy = -1


def visitors_out(y: Yoshi, now: bool) -> None:
    for v in range(VISITORS):
        visitor_out(y, v, now)


def approach(y: Yoshi, x: float, yy: float, tx: float, ty: float, speed: float) -> bool:
    """Moves (x, yy) towards (tx, ty) by at most speed, into (px, py); true once there."""
    dx: float = tx - x
    dy: float = ty - yy
    d: float = math.sqrt(dx * dx + dy * dy)
    if d <= speed:
        y.px = tx
        y.py = ty
        return True
    y.px = x + dx / d * speed
    y.py = yy + dy / d * speed
    return False


def animate_butterflies(y: Yoshi) -> None:
    f: Flutter = y.flutter
    if not f.on:
        return
    f.tick += 1
    head_x: float = y.x + 64  # the middle of his frame, about his head's height
    head_y: float = y.y + 20
    gone: bool = True
    for i in range(BUTTERFLIES):
        tx: float = 0.0
        ty: float = 0.0
        speed: float = 0.0
        if f.leaving:
            tx = float(y.width + 80)
            ty = -60.0
            speed = 9.0
        elif f.chased:  # ahead of him whichever way he runs, just out of reach
            tx = head_x + y.facing * 90 + 25 * math.sin(f.tick * 0.3 + i * 2)
            ty = head_y - 10 + 18 * math.sin(f.tick * 0.25 + i)
            speed = RUN_STEP * 1.2
        else:  # wandering about in front of him
            tx = head_x + 80 * math.sin(f.tick * 0.045 + i * 2.1)
            ty = head_y - 40 + 28 * math.sin(f.tick * 0.07 + i * 1.3)
            speed = 6.0
        if math.hypot(tx - f.x[i], ty - f.y[i]) > 80:
            speed = max(speed, 12.0)  # on their way in
        approach(y, f.x[i], f.y[i], tx, ty, speed)
        f.x[i] = y.px
        f.y[i] = y.py
        gone = gone and (f.x[i] > y.width + 20 or f.y[i] < -BUTTERFLY_H)
    if f.leaving and gone:
        f.on = False


def animate_squirrel(y: Yoshi) -> None:
    """It runs in to the pine, waits at its foot, and goes up the trunk when he comes near."""
    c: Critter = y.squirrel
    if c.phase == C_OFF:
        return
    v: int = V_SQUIRREL
    c.tick += 1
    c.frame = 2  # up the trunk, still
    if c.phase == C_COMING:
        c.frame = c.tick % 2
        if approach(y, c.x, c.y, float(V_X[v]), float(V_Y[v]), max(8.0, (c.x - V_X[v]) / 12)):
            c.phase = C_THERE
        c.x = y.px
        c.y = y.py
    elif c.phase == C_THERE:
        c.frame = 0
        if c.leaving or abs(y.x + 64 - c.x) < V_FLEES_AT[v]:
            c.phase = C_FLEEING
    elif c.phase == C_FLEEING:  # up to the branches, a scrabble a step
        c.frame = 2 + c.tick % 2
        if approach(y, c.x, c.y, float(V_UP_X[v]), float(V_UP_Y[v]), 9.0):
            c.phase = C_GONE
        c.x = y.px
        c.y = y.py
    elif c.phase == C_GONE:  # peeking from the branches until it leaves
        if c.leaving:
            c.phase = C_OFF


def animate_bird(y: Yoshi) -> None:
    """It flies in and hops about pecking; it flies off when he comes near or it is told to leave."""
    c: Critter = y.bird
    if c.phase == C_OFF:
        return
    v: int = V_BIRD
    c.tick += 1
    if c.phase == C_COMING:
        c.frame = 2 + c.tick % 2
        if approach(y, c.x, c.y, float(V_X[v]), float(V_Y[v]), 10.0):
            c.phase = C_THERE
        c.x = y.px
        c.y = y.py
    elif c.phase == C_THERE:
        c.frame = 1 if (c.tick // 3) % 3 == 1 else 0  # pecking now and then
        if c.tick % 17 == 0:
            c.x += 4.0 if rnd(2) == 1 else -4.0  # a hop
        if c.leaving or abs(y.x + 10 - c.x) < V_FLEES_AT[v]:
            c.phase = C_FLEEING
    elif c.phase == C_FLEEING:
        c.frame = 2 + c.tick % 2
        approach(y, c.x, c.y, -80.0, 220.0, 14.0)
        c.x = y.px
        c.y = y.py
        if c.x <= -60:
            c.phase = C_GONE
    else:
        c.phase = C_OFF


# ------------------------------------------------------------------ trips
def cancel_trip(y: Yoshi, now: bool) -> None:
    """Stops the trip; its visitors leave, at once if nobody is watching."""
    y.count = 0
    y.activity = -1
    visitors_out(y, now)


def finish_trip(y: Yoshi) -> None:
    """Nobody is watching: jump to where the trip ends."""
    if not y.loop:
        i: int = y.count - 1
        while i >= 0:
            if y.legs[i].op <= OP_LEAP:
                y.x = y.legs[i].x
                y.y = y.legs[i].y
                y.scale = y.legs[i].scale
                break
            i -= 1
    cancel_trip(y, True)


def play(y: Yoshi, first: int, count: int, looping: bool, activity: int) -> None:
    cancel_trip(y, not y.animating)
    y.count = 0
    y.at = 0
    y.steps = 0
    for i in range(count):
        s: int = first + i
        leg: Leg = y.legs[y.count]
        leg.op = STEP_OP[s]
        leg.pose = STEP_POSE[s]
        leg.steps = STEP_N[s]
        leg.face = STEP_FACE[s]
        leg.visitor = STEP_ARG[s]
        leg.x = 0.0
        leg.y = 0.0
        leg.scale = 1.0
        if STEP_OP[s] <= OP_LEAP:
            place(y, STEP_ARG[s])
            leg.x = y.px
            leg.y = y.py
            leg.scale = y.ps
        y.count += 1
    y.loop = looping
    y.activity = activity


def next_leg(y: Yoshi) -> None:
    y.steps = 0
    y.at += 1
    if y.at < y.count:
        return
    if y.loop:
        y.at = 0
        return
    y.count = 0
    if y.activity >= 0:
        y.arrived = False  # an activity done: back to the state's place, if he is not there
    y.activity = -1
    refresh(y)  # done: back to the state


def face(y: Yoshi, f: int) -> None:
    if f == FACE_LEFT or f == FACE_RIGHT:
        y.facing = f
    elif f == FACE_RANDOM:
        y.facing = 1 if rnd(2) == 1 else -1
    elif f == FACE_NIGHT:
        y.facing = y.night_facing


def step_trip(y: Yoshi) -> None:
    """A step of the trip: a frame, and a stride on the move. Visitors come and go between steps."""
    guard: int = 0
    while y.count > 0 and guard < MAX_SCRIPT:
        guard += 1
        leg: Leg = y.legs[y.at]
        if leg.op == OP_VISIT or leg.op == OP_LEAVE:
            if leg.op == OP_VISIT:
                visitor_in(y, leg.visitor)
            else:
                visitor_out(y, leg.visitor, False)
            next_leg(y)
            continue
        if leg.op == OP_HOLD:
            if y.steps == 0:
                face(y, leg.face)
                set_pose(y, pose_of(y, leg.pose))
            if y.pose >= 0 and POSE_STEPPED[y.pose] and y.flutter.on:  # watching: he follows the first one
                d: float = y.flutter.x[0] - (y.x + 64)
                y.frame = 0 if d < -25 else (2 if d > 25 else 1)  # left, up, right (golden.watching)
            y.steps += 1
            if y.steps >= leg.steps:
                next_leg(y)
            return
        # on the move: walk, run, zoom, or a leap that takes its steps (three by default) whatever the distance
        dx: float = leg.x - y.x
        dy: float = leg.y - y.y
        d2: float = math.sqrt(dx * dx + dy * dy)
        speed: float = WALK_STEP
        if leg.op == OP_RUN:
            speed = RUN_STEP
        elif leg.op == OP_ZOOM:
            speed = RUN_STEP * ZOOM
        elif leg.op == OP_LEAP:
            speed = max(1.0, d2 / max(1, (leg.steps if leg.steps != 0 else 3) - y.steps))
        if abs(dx) > 0.5:
            y.facing = 1 if dx > 0 else -1
        # his size on the way: the same share of what is left as of the distance
        y.scale += (leg.scale - y.scale) * (min(1.0, speed / d2) if d2 > 0 else 1.0)
        there: bool = approach(y, y.x, y.y, leg.x, leg.y, speed)
        y.x = y.px
        y.y = y.py
        if there:
            y.scale = leg.scale
        set_pose(y, pose_of(y, leg.pose))
        if y.pose >= 0 and POSE_STEPPED[y.pose]:
            y.frame += 1
        y.steps += 1
        if there:
            next_leg(y)
        return


def step(y: Yoshi) -> None:
    """Every behaviour.STEP_MS while on screen: the trip, the visitors, and a debug outing asked for."""
    if not y.animating:
        return
    if y.pending == -2:
        y.pending = -1
        new_night_spot(y)
    elif y.pending >= 0:
        start_activity(y, y.pending)
        y.pending = -1
    step_trip(y)
    animate_butterflies(y)
    animate_squirrel(y)
    animate_bird(y)


def moving(y: Yoshi) -> bool:
    """Whether anything moves a step at a time: a trip, or a visitor."""
    return y.count > 0 or y.flutter.on or y.squirrel.phase != C_OFF or y.bird.phase != C_OFF


# ------------------------------------------------------------------ the machine
def holds(y: Yoshi, sense: int) -> bool:
    if sense == S_LEAK:
        return y.leak
    if sense == S_ENTRANCE_OPEN:
        return y.entrance_open
    if sense == S_ARRIVED:
        return y.arrived_ms > 0
    if sense == S_WOKE:
        return y.woke_ms > 0
    if sense == S_IN_BED:
        return y.in_bed
    if sense == S_ANNIVERSARY:
        return y.fest == FEST_ANNIVERSARY
    if sense == S_HOME:
        return y.home
    return True


def sense_ms(sense: int) -> int:
    for i in range(STATES):
        if STATE_WHEN[i] == sense:
            return STATE_FOR_MS[i]
    return 0


def outings(y: Yoshi) -> bool:
    """Whether what he wears lets him go on activities."""
    return y.coat == COAT_NONE or COAT_OUTINGS[y.coat]


def allowed(y: Yoshi, a: int) -> bool:
    n: int = ACT_NEEDS[a]
    return (ACT_WEIGHT[a] > 0 and outings(y) and ((n & NEED_DAY) == 0 or not y.night) and ((n & NEED_DRY) == 0 or y.dry)
            and ((n & NEED_FULL) == 0 or y.full))


def pick_activity(y: Yoshi) -> int:
    """An activity, at random by weight among those allowed now; -1 if none is."""
    total: int = 0
    for a in range(ACTIVITIES):
        if allowed(y, a):
            total += ACT_WEIGHT[a]
    if total == 0:
        return -1
    r: int = rnd(total)
    for a in range(ACTIVITIES):
        if allowed(y, a):
            r -= ACT_WEIGHT[a]
            if r < 0:
                return a
    return -1


def start_activity(y: Yoshi, a: int) -> None:
    if a < 0 or a >= ACTIVITIES or y.state < 0:
        return
    play(y, ACT_FIRST[a], ACT_COUNT[a], False, a)


def rest(y: Yoshi) -> None:
    """The state's resting pose, where it rests, facing out (or tonight's way in bed)."""
    y.facing = y.night_facing if STATE_POSE[y.state] == POSE_NIGHT else -1
    set_pose(y, pose_of(y, STATE_POSE[y.state]))


def choose_night_spot(y: Yoshi) -> None:
    """Tonight's spot: another one, a sleeping pose and a way to face, at random. In bed he then goes there."""
    nxt: int = y.spot
    tries: int = 0
    while tries < 10 and (nxt == y.spot or (SPOT_FULL[nxt] and not y.full)):
        nxt = rnd(SPOTS)
        tries += 1
    y.spot = nxt
    y.night_pose = NIGHT_POSES[rnd(NIGHT_POSE_COUNT)]
    y.night_facing = 1 if rnd(2) == 1 else -1
    if y.state < 0 or STATE_POSE[y.state] != POSE_NIGHT:
        return
    cancel_trip(y, not y.animating)
    y.arrived = False


def new_night_spot(y: Yoshi) -> None:
    choose_night_spot(y)
    refresh(y)


def sense(y: Yoshi, home: bool, bed: bool, leak: bool, entrance_open: bool, known: bool) -> None:
    """What the house is doing; then refresh. `known`: the clock or the sun has been read, so getting up is real."""
    y.home = home
    y.in_bed = bed
    y.leak = leak
    y.entrance_open = entrance_open
    y.known = known
    settled: bool = y.settle_ms <= 0
    if home and not y.was_home and settled:
        y.arrived_ms = sense_ms(S_ARRIVED)
    if not bed and y.was_in_bed and settled and known:
        y.woke_ms = sense_ms(S_WOKE)
    y.was_home = home
    y.was_in_bed = bed
    refresh(y)


def elapse(y: Yoshi, ms: int) -> None:
    """Time passing: the timers count down, and the pose plays on. At most ELAPSE_MAX_MS counts."""
    ms = min(max(0, ms), ELAPSE_MAX_MS)
    y.settle_ms = max(0, y.settle_ms - ms)
    y.arrived_ms = max(0, y.arrived_ms - ms)
    y.woke_ms = max(0, y.woke_ms - ms)
    y.idle_ms = max(0, y.idle_ms - ms)
    y.shuffle_ms = max(0, y.shuffle_ms - ms)
    y.pose_ms = min(y.pose_ms + ms, 1000000000)


def refresh(y: Yoshi) -> None:
    """The state, getting there, its script, its rest and, from an idle state, the next activity. Call on each change
    of the senses and every few seconds."""
    if y.count > 0 and not y.animating:
        finish_trip(y)
    want: int = STATES - 1
    for i in range(STATES):
        if holds(y, STATE_WHEN[i]):
            want = i
            break
    if want != y.state:  # a new state interrupts whatever he was doing
        cancel_trip(y, not y.animating)
        y.state = want
        y.arrived = False
        y.acted = False
    # To bed: tonight's spot, then another every SHUFFLE_ minutes.
    if y.in_bed and (not y.night_script or (y.shuffle_ms <= 0 and y.count == 0)):
        y.night_script = True
        y.shuffle_ms = SHUFFLE_MIN_MS + rnd(SHUFFLE_SPREAD_MS)
        choose_night_spot(y)
    if not y.in_bed:
        y.night_script = False
    if y.count > 0:  # getting there, its script, or an activity
        return
    s: int = y.state
    if not y.arrived:
        place(y, STATE_AT[s])
        y.arrived = True
        if not at_place(y):
            if y.animating and STATE_GO[s] != GO_JUMP:
                if STATE_GO[s] == GO_SCRIPT:
                    play(y, STATE_ARRIVE_FIRST[s], STATE_ARRIVE_COUNT[s], False, -1)
                else:  # one leg: walk there
                    cancel_trip(y, False)
                    leg: Leg = y.legs[0]
                    leg.op = OP_WALK
                    leg.pose = POSE_WALKING
                    leg.x = y.px
                    leg.y = y.py
                    leg.steps = 0
                    leg.face = 0
                    leg.visitor = 0
                    leg.scale = y.ps
                    y.count = 1
                    y.at = 0
                    y.steps = 0
                    y.loop = False
                return
            y.x = y.px
            y.y = y.py
            y.scale = y.ps
    if not y.acted and STATE_ACT_COUNT[s] > 0:
        y.acted = True
        if y.animating:
            play(y, STATE_ACT_FIRST[s], STATE_ACT_COUNT[s], STATE_LOOP[s], -1)
            return
    rest(y)
    if not STATE_IDLE[s]:
        return
    # The next activity: due IDLE_MIN_MS to IDLE_MAX_MS after the last, and taken once the scene shows.
    if not y.idle_scheduled:
        y.idle_ms = IDLE_MIN_MS + rnd(IDLE_MAX_MS - IDLE_MIN_MS)
        y.idle_scheduled = True
    if y.idle_ms <= 0 and y.animating:
        y.idle_scheduled = False
        start_activity(y, pick_activity(y))


# ------------------------------------------------------------------ the scene's conditions
def set_view(y: Yoshi, full: bool, width: int) -> None:
    """The view on show. Switching ends a trip where it would end; visitors come with the next activity."""
    y.width = width
    if full == y.full:
        return
    y.full = full
    finish_trip(y)
    y.flutter.on = False
    y.squirrel.phase = C_OFF
    y.bird.phase = C_OFF
    y.toy = -1
    y.arrived = False  # the new view's place for him (a spot full screen only is the door's in the hero)


def set_animating(y: Yoshi, on: bool) -> None:
    """On screen and awake: things move. Off screen a trip jumps to its end."""
    y.animating = on
    if not on and y.count > 0:
        finish_trip(y)


def set_sky(y: Yoshi, night: bool, rain: bool, snow: bool, storm: bool, fog: bool) -> None:
    """Day or night and the weather. The first coat whose weather holds goes on (yoshi.yaml `coats`), and the pose
    playing changes at once; a coat without outings ends an activity under way, and he walks back. Rain, snow or a
    storm stopping makes him shake."""
    y.night = night
    wet: bool = rain or snow or storm
    y.dry = not wet and not fog
    weather: int = ((WEATHER_RAIN if rain else 0) + (WEATHER_SNOW if snow else 0) + (WEATHER_STORM if storm else 0)
                    + (WEATHER_FOG if fog else 0))
    coat: int = COAT_NONE
    for c in range(COATS):
        if coat == COAT_NONE and (COAT_WEATHER[c] & weather) != 0:
            coat = c
    if coat != y.coat:
        y.coat = coat
        if y.asked >= 0:
            set_pose(y, y.asked)
        if not outings(y) and y.activity >= 0:
            cancel_trip(y, not y.animating)
            y.arrived = False  # back to where the state rests
    if y.wet and not wet:
        on_event(y, EVENT_RAIN_STOPPED)
    y.wet = wet


def on_event(y: Yoshi, a: int) -> None:
    """An event while he rests in an idle state, on screen: its reaction."""
    if a < 0 or not y.animating or y.state < 0 or not STATE_IDLE[y.state] or y.count > 0:
        return
    start_activity(y, a)


# ------------------------------------------------------------------ what the hosts draw
def toy(y: Yoshi) -> int:
    """The toy lying on the grass, in TOY_NAMES, or -1; it lies at toy_x(), toy_y()."""
    return y.toy - TOY_FIRST if y.toy >= TOY_FIRST else -1


def toy_x(y: Yoshi) -> float:
    return float(V_X[y.toy]) if y.toy >= 0 else 0.0


def toy_y(y: Yoshi) -> float:
    return float(V_Y[y.toy]) if y.toy >= 0 else 0.0


def butterfly_x(y: Yoshi, i: int) -> float:
    """A butterfly's picture's top-left corner, bobbing as it flies."""
    return y.flutter.x[i] - float(BUTTERFLY_W) / 2.0


def butterfly_y(y: Yoshi, i: int) -> float:
    return y.flutter.y[i] + 4.0 * math.sin(float(y.flutter.tick) * 0.9 + float(i * 2))


def squirrel_x(y: Yoshi) -> float:
    """The squirrel's picture's top-left corner: it stands on (x, y)."""
    return y.squirrel.x - float(SQUIRREL_W) / 2.0


def squirrel_y(y: Yoshi) -> float:
    return y.squirrel.y - float(SQUIRREL_W)


def bird_x(y: Yoshi) -> float:
    """The bird's picture's top-left corner: centred on (x, y)."""
    return y.bird.x - float(BIRD_W) / 2.0


def bird_y(y: Yoshi) -> float:
    return y.bird.y - float(BIRD_W) / 2.0


def draw_x(y: Yoshi) -> float:
    """The left of his frame as drawn, scaled about his paws; FRAME_W * y.scale wide."""
    return y.x + PIVOT_X * (1.0 - y.scale)


def behind_house(y: Yoshi) -> bool:
    """Whether the house hides any of him: his paws above the foot of its wall, his frame across it."""
    x1: float = draw_x(y)
    return y.y + FEET_Y < HOUSE_FOOT and x1 < HOUSE_RIGHT and x1 + FRAME_W * y.scale > HOUSE_LEFT


def visible_from(y: Yoshi) -> float:
    """The part of his frame the hosts draw, from here to visible_to (hero units); none when it is not after this. The
    wall is wider than he is, so what shows is to one side of it."""
    x1: float = draw_x(y)
    if not behind_house(y):
        return x1
    return x1 if x1 < HOUSE_LEFT else float(HOUSE_RIGHT)


def visible_to(y: Yoshi) -> float:
    x1: float = draw_x(y)
    x2: float = x1 + FRAME_W * y.scale
    if not behind_house(y):
        return x2
    return float(HOUSE_LEFT) if x1 < HOUSE_LEFT else max(x2, float(HOUSE_RIGHT))


def hat(fest: int, pose: int) -> int:
    """The hat a festivity puts on him in a pose, in HAT_NAMES, or -1: none that day, or no room for one."""
    if pose < 0 or pose >= POSE_COUNT or not POSE_HAT[pose] or fest < 0 or fest >= FESTIVITIES:
        return -1
    return FEST_HAT[fest]


def hat_deg(pose: int) -> int:
    """The hat's tilt in a pose, in degrees clockwise about its bottom centre; 0 for a pose out of range."""
    if pose < 0 or pose >= POSE_COUNT:
        return 0
    return POSE_HAT_DEG[pose]


def hat_x(y: Yoshi, pose: int) -> float:
    """Where the hat's picture sits in a pose: its bottom centre, tilted hat_deg() about that point."""
    return y.x + float(POSE_HAT_X[pose])


def hat_y(y: Yoshi, pose: int) -> float:
    return y.y + float(POSE_HAT_Y[pose] + HAT_LIFT)


def debug_outing(y: Yoshi, name: str) -> None:
    """Debug: an activity by name ("play" picks at random among play_ball, play_kong, ...), or "spot" for a new
    sleeping spot; it starts on the next step on screen."""
    if name == 'spot':
        y.pending = -2
        return
    found: int = 0
    for i in range(ACTIVITIES):
        if name == ACTIVITY_NAMES[i]:
            y.pending = i
            return
        if ACTIVITY_NAMES[i].startswith(name + '_'):
            found += 1
    if found == 0:
        return
    pick: int = rnd(found)
    for i in range(ACTIVITIES):
        if ACTIVITY_NAMES[i].startswith(name + '_'):
            if pick == 0:
                y.pending = i
                return
            pick -= 1
