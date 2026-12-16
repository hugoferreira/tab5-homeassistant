"""The sky's rules: which of seven skies a Home Assistant weather state is, which layers show for it by day and by
night, their colours and opacities, the shade rain, snow and storms lay over the sky and the land (each panel blends
it in its own way), and tonight's moon. Written in the subset
(subset.py): transpile.py emits it for the firmware (generated/logic/sky_logic.h, which packages/scene.h applies to its
widgets) and for the Android panel. The geometry and the palette are sky.py's.
"""
from dashboard import sky
from .subset import Array

# Home Assistant's weather states fall into seven skies; anything else is NONE (no weather in the sky).
_WEATHER = {'sunny': 'clear', 'clear-night': 'clear', 'windy': 'clear', 'partlycloudy': 'part', 'cloudy': 'cloud',
            'windy-variant': 'cloud', 'exceptional': 'cloud', 'rainy': 'rain', 'pouring': 'rain', 'hail': 'rain',
            'snowy': 'snow', 'snowy-rainy': 'snow', 'fog': 'fog', 'lightning': 'storm', 'lightning-rainy': 'storm'}
_SKIES = ['none', 'clear', 'part', 'cloud', 'rain', 'snow', 'fog', 'storm']

SKY_NONE: int = _SKIES.index('none')
SKY_CLEAR: int = _SKIES.index('clear')
SKY_PART: int = _SKIES.index('part')
SKY_CLOUD: int = _SKIES.index('cloud')
SKY_RAIN: int = _SKIES.index('rain')
SKY_SNOW: int = _SKIES.index('snow')
SKY_FOG: int = _SKIES.index('fog')
SKY_STORM: int = _SKIES.index('storm')
SKIES: int = len(_SKIES)
SKY_NAMES: Array[str, SKIES] = _SKIES
WEATHERS: int = len(_WEATHER)
WEATHER_STATES: Array[str, WEATHERS] = list(_WEATHER)
WEATHER_SKIES: Array[int, WEATHERS] = [_SKIES.index(v) for v in _WEATHER.values()]

# The layers, as bits of layers().
L_MOON: int = 1
L_STARS: int = 2
L_SUN: int = 4
L_HALO: int = 8
L_CLOUD_BACK: int = 16
L_CLOUD_FRONT: int = 32
L_CLOUD_FAR: int = 64
L_RAIN: int = 128         # far and near
L_SNOW: int = 256         # far and near
L_BOLT: int = 512
L_FOG: int = 1024
L_SNOW_COVER: int = 2048  # on the roof and the pines
L_PUDDLES: int = 4096

# The palette (sky.py), [day, night].
SKY_COLOUR: Array[int, 2] = [sky.SKY['day'], sky.SKY['night']]
_tint = lambda name: [sky.TINTS['day'][name], sky.TINTS['night'][name]]
PALE: Array[int, 2] = _tint('pale')
MID: Array[int, 2] = _tint('mid')
DARK: Array[int, 2] = _tint('dark')
HEAVY: Array[int, 2] = _tint('heavy')
RAIN: Array[int, 2] = _tint('rain')
FOG: Array[int, 2] = _tint('fog')
SNOW_COVER: Array[int, 2] = _tint('snow_cover')
PUDDLE: Array[int, 2] = _tint('puddle')
_shade = lambda w, i: [sky.SHADES[w]['day'][i], sky.SHADES[w]['night'][i]]
SHADE_RAIN: Array[int, 2] = _shade('rain', 0)
SHADE_RAIN_OPA: Array[int, 2] = _shade('rain', 1)
SHADE_SNOW: Array[int, 2] = _shade('snow', 0)
SHADE_SNOW_OPA: Array[int, 2] = _shade('snow', 1)
SHADE_STORM: Array[int, 2] = _shade('storm', 0)
SHADE_STORM_OPA: Array[int, 2] = _shade('storm', 1)
SNOWFLAKES: int = sky.SNOWFLAKES
BOLT: int = sky.BOLT_COLOUR
OPA_FAR_CLOUD: int = sky.OPACITY['far_cloud']
OPA_FOG_CLOUD: int = sky.OPACITY['fog_cloud']
OPA_RAIN: int = sky.OPACITY['rain']
OPA_SNOW: int = sky.OPACITY['snow']

