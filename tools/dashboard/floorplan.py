"""The floor plan on Doors & Alerts, from house.yaml's alerts.floorplan. Coordinates are pixels of the plan it was
traced from, with room edges on shared grid lines so that neighbouring rooms line up; px() scales them onto the
card. Each alerts item with a `plan` adds its markers, which panes.h colours (marker_ids)."""
from .house import HOUSE, wid
from .theme import LIGHT
from .ui import box, image, muted

PLAN = HOUSE['alerts'].get('floorplan')
ORIGIN, GUTTER, BAR, LEGEND_Y = (34, 56), 6, 10, 478  # plan corner in the card, room gap, bar width, legend's top
# A room's look: its styles and extra properties.
LOOKS = {'quiet': ('b_room_quiet', {}), 'room': ('b_room', {}),
         'inset': (['b_room', 'border_plan'], {'border_width': 4}),
         'outdoor': ('border_dot', {'border_width': 2, 'bg_opa': 'TRANSP'})}
LIT = ['b_room', 'border_accent']  # a room with a presence sensor; panes.h repaints it as occupancy changes


def marker_ids(group, item):
    """The plan widgets panes.h drives for an alerts item, or None when it is not on the plan.
    contacts: (wall bars, door prefix or None); leaks: marker; presence: prefix of its room tile, glows and badge."""
    if PLAN is None or 'plan' not in item:
        return None
    w = wid(item)
    if group == 'contacts':
        bars = [f'{w}_marker' + (str(i + 1) if i else '') for i in range(len(item['plan']['walls']))]
        return bars, (w if 'swing' in item['plan'] else None)
    return f'{w}_marker' if group == 'leaks' else w


def px(x, y):
    return (ORIGIN[0] + (x - min(PLAN['columns'].values())) * PLAN['scale'],
            ORIGIN[1] + (y - min(PLAN['rows'].values())) * PLAN['scale'])


def room(name, edges, styles, glyph, at, extra):
    (a, b), (c, d), g = px(*edges[:2]), px(*edges[2:]), GUTTER / 2
    kids = [muted(name, *at, 'f18') if at else muted(name, 14, -10, 'f18', align='BOTTOM_LEFT')] if name else []
    kids += [image(f'img_glyph_{glyph}', -12, -10, 'i_dot', align='BOTTOM_RIGHT')] if glyph else []
    return box(round(a + g), round(b + g), round(c - a - GUTTER), round(d - b - GUTTER), styles, 12, kids, **extra)


