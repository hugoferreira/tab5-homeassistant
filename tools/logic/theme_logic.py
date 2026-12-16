"""The theme's colours as the pane logic names them: an index into theme.py's palette, in its order, which is also
the firmware's `tab5_dashboard::Shade` (dashboard-theme.h). Each host turns an index into a colour of the theme it
shows: the firmware with `c()`, the Tab M8 by SHADE_NAMES. Written in the subset (subset.py).
"""
from dashboard import theme
from .subset import Array

_NAMES = list(theme.LIGHT)

SHADES: int = len(_NAMES)
SHADE_NAMES: Array[str, SHADES] = _NAMES
CANVAS: int = _NAMES.index('canvas')
SURFACE: int = _NAMES.index('surface')
INK: int = _NAMES.index('ink')
MUTED: int = _NAMES.index('muted')
SAGE: int = _NAMES.index('sage')
ACCENT: int = _NAMES.index('accent')
ACCENT_INK: int = _NAMES.index('accent_ink')
NEUTRAL: int = _NAMES.index('neutral')
DOT: int = _NAMES.index('dot')
ALERT: int = _NAMES.index('alert')
ALERT_INK: int = _NAMES.index('alert_ink')
OPEN: int = _NAMES.index('open')
OPEN_CHIP: int = _NAMES.index('open_chip')
OPEN_INK: int = _NAMES.index('open_ink')
WARM_CHIP: int = _NAMES.index('warm_chip')
WARM_INK: int = _NAMES.index('warm_ink')
OCCUPIED: int = _NAMES.index('occupied')
ROOM: int = _NAMES.index('room')
WALK: int = _NAMES.index('walk')
CHANGE: int = _NAMES.index('change')
# Past the palette: white on the accent, the same in both themes; no colour at all (a see-through fill); and the
# item's own colour, an RGB the logic gives beside it (a line's, a traffic level's).
WHITE: int = SHADES
WHITE_RGB: int = int(theme.FIXED['white'][1:], 16)
CLEAR: int = -1
OWN: int = -2
