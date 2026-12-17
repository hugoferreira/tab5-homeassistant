"""The weather in words and the Forecast pane: a Home Assistant weather state's words and forecast icon, the wind, the
twelve hours and the week with their rain and range bars, today's summary and next rain, and Home's
forecast line. Written in the subset (subset.py): transpile.py emits it for the firmware (generated/logic/
forecast_logic.h, which packages/forecast.h applies) and for the Android panel.

Each host reads the forecast it gets into a Forecast as it comes: Home Assistant's hourly and daily lists, each hour's
start in minutes from today's midnight and each day's offset from today, the sun's times and the time now. update()
keeps the hours not yet over and the days from today on, and works out what every widget shows.
"""
import math

from dashboard import panes
from . import panel_logic as panel
from . import text_logic as text
from .subset import Array, array, struct

# The forecast icons (panes.WX_ICONS, the pictures img_wx_<name>); the first stands for a state not listed.
ICONS: int = len(panes.WX_ICONS)
ICON_NAMES: Array[str, ICONS] = panes.WX_ICONS
_ICON = {'sunny': 'sun', 'clear-night': 'moon', 'partlycloudy': 'part', 'cloudy': 'cloud', 'fog': 'fog',
         'rainy': 'rain', 'pouring': 'rain', 'snowy': 'snow', 'snowy-rainy': 'snow', 'hail': 'snow',
         'lightning': 'storm', 'lightning-rainy': 'storm', 'windy': 'cloud', 'windy-variant': 'cloud',
         'exceptional': 'cloud'}
# Home Assistant's weather states in words; another state reads as text_logic.readable() has it.
_WORDS = {'sunny': 'Sunny', 'clear-night': 'Clear', 'partlycloudy': 'Partly cloudy', 'cloudy': 'Cloudy', 'fog': 'Fog',
          'rainy': 'Rain', 'pouring': 'Heavy rain', 'snowy': 'Snow', 'snowy-rainy': 'Sleet', 'hail': 'Hail',
          'lightning': 'Thunder', 'lightning-rainy': 'Thunderstorms', 'windy': 'Windy', 'windy-variant': 'Windy',
          'exceptional': 'Unusual weather'}
assert set(_ICON) == set(_WORDS) and set(_ICON.values()) <= set(panes.WX_ICONS)
STATES: int = len(_WORDS)
STATE_NAMES: Array[str, STATES] = list(_WORDS)
STATE_WORDS: Array[str, STATES] = list(_WORDS.values())
STATE_ICONS: Array[int, STATES] = [panes.WX_ICONS.index(_ICON[k]) for k in _WORDS]
ICON_UNKNOWN: int = 0
ICON_SUN: int = panes.WX_ICONS.index('sun')
ICON_PART: int = panes.WX_ICONS.index('part')
ICON_MOON: int = panes.WX_ICONS.index('moon')
ICON_MOONCLOUD: int = panes.WX_ICONS.index('mooncloud')
WEATHER_UNAVAILABLE: str = 'Weather unavailable'
WEATHER_OFFLINE: str = 'Weather offline'
WIND_UNIT: str = 'km/h'  # when the weather entity names none
POINTS: Array[str, 8] = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']

HOURS: int = panes.HOURS
DAYS: int = panes.DAYS
TRACK: int = panes.TRACK          # the week's range bars: the track's width
RAW_HOURS: int = HOURS + 2        # the hosts read this many: an hour already over is dropped
RAW_DAYS: int = DAYS + 2          # and a day before today, listed just after midnight
REFRESH_MIN: int = 30             # both panels have Home Assistant's forecasts read again this often (a divisor of 60)
assert 60 % REFRESH_MIN == 0  # Home Assistant's time pattern
RAIN_CHANCE: int = 40             # the next rain: a chance from this many percent ...
RAIN_MM: float = 0.2              # ... or an amount from this many mm
RAIN_TRACE: float = 0.05          # less reads "0"
MM_BAR: int = 25                  # a rain bar's percent for each mm
MIN_RANGE: int = 8                # a day's range bar is at least this wide
DAY_MINUTES: int = 24 * 60
NOW: str = 'Now'
TODAY: str = 'Today'
DRY: str = 'Dry'
RAIN_NOW: str = 'Rain now'
RAIN_AT: str = 'Rain at '
CHANCE_CAPTION: str = 'Rain chance'
MM_CAPTION: str = 'Rain, mm'
UNAVAILABLE: str = 'Forecast unavailable'
UPDATED: str = 'Updated '
UPDATED_SOON: str = 'Updated'  # before the clock is set
NONE: str = '--'


