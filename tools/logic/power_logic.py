"""The Power pane's plugs: each row's watts, bar and colours, the total, and what a tap on a plug does: switch it, show
the locked plug's hint, or ask to confirm with the dialog's words. Written in the subset (subset.py): transpile.py
emits it for the firmware (generated/logic/power_logic.h, which packages/panes.h applies to its widgets) and for the
Android panel.

Each host fills the readings (each plug's watts, and its switch's entity and state, 'on', 'off' or anything else for
unknown, as Home Assistant finds them) and calls update(). The plugs are house.yaml's, in its order; the colours are
theme_logic's.
"""
from dashboard import house
from . import text_logic as text
from . import theme_logic as theme
from .subset import Array, array, pad, size, struct

_PLUGS = house.HOUSE['power']['plugs'] if house.shows('power') else []

PLUGS: int = len(_PLUGS)
PLUG_KEYS: Array[str, size(PLUGS)] = pad([p['key'] for p in _PLUGS], size(PLUGS), '')
PLUG_NOUNS: Array[str, size(PLUGS)] = pad([house.noun(p['name']) for p in _PLUGS], size(PLUGS), '')  # in a sentence
PLUG_LOCKED: Array[bool, size(PLUGS)] = pad([bool(p.get('locked')) for p in _PLUGS], size(PLUGS), False)
ACTIVE_W: float = 0.5    # a plug drawing less is idle
HINT_MS: int = 2000      # the locked plug's hint replaces its name this long

# What a tap does.
NOTHING: int = 0
SWITCH: int = 1
HINT: int = 2            # a single tap on a locked plug: say it takes a double tap
CONFIRM: int = 3         # a double tap on a locked plug: ask first

# The words.
OFF: str = 'Off'
UNKNOWN: str = '--'
WATTS: str = ' W'
DOUBLE_TAP: str = 'Double-tap'
# The confirm dialog: "Turn off the server?", "The server plug is locked. ..."
TURN_OFF: str = 'Turn off'
TURN_ON: str = 'Turn on'
THE: str = ' the '
QUESTION: str = '?'
THE_PLUG: str = 'The '
LOCKED_BODY: str = ' plug is locked. Turning it off cuts power to everything plugged into it.'
OFF_BODY: str = ' plug is off. Turning it on powers everything plugged into it.'


@struct
class Plug:
    known: bool = False  # watts is a reading
    watts: float = 0.0
    relay: str = ''      # its switch's entity, '' unknown: plugs on one relay switch together
    state: str = ''      # its switch: 'on', 'off', else unknown
    value: str = ''
    bar: int = 0         # percent of the busiest plug
    ink: int = 0         # its name and value
    chip: int = 0        # its icon's chip, and the icon
    icon: int = 0


@struct
class Power:
    plugs: Array[Plug, size(PLUGS)] = array(size(PLUGS), Plug)
    total: str = ''
    # The confirm dialog, when tap() asks to CONFIRM
    title: str = ''
    body: str = ''
    ok: str = ''
    ok_ink: int = 0


def update(pw: Power) -> None:
    total: float = 0.0
    peak: float = 0.0
    heard: bool = False
    for i in range(PLUGS):
        p: Plug = pw.plugs[i]
        if p.known:
            total += p.watts
            peak = max(peak, p.watts)
            heard = True
    for i in range(PLUGS):
        p: Plug = pw.plugs[i]
        off: bool = p.state == 'off'
        active: bool = not off and p.known and p.watts >= ACTIVE_W
        p.value = OFF if off else str(text.round_half(p.watts)) + WATTS if p.known else UNKNOWN
        p.bar = text.round_half(p.watts * 100 / peak) if active and peak > 0 else 0
        p.ink = theme.INK if active else theme.MUTED
        p.chip = theme.WARM_CHIP if active else theme.NEUTRAL
        p.icon = theme.WARM_INK if active else theme.MUTED
    pw.total = str(text.round_half(total)) + WATTS if heard else UNKNOWN


