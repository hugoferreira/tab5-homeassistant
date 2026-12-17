"""The Journeys pane: one card per person, each row one way to work or home laid out in time. Which way each card
faces (To work before `home_after`, Home after it, or a tap's choice until the next half-day), the rows sorted with
the fastest marked, the bars to one scale per card, the drives' traffic, the arrival times and how stale each card is.
Written in the subset (subset.py): transpile.py emits it for the firmware (generated/logic/journeys_logic.h, which
packages/journeys.h applies to its widgets) and for the Android panel.

Each host parses its own transport into the people's options, segment by segment (begin(), option(), segment()),
and sets each person's `age` (seconds since its update) before update(). The people, lines and sizes are
journeys.py's, from house.yaml. The colours are theme_logic's, except a ride's line and a stretch of road's
traffic, which are RGB the same in both themes (LINE_COLOURS, OTHER_LINE, TRAFFIC_RGB).
"""
from dashboard import journeys
from . import text_logic as text
from . import theme_logic as theme
from .subset import Array, array, pad, size, struct

_PEOPLE = journeys.PEOPLE
_LINES = journeys.JOURNEYS['all_lines'] if journeys.JOURNEYS else []
_every = lambda p: journeys.DRIVE_EVERY if 'drive' in p else journeys.TRANSIT_EVERY

SEGS: int = journeys.SEGS          # segments a row's bar shows; a longer trip's tail folds into the last
SEG_GAP: int = journeys.SEG_GAP
WALK_LINE: int = journeys.WALK_LINE  # a walk's dashed line: its thickness (the segment's h), dash and gap
WALK_DASH: int = journeys.WALK_DASH
WALK_GAP: int = journeys.WALK_GAP
TRACK: int = journeys.TRACK_W      # the bar's width
BAR_H: int = 24
STALE_POLLS: int = 3               # a card not updated for this many polls and a minute: say so
TICK_MS: int = 10000              # both panels redraw the clock, the arrival times and staleness this often
HOME_AFTER: int = journeys.JOURNEYS['home_after_min'] if journeys.JOURNEYS else 720  # minutes after midnight
PEOPLE: int = len(_PEOPLE)
PERSON_KEYS: Array[str, size(PEOPLE)] = pad([p['key'] for p in _PEOPLE], size(PEOPLE), '')
PERSON_DRIVE: Array[bool, size(PEOPLE)] = pad(['drive' in p for p in _PEOPLE], size(PEOPLE), False)
PERSON_ROWS: Array[int, size(PEOPLE)] = pad([journeys.rows(p) for p in _PEOPLE], size(PEOPLE), 0)
PERSON_STALE_S: Array[int, size(PEOPLE)] = pad([(STALE_POLLS * _every(p) + 1) * 60 for p in _PEOPLE], size(PEOPLE), 0)
ROWS: int = size(max([journeys.rows(p) for p in _PEOPLE], default=0))
OPTIONS: int = ROWS                # Home Assistant sends at most a card's rows of options
LINES: int = len(_LINES)
LINE_KEYS: Array[str, size(LINES)] = pad([l['key'] for l in _LINES], size(LINES), '')
LINE_NAMES: Array[str, size(LINES)] = pad([l['name'] for l in _LINES], size(LINES), '')
LINE_COLOURS: Array[int, size(LINES)] = pad([l['colour'] for l in _LINES], size(LINES), 0)
OTHER_LINE: int = 0x7D8C84         # a ride on a line house.yaml does not list
DIRS: Array[str, 2] = [d for d, _ in journeys.DIRECTIONS]  # the switch's halves: To work, Home
WORK: str = DIRS[0]
HOME: str = DIRS[1]

