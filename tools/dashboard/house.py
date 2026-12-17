"""The home the panel shows, read from house.yaml at the repository root and checked before anything is generated.

Everything that names this home (panes, rooms, devices, entity IDs) comes from here; the pane layouts, the entity
mappings and the Home Assistant automation are built from HOUSE. load() fails with the path of the key at fault.
"""
import os
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PATH = Path(os.environ.get('TAB5_HOUSE', ROOT / 'house.yaml'))
MASKS = ROOT / 'images'
KINDS = ('home',)  # first, always
OPTIONAL_KINDS = ('forecast', 'lights', 'air', 'power', 'alerts', 'tube', 'journeys')  # any of them, once each, in any order
KEY = re.compile(r'[a-z][a-z0-9_]*\Z')
# What each pane's layout has room for (see panes.py).
# Air-quality readings the Air & Comfort cards can grade: key -> (format, measure in panes.h).
QUALITY = ('pm', 'co2')  # a room's air-quality measure: PM2.5 or CO2; comfort_logic grades them
LIMITS = {'lights.others': (0, 2), 'rooms': (1, 4), 'power.plugs': (1, 5), 'journeys.people': (1, 3),
          'journeys.routes': (1, 3), 'journeys.via': (0, 3), 'journeys.stretches': (1, 8)}


class HouseError(ValueError):
    pass


def noun(name):
    """A name as it reads inside a sentence: 'Server' -> 'server', '3D printer' unchanged."""
    return name[0].lower() + name[1:] if name[:2].istitle() and name[1:2].islower() else name


def _fail(path, message):
    raise HouseError(f'{PATH.name}: {path}: {message}')


def _fields(node, path, required, optional=()):
    if not isinstance(node, dict):
        _fail(path, 'expected a mapping')
    unknown = set(node) - set(required) - set(optional)
    if unknown:
        _fail(path, f'unknown key(s) {", ".join(sorted(unknown))}')
    for name in required:
        if name not in node:
            _fail(path, f'missing {name}')
    return node


def _text(node, path):
    if not isinstance(node, str) or not node:
        _fail(path, 'expected text')
    return node


def _key(node, path):
    if not isinstance(node, str) or not KEY.match(node):
        _fail(path, f'{node!r} is not a key (lower-case letters, digits and _, starting with a letter)')
    return node


def _entity(node, path, *domains):
    _text(node, path)
    domain = node.split('.', 1)[0]
    if '.' not in node or domain not in domains:
        _fail(path, f'{node!r} is not a {" or ".join(domains)} entity')
    return node


def _icon(node, path):
    _key(node, path)
    if not (MASKS / f'mask_{node}.png').exists():
        _fail(path, f'no picture images/mask_{node}.png')
    return node


def _items(node, path, check, limit=None):
    if not isinstance(node, list):
        _fail(path, 'expected a list')
    low, high = LIMITS.get(limit or path, (0, None))
    if len(node) < low or (high is not None and len(node) > high):
        _fail(path, f'{len(node)} items; the layout holds {low} to {high}')
    for i, item in enumerate(node):
        check(item, f'{path}[{i}]')
    keys = [item['key'] for item in node if isinstance(item, dict) and 'key' in item]
    dupes = {k for k in keys if keys.count(k) > 1}
    if dupes:
        _fail(path, f'repeated key(s) {", ".join(sorted(dupes))}')
    return node


def _device(domains, *optional):
    def check(item, path):
        _fields(item, path, ('key', 'name', 'entity'), ('id', *optional))
        _key(item['key'], f'{path}.key')
        if 'id' in item:
            _key(item['id'], f'{path}.id')
        _text(item['name'], f'{path}.name')
        _entity(item['entity'], f'{path}.entity', *domains)
    return check


