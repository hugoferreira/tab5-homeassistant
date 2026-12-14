"""The flat's floor plan. Room edges are source-plan pixels (images/floorplan-source.jpg) snapped to shared
grid lines, so neighbouring rooms line up; px() scales them onto the card."""
from .theme import LIGHT
from .ui import box, image, muted

SCALE, ORIGIN, GUTTER, BAR = 0.75, (34, 56), 6, 10  # plan → screen, plan corner in the card, room gap, bar width
C = dict(west=160, ensuite=300, bed=410, corr_w=545, corr_e=612, bath_w=668, office_w=808, living_e=902, east=1052)
R = dict(north=318, hall_n=465, ensuite_s=575, hall_s=548, south=792)
ROOMS = [  # name, (west, north, east, south), styles, glyph, label position, extra properties
    (None, (C['corr_w'], R['north'], C['corr_e'], R['hall_s']), 'b_room_quiet', None, None, {}),  # corridor
    ('Hall', (C['bed'], R['hall_n'], C['office_w'], R['hall_s']), 'b_room_quiet', None, (14, 18), {}),
    (None, (C['corr_e'], R['north'], C['bath_w'], R['hall_n']), 'b_room_quiet', None, None, {}),  # cupboard
    ('Bathroom', (C['bath_w'], R['north'], C['office_w'], R['hall_n']), 'b_room', 'bath', (14, 10), {}),
    ('Office', (C['office_w'], R['north'], C['east'], R['hall_s']), 'b_room', 'desk', (14, 10), {}),
    ('Bedroom 1', (C['west'], R['hall_n'], C['bed'], R['south']), 'b_occupied', None, None,
     {'id': 'bedroom_tile', 'border_width': 2}),  # name at the bottom, clear of the en-suite
    ('En-suite', (C['west'], R['hall_n'], C['ensuite'], R['ensuite_s']), ['b_room', 'border_plan'], None, (14, 10),
     {'border_width': 4}),
    ('Kitchen & Living', (C['bed'], R['hall_s'], C['living_e'], R['south']), ['b_room', 'border_accent'], 'sofa',
     (14, 10), {'id': 'living_tile', 'border_width': 0}),
    ('Balcony', (C['living_e'], R['hall_s'], C['east'], R['south']), 'border_dot', 'plant', (14, 10),
     {'border_width': 2, 'bg_opa': 'TRANSP'}),
]

# The plan's widgets for each Doors & Alerts item, by key; bind_panes hands them to panes.h, which colours them.
# A contact: its wall bars and the door drawn swinging open (or None). A leak: its marker. Presence: the room.
CONTACT_MARKS = {'entrance': (['entrance_door_marker'], 'entrance_door'),
                 'office_door': (['office_door_marker'], 'office_door'),
                 'office_window': (['office_window_marker', 'office_window_marker2'], None),
                 'kitchen_window': (['kitchen_window_marker'], None)}
LEAK_MARKS = {'kitchen_leak': 'kitchen_sink_marker', 'storage_leak': 'storage_marker'}
PRESENCE_ROOMS = {'bedroom': 'bedroom', 'living': 'living'}  # presence key -> prefix of tile, glows and badge


def px(x, y):
    return ORIGIN[0] + (x - C['west']) * SCALE, ORIGIN[1] + (y - R['north']) * SCALE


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
    return [box(*leaf, 'b_open', half, id=f'{prefix}_leaf', hidden=True),
            {'arc': dict(id=f'{prefix}_swing', x=round(hx - r), y=round(hy - r), width=2 * r, height=2 * r,
                         start_angle=start, end_angle=end, value=0, min_value=0, max_value=100, adjustable=False,
                         clickable=False, hidden=True, arc_width=2, arc_opa='70%', arc_color='0x' + LIGHT['open'][1:],
                         bg_opa='TRANSP', pad_all=0, indicator={'arc_opa': 'TRANSP'},
                         knob={'bg_opa': 'TRANSP', 'pad_all': 0})}]


def leak(id, x, y):
    cx, cy = px(x, y)
    return box(round(cx - 18), round(cy - 18), 36, 36, ['b_neutral', 'border_dot'], 18,
               [image('img_mask_drop', 0, 0, 'i_dot', align='CENTER', id=f'{id}_drop')], id=id, border_width=2)


def presence(prefix, x, y):
    """Person badge, two glow rings while occupied, and the occupancy text."""
    cx, cy = (round(v) for v in px(x, y))
    glow = lambda n, r, opa: box(cx - r, cy - r, 2 * r, 2 * r, 'b_accent', r, id=f'{prefix}_glow{n}', bg_opa=opa,
                                 hidden=True)
    return [glow(1, 60, '14%'), glow(2, 38, '22%'),
            box(cx - 22, cy - 22, 44, 44, ['b_surface', 'border_dot'], 22,
                [image('img_mask_person', 0, 0, 'i_dot', align='CENTER', id=f'{prefix}_person')],
                id=f'{prefix}_badge', border_width=2, bg_opa='TRANSP'),
            muted('--', cx - 70, cy + 28, 'f16', id=f'{prefix}_presence_label', width=140, text_align='CENTER')]


def legend(x, y):
    out = []
    for name, role, text_w in [('Closed', 'b_accent', 55), ('Open', 'b_open', 42), ('Leak', 'b_alert_ink', 36),
                               ('Offline', 'b_dot', 56), ('Someone there', None, 115)]:
        out += [box(x, y + 4, 14, 14, 'b_accent', 7, bg_opa='40%') if role is None else box(x, y + 6, 18, 10, role, 5),
                muted(name, x + 26, y, 'f18')]
        x += 50 + text_w
    return out


def widgets():
    (kx, ky), (kx2, ky2) = px(424, 606), px(452, 778)  # kitchen counter
    return [
        *[room(*r) for r in ROOMS],
        box(round(kx), round(ky), round(kx2 - kx), round(ky2 - ky), 'b_neutral', 8),
        door(745, R['hall_n'], 800, R['hall_n']),        # bathroom
        door(185, R['ensuite_s'], 240, R['ensuite_s']),  # en-suite
        door(C['bed'], 478, C['bed'], 536),              # hall to bedroom 1
        sensor_bar('entrance_door_marker', 550, R['north'], 608, R['north']),
        *swing('entrance_door', (550, R['north']), (550, R['north'] + 58), 0, 90),
        sensor_bar('office_door_marker', C['office_w'], 487, C['office_w'], 540),
        *swing('office_door', (C['office_w'], 540), (C['office_w'] + 53, 540), 270, 0),
        sensor_bar('office_window_marker', C['east'], 336, C['east'], 392),
        sensor_bar('office_window_marker2', C['east'], 460, C['east'], 516),
        sensor_bar('kitchen_window_marker', 548, R['south'], 632, R['south']),
        leak('kitchen_sink_marker', 478, 700), leak('storage_marker', 640, 392),
        *presence('bedroom', 285, 650), *presence('living', 690, 660),
        *legend(34, 478),
    ]
