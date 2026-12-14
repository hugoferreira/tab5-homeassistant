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
    (lambda h: [p.__setitem__('locked', True) for p in h['power']['plugs']], 'power.plugs'),
    (lambda h: h['panes'].append({'kind': 'tube', 'title': 'Tube'}), 'panes'),
])
def test_broken_homes_name_the_problem(example, break_it, where):
    break_it(example)
    with pytest.raises(house.HouseError, match=where):
        house.check(example)
