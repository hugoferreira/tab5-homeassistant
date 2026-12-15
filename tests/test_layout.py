"""The counts the hand-written C++ takes from dashboard-panes.h match the widgets the generator made."""
import re

from conftest import ROOT
from dashboard import entities, journeys, panes, tube


def header(name):
    text = (ROOT / 'packages' / 'dashboard-panes.h').read_text()
    return int(re.search(rf'\b{name} = (-?\d+)', text)[1])


def widgets(pattern):
    text = ''.join(p.read_text() for p in (ROOT / 'packages' / 'panes').glob('*.yaml'))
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
