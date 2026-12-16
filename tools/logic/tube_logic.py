"""The Tube pane: which trains each departure card lists, the one to catch, the cards' and the header's words and
colours, the stop and direction a card is switched to, and where each train sits on the map, from TfL's words for
where it is ("At Leyton", "Between Leyton and Stratford"). Written in the subset (subset.py): transpile.py emits it for
the firmware (generated/logic/tube_logic.h, which packages/tube.h applies to its widgets) and for the Android panel.

Each host parses its own transport into the feed (Home Assistant's snapshot: one train per row), with the place it is
at in lower case, and says how old the snapshot is. The lines, stops, cards and the map's paths are house.yaml's, laid
out by tube.py; the colours are theme_logic's.
"""
import math

from dashboard import tube
from . import text_logic as text
from . import theme_logic as theme
from .subset import Array, array, make, pad, size, struct

_T = tube.TUBE or {'lines': [], 'stops': [], 'cards': [], 'map': {'lines': {}}}
_LINES, _STOPS, _CARDS, _DRAWN = _T['lines'], _T['stops'], _T['cards'], _T['map']['lines']


def _stations(line):  # (lower-case name, distance along the path), longest name first: "stratford international" wins
    drawn = _DRAWN.get(line['key'], {})
    return sorted(((text.lower(st['name']), float(st['s'])) for st in drawn.get('stations', [])), key=lambda s: -len(s[0]))


def _along(stop, line):  # where the stop is on the line's path, or -1
    return next((s for name, s in _stations(line) if name == text.lower(stop['name'])), -1.0)


def _length(path):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:]))


ROWS: int = tube.ROWS            # trains on a card
MARKERS: int = tube.TRAINS       # train markers on the map
STALE_S: int = 180               # no snapshot for this long: the header says so, and a returning pane drops the trains
GONE_S: int = 30                 # a train stays listed ("Due") this long after its time
TICK_MS: int = 10000             # both panels count the minutes down and move the trains on this often between snapshots
TEXT_SHIFT: int = 6              # a badge's minutes sit this far right of its centre, clear of the arrow
PI: float = math.pi

LINES: int = len(_LINES)
STOPS: int = len(_STOPS)
CARDS: int = len(_CARDS)
LINE_KEYS: Array[str, size(LINES)] = pad([l['key'] for l in _LINES], size(LINES), '')
LINE_NAMES: Array[str, size(LINES)] = pad([l['name'] for l in _LINES], size(LINES), '')
LINE_COLOURS: Array[int, size(LINES)] = pad([l['colour'] for l in _LINES], size(LINES), 0)
LINE_TWIN: Array[bool, size(LINES)] = pad([bool(l.get('twin')) for l in _LINES], size(LINES), False)
LINE_AXIS: Array[str, size(LINES), 2] = pad([list(l['axis']) for l in _LINES], size(LINES), ['', ''])
# The map: each line's path (empty when the line is not drawn), its length, and its stations along it.
POINTS: int = size(max([len(d['path']) for d in _DRAWN.values()], default=0))
PATH_N: Array[int, size(LINES)] = pad([len(_DRAWN.get(l['key'], {}).get('path', [])) for l in _LINES], size(LINES), 0)
_paths = [_DRAWN.get(l['key'], {}).get('path', []) for l in _LINES]
PATH_X: Array[float, size(LINES), POINTS] = pad([pad([float(round(p[0])) for p in path], POINTS, 0.0) for path in _paths],
                                               size(LINES), [0.0] * POINTS)
PATH_Y: Array[float, size(LINES), POINTS] = pad([pad([float(round(p[1])) for p in path], POINTS, 0.0) for path in _paths],
                                               size(LINES), [0.0] * POINTS)
PATH_LENGTH: Array[float, size(LINES)] = pad([_length([(round(x), round(y)) for x, y in path]) for path in _paths],
                                            size(LINES), 0.0)
STATIONS: int = size(max([len(_stations(l)) for l in _LINES], default=0))
STATION_N: Array[int, size(LINES)] = pad([len(_stations(l)) for l in _LINES], size(LINES), 0)
STATION_NAMES: Array[str, size(LINES), STATIONS] = pad([pad([n for n, _ in _stations(l)], STATIONS, '') for l in _LINES],
                                                      size(LINES), [''] * STATIONS)
