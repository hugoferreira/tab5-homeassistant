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
        panes.screensaver(ui.Viewport(800, 1280, 189.9))




def test_anchors_keep_their_edges_on_a_larger_screen():
    """ui.fit: each widget keeps its distance from the parent's edges it is anchored to; children follow their
    parent's growth; on the layout's own size nothing moves, and no anchor reaches the output."""
    from dashboard.ui import anchor, box, fit
    tree = [anchor(box(10, 20, 100, 50), h='right', v='bottom'),
            anchor(box(10, 20, 100, 50), v='middle'),
            anchor(box(0, 0, 200, 100, children=[box(0, 40, 4, 4), anchor(box(0, 90, 4, 4), v='bottom')]),
                   h='stretch', v='stretch', inner=('left', 'scale')),
            box(5, 5, 10, 10)]
    import copy
    same = fit(copy.deepcopy(tree), (200, 100), (200, 100))
    out = fit(tree, (200, 100), (240, 180), default=('left', 'top'))
    nodes = [w['obj'] for w in out]
    assert (nodes[0]['x'], nodes[0]['y']) == (50, 100)
    assert (nodes[1]['x'], nodes[1]['y']) == (10, 60)
    assert (nodes[2]['width'], nodes[2]['height']) == (240, 180)
    assert [c['obj']['y'] for c in nodes[2]['widgets']] == [72, 170]  # scaled; the second anchored to the bottom
    assert (nodes[3]['x'], nodes[3]['y']) == (5, 5)
    assert 'anchor' not in repr(out) and 'anchor' not in repr(same)
    assert [w['obj']['y'] for w in same] == [20, 20, 0, 5]


def test_line_heights_match_the_fonts():
    """ui.line_height is ESPHome's line height for each font: FreeType's, rounded up (where the fonts are cached)."""
    import pytest
    from dashboard import build, ui
    freetype = pytest.importorskip('freetype')
    for key, size, weight, _ in build.FONTS:
        path = ROOT / '.esphome' / 'font' / f'Outfit@{weight}@False@v1.ttf'
        if not path.exists():
            pytest.skip('fonts not downloaded yet (esphome config)')
        face = freetype.Face(str(path))
        face.set_pixel_sizes(size, 0)
        assert ui.line_height(key) == (face.size.height + 63) // 64, key


def test_dotted_labels_have_a_height():
    """A label LVGL should shorten with dots needs a fixed size; one whose height follows its text wraps instead."""
    import yaml
    loose = []

    def walk(node):
        if isinstance(node, dict):
            label = node.get('label')
            if isinstance(label, dict) and label.get('long_mode') == 'DOT' and 'height' not in label:
                loose.append(label.get('id', label.get('text')))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    class Loader(yaml.SafeLoader):  # ESPHome's tags (!lambda, !include) as plain values
        pass
    Loader.add_multi_constructor('!', lambda loader, tag, node: None)
    for path in (ROOT / 'generated' / 'packages' / 'panes').glob('*.yaml'):
        walk(yaml.load(path.read_text(), Loader=Loader))
    assert not loose


def test_a_baseline_row_lowers_each_smaller_label_by_half_its_pad():
    """BASELINE: a smaller label's box grows by its top pad and is centred, so its text drops by half the pad, whether
    its height follows its text or is fixed (a DOT label's one line)."""
    from dashboard import ui
    for extra in ({}, {'long_mode': 'DOT'}):
        big, small = ui.label('Name', 0, 0, 'f26m'), ui.label('to work', 0, 0, 'f18', **extra)
        row = ui.box(0, 0, 400, 44, layout=dict(type='FLEX', flex_flow='ROW', flex_align_cross='BASELINE'),
                     children=[big, small])
        ui.fit([row], (400, 44), (400, 44))
        n = small['label']
        assert n['pad_top'] == 6 and row['obj']['layout']['flex_align_cross'] == 'CENTER'
        if 'height' in n:
            assert n['height'] - n['pad_top'] == ui.line_height('f18')