def _room(item, path):
    _fields(item, path, ('key', 'name', 'icon', 'temperature', 'humidity'), ('quality',))
    _key(item['key'], f'{path}.key')
    _text(item['name'], f'{path}.name')
    _icon(item['icon'], f'{path}.icon')
    _entity(item['temperature'], f'{path}.temperature', 'sensor')
    _entity(item['humidity'], f'{path}.humidity', 'sensor')
    if 'quality' in item:
        q = _fields(item['quality'], f'{path}.quality', ('key', 'label', 'entity'), ('chart',))
        if q['key'] not in QUALITY:
            _fail(f'{path}.quality.key', f'{q["key"]!r} is not one of {", ".join(QUALITY)}')
        _text(q['label'], f'{path}.quality.label')
        _entity(q['entity'], f'{path}.quality.entity', 'sensor')
        if not isinstance(q.get('chart', True), bool):
            _fail(f'{path}.quality.chart', 'expected true or false')


def _plug(item, path):
    _fields(item, path, ('key', 'name', 'icon', 'power'), ('locked',))
    _key(item['key'], f'{path}.key')
    _text(item['name'], f'{path}.name')
    _icon(item['icon'], f'{path}.icon')
    _entity(item['power'], f'{path}.power', 'sensor')
    if not isinstance(item.get('locked', False), bool):
        _fail(f'{path}.locked', 'expected true or false')


def _number(node, path):
    if isinstance(node, bool) or not isinstance(node, (int, float)):
        _fail(path, 'expected a number')
    return node


SCENE_DEFAULTS = {'bedtime': '22:00', 'wake': '07:00'}
TEMPERATURE_DEFAULTS = {'cold': 20, 'ok': 25, 'hot': 30}  # °C: home.temperature, the room card's arc
CLOCK = re.compile(r'([01][0-9]|2[0-3]):([0-5][0-9])\Z')


def _temperature(home):
    """The room card's temperatures, °C: cold, ok and hot, rising (comfort_logic places the arc's colours by them).
    Fills in the defaults."""
    t = home.setdefault('temperature', {})
    _fields(t, 'home.temperature', (), tuple(TEMPERATURE_DEFAULTS))
    for name, default in TEMPERATURE_DEFAULTS.items():
        if not isinstance(t.setdefault(name, default), (int, float)) or isinstance(t[name], bool):
            _fail(f'home.temperature.{name}', f'{t[name]!r} is not a number of °C')
    if not t['cold'] < t['ok'] < t['hot']:
        _fail('home.temperature', f'expected cold < ok < hot, got {t["cold"]}, {t["ok"]}, {t["hot"]}')


def _scene(house):
    """The Home scene's household: Yoshi's hours. Fills in the defaults, and gives `bedtime` and `wake` as minutes
    after midnight (`bedtime_min`, `wake_min`). Birthdays and anniversaries are in secrets.yaml, not here."""
    scene = house.setdefault('scene', {})
    _fields(scene, 'scene', (), ('bedtime', 'wake'))
    for name, default in SCENE_DEFAULTS.items():
        value = scene.setdefault(name, default)
        m = CLOCK.match(value) if isinstance(value, str) else None
        if not m:
            _fail(f'scene.{name}', f'{value!r} is not a time of day like {default!r} (quote it)')
        scene[f'{name}_min'] = int(m[1]) * 60 + int(m[2])


