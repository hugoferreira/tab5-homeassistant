"""The counts the hand-written C++ takes from dashboard-panes.h match the widgets the generator made."""
import re

from conftest import ROOT
from dashboard import entities, journeys, panes, tube


def header(name):
    text = (ROOT / 'generated' / 'packages' / 'dashboard-panes.h').read_text()
    return int(re.search(rf'\b{name} = (-?\d+)', text)[1])


def widgets(pattern):
    text = ''.join(p.read_text() for p in (ROOT / 'generated' / 'packages' / 'panes').glob('*.yaml'))
    return set(re.findall(rf'\bid: ({pattern})\b', text))


def test_forecast_rows():
    assert header('FORECAST_HOURS') == panes.HOURS == len(widgets(r'fc_h\d+_time'))
    assert header('FORECAST_DAYS') == panes.DAYS == len(widgets(r'fc_d\d+_day'))


def test_tube_rows():
    assert header('TUBE_ROWS') == tube.ROWS == len(widgets(r'tube_c0_r\d+'))


def test_journey_rows():
    assert header('JOURNEY_SEGS') == journeys.SEGS
    assert header('JOURNEY_TRACK') == journeys.TRACK_W
    expected = sum(journeys.rows(p) for p in journeys.PEOPLE)
    assert len(widgets(r'jr_c\d+_r\d+')) == expected


def test_presets():
    assert len(widgets(r'light_level_\d+')) == len(entities.LEVELS)
    assert len(widgets(r'light_tone_\w+')) == len(entities.TONES)
    assert len(widgets(r'fan_(?!off)\w+_button')) == len(entities.FAN_SPEEDS)
    assert len(widgets(r'saver_\d+')) == len(panes.SCREENSAVER)


def test_screensaver_viewports():
    from dashboard import ui
    import pytest

    def index(tree):
        return {v['id']: v for w in tree['obj']['widgets'] for v in w.values()}

    baseline = panes.screensaver()
    taller = panes.screensaver(ui.TAB_M8)
    assert baseline == panes.screensaver(ui.TAB5)
    assert (baseline['obj']['width'], baseline['obj']['height']) == (1280, 720)
    assert (taller['obj']['width'], taller['obj']['height']) == (1280, 800)
    old, new = index(baseline), index(taller)
    assert old.keys() == new.keys()
    assert new['home_sky_fs']['height'] == 800
    for name in ('golden_fs', 'home_land_fs', 'xmas_fs', 'sky_roof_snow_fs', 'fest_halloween_fs'):
        assert new[name] == dict(old[name], y=old[name]['y'] + 80)
    assert new['sky_sun_fs']['width'] == new['sky_sun_fs']['height'] == old['sky_sun_fs']['width']
    assert new['clock_time_fs']['text_font'] == old['clock_time_fs']['text_font']
    for star in new['sky_stars_fs']['widgets']:
        dot = star['obj']
        assert 0 <= dot['y'] < new['sky_stars_fs']['height']
    with pytest.raises(ValueError, match='No screensaver layout'):
        panes.screensaver(ui.Viewport(800, 1280))