def locked(pw: Power, i: int) -> bool:
    """A locked plug, or one on a locked plug's relay: switching it switches that plug too."""
    if i < 0 or i >= PLUGS:
        return False
    if PLUG_LOCKED[i]:
        return True
    relay: str = pw.plugs[i].relay
    if len(relay) == 0:
        return False
    for k in range(PLUGS):
        if PLUG_LOCKED[k] and pw.plugs[k].relay == relay:
            return True
    return False


def tap(pw: Power, i: int, double_tap: bool) -> int:
    """A tap on plug i's icon. A locked plug (locked()) shows a hint on a single tap and asks to confirm on a double
    tap (the dialog's words in pw); the others switch on a single tap. Nothing while its state is unknown."""
    if i < 0 or i >= PLUGS:
        return NOTHING
    p: Plug = pw.plugs[i]
    if not locked(pw, i):
        return NOTHING if double_tap else SWITCH
    if not double_tap:
        return HINT
    if p.state != 'on' and p.state != 'off':
        return NOTHING
    on: bool = p.state == 'on'
    pw.title = (TURN_OFF if on else TURN_ON) + THE + PLUG_NOUNS[i] + QUESTION
    pw.body = THE_PLUG + PLUG_NOUNS[i] + (LOCKED_BODY if on else OFF_BODY)
    pw.ok = TURN_OFF if on else TURN_ON
    pw.ok_ink = theme.ALERT_INK if on else theme.INK
    return CONFIRM


def toggle(pw: Power, i: int) -> str:
    """Flips plug i at once and returns its command for Home Assistant (plug_<key>_on or _off), or '' when its state
    is not known."""
    if i < 0 or i >= PLUGS:
        return ''
    p: Plug = pw.plugs[i]
    if p.state != 'on' and p.state != 'off':
        return ''
    on: bool = p.state == 'off'
    p.state = 'on' if on else 'off'
    update(pw)
    return 'plug_' + PLUG_KEYS[i] + ('_on' if on else '_off')


# ------------------------------------------------------------------ the last 24 hours
# The energy the home took from the grid each hour, as Home Assistant's Energy dashboard counts it (the hourly change
# of its grid meters, energy/get_prefs): the 24 hours before this one, oldest first, under the Power pane where a screen
# has room for them.
HOURS: int = 24
TICK_EVERY: int = 6       # an hour's label under every sixth bar
TICKS: int = HOURS // TICK_EVERY
KWH: str = ' kWh'
HISTORY_TITLE: str = 'Last 24 hours'
NO_HISTORY: str = 'No energy history'


@struct
class History:
    kwh: Array[float, 24] = array(24, float)   # each hour's energy, oldest first
    known: Array[bool, 24] = array(24, bool)   # Home Assistant has that hour
    first: int = 0                             # the oldest hour's hour of the day, 0 to 23
    bar: Array[int, 24] = array(24, int)       # percent of the busiest hour
    tick: Array[str, 4] = array(4, str)        # under bars 0, 6, 12 and 18: their hour, "06"
    total: str = UNKNOWN                       # "8.4 kWh"
    title: str = HISTORY_TITLE


def history(hs: History) -> None:
    """Each hour's bar, the hours' labels and the total, from kwh and known (filled by the host)."""
    total: float = 0.0
    peak: float = 0.0
    heard: bool = False
    for i in range(HOURS):
        if hs.known[i] and hs.kwh[i] > 0.0:
            total += hs.kwh[i]
            peak = max(peak, hs.kwh[i])
        heard = heard or hs.known[i]
    for i in range(HOURS):
        hs.bar[i] = text.round_half(hs.kwh[i] * 100.0 / peak) if hs.known[i] and peak > 0.0 and hs.kwh[i] > 0.0 else 0
    for k in range(TICKS):
        hs.tick[k] = text.two((hs.first + k * TICK_EVERY) % 24)
    hs.total = text.tenths(total) + KWH if heard else UNKNOWN
    hs.title = HISTORY_TITLE if heard else NO_HISTORY