def _plan(alerts):
    """The floor plan, and where each alerts item sits on it. Names of grid lines are resolved to numbers here."""
    if 'floorplan' not in alerts:
        for group in ('presence', 'contacts', 'leaks'):
            for i, item in enumerate(alerts[group]):
                if 'plan' in item:
                    _fail(f'alerts.{group}[{i}].plan', 'there is no alerts.floorplan to place it on')
        return
    fp = _fields(alerts['floorplan'], 'alerts.floorplan', ('scale', 'columns', 'rows', 'rooms'), ('fixtures', 'doors'))
    _number(fp['scale'], 'alerts.floorplan.scale')
    for axis in ('columns', 'rows'):
        lines = _fields(fp[axis], f'alerts.floorplan.{axis}', fp[axis].keys() if isinstance(fp[axis], dict) else ())
        for name, value in lines.items():
            _key(name, f'alerts.floorplan.{axis}.{name}')
            _number(value, f'alerts.floorplan.{axis}.{name}')

    def point(node, path, n=2):  # [x, y] or [x1, y1, x2, y2]: names or numbers
        if not isinstance(node, list) or len(node) != n:
            _fail(path, f'expected [{", ".join(["x", "y"] * (n // 2))}]')
        out = []
        for i, v in enumerate(node):
            lines = fp['columns'] if i % 2 == 0 else fp['rows']
            if isinstance(v, str):
                if v not in lines:
                    _fail(f'{path}[{i}]', f'{v!r} is not one of the plan\'s {"columns" if i % 2 == 0 else "rows"}')
                v = lines[v]
            out.append(_number(v, f'{path}[{i}]'))
        return out

    looks = ('quiet', 'room', 'inset', 'outdoor')
    for i, room in enumerate(fp['rooms']):
        path = f'alerts.floorplan.rooms[{i}]'
        _fields(room, path, ('box',), ('key', 'name', 'look', 'label', 'glyph'))
        room['box'] = point(room['box'], f'{path}.box', 4)
        if 'key' in room:
            _key(room['key'], f'{path}.key')
        if room.get('look', 'room') not in looks:
            _fail(f'{path}.look', f'{room["look"]!r} is not one of {", ".join(looks)}')
        if 'glyph' in room and not (MASKS / f'glyph_{_key(room["glyph"], f"{path}.glyph")}.png').exists():
            _fail(f'{path}.glyph', f'no picture images/glyph_{room["glyph"]}.png')
        label = room.get('label')
        if label is not None and label != 'bottom' and not (
                isinstance(label, list) and len(label) == 2 and all(isinstance(v, int) for v in label)):
            _fail(f'{path}.label', 'expected [x, y] or bottom')
    fp['fixtures'] = [point(f, f'alerts.floorplan.fixtures[{i}]', 4) for i, f in enumerate(fp.get('fixtures', []))]
    fp['doors'] = [point(d, f'alerts.floorplan.doors[{i}]', 4) for i, d in enumerate(fp.get('doors', []))]
    rooms = {r['key'] for r in fp['rooms'] if 'key' in r}
    for i, item in enumerate(alerts['presence']):
        if 'plan' in item:
            path = f'alerts.presence[{i}].plan'
            plan = _fields(item['plan'], path, ('room', 'at'))
            if plan['room'] not in rooms:
                _fail(f'{path}.room', f'{plan["room"]!r} is not a key in alerts.floorplan.rooms')
            plan['at'] = point(plan['at'], f'{path}.at')
    for i, item in enumerate(alerts['contacts']):
        if 'plan' in item:
            path = f'alerts.contacts[{i}].plan'
            plan = _fields(item['plan'], path, ('walls',), ('swing',))
            if not isinstance(plan['walls'], list) or not plan['walls']:
                _fail(f'{path}.walls', 'expected a list of [x1, y1, x2, y2]')
            plan['walls'] = [point(w, f'{path}.walls[{j}]', 4) for j, w in enumerate(plan['walls'])]
            if 'swing' in plan:
                swing = _fields(plan['swing'], f'{path}.swing', ('hinge', 'leaf', 'arc'))
                swing['hinge'] = point(swing['hinge'], f'{path}.swing.hinge')
                swing['leaf'] = point(swing['leaf'], f'{path}.swing.leaf')
                if not (isinstance(swing['arc'], list) and len(swing['arc']) == 2):
                    _fail(f'{path}.swing.arc', 'expected [start angle, end angle]')
    for i, item in enumerate(alerts['leaks']):
        if 'plan' in item:
            plan = _fields(item['plan'], f'alerts.leaks[{i}].plan', ('at',))
            plan['at'] = point(plan['at'], f'alerts.leaks[{i}].plan.at')


TUBE_MAP = (776, 520)  # the map card (panes.py: tube)
TUBE_CARDS = (1, 8)    # the pager's dots fit eight
DIRECTIONS = {'WE': 'WE', 'NS': 'NS'}
SHADES = ('neutral', 'sage')


