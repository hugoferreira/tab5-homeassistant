"""The panel's own settings: when it sleeps, which theme it shows, when the screensaver starts, and the idle rotation
between Home and Forecast. Written in the subset (subset.py): transpile.py emits it for the firmware
(generated/logic/panel_logic.h) and for the Android panel. Its choices and levels are the source for the Status
dialog (panes.py) and the Home Assistant entities (build.py on the firmware, PanelDevice on the Tab M8).
"""
from .subset import Array, struct

_THEMES = [('Auto', 'auto'), ('Light', 'sun'), ('Dark', 'moon')]  # option, icon
_SCREENSAVER = ['Off', '5 min', '10 min', '30 min']                # the delay after the last touch

THEMES: int = len(_THEMES)
THEME_NAMES: Array[str, THEMES] = [name for name, _ in _THEMES]
THEME_ICONS: Array[str, THEMES] = [icon for _, icon in _THEMES]  # each theme button's picture: img_mask_<icon>
THEME_AUTO: int = THEME_NAMES.index('Auto')
THEME_LIGHT: int = THEME_NAMES.index('Light')
THEME_DARK: int = THEME_NAMES.index('Dark')
SCREENSAVERS: int = len(_SCREENSAVER)
SCREENSAVER_NAMES: Array[str, SCREENSAVERS] = _SCREENSAVER
SCREENSAVER_MINUTES: Array[int, SCREENSAVERS] = [0 if s == 'Off' else int(s.split()[0]) for s in _SCREENSAVER]
SCREENSAVER_DEFAULT: int = _SCREENSAVER.index('10 min')

SLEEP_FROM_HOUR: int = 2         # sleep starts at 02:00 ...
SLEEP_LATEST_HOUR: int = 12      # ... and ends by noon whatever dawn says
DAWN_WITHIN_S: int = 12 * 3600   # a next dawn this close is this morning's (after it passes, it is tomorrow's)
SUN_ABOVE: str = 'above_horizon'  # sun.sun's two real states
SUN_BELOW: str = 'below_horizon'
SUN_UNKNOWN: int = 0             # sun_of(): none read yet
SUN_UP: int = 1
SUN_DOWN: int = 2
DAY_HOUR: int = 7                # day and night by the clock, while the sun is unknown
NIGHT_HOUR: int = 19
IN_USE_MS: int = 30000           # a touch (or, on the Tab M8, motion) counts as use this long
SHOW_LEVEL_MS: int = 4000        # a brightness level just set shows on the screen this long, in use or not
SPEAKER_VOLUME: int = 45         # the speaker's volume, in percent, before any choice

