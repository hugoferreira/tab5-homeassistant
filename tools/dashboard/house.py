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
KINDS = ('home', 'forecast', 'lights', 'air', 'power', 'alerts')
KEY = re.compile(r'[a-z][a-z0-9_]*\Z')
# What each pane's layout has room for (see panes.py).
# Air-quality readings the Air & Comfort cards can grade: key -> (format, measure in panes.h).
QUALITY = {'pm': ('%.1f µg/m³', 'PM25'), 'co2': ('%.0f ppm', 'CO2')}
LIMITS = {'lights.others': (0, 2), 'rooms': (1, 4), 'power.plugs': (1, 5)}


class HouseError(ValueError):
    pass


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
    keys = [item['key'] for item in node]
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
        q = _fields(item['quality'], f'{path}.quality', ('key', 'label', 'entity'))
        if q['key'] not in QUALITY:
            _fail(f'{path}.quality.key', f'{q["key"]!r} is not one of {", ".join(QUALITY)}')
        _text(q['label'], f'{path}.quality.label')
        _entity(q['entity'], f'{path}.quality.entity', 'sensor')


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


def check(house):
    _fields(house, 'top level', ('panes', 'weather', 'home', 'lights', 'purifier', 'rooms', 'power', 'alerts'))
    panes = house['panes']
    if not isinstance(panes, list) or not panes:
        _fail('panes', 'expected a list of panes')
    for i, pane in enumerate(panes):
        _fields(pane, f'panes[{i}]', ('kind', 'title'))
        if pane['kind'] not in KINDS:
            _fail(f'panes[{i}].kind', f'{pane["kind"]!r} is not one of {", ".join(KINDS)}')
        _text(pane['title'], f'panes[{i}].title')
    kinds = [p['kind'] for p in panes]
    if kinds != list(KINDS):  # the idle rotation and Home's links still assume this order (dashboard-state.yaml)
        _fail('panes', f'must be {", ".join(KINDS)} in that order for now')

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
    home = _fields(house['home'], 'home', ('room',))
    if home['room'] not in [r['key'] for r in house['rooms']]:
        _fail('home.room', f'{home["room"]!r} is not a key in rooms')

    power = _fields(house['power'], 'power', ('energy', 'cost', 'plugs'), ('currency',))
    if 'currency' in power:
        _text(power['currency'], 'power.currency')
    _entity(power['energy'], 'power.energy', 'sensor')
    _entity(power['cost'], 'power.cost', 'sensor')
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
    return house


def load(path=PATH):
    with open(path, encoding='utf-8') as f:
        return check(yaml.safe_load(f))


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