def _tube(tube):
    """The Tube pane: lines, stops, cards and the schematic. Map points are checked against their line's path, and
    each station gets `s`, its distance along the path (what the firmware places trains with)."""
    _fields(tube, 'tube', ('lines', 'stops', 'cards', 'map'), ('when',))
    if 'when' in tube:
        _entity(tube['when'], 'tube.when', 'zone', 'binary_sensor', 'input_boolean', 'person', 'group')

    def line(item, path):
        _fields(item, path, ('key', 'name', 'colour', 'axis'), ('twin', 'directions'))
        _key(item['key'], f'{path}.key')
        _text(item['name'], f'{path}.name')
        if not isinstance(item['colour'], int) or not 0 <= item['colour'] <= 0xFFFFFF:
            _fail(f'{path}.colour', 'expected a colour such as 0xDC241F')
        if item['axis'] not in DIRECTIONS:
            _fail(f'{path}.axis', 'expected WE or NS')
        if not isinstance(item.get('twin', False), bool):
            _fail(f'{path}.twin', 'expected true or false')
        dirs = _fields(item.get('directions', {}), f'{path}.directions', (), ('inbound', 'outbound'))
        for k, v in dirs.items():
            if v not in item['axis']:
                _fail(f'{path}.directions.{k}', f'expected one of {", ".join(item["axis"])}')
    _items(tube['lines'], 'tube.lines', line)
    lines = {item['key']: item for item in tube['lines']}

    def stop(item, path):
        _fields(item, path, ('key', 'name', 'naptan', 'lines', 'walk'), ('short', 'ends', 'departure_board', 'journeys'))
        _key(item['key'], f'{path}.key')
        _text(item['name'], f'{path}.name')
        _text(item.get('short', item['name']), f'{path}.short')
        if not re.fullmatch(r'[0-9A-Z]+', str(item['naptan'])):
            _fail(f'{path}.naptan', f'{item["naptan"]!r} is not a TfL stop id such as 940GZZLUSTD')
        if not isinstance(item['lines'], list) or not item['lines']:
            _fail(f'{path}.lines', 'expected a list of line keys')
        for i, key in enumerate(item['lines']):
            if key not in lines:
                _fail(f'{path}.lines[{i}]', f'{key!r} is not a key in tube.lines')
        if isinstance(item['walk'], bool) or not isinstance(item['walk'], int) or not 0 <= item['walk'] <= 60:
            _fail(f'{path}.walk', 'expected whole minutes, 0 to 60')
        for key, d in _fields(item.get('ends', {}), f'{path}.ends', (), item['lines']).items():
            if d not in lines[key]['axis']:
                _fail(f'{path}.ends.{key}', f'expected one of {", ".join(lines[key]["axis"])}')
        journeys = _fields(item.get('journeys', {}), f'{path}.journeys', (), item.get('ends', {}))
        for key, target in journeys.items():
            if (not str(item['naptan']).startswith('940GZZLU') or not isinstance(target, str)
                    or not re.fullmatch(r'940GZZLU[A-Z0-9]+', target) or target == item['naptan']):
                _fail(f'{path}.journeys.{key}', 'expected two different London Underground stop ids')
        if 'departure_board' in item:
            if len(item['lines']) != 1 or journeys:
                _fail(f'{path}.departure_board', 'expected one line and no Journey Planner lookup')
            axis = lines[item['lines'][0]]['axis']
            board = _fields(item['departure_board'], f'{path}.departure_board', ('platforms', 'destinations'))
            for field, mapping in board.items():
                if not isinstance(mapping, dict):
                    _fail(f'{path}.departure_board.{field}', 'expected a mapping to directions')
                for name, direction in mapping.items():
                    _text(name, f'{path}.departure_board.{field}')
                    if direction not in tuple(axis):
                        _fail(f'{path}.departure_board.{field}.{name}', f'expected one of {", ".join(axis)}')
    _items(tube['stops'], 'tube.stops', stop)
    stops = {item['key']: item for item in tube['stops']}

    cards = tube['cards']
    if not isinstance(cards, list) or not TUBE_CARDS[0] <= len(cards) <= TUBE_CARDS[1]:
        _fail('tube.cards', f'expected {TUBE_CARDS[0]} to {TUBE_CARDS[1]} cards')
    for i, item in enumerate(cards):
        path = f'tube.cards[{i}]'
        _fields(item, path, ('line', 'stop', 'direction'))
        if item['line'] not in lines:
            _fail(f'{path}.line', f'{item["line"]!r} is not a key in tube.lines')
        if item['stop'] not in stops or item['line'] not in stops[item['stop']]['lines']:
            _fail(f'{path}.stop', f'{item["stop"]!r} is not a stop in tube.stops that serves {item["line"]}')
        if item['direction'] not in lines[item['line']]['axis']:
            _fail(f'{path}.direction', f'expected one of {", ".join(lines[item["line"]]["axis"])}')

    m = _fields(tube['map'], 'tube.map', ('lines', 'interchanges'), ('areas',))
    w, h = TUBE_MAP

    def xy(node, path, n=2):
        if not isinstance(node, list) or len(node) != n or not all(
                isinstance(v, (int, float)) and not isinstance(v, bool) for v in node):
            _fail(path, f'expected {n} numbers')
        return node

    def label(node, path):
        if not (isinstance(node, list) and len(node) == 3 and node[2] in ('left', 'centre', 'right')):
            _fail(path, 'expected [x, y, left|centre|right]')
        xy(node[:2], path)

    for i, area in enumerate(m.get('areas', [])):
        path = f'tube.map.areas[{i}]'
        _fields(area, path, ('at', 'r', 'shade'))
        xy(area['at'], f'{path}.at')
        _number(area['r'], f'{path}.r')
        if area['shade'] not in SHADES:
            _fail(f'{path}.shade', f'expected one of {", ".join(SHADES)}')
    drawn = _fields(m['lines'], 'tube.map.lines', (), lines)
    for key, ml in drawn.items():
        path = f'tube.map.lines.{key}'
        _fields(ml, path, ('path', 'stations'), ('notes',))
        if not isinstance(ml['path'], list) or len(ml['path']) < 2:
            _fail(f'{path}.path', 'expected two or more [x, y]')
        pts = [xy(p, f'{path}.path[{j}]') for j, p in enumerate(ml['path'])]
        for j, st in enumerate(ml['stations']):
            sp = f'{path}.stations[{j}]'
            _fields(st, sp, ('name', 'at'), ('tick', 'label'))
            _text(st['name'], f'{sp}.name')
            x, y = xy(st['at'], f'{sp}.at')
            if not (0 <= x <= w and 0 <= y <= h):
                _fail(f'{sp}.at', f'outside the {w} x {h} map')
            st['s'] = _along(pts, x, y, f'{sp}.at')
            if 'tick' in st:
                xy(st['tick'], f'{sp}.tick')
            if 'label' in st:
                label(st['label'], f'{sp}.label')
        for j, note in enumerate(ml.get('notes', [])):
            if not (isinstance(note, list) and len(note) == 4 and isinstance(note[0], str)):
                _fail(f'{path}.notes[{j}]', 'expected [text, x, y, left|centre|right]')
            label(note[1:], f'{path}.notes[{j}]')
    for i, ic in enumerate(m['interchanges']):
        path = f'tube.map.interchanges[{i}]'
        _fields(ic, path, ('name', 'label'), ('box', 'circle', 'main'))
        _text(ic['name'], f'{path}.name')
        if ('box' in ic) == ('circle' in ic):
            _fail(path, 'expected one of box or circle')
        xy(ic['box'], f'{path}.box', 4) if 'box' in ic else xy(ic['circle'], f'{path}.circle', 3)
        label(ic['label'], f'{path}.label')
    for i, item in enumerate(cards):
        if item['line'] in drawn and stops[item['stop']]['name'] not in [s['name'] for s in drawn[item['line']]['stations']]:
            _fail(f'tube.cards[{i}]', f'{stops[item["stop"]]["name"]!r} is not a station of {item["line"]} on the map')