@struct
class Hour:
    """An hour as Home Assistant lists it."""
    minute: int = 0          # when it starts, in minutes from today's midnight (the next day's are past 1440)
    condition: str = ''
    temp: float = 0.0
    temp_known: bool = False
    rain: float = 0.0        # a chance in percent, or mm: Forecast.percent
    rain_known: bool = False


@struct
class Day:
    """A day as Home Assistant lists it."""
    offset: int = 0          # days from today: 0 today, -1 yesterday
    weekday: int = 0         # 0 Monday ... 6 Sunday
    condition: str = ''
    low: float = 0.0
    high: float = 0.0
    known: bool = False      # low and high
    rain: float = 0.0        # Forecast.day_percent
    rain_known: bool = False


@struct
class HourRow:
    time: str = ''
    icon: int = 0            # in ICON_NAMES
    temp: str = ''
    bar: int = 0             # 0-100
    rain: str = ''


@struct
class DayRow:
    day: str = ''
    icon: int = 0
    rain: str = ''
    low: str = ''
    high: str = ''
    x: int = 0               # the range bar on the week's track: from x, `width` wide; 0 wide when unknown
    width: int = 0


@struct
class Forecast:
    # what the host read
    hours: Array[Hour, RAW_HOURS] = array(RAW_HOURS, Hour)
    hour_count: int = 0
    days: Array[Day, RAW_DAYS] = array(RAW_DAYS, Day)
    day_count: int = 0
    percent: bool = False    # the hours' rain is a chance, else mm
    day_percent: bool = False
    now: int = -1            # minutes after midnight; -1 unknown
    sunrise: int = -1        # minutes after midnight; -1 unknown
    sunset: int = -1
    current: float = 0.0     # the temperature now, for the week's marker
    current_known: bool = False
    # what it shows
    hour: Array[HourRow, HOURS] = array(HOURS, HourRow)
    day: Array[DayRow, DAYS] = array(DAYS, DayRow)
    summary: str = ''        # "High 14° · Low 6°"
    rain_chip: str = ''      # "40% · 15:00", "Dry"
    rain_note: str = ''      # Home's: "Rain at 15:00", "Rain now", "Dry"
    home_line: str = ''      # the summary and the note
    rain_caption: str = ''
    daylight: str = ''       # "07:42 – 16:01"
    updated: str = ''
    marker: int = 0          # today's temperature on the week's track, the marker's centre
    marker_shown: bool = False


def state_index(state: str) -> int:
    for i in range(STATES):
        if state == STATE_NAMES[i]:
            return i
    return -1


def condition(state: str, online: bool) -> str:
    """The weather in words: "Partly cloudy"; "Weather unavailable" without a state, "Weather offline" while Home
    Assistant is away."""
    if not online:
        return WEATHER_OFFLINE
    if not text.available(state):
        return WEATHER_UNAVAILABLE
    i: int = state_index(state)
    return STATE_WORDS[i] if i >= 0 else text.readable(state)


def icon(state: str, night: bool) -> int:
    """A state's forecast icon (ICON_NAMES): by night the sun is the moon, and part sun the moon behind a cloud."""
    i: int = state_index(state)
    out: int = STATE_ICONS[i] if i >= 0 else ICON_UNKNOWN
    if night and out == ICON_SUN:
        return ICON_MOON
    if night and out == ICON_PART:
        return ICON_MOONCLOUD
    return out


def degrees(t: float) -> str:
    return str(text.round_half(t)) + '°'


def wind(speed: float, known: bool, unit: str, bearing: float, bearing_known: bool) -> str:
    """ "12 km/h SW": the speed in the entity's unit, and where it blows from."""
    if not known:
        return NONE
    out: str = str(text.round_half(speed)) + ' ' + (unit if unit != '' else WIND_UNIT)
    if bearing_known:
        out = out + ' ' + POINTS[text.round_half(bearing / 45.0) % 8]
    return out


def rain_text(value: float, known: bool, percent: bool) -> str:
    if not known:
        return ''
    if percent:
        return text.percent(value)
    return text.tenths(value if value >= RAIN_TRACE else 0.0)  # one decimal throughout: a dry day is 0.0


def rain_bar(value: float, known: bool, percent: bool) -> int:
    if not known:
        return 0
    return min(100, max(0, text.round_half(value if percent else value * float(MM_BAR))))