# The screen's brightness levels, in percent: one setting each, in the Status dialog and Home Assistant. The firmware's
# numbers are backlight_<key>; the Tab M8 keeps brightness_<key>. Which level applies: brightness_level().
BRIGHTNESS_MIN: int = 5
BRIGHTNESS_MAX: int = 100
BRIGHTNESS_STEP: int = 5
_LEVELS = [  # key, Home Assistant name, icon, Status label, when it applies, default
    ('active', 'Brightness while in use', 'mdi:brightness-7', 'While in use', f'by day, {IN_USE_MS // 1000} s after a touch', 90),
    ('idle', 'Brightness when idle', 'mdi:brightness-5', 'When idle', 'by day', 50),
    ('night_active', 'Brightness at night while in use', 'mdi:brightness-4', 'At night, in use',
     f'after sunset, {IN_USE_MS // 1000} s after a touch', 30),
    ('night', 'Brightness at night', 'mdi:brightness-3', 'At night', 'after sunset', 15),
    ('sleep', 'Brightness in sleep mode', 'mdi:power-sleep', 'Sleep mode', f'{SLEEP_FROM_HOUR:02d}:00 until dawn, in red', 5),
]
BRIGHTNESS_LEVELS: int = len(_LEVELS)
BRIGHTNESS_KEYS: Array[str, BRIGHTNESS_LEVELS] = [k for k, *_ in _LEVELS]
BRIGHTNESS_NAMES: Array[str, BRIGHTNESS_LEVELS] = [n for _, n, *_ in _LEVELS]
BRIGHTNESS_ICONS: Array[str, BRIGHTNESS_LEVELS] = [l[2] for l in _LEVELS]
BRIGHTNESS_LABELS: Array[str, BRIGHTNESS_LEVELS] = [l[3] for l in _LEVELS]
BRIGHTNESS_WHEN: Array[str, BRIGHTNESS_LEVELS] = [l[4] for l in _LEVELS]
BRIGHTNESS_DEFAULTS: Array[int, BRIGHTNESS_LEVELS] = [l[5] for l in _LEVELS]
LEVEL_ACTIVE: int = BRIGHTNESS_KEYS.index('active')
LEVEL_IDLE: int = BRIGHTNESS_KEYS.index('idle')
LEVEL_NIGHT_ACTIVE: int = BRIGHTNESS_KEYS.index('night_active')
LEVEL_NIGHT: int = BRIGHTNESS_KEYS.index('night')
LEVEL_SLEEP: int = BRIGHTNESS_KEYS.index('sleep')
# The settings' switches, on both panels' Home Assistant devices: the firmware's template switches (dashboard-ui.yaml)
# and the Tab M8's (PanelDevice), with the same object id, name, icon and value before any choice.
_SWITCHES = [  # object id, Home Assistant name, icon, default
    ('idle_rotation', 'Idle rotation', 'mdi:rotate-3d-variant', True),
    ('sleep_mode', 'Sleep mode', 'mdi:power-sleep', False),
]
SWITCHES: int = len(_SWITCHES)
SWITCH_IDS: Array[str, SWITCHES] = [i for i, *_ in _SWITCHES]
SWITCH_NAMES: Array[str, SWITCHES] = [n for _, n, *_ in _SWITCHES]
SWITCH_ICONS: Array[str, SWITCHES] = [w[2] for w in _SWITCHES]
SWITCH_DEFAULTS: Array[bool, SWITCHES] = [w[3] for w in _SWITCHES]
SWITCH_ROTATION: int = SWITCH_IDS.index('idle_rotation')
SWITCH_SLEEP: int = SWITCH_IDS.index('sleep_mode')
ROTATE_AFTER_MS: int = 10 * 60000  # idle this long: show Home (or stay on Forecast) ...
ROTATE_EVERY_MS: int = 5 * 60000   # ... then alternate Home and Forecast this often
HOME_PAGE: int = 0


def theme_of(name: str) -> int:
    for i in range(THEMES):
        if name == THEME_NAMES[i]:
            return i
    return THEME_AUTO


def screensaver_of(name: str) -> int:
    for i in range(SCREENSAVERS):
        if name == SCREENSAVER_NAMES[i]:
            return i
    return SCREENSAVER_DEFAULT


def sun_of(last: int, state: str) -> int:
    """The last real sun: sun.sun's state as SUN_UP or SUN_DOWN. Anything else (unavailable or unknown while Home
    Assistant restarts, nothing during a disconnect) keeps `last`: read as day, it would switch Auto to the light theme
    at day brightness in the night. SUN_UNKNOWN until the first real state."""
    if state == SUN_ABOVE:
        return SUN_UP
    if state == SUN_BELOW:
        return SUN_DOWN
    return last


def night_by_clock(hour: int) -> bool:
    return hour < DAY_HOUR or hour >= NIGHT_HOUR


def night(sun_known: bool, sun_below: bool, hour: int) -> bool:
    """After sunset by the sun; by the clock, 19:00 to 07:00, while the sun is unknown (sun_of(): known is not
    SUN_UNKNOWN, below is SUN_DOWN)."""
    if sun_known:
        return sun_below
    return night_by_clock(hour)