def _along(points, x, y, path):
    """Distance along the polyline to the point nearest (x, y), which must lie on it (within 2 px)."""
    best, s0 = None, 0.0
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        dx, dy = bx - ax, by - ay
        length = (dx * dx + dy * dy) ** 0.5
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (length * length))) if length else 0.0
        d = ((ax + t * dx - x) ** 2 + (ay + t * dy - y) ** 2) ** 0.5
        if best is None or d < best[0]:
            best = (d, s0 + t * length)
        s0 += length
    if best[0] > 2:
        _fail(path, f'{x}, {y} is {best[0]:.0f} px off the line\'s path')
    return round(best[1], 1)


NAPTAN = re.compile(r'[0-9]{3}[0-9A-Z]+\Z')


def _line(item, path):
    _fields(item, path, ('key', 'name', 'colour'), ('axis', 'twin', 'directions'))
    if not isinstance(item['key'], str) or not re.fullmatch(r'[a-z0-9-]+', item['key']):
        _fail(f'{path}.key', f"{item['key']!r} is not a TfL line id (lower-case letters, digits and -)")
    _text(item['name'], f'{path}.name')
    if isinstance(item['colour'], bool) or not isinstance(item['colour'], int) or not 0 <= item['colour'] <= 0xFFFFFF:
        _fail(f'{path}.colour', 'expected a colour such as 0xDC241F')