def raining(value: float, known: bool, percent: bool) -> bool:
    return known and value >= (float(RAIN_CHANCE) if percent else RAIN_MM)


def night_at(f: Forecast, minute: int) -> bool:
    """Night at a minute of the day: before sunrise or from sunset, by the clock while the sun is unknown."""
    m: int = minute % DAY_MINUTES
    if f.sunrise >= 0 and f.sunset >= 0:
        return m < f.sunrise or m >= f.sunset
    return panel.night_by_clock(m // 60)


def edge(t: float, lowest: float, span: float) -> int:
    """A temperature's place on the week's track."""
    return min(TRACK, max(0, text.round_half((t - lowest) / span * float(TRACK))))


def update(f: Forecast) -> None:
    """Every widget's text, icon and bar from what the host read."""
    shown: int = 0
    found: int = -1          # the next rain: its row
    for i in range(f.hour_count):
        h: Hour = f.hours[i]
        if shown >= HOURS or (f.now >= 0 and h.minute + 60 <= f.now):
            continue
        r: HourRow = f.hour[shown]
        current: bool = shown == 0 and (f.now < 0 or h.minute <= f.now)
        r.time = NOW if current else text.two((h.minute % DAY_MINUTES) // 60)
        r.icon = icon(h.condition, night_at(f, h.minute))
        r.temp = degrees(h.temp) if h.temp_known else NONE
        r.bar = rain_bar(h.rain, h.rain_known, f.percent)
        r.rain = rain_text(h.rain, h.rain_known, f.percent)
        if found < 0 and raining(h.rain, h.rain_known, f.percent):
            found = shown
            when: str = 'now' if current else text.clock(h.minute)
            f.rain_chip = r.rain + ('' if f.percent else ' mm') + text.SEPARATOR + when
            f.rain_note = RAIN_NOW if current else RAIN_AT + when
        shown += 1
    for k in range(shown, HOURS):
        f.hour[k].time = NONE
        f.hour[k].icon = ICON_UNKNOWN
        f.hour[k].temp = NONE
        f.hour[k].bar = 0
        f.hour[k].rain = ''
    if found < 0:
        f.rain_chip = DRY if shown > 0 else NONE
        f.rain_note = DRY if shown > 0 else ''
    f.rain_caption = CHANCE_CAPTION if f.percent else MM_CAPTION

    # The week: today on, its range bars on one scale from the lowest low to the highest high.
    count: int = 0
    known: bool = False
    lowest: float = 0.0
    highest: float = 0.0
    f.summary = ''
    for i in range(f.day_count):
        d: Day = f.days[i]
        if count >= DAYS or d.offset < 0:
            continue
        row: DayRow = f.day[count]
        row.day = TODAY if d.offset == 0 else text.WEEKDAYS_SHORT[min(6, max(0, d.weekday))]
        row.icon = icon(d.condition, False)
        row.rain = rain_text(d.rain, d.rain_known, f.day_percent)
        row.low = degrees(d.low) if d.known else ''
        row.high = degrees(d.high) if d.known else ''
        if d.known:
            if not known or d.low < lowest:
                lowest = d.low
            if not known or d.high > highest:
                highest = d.high
            known = True
        if d.offset == 0 and d.known:
            f.summary = 'High ' + degrees(d.high) + text.SEPARATOR + 'Low ' + degrees(d.low)
        count += 1
    span: float = highest - lowest if highest > lowest else 1.0
    count = 0
    for i in range(f.day_count):
        d: Day = f.days[i]
        if count >= DAYS or d.offset < 0:
            continue
        row: DayRow = f.day[count]
        row.x = 0
        row.width = 0
        if d.known:
            x0: int = edge(d.low, lowest, span)
            row.width = max(MIN_RANGE, edge(d.high, lowest, span) - x0)
            row.x = min(x0, TRACK - row.width)
        count += 1
    for k in range(count, DAYS):
        row: DayRow = f.day[k]
        row.day = NONE
        row.icon = ICON_UNKNOWN
        row.rain = ''
        row.low = ''
        row.high = ''
        row.x = 0
        row.width = 0
    f.marker_shown = count > 0 and known and f.current_known
    f.marker = edge(f.current, lowest, span) if f.marker_shown else 0
    if f.summary == '' and shown == 0 and count == 0:
        f.summary = UNAVAILABLE
    f.home_line = f.summary
    if f.rain_note != '':
        f.home_line = f.rain_note if f.summary == '' else f.summary + text.SEPARATOR + f.rain_note
    f.daylight = text.clock(f.sunrise) + ' – ' + text.clock(f.sunset) if f.sunrise >= 0 and f.sunset >= 0 else NONE
    f.updated = UPDATED + text.clock(f.now) if f.now >= 0 else UPDATED_SOON


# ------------------------------------------------------------------ the wind's compass and the sun's arc
# Two widgets on the Forecast pane's left card. Their geometry is worked out here, in pixels relative to each widget's
# own box, so both panels only place what they are given. DIAL is the compass's diameter: the generator draws its
# ticks and letters to it (panes.py), and the needle below is laid on the same circle.
PI: float = math.pi
SUN_PAD: int = 4          # the curve's top and bottom inset in its band (vector.SUN_PAD draws it)


def px(x: float) -> int:
    """A pixel from geometry worked out with sines and cosines. A position that falls on a half exactly (the curve at
    six hours from noon) comes out a hair either side of it in 32-bit (C++, Java) and 64-bit (Python) floats, and
    rounding would split the panels; the tie point moves to .499, where such values do not fall."""
    return int(math.floor(x + 0.501))


@struct
class Dial:
    """The compass: the needle (a picture, vector.wind_needle) turned from north to where the wind blows from, the speed
    in the middle, and the gusts (or where the wind comes from) underneath."""
    shown: bool = False      # a bearing to point to
    rotation: int = 0        # the needle's turn, in tenths of a degree clockwise
    speed: str = NONE
    unit: str = ''
    below: str = ''


def dial(d: Dial, speed: float, known: bool, unit: str, bearing: float, bearing_known: bool, gust: float,
         gust_known: bool) -> None:
    """The compass for the wind now. The bearing is where the wind blows from, as Home Assistant gives it."""
    d.speed = str(text.round_half(speed)) if known else NONE
    d.unit = unit if unit != '' else WIND_UNIT
    d.shown = bearing_known
    if gust_known:
        d.below = 'Gusts ' + str(text.round_half(gust)) + ' ' + d.unit
    elif bearing_known:
        d.below = 'From ' + POINTS[text.round_half(bearing / 45.0) % 8]
    else:
        d.below = ''
    d.rotation = (text.round_half(bearing * 10.0) % 3600 + 3600) % 3600 if bearing_known else 0


@struct
class Sun:
    """The sun's arc: its height through the day as a curve across a band (midnight to midnight), the horizon, the
    daylight part, the dot at the time now; above, the next sunrise or sunset, and the other one below."""
    shown: bool = False
    curve_x: int = 0                           # the curve's picture's x: two days wide, its first peak at noon
    horizon: int = 0                           # the horizon's y; the night is dimmed below it
    dot_x: int = 0
    dot_y: int = 0
    title: str = 'Daylight'
    time: str = NONE
    other: str = ''


def arc_y(minute: float, noon: float, top: float, span: float) -> int:
    """The curve's y at a minute of the day: highest at noon, lowest twelve hours away."""
    c: float = math.cos(2.0 * PI * (minute - noon) / DAY_MINUTES)
    return px(top + (1.0 - c) / 2.0 * span)


def sun(s: Sun, sunrise: int, sunset: int, now: int, w: int, h: int) -> None:
    """The arc for a band w x h pixels; sunrise and sunset in minutes after midnight (-1 unknown), now likewise."""
    s.shown = sunrise >= 0 and sunset > sunrise
    if not s.shown:
        s.title = 'Daylight'
        s.time = NONE
        s.other = ''
        return
    day: bool = now >= sunrise and now < sunset
    s.title = 'Sunset' if day else 'Sunrise'
    s.time = text.clock(sunset if day else sunrise)
    s.other = ('Sunrise ' + text.clock(sunrise)) if day else ('Sunset ' + text.clock(sunset))
    noon: float = (sunrise + sunset) / 2.0
    top: float = SUN_PAD
    span: float = h - 2.0 * SUN_PAD
    # the picture's peaks are a band apart, the first half a band in: slide it so one falls at noon, covering the band
    s.curve_x = px(noon * w / DAY_MINUTES - w / 2.0)
    if s.curve_x > 0:
        s.curve_x -= w
    s.horizon = arc_y(float(sunrise), noon, top, span)
    t: float = float(now % DAY_MINUTES) if now >= 0 else noon
    s.dot_x = px(t * w / DAY_MINUTES)
    s.dot_y = arc_y(t, noon, top, span)