STATION_AT: Array[float, size(LINES), STATIONS] = pad([pad([s for _, s in _stations(l)], STATIONS, 0.0) for l in _LINES],
                                                     size(LINES), [0.0] * STATIONS)
# The stops: their names, the walk from home (0: no "leave in" hint), the lines they serve, the one direction a line
# runs from a stop where it ends ('' where it runs both ways), and where each stop is on each line's path (-1: not).
STOP_KEYS: Array[str, size(STOPS)] = pad([s['key'] for s in _STOPS], size(STOPS), '')
STOP_SHORT: Array[str, size(STOPS)] = pad([s.get('short', s['name']) for s in _STOPS], size(STOPS), '')
STOP_WALK: Array[int, size(STOPS)] = pad([s['walk'] for s in _STOPS], size(STOPS), 0)
STOP_SERVES: Array[bool, size(STOPS), size(LINES)] = pad([pad([l['key'] in s['lines'] for l in _LINES], size(LINES), False)
                                                       for s in _STOPS], size(STOPS), [False] * size(LINES))
STOP_END: Array[str, size(STOPS), size(LINES)] = pad([pad([s.get('ends', {}).get(l['key'], '') for l in _LINES], size(LINES), '')
                                                    for s in _STOPS], size(STOPS), [''] * size(LINES))
STOP_ALONG: Array[float, size(STOPS), size(LINES)] = pad([pad([_along(s, l) for l in _LINES], size(LINES), -1.0)
                                                       for s in _STOPS], size(STOPS), [-1.0] * size(LINES))
_line = {l['key']: i for i, l in enumerate(_LINES)}
_stop = {s['key']: i for i, s in enumerate(_STOPS)}
CARD_LINE: Array[int, size(CARDS)] = pad([_line[c['line']] for c in _CARDS], size(CARDS), 0)
CARD_STOP: Array[int, size(CARDS)] = pad([_stop[c['stop']] for c in _CARDS], size(CARDS), 0)
CARD_DIR: Array[str, size(CARDS)] = pad([c['direction'] for c in _CARDS], size(CARDS), '')
# The snapshot holds at most ROWS trains per stop, line and direction.
TRAINS: int = size(sum(len(s['lines']) for s in _STOPS) * 2 * ROWS)

# The words.
WAITING: str = 'Waiting for trains'
NO_TRAINS: str = 'No trains listed'
TOO_SOON: str = 'Too soon to catch'
LEAVE_IN: str = 'Leave in '
LEAVE_NOW: str = 'Leave now'
UPDATED: str = 'Updated '
DUE: str = 'Due'
MIN: str = text.MIN
BAR_W: int = tube.BAR_W              # a card's line mark (tube.py)
TWIN_BAR_W: int = tube.TWIN_BAR_W
BAR_RADIUS: int = tube.BAR_RADIUS
DOT: int = tube.DOT                  # a pager dot's height, and the active card's
DOT_ACTIVE: int = tube.DOT_ACTIVE
FADED_OPA: int = 40      # percent: a train or a line layer not on the active card's line
LAYER_FADED_OPA: int = 30
# The marker's arrow: a chevron in a 10 px box, turned to the direction of travel.
ARROW: int = 10
MARKER_BORDER: int = tube.MARKER_BORDER  # a train marker's border, and its arrow's line, on both panels
ARROW_LINE: int = tube.ARROW_LINE
CHEVRON_X: Array[float, 3] = [-2.5, 2.0, -2.5]
CHEVRON_Y: Array[float, 3] = [-3.5, 0.0, 3.5]


@struct
class Train:
    """One row of the snapshot."""
    stop: int = 0
    line: int = 0
    dir: str = ''
    dest: str = ''
    where: str = ''    # as TfL words it, for the card
    vehicle: str = ''
    secs: int = 0      # to the stop, when the snapshot was taken
    on_map: bool = False  # where it is on its line's path (locate), worked out once when the snapshot comes:
    along: float = 0.0    # how far along the path ...
    forward: bool = True  # ... and which way it faces


@struct
class Card:
    """What a card shows: its line, and the stop and direction it is switched to."""
    line: int = 0
    stop: int = 0
    dir: str = ''