def _journeys(journeys, tube):
    """The Journeys pane: people, each with transit routes or a drive. Fills in `home_after_min` (minutes after
    midnight) and `lines`: the Tube pane's lines and this section's own, for the route's colours and names."""
    _fields(journeys, 'journeys', ('people',), ('when', 'home_after', 'lines'))
    if 'when' in journeys:
        _entity(journeys['when'], 'journeys.when', 'zone', 'binary_sensor', 'input_boolean', 'person', 'group')
    value = journeys.setdefault('home_after', '12:00')
    m = CLOCK.match(value) if isinstance(value, str) else None
    if not m:
        _fail('journeys.home_after', f'{value!r} is not a time of day like \'12:00\' (quote it)')
    journeys['home_after_min'] = int(m[1]) * 60 + int(m[2])
    own = journeys.get('lines', [])
    if not isinstance(own, list):
        _fail('journeys.lines', 'expected a list')
    for i, item in enumerate(own):
        _line(item, f'journeys.lines[{i}]')
    lines = {item['key']: item for item in (tube or {}).get('lines', [])}
    for item in own:
        if item['key'] in lines:
            _fail('journeys.lines', f"{item['key']!r} is already in tube.lines")
        lines[item['key']] = item
    journeys['all_lines'] = list(lines.values())

    def transit(item, path):
        _fields(item, path, (), ('routes', 'via'))
        routes = item.setdefault('routes', LIMITS['journeys.routes'][1])
        low, high = LIMITS['journeys.routes']
        if isinstance(routes, bool) or not isinstance(routes, int) or not low <= routes <= high:
            _fail(f'{path}.routes', f'expected a whole number from {low} to {high}')

        _count(item.setdefault('via', 0), f'{path}.via', 'journeys.via')

    def drive(item, path):
        _fields(item, path, ('stretches',))
        _count(item['stretches'], f'{path}.stretches', 'journeys.stretches')

    def _count(value, path, limit):
        low, high = LIMITS[limit]
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            _fail(path, f'expected a whole number from {low} to {high}')

    def person(item, path):
        _fields(item, path, ('key', 'name'), ('transit', 'drive'))
        _key(item['key'], f'{path}.key')
        _text(item['name'], f'{path}.name')
        if ('transit' in item) == ('drive' in item):
            _fail(path, 'expected either transit or drive')
        if 'transit' in item:
            transit(item['transit'], f'{path}.transit')
        else:
            drive(item['drive'], f'{path}.drive')

    _items(journeys['people'], 'journeys.people', person)