# Segments
WALK: int = 0
GAP: int = 1
RIDE: int = 2
ROAD: int = 3
_KINDS = ['walk', 'gap', 'ride', 'road']
KIND_NAMES: Array[str, 4] = _KINDS
LEAST_W: int = 10                  # a segment's narrowest ...
LEAST_ROAD_W: int = 42             # ... and a stretch of road's, to hold its name
NAMED_W: int = 70                  # wide enough for a ride's line name beside its minutes
NUMBER_W: int = 34                 # for the minutes alone
BLOCK_PAD: int = 4                 # a block's text keeps this far from its ends (a line name's length is measured
                                   # by the hosts, in their font: the logic only knows the block's width)
CAPTION_W: int = 30                # for a stretch of road's name under it
# A stretch of road's traffic: its time now over its usual time, in percent; and its colour and word.
SLOW_PERCENT: int = 115
QUEUE_PERCENT: int = 150
TRAFFIC_RGB: Array[int, 3] = [0x3F8C64, 0xD9952E, 0xC8452E]  # usual, slow, queue
TRAFFIC_WORDS: Array[str, 3] = ['', 'slow', 'queue']

# The words.
WAITING: str = 'Waiting for journeys'
NO_ROUTES: str = 'No routes found'
USUAL_TRAFFIC: str = 'Usual traffic'
LEAVING: str = 'Leaving now'
ARRIVE: str = 'arrive '
TO: str = 'to '
HOME_FROM: str = 'home from '
MIN: str = text.MIN


@struct
class Seg:
    kind: int = 0
    mins: int = 0
    usual: int = 0       # a stretch of road's usual time, 0: unknown
    label: str = ''      # a ride's TfL line id, or a stretch of road's name


@struct
class Option:
    """One way to go, as Home Assistant sent it."""
    dir: str = ''
    name: str = ''
    note: str = ''
    caption: str = ''
    alert: bool = False
    segs: Array[Seg, SEGS] = array(SEGS, Seg)
    n: int = 0
    total: int = 0


@struct
class Person:
    received: bool = False
    answered: str = ''   # the direction Home Assistant last answered for
    place: str = ''
    address: str = ''
    at: int = -1         # minute of the day the update arrived, -1 if unknown
    age: int = 0         # seconds since the update: the host sets it before update()
    chosen: str = ''     # a tap's direction, kept until `chosen_half` passes; '': by the time of day
    chosen_half: int = -1
    options: Array[Option, OPTIONS] = array(OPTIONS, Option)
    n: int = 0


@struct
class SegView:
    """One piece of a bar: a block with its text, a dotted line for a walk, a stretch of road's name under it."""
    shown: bool = False
    walk: bool = False
    x: int = 0
    y: int = 0
    w: int = 0
    h: int = 0
    radius: int = 0
    fill: int = 0        # a theme_logic colour; OWN: `rgb`
    rgb: int = 0
    text: str = ''       # a ride's line name and minutes; the hosts show it if it fits within the block, less
    brief: str = ''      # BLOCK_PAD at each end, and `brief` (the minutes alone, or '') if it does not
    caption: str = ''    # '' for none
    caption_ink: int = 0


@struct
class RowView:
    option: int = -1     # the person's option shown, -1: none
    name: str = ''
    name_ink: int = 0
    fill: int = -1
    fastest: bool = False
    note: str = ''
    note_ink: int = 0
    caption: str = ''    # a transit trip's, under its bar; '' for a drive
    total: str = ''
    unit: str = ''
    arrive: str = ''
    segs: Array[SegView, SEGS] = array(SEGS, SegView)


@struct
class Card:
    subtitle: str = ''
    dir_fill: Array[int, 2] = array(2, int)
    dir_ink: Array[int, 2] = array(2, int)
    rows: Array[RowView, ROWS] = array(ROWS, RowView)
    scale: float = 0.0   # pixels a minute, the same for every bar on the card


