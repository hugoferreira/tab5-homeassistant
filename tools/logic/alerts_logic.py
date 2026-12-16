"""Doors & Alerts and the Home banner: each door, window, leak sensor, battery and presence sensor's words and colours
in the list and on the floor plan, the most pressing problem for the Home banner, and how many need attention.
Written in the subset (subset.py): transpile.py emits it for the firmware (generated/logic/alerts_logic.h, which
packages/panes.h applies to its widgets) and for the Android panel.

Each host fills the readings (Home Assistant's states, and when each sensor last changed as numbers: Change) and the
time now, and calls update(). The sensors, their banners and the batteries' thresholds are house.yaml's, in its
order; the colours are theme_logic's.
"""
from dashboard import house
from . import text_logic as text
from . import theme_logic as theme
from .subset import Array, array, make, pad, size, struct

_A = house.HOUSE['alerts']

CONTACTS: int = len(_A['contacts'])
LEAKS: int = len(_A['leaks'])
BATTERIES: int = len(_A['batteries'])
PRESENCE: int = len(_A['presence'])
# The Home banner for each, '' for a door or window that never raises it.
CONTACT_BANNERS: Array[str, size(CONTACTS)] = pad([house.banner(c, 'contacts') or '' for c in _A['contacts']],
                                                  size(CONTACTS), '')
LEAK_BANNERS: Array[str, size(LEAKS)] = pad([house.banner(k, 'leaks') for k in _A['leaks']], size(LEAKS), '')
LEAK_OFFLINE: Array[str, size(LEAKS)] = pad([k.get('offline', f"{k['name']} leak detector offline")
                                             for k in _A['leaks']], size(LEAKS), '')
BATTERY_BANNERS: Array[str, size(BATTERIES)] = pad([house.banner(b, 'batteries') for b in _A['batteries']],
                                                   size(BATTERIES), '')
LOW_DEFAULT: float = 20.0          # %: a battery at or below this needs attention, unless house.yaml says otherwise
BATTERY_LOW: Array[float, size(BATTERIES)] = pad([float(b.get('low', LOW_DEFAULT)) for b in _A['batteries']],
                                                 size(BATTERIES), LOW_DEFAULT)
TILE_BORDER: int = 2               # an occupied room's border, in pixels

# The words.
OPEN: str = 'Open'
CLOSED: str = 'Closed'
UNAVAILABLE: str = 'Unavailable'
DRY: str = 'Dry'
LEAK: str = 'Leak'
OFFLINE: str = 'Offline'
OCCUPIED: str = 'Occupied'
CLEAR: str = 'Clear'
UNKNOWN: str = '--'
SINCE: str = 'since '
PERCENT: str = ' %'
NEEDS: str = ' needs attention'
NEED: str = ' need attention'


@struct
class Change:
    """When a sensor last changed, as the host's clock reads Home Assistant's time: its local day (days since
    1970-01-01; -1: unknown), the minute of that day, and the day of the month and the month, for its date."""
    day: int = -1
    minute: int = 0
    mday: int = 1
    month: int = 1


@struct
class Contact:
    """A door or window. Readings: its state and when it last changed."""
    state: str = ''
    changed: Change = make(Change)
    text: str = ''
    fill: int = 0
    ink: int = 0
    mark: int = 0        # its bars on the plan's walls
    open: bool = False   # a door drawn on the plan swings open (its bars hide) ...
    leaf: int = 0        # ... in this colour: its leaf and its swing
    when: str = ''       # when it last changed: "08:15" today, "3 Dec" before


@struct
class Leak:
    state: str = ''
    text: str = ''
    fill: int = 0
    ink: int = 0
    marker: int = 0      # on the plan: its fill, and its border and drop
    marker_ink: int = 0


@struct
class Battery:
    known: bool = False
    level: float = 0.0   # %
    text: str = ''
    fill: int = 0
    ink: int = 0


@struct
class Presence:
    """Readings: known and occupied, and when it last changed."""
    known: bool = False
    on: bool = False
    changed: Change = make(Change)
    minutes: int = -1    # since it changed: -1 unknown, or a day or more
    text: str = ''
    fill: int = 0
    ink: int = 0
    when: str = ''
    label: str = ''      # on the plan: under its badge
    label_ink: int = 0
    tile: int = 0        # its room's fill, and its border's colour and width
    tile_edge: int = 0
    tile_border: int = 0
    badge_fill: int = 0
    badge_border: int = 0
    person_ink: int = 0  # the person in the badge
    glow: bool = False


@struct
class Alerts:
    contacts: Array[Contact, size(CONTACTS)] = array(size(CONTACTS), Contact)
    leaks: Array[Leak, size(LEAKS)] = array(size(LEAKS), Leak)
    batteries: Array[Battery, size(BATTERIES)] = array(size(BATTERIES), Battery)
    presence: Array[Presence, size(PRESENCE)] = array(size(PRESENCE), Presence)
    today: int = -1      # now, as Change.day and Change.minute: the host sets it before update()
    minute: int = 0
    banner: str = ''     # '' for none
    count: int = 0       # how many need attention
    count_text: str = ''


def battery_low(i: int, b: Battery) -> bool:
    return b.known and b.level <= BATTERY_LOW[i]


def watched(a: Alerts) -> int:
    """The first open door or window that raises the Home banner, or -1."""
    for i in range(CONTACTS):
        if len(CONTACT_BANNERS[i]) > 0 and a.contacts[i].state == 'on':
            return i
    return -1