def check(house):
    _fields(house, 'top level', ('panes', 'weather', 'home', 'lights', 'purifier', 'rooms', 'power', 'alerts'),
            ('tube', 'journeys', 'timezone', 'scene', 'android_panels', 'photos'))
    if 'timezone' in house and not re.fullmatch(r'[A-Za-z_]+(/[A-Za-z0-9_+-]+)*', str(house['timezone'])):
        _fail('timezone', f'{house["timezone"]!r} is not a time zone name such as Europe/London')
    panes = house['panes']
    if not isinstance(panes, list) or not panes:
        _fail('panes', 'expected a list of panes')
    for i, pane in enumerate(panes):
        _fields(pane, f'panes[{i}]', ('kind', 'title'))
        if pane['kind'] not in KINDS + OPTIONAL_KINDS:
            _fail(f'panes[{i}].kind', f'{pane["kind"]!r} is not one of {", ".join(KINDS + OPTIONAL_KINDS)}')
        _text(pane['title'], f'panes[{i}].title')
    kinds = [p['kind'] for p in panes]
    if kinds[0] != 'home' or len(set(kinds)) != len(kinds):
        _fail('panes', 'home first, then each other kind at most once')
    if ('tube' in kinds) != ('tube' in house):
        _fail('tube' if 'tube' in house else 'panes', 'the tube pane and the tube section go together')
    if ('journeys' in kinds) != ('journeys' in house):
        _fail('journeys' if 'journeys' in house else 'panes', 'the journeys pane and the journeys section go together')

    _entity(house['weather'], 'weather', 'weather')

    lights = _fields(house['lights'], 'lights', ('main', 'others', 'media'))
    _device(('light',))(lights['main'], 'lights.main')
    _items(lights['others'], 'lights.others', _device(('light',)))
    media = _fields(lights['media'], 'lights.media', ('name', 'entity'))
    _text(media['name'], 'lights.media.name')
    _entity(media['entity'], 'lights.media.entity', 'media_player')

    purifier = _fields(house['purifier'], 'purifier', ('name', 'caption', 'entity'))
    _text(purifier['name'], 'purifier.name')
    _text(purifier['caption'], 'purifier.caption')
    _entity(purifier['entity'], 'purifier.entity', 'fan')

    _items(house['rooms'], 'rooms', _room)
    home = _fields(house['home'], 'home', ('room',), ('wake', 'temperature'))
    if home['room'] not in [r['key'] for r in house['rooms']]:
        _fail('home.room', f'{home["room"]!r} is not a key in rooms')
    _temperature(home)

    # Today's energy and cost sensors are named in Home Assistant's secrets.yaml (entities.SECRET_SOURCES): a
    # meter's entity ID holds its serial number and supply number.
    power = _fields(house['power'], 'power', ('plugs',), ('currency',))
    if 'currency' in power:
        _text(power['currency'], 'power.currency')
    _items(power['plugs'], 'power.plugs', _plug)
    if sum(p.get('locked', False) for p in power['plugs']) > 1:
        _fail('power.plugs', 'at most one plug can be locked')

    alerts = _fields(house['alerts'], 'alerts', ('presence', 'contacts', 'leaks', 'batteries'), ('floorplan',))
    _items(alerts['presence'], 'alerts.presence', _device(('binary_sensor',), 'plan'))
    _items(alerts['contacts'], 'alerts.contacts', _device(('binary_sensor',), 'banner', 'plan'))
    _items(alerts['leaks'], 'alerts.leaks', _device(('binary_sensor',), 'banner', 'offline', 'plan'))
    _items(alerts['batteries'], 'alerts.batteries', _device(('sensor',), 'banner', 'low'))
    for group in ('contacts', 'leaks', 'batteries'):
        for i, item in enumerate(alerts[group]):
            for name in ('banner', 'offline'):
                if name in item:
                    _text(item[name], f'alerts.{group}[{i}].{name}')
            if 'low' in item and not isinstance(item['low'], (int, float)):
                _fail(f'alerts.{group}[{i}].low', 'expected a number')
    _plan(alerts)
    presence = [item['key'] for item in alerts['presence']]
    if not isinstance(home.get('wake', []), list):
        _fail('home.wake', 'expected a list of alerts.presence keys')
    for i, key in enumerate(home.get('wake', [])):
        if key not in presence:
            _fail(f'home.wake[{i}]', f'{key!r} is not a key in alerts.presence')
    if 'tube' in house:
        _tube(house['tube'])
    if 'journeys' in house:
        _journeys(house['journeys'], house.get('tube'))
    _scene(house)
    if 'android_panels' in house:
        _android_panels(house['android_panels'])
    if 'photos' in house:
        _photos(house['photos'])
    return house


