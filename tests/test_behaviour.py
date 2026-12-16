"""Yoshi's state machine (yoshi.yaml): it checks out, it catches a broken script, and yoshi_logic.py handles every
sense, op and visitor the tables use."""
import copy
import re

import pytest

from conftest import ROOT
from dashboard import behaviour, golden

LOGIC = (ROOT / 'tools' / 'dashboard' / 'yoshi_logic.py').read_text()


def test_spec_checks():
    behaviour.check()


@pytest.mark.parametrize('breakage, message', [
    (lambda s: s['activities']['pine']['steps'].append({'walk': 'nowhere'}), "no place 'nowhere'"),
    (lambda s: s['activities']['pine']['steps'].append({'hold': 'flying', 'steps': 3}), "no pose 'flying'"),
    (lambda s: s['activities']['watch']['steps'].append({'visit': 'cat'}), "no visitor 'cat'"),
    (lambda s: s['states']['sitting'].update(when='home'), 'the last state must have no `when`'),
    (lambda s: s['events'].update(rain_stopped='dance'), "no activity 'dance'"),
])
def test_spec_catches(monkeypatch, breakage, message):
    spec = copy.deepcopy(behaviour.SPEC)
    breakage(spec)
    monkeypatch.setattr(behaviour, 'SPEC', spec)
    with pytest.raises(behaviour.SpecError, match=re.escape(message)):
        behaviour.check()


def test_logic_handles_every_sense_and_op():
    for sense in behaviour.SENSES[1:]:  # S_ALWAYS is the default
        assert f'if sense == S_{sense.upper()}:' in LOGIC, sense
    for op in behaviour.OPS:
        assert f'== OP_{op.upper()}' in LOGIC or op in ('walk', 'leap'), op  # walk: the default speed; leap: the last move


def test_visitors_have_pictures():
    ids = list(behaviour.visitors())
    toys = [v for v in ids if v.startswith('toy_')]
    assert toys == [f'toy_{t}' for t in golden.TOY_BOX]  # scene.h indexes pic.toys in this order, after the bird
    assert ids.index(toys[0]) == ids.index('bird') + 1 == len(ids) - len(toys)  # the toys last: visitor_in's else


def test_only_twins_end_in_back():  # yoshi_logic's POSE_TWIN: name + BACK is the pose facing right
    for name in golden.POSES:
        if name.endswith(golden.BACK):
            assert name[:-len(golden.BACK)] in golden.FACING, name


def test_every_activity_documented():
    doc = (ROOT / behaviour.DOC).read_text()
    for name in behaviour.activities():
        assert f'| {name} |' in doc