def banner(a: Alerts) -> str:
    """The most pressing problem: a leak, an open door or window that raises the banner, a low battery, then a leak
    sensor offline."""
    for i in range(LEAKS):
        if a.leaks[i].state == 'on':
            return LEAK_BANNERS[i]
    w: int = watched(a)
    if w >= 0:
        return CONTACT_BANNERS[w]
    for i in range(BATTERIES):
        if battery_low(i, a.batteries[i]):
            return BATTERY_BANNERS[i]
    for i in range(LEAKS):
        if len(a.leaks[i].state) > 0 and not text.available(a.leaks[i].state):
            return LEAK_OFFLINE[i]
    return ''


# What Yoshi senses (yoshi_logic.sense): someone home, a leak, and a door or window that raises the banner open.
def someone_home(a: Alerts) -> bool:
    for i in range(PRESENCE):
        if a.presence[i].known and a.presence[i].on:
            return True
    return False


def leaking(a: Alerts) -> bool:
    for i in range(LEAKS):
        if a.leaks[i].state == 'on':
            return True
    return False


def watched_open(a: Alerts) -> bool:
    return watched(a) >= 0


def when(c: Change, today: int) -> str:
    """When a sensor last changed, as the list says it: HH:MM today, "3 Dec" before, '' unknown."""
    if c.day < 0:
        return ''
    if c.day == today:
        return text.clock(c.minute)
    return text.date(c.mday, c.month)


def minutes_since(c: Change, today: int, minute: int) -> int:
    """Minutes since a sensor changed, or -1: unknown, or a day ago or more. A change ahead of the clock is now."""
    if c.day < 0 or today < 0:
        return -1
    m: int = max(0, (today - c.day) * text.DAY_MINUTES + minute - c.minute)
    return m if m < text.DAY_MINUTES else -1


def duration(minutes: int) -> str:
    if minutes < 0:
        return ''
    if minutes < 60:
        return text.SEPARATOR + str(minutes) + ' ' + text.MIN
    return text.SEPARATOR + str(minutes // 60) + ' ' + text.HOUR


def update(a: Alerts) -> None:
    a.banner = banner(a)
    a.count = 0
    # Doors and windows: closed shows on the wall; an open door swings its leaf into the room.
    for i in range(CONTACTS):
        c: Contact = a.contacts[i]
        c.open = c.state == 'on'
        closed: bool = c.state == 'off'
        c.text = OPEN if c.open else CLOSED if closed else UNAVAILABLE
        c.fill = theme.OPEN_CHIP if c.open else theme.SAGE if closed else theme.NEUTRAL
        c.ink = theme.OPEN_INK if c.open else theme.ACCENT_INK if closed else theme.MUTED
        c.mark = theme.OPEN if c.open else theme.ACCENT if closed else theme.DOT
        c.leaf = theme.OPEN
        changed: str = when(c.changed, a.today)
        c.when = changed if len(changed) > 0 else UNKNOWN
        if c.open:
            a.count += 1
    # Leak sensors: a leak and an offline sensor are different problems, with different words and colours.
    for i in range(LEAKS):
        k: Leak = a.leaks[i]
        k.text = UNKNOWN
        k.fill = theme.NEUTRAL
        k.ink = theme.MUTED
        k.marker = theme.NEUTRAL
        k.marker_ink = theme.DOT
        if k.state == 'off':
            k.text = DRY
            k.fill = theme.SAGE
            k.ink = theme.ACCENT_INK
            k.marker = theme.SAGE
            k.marker_ink = theme.ACCENT_INK
        elif k.state == 'on':
            k.text = LEAK
            k.fill = theme.ALERT_INK
            k.ink = theme.SURFACE
            k.marker = theme.ALERT
            k.marker_ink = theme.ALERT_INK
            a.count += 1
        elif len(k.state) > 0:
            k.text = OFFLINE
            a.count += 1
    for i in range(BATTERIES):
        b: Battery = a.batteries[i]
        low: bool = battery_low(i, b)
        b.text = str(text.round_half(b.level)) + PERCENT if b.known else UNAVAILABLE
        b.fill = theme.ALERT if low else theme.NEUTRAL
        b.ink = theme.ALERT_INK if low else theme.INK if b.known else theme.MUTED
        if low:
            a.count += 1
    for i in range(PRESENCE):
        p: Presence = a.presence[i]
        occupied: bool = p.known and p.on
        p.text = OCCUPIED if occupied else CLEAR if p.known else UNAVAILABLE
        p.fill = theme.ACCENT if occupied else theme.NEUTRAL
        p.ink = theme.WHITE if occupied else theme.MUTED
        since: str = when(p.changed, a.today)
        p.when = UNKNOWN if len(since) == 0 else SINCE + since if occupied else since
        p.minutes = minutes_since(p.changed, a.today, a.minute)
        p.label = p.text + (duration(p.minutes) if p.known else '')
        p.label_ink = theme.ACCENT_INK if occupied else theme.MUTED
        p.tile = theme.OCCUPIED if occupied else theme.ROOM
        p.tile_edge = theme.ACCENT
        p.tile_border = TILE_BORDER if occupied else 0
        p.badge_fill = theme.SURFACE if occupied else theme.CLEAR
        p.badge_border = theme.ACCENT if occupied else theme.DOT
        p.person_ink = theme.ACCENT_INK if occupied else theme.DOT
        p.glow = occupied
    a.count_text = str(a.count) + (NEEDS if a.count == 1 else NEED)