@struct
class Row:
    train: int = -1      # the feed's index, -1: none
    dest: str = ''
    dest_ink: int = 0
    note: str = ''
    note_ink: int = 0
    mins: str = ''
    unit: str = ''
    mins_ink: int = 0
    due: bool = False    # "Due" takes the unit's place
    fill: int = -1       # the row's background: theme_logic.SAGE for the train to catch, else CLEAR


@struct
class View:
    """A card on screen: 0 the active one, 1 the next, peeking below."""
    card: int = 0
    name: str = ''
    station: str = ''
    colour: int = 0      # the line's bar, RGB
    twin: bool = False   # twin bars
    bar_w: int = 0       # the first bar's width and corner radius
    bar_radius: int = 0
    dir_text: Array[str, 2] = array(2, str)
    dir_fill: Array[int, 2] = array(2, int)    # a shade, or CLEAR where the line cannot run that way from the stop
    dir_ink: Array[int, 2] = array(2, int)
    dir_struck: Array[bool, 2] = array(2, bool)
    rows: Array[Row, ROWS] = array(ROWS, Row)
    catching: int = -1   # the row to catch


@struct
class Place:
    x: float = 0.0
    y: float = 0.0
    angle: float = 0.0   # of travel, radians, 0 east, clockwise (screen y grows down)


@struct
class Found:
    along: float = -1.0
    end: int = 0


@struct
class Marker:
    """A train on the map: a badge with its minutes when the active card lists it, else a dot; both with an arrow."""
    shown: bool = False
    line: int = 0
    vehicle: str = ''
    x: int = 0           # top left
    y: int = 0
    w: int = 0
    h: int = 0
    angle: float = 0.0
    text: str = ''
    badge: bool = False
    catching: bool = False
    faded: bool = False
    colour: int = 0      # the line's, RGB
    border: int = 0      # a theme_logic colour; OWN: the line's
    fill: int = 0
    ink: int = 0         # the minutes and the arrow
    arrow_x: int = 0     # the arrow's box, in the marker
    arrow_y: int = 0
    chevron_x: Array[float, 3] = array(3)  # the arrow's points, in its box
    chevron_y: Array[float, 3] = array(3)


@struct
class Tube:
    trains: Array[Train, TRAINS] = array(TRAINS, Train)
    n: int = 0
    received: bool = False
    received_at: str = ''
    cards: Array[Card, size(CARDS)] = array(size(CARDS), Card)
    active: int = 0
    line_on: Array[bool, size(LINES)] = array(size(LINES), bool)
    # What update() works out for the hosts to show
    header: str = ''
    header_fill: int = -1
    header_ink: int = 0
    more: bool = False   # a second card peeks below the first
    views: Array[View, 2] = array(2, View)
    chip_ink: Array[int, size(LINES)] = array(size(LINES), int)
    layer_opa: Array[int, size(LINES)] = array(size(LINES), int)  # percent, 0: hidden
    dot_fill: Array[int, size(CARDS)] = array(size(CARDS), int)
    dot_h: Array[int, size(CARDS)] = array(size(CARDS), int)    # the active card's is tall
    markers: Array[Marker, MARKERS] = array(MARKERS, Marker)
    place: Place = make(Place)
    found: Found = make(Found)


# ------------------------------------------------------------------ setting up and the feed

def setup(t: Tube) -> None:
    """The cards as house.yaml sets them, every line on, no trains."""
    for i in range(CARDS):
        t.cards[i].line = CARD_LINE[i]
        t.cards[i].stop = CARD_STOP[i]
        t.cards[i].dir = CARD_DIR[i]
    for l in range(LINES):
        t.line_on[l] = True
    t.active = 0
    clear(t)


def line_of(key: str) -> int:
    for i in range(LINES):
        if key == LINE_KEYS[i]:
            return i
    return -1


def stop_of(key: str) -> int:
    for i in range(STOPS):
        if key == STOP_KEYS[i]:
            return i
    return -1


def clear(t: Tube) -> None:
    t.n = 0
    t.received = False
    t.received_at = ''


def add(t: Tube, stop: str, line: str, dir: str, dest: str, where: str, vehicle: str, secs: int) -> bool:
    """A row of a new snapshot (after clear()); false when it is for no card or the feed is full. `vehicle` may be
    empty."""
    s: int = stop_of(stop)
    l: int = line_of(line)
    if s < 0 or l < 0 or len(dir) == 0 or t.n >= TRAINS:
        return False
    a: Train = t.trains[t.n]
    a.stop = s
    a.line = l
    a.dir = dir
    a.dest = dest
    a.where = where
    a.vehicle = vehicle
    a.secs = secs
    locate(t, a, text.lower(where))
    t.n += 1
    return True