NEW_MOON: int = 947182440  # 2000-01-06 18:14 UTC, seconds since 1970
SYNODIC_MINUTES: int = round(29.530588853 * 24 * 60)  # the mean synodic month


def sky_of(state: str) -> int:
    """A Home Assistant weather state's sky."""
    for i in range(WEATHERS):
        if state == WEATHER_STATES[i]:
            return WEATHER_SKIES[i]
    return SKY_NONE


def wet(s: int) -> bool:
    """Rain, snow or a storm: the sky and the land are shaded, and Yoshi shakes when it stops."""
    return s == SKY_RAIN or s == SKY_SNOW or s == SKY_STORM


def layers(s: int, night: bool, moon_known: bool) -> int:
    """The layers that show (L_ bits). The moon goes behind the clouds on a cloudy night and is hidden by rain, snow
    and storms; the stars only on a clear or partly cloudy night; the sun by day when clear, partly cloudy or foggy,
    its halo only when clear."""
    out: int = 0
    if night and moon_known and (s == SKY_CLEAR or s == SKY_PART or s == SKY_CLOUD or s == SKY_FOG or s == SKY_NONE):
        out = out | L_MOON
    if night and (s == SKY_NONE or s == SKY_CLEAR or s == SKY_PART):
        out = out | L_STARS
    if not night and (s == SKY_CLEAR or s == SKY_PART or s == SKY_FOG):
        out = out | L_SUN
    if not night and s == SKY_CLEAR:
        out = out | L_HALO
    if s == SKY_CLOUD or wet(s):
        out = out | L_CLOUD_BACK
    if s >= SKY_PART:
        out = out | L_CLOUD_FRONT
    if s == SKY_PART or s == SKY_CLOUD:
        out = out | L_CLOUD_FAR
    if s == SKY_RAIN or s == SKY_STORM:
        out = out | L_RAIN | L_PUDDLES
    if s == SKY_SNOW:
        out = out | L_SNOW | L_SNOW_COVER
    if s == SKY_STORM:
        out = out | L_BOLT
    if s == SKY_FOG:
        out = out | L_FOG
    return out


def tod(night: bool) -> int:
    return 1 if night else 0


def cloud_back(s: int, night: bool) -> int:
    """The back clouds' colour: darker for rain, darker still for a storm."""
    if s == SKY_STORM:
        return HEAVY[tod(night)]
    if s == SKY_RAIN:
        return DARK[tod(night)]
    return MID[tod(night)]


def cloud_front(s: int, night: bool) -> int:
    if s == SKY_STORM:
        return DARK[tod(night)]
    if s == SKY_RAIN:
        return MID[tod(night)]
    return PALE[tod(night)]


def cloud_front_opa(s: int) -> int:
    """0-255: the front clouds thin out in fog."""
    return OPA_FOG_CLOUD if s == SKY_FOG else 255


def shade(s: int, night: bool) -> int:
    """The colour rain, snow and storms lay over the sky and the land."""
    if s == SKY_RAIN:
        return SHADE_RAIN[tod(night)]
    if s == SKY_SNOW:
        return SHADE_SNOW[tod(night)]
    if s == SKY_STORM:
        return SHADE_STORM[tod(night)]
    return 0


def shade_opa(s: int, night: bool) -> int:
    """0-255; 0 when the weather lays no shade."""
    if s == SKY_RAIN:
        return SHADE_RAIN_OPA[tod(night)]
    if s == SKY_SNOW:
        return SHADE_SNOW_OPA[tod(night)]
    if s == SKY_STORM:
        return SHADE_STORM_OPA[tod(night)]
    return 0


def part_sun(s: int) -> bool:
    """A smaller sun, higher, when partly cloudy (sky.SUN['part']); else the clear sun."""
    return s == SKY_PART


def moon_phase(seconds: int) -> int:
    """Tonight's moon in eighths, 0 new … 4 full … 7, from the mean synodic month. `seconds`: since NEW_MOON, which
    holds in 32 bits until 2068. In whole minutes, so every panel rounds the same way."""
    age: int = (seconds // 60) % SYNODIC_MINUTES
    return ((age * 8 + SYNODIC_MINUTES // 2) // SYNODIC_MINUTES) % 8