# How long a photo shows, the choices each Android panel offers (Status, Home Assistant); photos.every_s is the default.
PHOTO_EVERY_S = (10, 30, 60, 300)


def _photos(photos):
    _fields(photos, 'photos', ('folder',), ('every_s',))
    folder = str(photos['folder'])
    if not folder or folder.startswith('/') or '..' in folder.split('/') or folder.endswith('/'):
        _fail('photos.folder', f'{folder!r} is not a folder of Home Assistant\'s media, its media_dirs key first, such '
              'as local/Photos')
    every = photos.get('every_s', 30)
    if isinstance(every, bool) or every not in PHOTO_EVERY_S:
        _fail('photos.every_s', f'{every!r} is not one of the panels\' choices, {", ".join(map(str, PHOTO_EVERY_S))} s')


def _android_panels(panels):
    if not isinstance(panels, list) or not panels:
        _fail('android_panels', 'a list of panels, or leave it out')
    seen = {}
    for i, panel in enumerate(panels):
        where = f'android_panels[{i}]'
        if not isinstance(panel, dict):
            _fail(where, 'a mapping')
        _fields(panel, where, ('key', 'node', 'name', 'entity_prefix', 'board', 'model'))
        if not re.fullmatch(r'[a-z0-9]+', str(panel['key'])):
            _fail(f'{where}.key', f'{panel["key"]!r} is not a key (lower case letters and digits)')
        if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', str(panel['node'])):
            _fail(f'{where}.node', f'{panel["node"]!r} is not an ESPHome node name (lower case letters, digits and -)')
        _text(panel['name'], f'{where}.name')
        if not re.fullmatch(r'[a-z0-9_]+', str(panel['entity_prefix'])):
            _fail(f'{where}.entity_prefix', f'{panel["entity_prefix"]!r} is not an entity id prefix (lower case '
                  'letters, digits and _)')
        _text(panel['board'], f'{where}.board')
        if not re.fullmatch(r'[^.\s][^.]*\.[^.]+', str(panel['model'])):
            _fail(f'{where}.model', f'{panel["model"]!r} is not "maker.model", as ESPHome names a project')
        for field in ('key', 'node', 'entity_prefix'):
            if (field, panel[field]) in seen:
                _fail(f'{where}.{field}', f'{panel[field]!r} is also {seen[field, panel[field]]}\'s')
            seen[field, panel[field]] = where


def load(path=PATH):
    with open(path, encoding='utf-8') as f:
        return check(yaml.safe_load(f))


def shows(kind):
    """Whether the home has a pane of this kind."""
    return any(p['kind'] == kind for p in HOUSE['panes'])


def wid(item):
    """The stem of an item's widget IDs."""
    return item.get('id', item['key'])


def banner(item, group):
    """What the Home banner says for an alerts item (None: contacts without one never show)."""
    if group == 'contacts':
        return item.get('banner')
    if group == 'leaks':
        return item.get('banner', f"Water detected: {item['name']}")
    return item.get('banner', f"{item['name']} battery low")


HOUSE = load()


def android_panels():
    """The Android panels' ESPHome devices (android_panels: key, node, name, entity_prefix, board, model), in
    house.yaml's order; none for a home without any."""
    return HOUSE.get('android_panels', [])


def android_panel(key):
    """The Android panel `key`, for its build."""
    found = [p for p in android_panels() if p['key'] == key]
    if not found:
        raise HouseError(f'house.yaml: android_panels: no panel {key!r} (there are '
                         f"{', '.join(p['key'] for p in android_panels()) or 'none'})")
    return found[0]


def wake_presence():
    """The presence sensors whose clear-to-occupied change wakes the Tab M8's screen (home.wake), in alerts order."""
    keys = HOUSE['home'].get('wake', [])
    return [item['entity'] for item in HOUSE['alerts']['presence'] if item['key'] in keys]