def received(t: Tube, minute: int) -> None:
    """The snapshot is in; `minute`: the minute of the day it arrived, -1 if unknown."""
    t.received = True
    t.received_at = text.clock(minute) if minute >= 0 else text.NO_TIME


def show(t: Tube, age: int) -> None:
    """The pane comes on screen. Home Assistant polls only while it shows: trains from an earlier visit are gone."""
    if t.received and age > STALE_S:
        clear(t)


# ------------------------------------------------------------------ the cards

def seconds_left(a: Train, age: int) -> int:
    return a.secs - age


def minutes_left(a: Train, age: int) -> int:
    return max(0, seconds_left(a, age)) // 60


def list_trains(t: Tube, v: View, card: Card, age: int) -> None:
    """The card's trains into v.rows[].train, soonest first (ties in feed order). Trains long gone are left out."""
    last_secs: int = 0
    last: int = -1
    for r in range(ROWS):
        best: int = -1
        for i in range(t.n):
            a: Train = t.trains[i]
            if a.stop != card.stop or a.line != card.line or a.dir != card.dir or seconds_left(a, age) <= -GONE_S:
                continue
            if last >= 0 and (a.secs < last_secs or (a.secs == last_secs and i <= last)):
                continue
            if best < 0 or a.secs < t.trains[best].secs:
                best = i
        v.rows[r].train = best
        if best >= 0:
            last = best
            last_secs = t.trains[best].secs


def catch_row(t: Tube, v: View, card: Card, age: int) -> int:
    """The first train due at or after the walk is the one to catch; earlier ones are too soon."""
    walk: int = STOP_WALK[card.stop]
    if walk <= 0:
        return -1
    for r in range(ROWS):
        if v.rows[r].train >= 0 and minutes_left(t.trains[v.rows[r].train], age) >= walk:
            return r
    return -1


def only_direction(card: Card) -> str:
    return STOP_END[card.stop][card.line]


def view(t: Tube, v: View, c: int, age: int) -> None:
    card: Card = t.cards[c]
    v.card = c
    v.name = LINE_NAMES[card.line]
    v.station = STOP_SHORT[card.stop]
    v.colour = LINE_COLOURS[card.line]
    v.twin = LINE_TWIN[card.line]
    v.bar_w = TWIN_BAR_W if v.twin else BAR_W
    v.bar_radius = 0 if v.twin else BAR_RADIUS
    only: str = only_direction(card)
    for k in range(2):
        d: str = LINE_AXIS[card.line][k]
        on: bool = d == card.dir
        off: bool = len(only) > 0 and d != only
        v.dir_text[k] = d
        v.dir_fill[k] = theme.CLEAR if off else theme.ACCENT if on else theme.SURFACE
        v.dir_ink[k] = theme.WHITE if on else theme.DOT if off else theme.INK
        v.dir_struck[k] = off
    list_trains(t, v, card, age)
    v.catching = catch_row(t, v, card, age)
    walk: int = STOP_WALK[card.stop]
    for r in range(ROWS):
        row: Row = v.rows[r]
        row.fill = theme.SAGE if r == v.catching else theme.CLEAR
        row.due = False
        if row.train < 0:
            row.dest = (NO_TRAINS if t.received else WAITING) if r == 0 else ''
            row.dest_ink = theme.MUTED
            row.note = ''
            row.mins = ''
            row.unit = ''
            continue
        a: Train = t.trains[row.train]
        m: int = minutes_left(a, age)
        soon: bool = walk > 0 and m < walk
        row.dest = a.dest
        row.dest_ink = theme.MUTED if soon else theme.INK
        row.mins_ink = row.dest_ink
        if soon:
            row.note = TOO_SOON
        elif r == v.catching:
            row.note = LEAVE_NOW if m == walk else LEAVE_IN + str(m - walk) + ' ' + MIN
        else:
            row.note = a.where
        row.note_ink = theme.ACCENT_INK if r == v.catching else theme.MUTED
        row.due = m == 0
        row.mins = DUE if m == 0 else str(m)
        row.unit = '' if m == 0 else MIN


