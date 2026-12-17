"""house.py accepts the example home and names the first problem in a broken one."""
import copy

import pytest
import yaml

from conftest import ROOT
from dashboard import house


@pytest.fixture
def example():
    with open(ROOT / 'house.example.yaml', encoding='utf-8') as f:
        return yaml.safe_load(f)


def test_both_homes_load(example):
    house.check(copy.deepcopy(example))
    house.load(ROOT / 'house.yaml')


@pytest.mark.parametrize('break_it, where', [
    (lambda h: h.pop('weather'), 'weather'),
    (lambda h: h['panes'].reverse(), 'panes'),
    (lambda h: h.__setitem__('weather', 'sensor.outside'), 'weather'),
    (lambda h: h['home'].__setitem__('room', 'attic'), 'home.room'),
    (lambda h: h['home'].__setitem__('wake', ['attic']), 'home.wake'),
    (lambda h: h['home'].__setitem__('temperature', {'cold': 22, 'ok': 21}), r'home\.temperature'),
    (lambda h: h['home'].__setitem__('temperature', {'hot': 'warm'}), r'home\.temperature\.hot'),
    (lambda h: h['home'].__setitem__('temperature', {'warm': 25}), r'home\.temperature'),
    (lambda h: [p.__setitem__('locked', True) for p in h['power']['plugs']], 'power.plugs'),
    (lambda h: h['panes'].append({'kind': 'tube', 'title': 'Tube'}), 'panes'),
    (lambda h: h['panes'].append({'kind': 'power', 'title': 'Again'}), 'panes'),
    (lambda h: h.__setitem__('timezone', 'London time'), 'timezone'),
    (lambda h: h['panes'].append({'kind': 'journeys', 'title': 'Journeys'}), 'panes'),
    (lambda h: h['android_panels'][0].__setitem__('node', 'Tab M8'), r'android_panels\[0\]\.node'),
    (lambda h: h['android_panels'][0].__setitem__('entity_prefix', 'living-room'), r'android_panels\[0\]\.entity_prefix'),
    (lambda h: h['android_panels'][0].pop('name'), r'android_panels\[0\]'),
    (lambda h: h['android_panels'][0].__setitem__('model', 'Tab M8'), r'android_panels\[0\]\.model'),
    (lambda h: h['photos'].__setitem__('folder', '/media/x'), r'photos\.folder'),
    (lambda h: h['photos'].__setitem__('every_s', 2), r'photos\.every_s'),
    (lambda h: h['android_panels'].append(dict(h['android_panels'][0])), r'android_panels\[\d\]\.key'),
])
def test_broken_homes_name_the_problem(example, break_it, where):
    break_it(example)
    with pytest.raises(house.HouseError, match=where):
        house.check(example)


@pytest.mark.parametrize('kinds', [['home'], ['home', 'alerts', 'forecast'], ['home', 'power', 'lights', 'air']])
def test_panes_can_be_left_out_or_reordered(example, kinds):
    titles = {p['kind']: p['title'] for p in example['panes']}
    example['panes'] = [{'kind': k, 'title': titles[k]} for k in kinds]
    house.check(example)


def journeys(example):
    example['panes'].append({'kind': 'journeys', 'title': 'Journeys'})
    example['journeys'] = {'people': [
        {'key': 'ana', 'name': 'Ana', 'transit': {'routes': 2, 'via': 1}},
        {'key': 'rui', 'name': 'Rui', 'drive': {'stretches': 2}},
    ]}
    return example


def test_journeys_load_and_fill_in(example):
    checked = house.check(journeys(example))['journeys']
    assert checked['home_after_min'] == 720
    assert checked['all_lines'] == []


@pytest.mark.parametrize('break_it, where', [
    (lambda j: j['people'][0].__setitem__('drive', []), r'people\[0\]'),
    (lambda j: j['people'][0]['transit'].__setitem__('via', ['940GZZLUBNK']), r'transit\.via'),
    (lambda j: j['people'][0]['transit'].__setitem__('routes', 4), r'transit\.routes'),
    (lambda j: j['people'][0]['transit'].__setitem__('via', 4), r'transit\.via'),
    (lambda j: j['people'][1].__setitem__('drive', {'stretches': 0}), r'drive\.stretches'),
    (lambda j: j['people'][1].__setitem__('drive', [{'name': 'A12', 'at': [51.5, 0.04]}]), r'people\[1\]\.drive'),
    (lambda j: j.__setitem__('home_after', '12'), 'home_after'),
    (lambda j: j.__setitem__('lines', [{'key': 'District', 'name': 'District', 'colour': 0x007D32}]), r'lines\[0\]\.key'),
])
def test_broken_journeys_name_the_problem(example, break_it, where):
    example = journeys(example)
    break_it(example['journeys'])
    with pytest.raises(house.HouseError, match=where):
        house.check(example)


def test_no_places_in_the_repository():
    """The repository is public: where people live, work and travel (coordinates) stays in Home Assistant's
    secrets.yaml. house.yaml and every generated file must hold none."""
    import re
    from conftest import ROOT
    point = re.compile(r'-?\d{1,2}\.\d{3,}\s*,\s*-?\d{1,3}\.\d{3,}')
    files = [ROOT / 'house.yaml', ROOT / 'house.example.yaml', *(ROOT / 'generated').rglob('*.yaml'),
             *(ROOT / 'packages').rglob('*.yaml')]
    found = [f'{f.relative_to(ROOT)}: {m[0]}' for f in files for m in point.finditer(f.read_text())]
    assert not found


def test_no_meter_numbers_in_the_repository():
    """An energy meter's entity ID holds its serial and supply numbers (MPAN, 13 digits); Home Assistant's
    secrets.yaml names it (entities.SECRET_SOURCES). house.yaml and every generated file must hold none."""
    import re
    from conftest import ROOT
    number = re.compile(r'\b[a-z_]+\.\w*?\d{10,}\w*')
    files = [ROOT / 'house.yaml', ROOT / 'house.example.yaml', *(ROOT / 'generated').rglob('*.yaml'),
             *(ROOT / 'packages').rglob('*.yaml')]
    found = [f'{f.relative_to(ROOT)}: {m[0]}' for f in files for m in number.finditer(f.read_text())]
    assert not found