@struct
class Journeys:
    people: Array[Person, size(PEOPLE)] = array(size(PEOPLE), Person)
    now: int = -1        # minutes after midnight and day of the year, -1 until the clock is set
    day: int = -1
    # What update() works out for the hosts to show
    header: str = ''
    header_fill: int = -1
    header_ink: int = 0
    cards: Array[Card, size(PEOPLE)] = array(size(PEOPLE), Card)


# ------------------------------------------------------------------ the feed

def person_of(key: str) -> int:
    for i in range(PEOPLE):
        if key == PERSON_KEYS[i]:
            return i
    return -1


def kind_of(name: str) -> int:
    for k in range(4):
        if name == KIND_NAMES[k]:
            return k
    return GAP


def begin(j: Journeys, p: int, dir: str, place: str, address: str, at: int) -> None:
    """An update for person p, answering for `dir`: its options replace the ones it had. `at`: its minute of the day,
    -1 if unknown. Then option() and segment() for each of its ways."""
    if p < 0 or p >= PEOPLE:
        return
    person: Person = j.people[p]
    person.received = True
    person.answered = dir
    person.place = place
    person.address = address
    person.at = at
    person.age = 0
    person.n = 0


def forget(j: Journeys, p: int) -> None:
    """Nothing from Home Assistant for person p."""
    if p >= 0 and p < PEOPLE:
        j.people[p].received = False
        j.people[p].n = 0


def option(j: Journeys, p: int, dir: str, name: str, note: str, caption: str, alert: bool) -> int:
    """A way to go for person p; its index, or -1 when it is for nobody or the card is full."""
    if p < 0 or p >= PEOPLE or j.people[p].n >= OPTIONS:
        return -1
    person: Person = j.people[p]
    o: Option = person.options[person.n]
    o.dir = dir
    o.name = name
    o.note = note
    o.caption = caption
    o.alert = alert
    o.n = 0
    o.total = 0
    person.n += 1
    return person.n - 1


def segment(j: Journeys, p: int, i: int, kind: str, mins: int, usual: int, label: str) -> None:
    """The next segment of option i. Past SEGS, it folds into the last, which takes the longer one's look, so the bar
    still spans the whole trip."""
    if p < 0 or p >= PEOPLE or i < 0 or i >= j.people[p].n:
        return
    o: Option = j.people[p].options[i]
    m: int = max(0, mins)
    o.total += m
    if o.n < SEGS:
        s: Seg = o.segs[o.n]
        s.kind = kind_of(kind)
        s.mins = m
        s.usual = max(0, usual)
        s.label = label
        o.n += 1
        return
    last: Seg = o.segs[SEGS - 1]
    if m > last.mins:
        last.kind = kind_of(kind)
        last.label = label
    last.mins += m
    last.usual += max(0, usual)


# ------------------------------------------------------------------ directions and the clock

def half_day(j: Journeys) -> int:
    if j.now < 0:
        return -1
    return j.day * 2 + (1 if j.now >= HOME_AFTER else 0)


def by_time(j: Journeys) -> str:
    return HOME if j.now >= HOME_AFTER else WORK


def direction(j: Journeys, p: int) -> str:
    person: Person = j.people[p]
    if len(person.chosen) > 0 and person.chosen_half == half_day(j):
        return person.chosen
    return by_time(j)


def directions(j: Journeys) -> str:
    """"W H": each card's direction, in house.yaml's order, for Home Assistant to ask for."""
    out: str = ''
    for p in range(PEOPLE):
        if p > 0:
            out = out + ' '
        out = out + direction(j, p)
    return out


def tick(j: Journeys, now: int, day: int) -> bool:
    """The clock: minutes after midnight and day of the year (-1 before it is set). True when it moved on."""
    if now == j.now and day == j.day:
        return False
    j.now = now
    j.day = day
    return True


def set_direction(j: Journeys, p: int, half: int) -> None:
    """A tap on person p's switch. Back to the time of day's own direction is no override at all."""
    if p < 0 or p >= PEOPLE:
        return
    d: str = DIRS[half % 2]
    j.people[p].chosen = '' if d == by_time(j) else d
    j.people[p].chosen_half = half_day(j)