def asleep_by_schedule(hour: int, dawn_known: bool, seconds_to_dawn: int, sun_known: bool, sun_below: bool) -> bool:
    """From 02:00 until dawn (sun.sun's next_dawn): before dawn, next_dawn is this morning and less than twelve hours
    away; once dawn passes it moves to tomorrow. Without a dawn time, until sunrise; without the sun, until 07:00.
    Hosts clamp `seconds_to_dawn` to a day either way, to fit an int."""
    if hour < SLEEP_FROM_HOUR or hour >= SLEEP_LATEST_HOUR:
        return False
    if dawn_known:
        return seconds_to_dawn > 0 and seconds_to_dawn < DAWN_WITHIN_S
    if sun_known:
        return sun_below
    return hour < DAY_HOUR


@struct
class Sleep:
    """Sleep mode: the schedule sets it at its two moments; a choice made by hand holds until the next one. Hosts
    keep both fields across restarts, so a choice made by hand survives one."""
    on: bool = False
    scheduled: int = -1  # the schedule's last decision: -1 none yet, 0 awake, 1 asleep


def schedule_sleep(s: Sleep, asleep: bool) -> bool:
    """The schedule's decision now; true when it changed sleep mode."""
    decision: int = 1 if asleep else 0
    if decision == s.scheduled:
        return False
    s.scheduled = decision
    if s.on == asleep:
        return False
    s.on = asleep
    return True


@struct
class Mute:
    """The speaker's mute, and whether sleep mode set it. Hosts keep both across restarts, so a restart during sleep
    mode does not leave the speaker muted for good."""
    on: bool = False
    by_sleep: bool = False


def sleep_mute(m: Mute, sleeping: bool) -> bool:
    """Sleep mode mutes the speaker and leaving it unmutes only what it muted; true when the mute changed."""
    if sleeping:
        if m.on:  # muted by hand, or by sleep mode before a restart
            return False
        m.on = True
        m.by_sleep = True
        return True
    if not m.by_sleep:
        return False
    m.by_sleep = False
    m.on = False
    return True


def dark(theme: int, sleeping: bool, is_night: bool) -> bool:
    """Sleep shows the dark theme (through the red filter); Auto follows the sun."""
    return sleeping or theme == THEME_DARK or (theme == THEME_AUTO and is_night)


def brightness_level(is_night: bool, in_use: bool, sleeping: bool) -> int:
    """Which level applies: sleep mode's, else in use or idle, by day or at night."""
    if sleeping:
        return LEVEL_SLEEP
    if is_night:
        return LEVEL_NIGHT_ACTIVE if in_use else LEVEL_NIGHT
    return LEVEL_ACTIVE if in_use else LEVEL_IDLE


def screensaver_due(screensaver: int, idle_ms: int) -> bool:
    """The screensaver starts this long after the last touch; Off only on a double tap."""
    minutes: int = SCREENSAVER_MINUTES[screensaver]
    return minutes > 0 and idle_ms >= minutes * 60000


@struct
class Rotation:
    phase: int = -1      # the idle period last acted on: 0 at ROTATE_AFTER_MS, then one more each ROTATE_EVERY_MS
    began: bool = False  # true on the check that started the rotation: hosts close their dialogs then


def rotate(r: Rotation, on: bool, idle_ms: int, page: int, forecast_page: int) -> int:
    """The page to show now for the idle rotation, or -1 to stay. After ROTATE_AFTER_MS without a touch it shows
    Home unless Forecast shows; then every ROTATE_EVERY_MS it alternates Home and Forecast (`forecast_page` -1 when
    the home has none: then it only returns to Home)."""
    r.began = False
    if not on or idle_ms < ROTATE_AFTER_MS:
        r.phase = -1
        return -1
    phase: int = (idle_ms - ROTATE_AFTER_MS) // ROTATE_EVERY_MS
    if phase == r.phase:
        return -1
    first: bool = r.phase < 0
    r.phase = phase
    r.began = first
    if first:
        if page == HOME_PAGE or page == forecast_page:
            return -1
        return HOME_PAGE
    if page == HOME_PAGE:
        return forecast_page
    return HOME_PAGE
