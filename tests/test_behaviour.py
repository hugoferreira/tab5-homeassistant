"""Yoshi's state machine (yoshi.yaml): it checks out, it catches a broken script, and scene.h handles every sense,
op and visitor the tables use."""
import copy
import re

import pytest

from conftest import ROOT
from dashboard import behaviour, golden

SCENE_H = (ROOT / 'packages' / 'scene.h').read_text()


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


def test_scene_handles_every_sense_and_op():
    for sense in behaviour.SENSES[1:]:  # S_ALWAYS is the default
        assert f'case S_{sense.upper()}:' in SCENE_H, sense
    for op in behaviour.OPS:
        assert f'OP_{op.upper()}' in SCENE_H or op in ('run', 'walk', 'zoom', 'leap'), op


def test_visitors_have_pictures():
    ids = list(behaviour.visitors())
    toys = [v for v in ids if v.startswith('toy_')]
    assert toys == [f'toy_{t}' for t in golden.TOY_BOX]  # scene.h indexes pic.toys from V_TOY_BALL in this order
    assert ids.index(toys[0]) == len(ids) - len(toys)    # the toys last: scene.h's default case


def test_only_twins_end_in_back():  # set_pose takes name + BACK for the pose facing right
    for name in golden.POSES:
        if name.endswith(golden.BACK):
            assert name[:-len(golden.BACK)] in golden.FACING, name


def test_every_activity_documented():
    doc = (ROOT / behaviour.DOC).read_text()
    for name in behaviour.activities():
        assert f'| {name} |' in doc