def stale(p: int, person: Person) -> bool:
    return person.received and person.age > PERSON_STALE_S[p]


def show(j: Journeys) -> None:
    """The pane comes on screen. Home Assistant asks only while it shows: a card's options from an earlier visit are
    out of date, not late."""
    for p in range(PEOPLE):
        if stale(p, j.people[p]):
            forget(j, p)


# ------------------------------------------------------------------ the cards

def traffic(s: Seg) -> int:
    """0 usual, 1 slow, 2 a queue: a stretch's time now over its usual time."""
    if s.usual <= 0:
        return 0
    if s.mins * 100 > s.usual * QUEUE_PERCENT:
        return 2
    if s.mins * 100 > s.usual * SLOW_PERCENT:
        return 1
    return 0


def drive_note(o: Option) -> str:
    """What the traffic adds now, and where it is worst ("" when it adds nothing)."""
    usual: int = 0
    worst: int = -1
    for i in range(o.n):
        s: Seg = o.segs[i]
        usual += s.usual if s.usual > 0 else s.mins  # a stretch without a usual time counts as usual
        if traffic(s) > 0 and (worst < 0 or s.mins * o.segs[worst].usual > o.segs[worst].mins * s.usual):
            worst = i
    extra: int = o.total - usual
    if worst < 0 or extra <= 0:
        return ''
    return '+' + str(extra) + ' ' + MIN + ': ' + o.segs[worst].label + ' ' + TRAFFIC_WORDS[traffic(o.segs[worst])]


def line_of(key: str) -> int:
    for i in range(LINES):
        if key == LINE_KEYS[i]:
            return i
    return -1


def bar(row: RowView, o: Option, scale: float) -> None:
    """A row's segments at `scale` pixels a minute: at least LEAST_W (LEAST_ROAD_W for a stretch of road), shrunk to
    fit the bar when the minimums push it over."""
    room: int = TRACK - SEG_GAP * (o.n - 1)
    for attempt in range(4):
        used: int = 0
        for i in range(o.n):
            least: int = LEAST_ROAD_W if o.segs[i].kind == ROAD else LEAST_W
            row.segs[i].w = max(least, text.round_half(o.segs[i].mins * scale))
            used += row.segs[i].w
        if used <= room:
            break
        scale = scale * room / used
    x: int = 0
    for i in range(SEGS):
        v: SegView = row.segs[i]
        v.shown = i < o.n
        v.caption = ''
        v.caption_ink = theme.MUTED
        v.text = ''
        v.brief = ''
        if not v.shown:
            continue
        s: Seg = o.segs[i]
        v.x = x
        v.walk = s.kind == WALK
        v.h = WALK_LINE if s.kind == WALK else 8 if s.kind == GAP else BAR_H
        v.y = (BAR_H - v.h) // 2
        v.radius = 4 if s.kind == GAP else 6
        v.fill = theme.WALK if s.kind == WALK else theme.CHANGE
        if s.kind == RIDE:
            line: int = line_of(s.label)
            name: str = LINE_NAMES[line] if line >= 0 else s.label
            v.fill = theme.OWN
            v.rgb = LINE_COLOURS[line] if line >= 0 else OTHER_LINE
            v.brief = str(s.mins) if v.w >= NUMBER_W else ''
            v.text = name + ' ' + str(s.mins) if v.w >= NAMED_W else v.brief
        elif s.kind == ROAD:
            v.fill = theme.OWN
            v.rgb = TRAFFIC_RGB[traffic(s)]
            v.text = str(s.mins) if v.w >= NUMBER_W else ''
            v.brief = v.text
            v.caption = s.label if v.w >= CAPTION_W else ''
        x += v.w + SEG_GAP


def listed(person: Person, d: str, i: int) -> bool:
    return person.options[i].dir == d and person.options[i].n > 0