def update(t: Tube, age: int) -> None:
    """Everything the pane shows, `age` seconds after the snapshot (a negative age, from clock skew, is no age)."""
    age = max(0, age)
    stale: bool = t.received and age > STALE_S
    if not t.received:
        t.header = WAITING
    elif stale:
        t.header = text.no_update(age)
    else:
        t.header = UPDATED + t.received_at
    t.header_fill = theme.ALERT if stale else theme.CLEAR
    t.header_ink = theme.ALERT_INK if stale else theme.MUTED
    if CARDS == 0:
        return
    active: int = t.cards[t.active].line
    for l in range(LINES):
        t.chip_ink[l] = theme.INK if t.line_on[l] else theme.MUTED
        t.layer_opa[l] = 0 if not t.line_on[l] else 100 if l == active else LAYER_FADED_OPA
    for i in range(CARDS):
        t.dot_fill[i] = theme.ACCENT if i == t.active else theme.DOT
        t.dot_h[i] = DOT_ACTIVE if i == t.active else DOT
    view(t, t.views[0], t.active, age)
    t.more = CARDS > 1
    if t.more:
        view(t, t.views[1], (t.active + 1) % CARDS, age)
    place_trains(t, age)


# ------------------------------------------------------------------ the map

def at(t: Tube, line: int, along: float, forward: bool) -> None:
    """t.place: the point `along` the line's path, and the path's angle there, facing the way of `forward`."""
    s0: float = 0.0
    for i in range(PATH_N[line] - 1):
        dx: float = PATH_X[line][i + 1] - PATH_X[line][i]
        dy: float = PATH_Y[line][i + 1] - PATH_Y[line][i]
        length: float = math.sqrt(dx * dx + dy * dy)
        if along <= s0 + length or i + 2 == PATH_N[line]:
            f: float = min(1.0, max(0.0, (along - s0) / length)) if length > 0 else 0.0
            t.place.x = PATH_X[line][i] + f * dx
            t.place.y = PATH_Y[line][i] + f * dy
            t.place.angle = math.atan2(dy, dx) + (0.0 if forward else PI)
            return
        s0 += length
    t.place.x = 0.0
    t.place.y = 0.0
    t.place.angle = 0.0


def station_in(t: Tube, line: int, where: str, start: int) -> float:
    """The earliest station named in `where` from `start` (t.found.end: just past its name), or -1."""
    best: int = -1
    t.found.along = -1.0
    for i in range(STATION_N[line]):  # longest name first, so the earliest of equals is the longest
        pos: int = where.find(STATION_NAMES[line][i], start)
        if pos >= 0 and (best < 0 or pos < best):
            best = pos
            t.found.along = STATION_AT[line][i]
            t.found.end = pos + len(STATION_NAMES[line][i])
    return t.found.along


def locate(t: Tube, a: Train, where: str) -> None:
    """Where TfL says a train is (`where`, in lower case) on its line's path: a.on_map, a.along and a.forward. The
    train heads for its stop; one at the stop leaves it the way its direction points, or by the path's only way out.
    Worked out once per snapshot (add); placing it is then at(), each update."""
    a.on_map = False
    line: int = a.line
    target: float = STOP_ALONG[a.stop][line]
    if PATH_N[line] == 0 or target < 0:
        return
    along: float = -1.0
    towards: float = target
    if where.startswith('between '):  # "between a and b": from a, half way to b
        start: float = station_in(t, line, where, 8)
        if start >= 0:
            end: float = station_in(t, line, where, t.found.end)
            if end >= 0:
                along = (start + end) / 2
                towards = end
    else:
        along = station_in(t, line, where, 0)
        if along < 0 and where.find('platform') >= 0:
            along = target  # "at platform": at the stop
        if along >= 0 and (where.startswith('left ') or where.startswith('leaving ') or where.startswith('departed ')):
            along += (1.0 if target > along else -1.0) * min(15.0, abs(target - along) / 2)  # just past it
    if along < 0:
        return
    forward: bool = towards > along
    if abs(towards - along) < 1:
        if along < 1:
            forward = True
        elif along > PATH_LENGTH[line] - 1:
            forward = False
        else:
            at(t, line, along, True)
            cx: float = 1.0 if a.dir == 'E' else -1.0 if a.dir == 'W' else 0.0
            cy: float = 1.0 if a.dir == 'S' else -1.0 if a.dir == 'N' else 0.0
            forward = math.cos(t.place.angle) * cx + math.sin(t.place.angle) * cy >= 0
    a.along = along
    a.forward = forward
    a.on_map = True