def bar(x1, y1, x2, y2, styles, **kw):
    """A BAR-wide bar centred on the wall line from (x1, y1) to (x2, y2)."""
    (a, b), (c, d) = px(x1, y1), px(x2, y2)
    geometry = (round(a), round(b - BAR / 2), round(c - a), BAR) if abs(d - b) < 1 else \
        (round(a - BAR / 2), round(b), BAR, round(d - b))
    return box(*geometry, styles, BAR // 2 + 1, **kw, border_width=3)


sensor_bar = lambda id, *line: bar(*line, ['b_dot', 'border_plan'], id=id)  # coloured by the firmware
door = lambda *line: bar(*line, ['b_accent', 'border_plan'])                 # no sensor: always closed green


def swing(prefix, hinge, leaf_to, start, end):
    """An open door (hidden while closed): the leaf at right angles to the wall and its quarter-circle swing."""
    (hx, hy), (lx, ly) = px(*hinge), px(*leaf_to)
    r, half = round(max(abs(lx - hx), abs(ly - hy))), BAR // 2
    leaf = (round(min(hx, lx)), round(hy - half), r, BAR) if abs(ly - hy) < 1 else \
        (round(hx - half), round(min(hy, ly)), BAR, r)
    n = door_ids(prefix)
    return [box(*leaf, 'b_open', half, id=n['leaf'], hidden=True),
            {'arc': dict(id=n['swing'], x=round(hx - r), y=round(hy - r), width=2 * r, height=2 * r,
                         start_angle=start, end_angle=end, value=0, min_value=0, max_value=100, adjustable=False,
                         clickable=False, hidden=True, arc_width=2, arc_opa='70%', arc_color='0x' + LIGHT['open'][1:],
                         bg_opa='TRANSP', pad_all=0, indicator={'arc_opa': 'TRANSP'},
                         knob={'bg_opa': 'TRANSP', 'pad_all': 0})}]


def leak(id, x, y):
    cx, cy = px(x, y)
    return box(round(cx - 18), round(cy - 18), 36, 36, ['b_neutral', 'border_dot'], 18,
               [image('img_mask_drop', 0, 0, 'i_dot', align='CENTER', id=leak_ids(id)['drop'])], id=id, border_width=2)


def presence(prefix, x, y):
    """Person badge, two glow rings while occupied, and the occupancy text."""
    cx, cy = (round(v) for v in px(x, y))
    n = presence_ids(prefix)
    glow = lambda k, r, opa: box(cx - r, cy - r, 2 * r, 2 * r, 'b_accent', r, id=n[f'glow{k}'], bg_opa=opa,
                                 hidden=True)
    return [glow(1, 60, '14%'), glow(2, 38, '22%'),
            box(cx - 22, cy - 22, 44, 44, ['b_surface', 'border_dot'], 22,
                [image('img_mask_person', 0, 0, 'i_dot', align='CENTER', id=n['person'])],
                id=n['badge'], border_width=2, bg_opa='TRANSP'),
            muted('--', cx - 70, cy + 28, 'f16', id=n['label'], width=140, text_align='CENTER')]


def legend(x, y):
    out = []
    for name, role, text_w in [('Closed', 'b_accent', 55), ('Open', 'b_open', 42), ('Leak', 'b_alert_ink', 36),
                               ('Offline', 'b_dot', 56), ('Someone there', None, 115)]:
        out += [box(x, y + 4, 14, 14, 'b_accent', 7, bg_opa='40%') if role is None else box(x, y + 6, 18, 10, role, 5),
                muted(name, x + 26, y, 'f18')]
        x += 50 + text_w
    return out


# The plan widgets' ids, one source for the drawing below, panes.h's binding (firmware.py) and the Tab M8 (export.py).
def door_ids(prefix):
    return dict(leaf=f'{prefix}_leaf', swing=f'{prefix}_swing')


def leak_ids(marker):
    return dict(marker=marker, drop=f'{marker}_drop')


def presence_ids(prefix):
    return dict(tile=f'{prefix}_tile', glow1=f'{prefix}_glow1', glow2=f'{prefix}_glow2', badge=f'{prefix}_badge',
                person=f'{prefix}_person', label=f'{prefix}_presence_label')


def plan_ids(group, item):
    """An alerts item's plan widgets by role, or None when it is not on the plan. contacts: its wall bars, and the
    door's leaf and swing (None for a window)."""
    found = marker_ids(group, item)
    if found is None:
        return None
    if group == 'contacts':
        bars, door_prefix = found
        return dict(bars=bars, **(door_ids(door_prefix) if door_prefix else dict(leaf=None, swing=None)))
    return leak_ids(found) if group == 'leaks' else presence_ids(found)


def widgets():
    a = HOUSE['alerts']
    lit = {p['plan']['room']: wid(p) for p in a['presence'] if 'plan' in p}
    rooms = []
    for r in PLAN['rooms']:
        styles, extra = LOOKS[r.get('look', 'room')]
        if r.get('key') in lit:
            styles, extra = LIT, {'id': presence_ids(lit[r['key']])['tile'], 'border_width': 0}
        at = None if r.get('label') == 'bottom' else tuple(r.get('label', (14, 10)))
        styles = list(styles) if isinstance(styles, list) else styles  # a shared list would become a YAML alias
        rooms.append(room(r.get('name'), r['box'], styles, r.get('glyph'), at, dict(extra)))
    fixtures = []
    for x1, y1, x2, y2 in PLAN['fixtures']:
        (kx, ky), (kx2, ky2) = px(x1, y1), px(x2, y2)
        fixtures.append(box(round(kx), round(ky), round(kx2 - kx), round(ky2 - ky), 'b_neutral', 8))
    sensors = []
    for c in a['contacts']:
        if marker_ids('contacts', c):
            bars, door_prefix = marker_ids('contacts', c)
            sensors += [sensor_bar(bar_id, *line) for bar_id, line in zip(bars, c['plan']['walls'])]
            if door_prefix:
                sw = c['plan']['swing']
                sensors += swing(door_prefix, sw['hinge'], sw['leaf'], *sw['arc'])
    sensors += [leak(marker_ids('leaks', k), *k['plan']['at']) for k in a['leaks'] if marker_ids('leaks', k)]
    for p in a['presence']:
        if marker_ids('presence', p):
            sensors += presence(marker_ids('presence', p), *p['plan']['at'])
    return [*rooms, *fixtures, *[door(*d) for d in PLAN['doors']], *sensors, *legend(ORIGIN[0], LEGEND_Y)]
