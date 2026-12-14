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

    alerts = _fields(house['alerts'], 'alerts', ('presence', 'contacts', 'leaks', 'batteries'))
    _items(alerts['presence'], 'alerts.presence', _device(('binary_sensor',)))
    _items(alerts['contacts'], 'alerts.contacts', _device(('binary_sensor',), 'banner'))
    _items(alerts['leaks'], 'alerts.leaks', _device(('binary_sensor',), 'banner', 'offline'))
    _items(alerts['batteries'], 'alerts.batteries', _device(('sensor',), 'banner', 'low'))
    for group in ('contacts', 'leaks', 'batteries'):
        for i, item in enumerate(alerts[group]):
            for name in ('banner', 'offline'):
                if name in item:
                    _text(item[name], f'alerts.{group}[{i}].{name}')
            if 'low' in item and not isinstance(item['low'], (int, float)):
                _fail(f'alerts.{group}[{i}].low', 'expected a number')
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