def card(j: Journeys, p: int) -> None:
    person: Person = j.people[p]
    c: Card = j.cards[p]
    d: str = direction(j, p)
    drive: bool = PERSON_DRIVE[p]
    c.subtitle = ''
    if len(person.place) > 0:  # the place's name only: its street address stays off the screen and its captures
        c.subtitle = (TO if d == WORK else HOME_FROM) + person.place
    for k in range(2):
        on: bool = DIRS[k] == d
        c.dir_fill[k] = theme.ACCENT if on else theme.SURFACE
        c.dir_ink[k] = theme.WHITE if on else theme.INK
    # One scale for the card, so its bars compare: the one that needs the most room fills the bar.
    c.scale = float(TRACK)
    count: int = 0
    for i in range(person.n):
        if listed(person, d, i):
            o: Option = person.options[i]
            c.scale = min(c.scale, (TRACK - SEG_GAP * (o.n - 1)) / max(1, o.total))
            count += 1
    # Quickest first; ties in the order they came.
    last: int = -1
    for r in range(PERSON_ROWS[p]):
        best: int = -1
        for i in range(person.n):
            if not listed(person, d, i):
                continue
            t: int = person.options[i].total
            if last >= 0 and (t < person.options[last].total or (t == person.options[last].total and i <= last)):
                continue
            if best < 0 or t < person.options[best].total:
                best = i
        c.rows[r].option = best
        if best >= 0:
            last = best
    for r in range(PERSON_ROWS[p]):
        row: RowView = c.rows[r]
        if row.option < 0:
            waiting: bool = not person.received or person.answered != d
            row.name = '' if r > 0 else WAITING if waiting else NO_ROUTES
            row.name_ink = theme.MUTED
            row.fill = theme.CLEAR
            row.fastest = False
            row.note = ''
            row.caption = ''
            row.total = ''
            row.unit = ''
            row.arrive = ''
            for i in range(SEGS):
                row.segs[i].shown = False
            continue
        o: Option = person.options[row.option]
        row.fastest = count > 1 and r == 0
        row.name = o.name
        row.name_ink = theme.INK
        row.fill = theme.SAGE if row.fastest else theme.CLEAR
        alert: bool = o.alert
        row.note = o.note
        if drive:
            row.note = drive_note(o)
            alert = len(row.note) > 0
            if not alert:
                row.note = USUAL_TRAFFIC
        row.note_ink = theme.ALERT_INK if alert else theme.MUTED
        row.caption = '' if drive else o.caption
        bar(row, o, c.scale)
        if o.total < 60:
            row.total = str(o.total)
            row.unit = MIN
        else:
            row.total = str(o.total // 60) + ' ' + text.HOUR + ' ' + text.two(o.total % 60)
            row.unit = ''
        # A drive leaves whenever you do; a transit trip's total runs to a timetabled arrival, counted from its update.
        start: int = j.now if drive or person.at < 0 else person.at
        row.arrive = '' if start < 0 else ARRIVE + text.clock(start + o.total)


def update(j: Journeys) -> None:
    """Everything the pane shows, at j.now, with each person's age set."""
    heard: bool = False
    old: bool = False
    age: int = 0
    for p in range(PEOPLE):
        person: Person = j.people[p]
        person.age = max(0, person.age)  # a negative age, from clock skew, is no age
        heard = heard or person.received
        if stale(p, person):
            old = True
            age = max(age, person.age)
    if not heard:
        j.header = WAITING
    elif old:
        j.header = text.no_update(age)
    elif j.now < 0:
        j.header = LEAVING
    else:
        j.header = LEAVING + text.SEPARATOR + text.clock(j.now)
    j.header_fill = theme.ALERT if old else theme.CLEAR
    j.header_ink = theme.ALERT_INK if old else theme.MUTED
    for p in range(PEOPLE):
        card(j, p)