def mark(t: Tube, m: Marker, a: Train, label: str, badge: bool, catching: bool, faded: bool) -> None:
    m.w = 22 if not badge else 58 if label.startswith('D') else 44 if len(label) < 2 else 52
    m.h = 28 if badge else 22
    m.x = text.round_half(t.place.x - m.w / 2)
    m.y = text.round_half(t.place.y - m.h / 2)
    m.angle = t.place.angle
    m.text = label if badge else ''
    m.badge = badge
    m.catching = catching
    m.faded = faded
    m.colour = LINE_COLOURS[a.line]
    m.border = theme.OWN if badge else theme.SURFACE
    m.fill = theme.OWN if not badge else theme.ACCENT if catching else theme.INK
    m.ink = theme.SURFACE if badge and not catching else theme.WHITE
    m.arrow_x = 4 if badge else (m.w - ARROW) // 2
    m.arrow_y = (m.h - ARROW) // 2
    cs: float = math.cos(m.angle)
    sn: float = math.sin(m.angle)
    for i in range(3):
        m.chevron_x[i] = ARROW / 2 + CHEVRON_X[i] * cs - CHEVRON_Y[i] * sn
        m.chevron_y[i] = ARROW / 2 + CHEVRON_X[i] * sn + CHEVRON_Y[i] * cs
    m.shown = True


def place_train(t: Tube, used: int, i: int, listed: bool, catching: bool, age: int) -> int:
    """Marker `used` for train i, unless the markers are spent, its line is off, it is already on the map (one marker
    per vehicle) or it is off the map. The markers used after it."""
    if used >= MARKERS:
        return used
    a: Train = t.trains[i]
    if not t.line_on[a.line]:
        return used
    if len(a.vehicle) > 0:
        for k in range(used):
            if t.markers[k].line == a.line and t.markers[k].vehicle == a.vehicle:
                return used
    if not a.on_map:
        return used
    at(t, a.line, a.along, a.forward)
    m: int = minutes_left(a, age)
    mark(t, t.markers[used], a, DUE if m == 0 else str(m), listed, catching, a.line != t.cards[t.active].line)
    t.markers[used].line = a.line
    t.markers[used].vehicle = a.vehicle
    return used + 1


def place_trains(t: Tube, age: int) -> None:
    """The active card's trains as badges, the one to catch in the accent; every other coming train as a dot."""
    v: View = t.views[0]
    used: int = 0
    for r in range(ROWS):
        if v.rows[r].train >= 0:
            used = place_train(t, used, v.rows[r].train, True, r == v.catching, age)
    for i in range(t.n):
        if seconds_left(t.trains[i], age) > 0:
            used = place_train(t, used, i, False, False, age)
    for k in range(used, MARKERS):
        t.markers[k].shown = False
        t.markers[k].vehicle = ''


# ------------------------------------------------------------------ taps and swipes

def pick(t: Tube, card: int) -> None:
    if card >= 0 and card < CARDS:
        t.active = card


def next_card(t: Tube, step: int) -> None:
    if CARDS > 0:
        t.active = (t.active + step) % CARDS


def toggle_line(t: Tube, line: int) -> None:
    if line >= 0 and line < LINES:
        t.line_on[line] = not t.line_on[line]


def next_stop(t: Tube) -> None:
    """The station button: the next stop that serves the card's line, switched to the one way it runs from there."""
    if CARDS == 0:
        return
    card: Card = t.cards[t.active]
    for step in range(1, STOPS):
        stop: int = (card.stop + step) % STOPS
        if STOP_SERVES[stop][card.line]:
            card.stop = stop
            only: str = only_direction(card)
            if len(only) > 0:
                card.dir = only
            return


def set_direction(t: Tube, half: int) -> None:
    """The direction switch's half 0 or 1; a way the line does not run from the stop is refused."""
    if CARDS == 0:
        return
    card: Card = t.cards[t.active]
    d: str = LINE_AXIS[card.line][half % 2]
    only: str = only_direction(card)
    if len(only) > 0 and d != only:
        return
    card.dir = d
