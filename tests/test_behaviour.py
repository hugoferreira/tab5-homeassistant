"""Yoshi's state machine (yoshi.yaml): it checks out, it catches a broken script, and yoshi_logic.py handles every
sense, op and visitor the tables use."""
import copy
import re

import pytest

from conftest import ROOT
from logic import yoshi_logic as Y
from dashboard import behaviour, golden, sky

LOGIC = (ROOT / 'tools' / 'logic' / 'yoshi_logic.py').read_text()


def test_spec_checks():
    behaviour.check()


@pytest.mark.parametrize('breakage, message', [
    (lambda s: s['activities']['pine']['steps'].append({'walk': 'nowhere'}), "no place 'nowhere'"),
    (lambda s: s['activities']['pine']['steps'].append({'hold': 'flying', 'steps': 3}), "no pose 'flying'"),
    (lambda s: s['activities']['watch']['steps'].append({'visit': 'cat'}), "no visitor 'cat'"),
    (lambda s: s['states']['sitting'].update(when='home'), 'the last state must have no `when`'),
    (lambda s: s['events'].update(rain_stopped='dance'), "no activity 'dance'"),
    # The views: a common activity or state stays in common places, and those keep his frame inside the hero.
    (lambda s: s['activities']['pond'].pop('view'), "activity pond: goes to pond, the screensaver's only"),
    (lambda s: s['states']['sitting'].update(at='pond'), "state sitting: rests at pond, the screensaver's only"),
    (lambda s: s['places'].update(pond=[555, 415]), 'place pond: x 555 puts his frame past the hero'),
    (lambda s: s['spots'].append([600, 420]), 'spot 6: x 600 puts his frame past the hero'),
    (lambda s: s['places'].update(anywhere={'at': [20, 405], 'right': 100, 'y2': 425}),
     'place anywhere: x 540 puts his frame past the hero'),
    (lambda s: s['activities']['pond'].update(view='hero'), "activity pond: no view 'hero'"),
    (lambda s: s['activities']['pond'].update(needs=['full']), '`needs: [full]` is `view: screensaver`'),
    # The house: he passes behind it, never stops there out of sight; a size is a fraction.
    (lambda s: s['activities']['laps_right']['steps'][0]['steps'].insert(2, {'hold': 'happy', 'steps': 3}),
     'activity laps_right: holds a pose at house_right_back, behind the house'),
    (lambda s: s['activities']['laps_left']['steps'].append({'walk': 'house_right_back'}),
     'activity laps_left: ends at house_right_back, behind the house'),
    (lambda s: s['states']['sitting'].update(at='house_right_back'), 'state sitting: rests at house_right_back, behind the house'),
    (lambda s: s['spots'].append([200, 360]), 'spot 6: behind the house'),
    (lambda s: s['places']['house_right_back'].update(scale=1.2), 'place house_right_back: scale 1.2 is not in (0, 1]'),
    # Coats: golden's, with a weather set_sky knows.
    (lambda s: s['coats'].update(scarf={'weather': ['snow']}), 'coat scarf: not one of golden.COATS'),
    (lambda s: s['coats']['rain'].update(weather=['hail']), "coat rain: no weather 'hail'"),
    (lambda s: s['coats']['rain'].update(weather=[]), 'coat rain: no weather'),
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


def test_screensaver_tags_reach_the_logic():
    """`view: screensaver` sets the 'full' need and place and spot flags yoshi_logic reads; the rest are common."""
    views = behaviour.views()
    assert views['pine'] == 'common'
    assert all(views[n] == 'screensaver' for n in ('pond', 'splash', 'reflection', 'dizzy', 'laps_right', 'laps_left'))
    assert {n for n, p in behaviour.places().items() if p[4]} == {
        'pond', 'pond_back', 'pond_behind', 'pond_far', 'pond_in', 'house_right', 'house_right_back', 'house_off',
        'house_off_back'}
    assert [s[2] for s in behaviour.spots()] == [False] * 4 + [True] * 2


def test_house_hides_only_what_is_across_it():
    """behind_house and the visible span: nothing in front of the wall, the side clear of it behind, none in its middle."""
    y = Y.Yoshi()
    at = lambda x, yy, scale=1.0: (setattr(y, 'x', x), setattr(y, 'y', yy), setattr(y, 'scale', scale))
    left, right, _ = sky.HOUSE
    at(300, 415)  # in front of it: all of him
    assert not Y.behind_house(y) and (Y.visible_from(y), Y.visible_to(y)) == (300, 300 + Y.FRAME_W)
    at(300, 372, 0.85)  # behind, past its right edge: the part right of the wall
    assert Y.behind_house(y) and Y.visible_from(y) == right and Y.visible_to(y) == pytest.approx(300 + 64 * 0.15 + 128 * 0.85)
    at(0, 372, 0.85)  # behind, past its left edge: the part left of it
    assert (Y.visible_from(y), Y.visible_to(y)) == (pytest.approx(64 * 0.15), left)
    at(150, 372, 0.85)  # in the middle: none
    assert Y.visible_from(y) >= Y.visible_to(y)
    at(397, 380)  # the pine, clear of the wall though further off: all of him
    assert not Y.behind_house(y)


def test_every_activity_documented():
    doc = (ROOT / behaviour.DOC).read_text()
    for name in behaviour.activities():
        assert f'| {name} |' in doc
