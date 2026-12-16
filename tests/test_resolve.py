"""tools/dashboard/resolve.py: the generator's trees as the Tab M8 paints them, with LVGL's meaning."""
import pytest
from PIL import Image

from conftest import ROOT
from dashboard import build, panes, resolve, ui

IMAGES = {'img_' + name: stem for name, stem, _ in build.IMAGES}


def image_size(key):
    with Image.open(ROOT / 'images' / (IMAGES[key] + '.png')) as picture:
        return picture.size


def one(kind, size=(400, 300), **props):
    return resolve.resolve([{kind: props}], size, image_size)[0]


@pytest.mark.parametrize('index', range(len(panes.PANES)))
def test_every_pane_resolves(index):
    """A property the generator starts using that the other panel cannot draw fails here, before it reaches it."""
    kind, _, generate = panes.PANES[index]
    resolve.resolve(generate(index + 1), (ui.W, ui.H), image_size)


def test_the_status_dialog_resolves():
    for viewport in (ui.TAB5, ui.TAB_M8):
        resolve.resolve([panes.status_dialog(viewport)], (ui.W, ui.H), image_size)


def test_an_unknown_property_stops_the_build():
    with pytest.raises(resolve.Unresolved, match='glow'):
        one('obj', x=0, y=0, width=10, height=10, glow=3)
    with pytest.raises(resolve.Unresolved, match='style'):
        one('obj', x=0, y=0, width=10, height=10, styles='no_such_style')
    one('obj', x=0, y=0, width=10, height=10, scrollable=False, on_click=[])  # the firmware's own


def test_alignment_within_the_content_box():
    assert (one('obj', x=-10, y=4, width=100, height=20, align='TOP_RIGHT')['x'], 4) == (290, 4)
    n = one('obj', x=0, y=0, width=100, height=21, align='CENTER')
    assert (n['x'], n['y']) == (150, 139)  # LVGL halves rounding down
    n = one('obj', x=0, y=-2, width=100, height=20, align='BOTTOM_MID')
    assert (n['x'], n['y']) == (150, 278)
    # Inside padding: a parent's children are placed in its content box.
    parent = one('obj', x=0, y=0, width=200, height=100, pad_all=10,
                 widgets=[{'obj': dict(width=20, height=20, align='BOTTOM_RIGHT')}])
    child = parent['children'][0]
    assert parent['pad'] == [10, 10, 10, 10] and (child['x'], child['y']) == (160, 60)


def test_a_label_without_a_size_is_aligned_once_measured():
    n = one('label', text='Hi', align='TOP_RIGHT', x=-4)
    assert n['w'] is None and n['align'] == 'TOP_RIGHT' and n['x'] == -4


def test_paints_carry_their_opacity_and_themes_stay_roles():
    n = one('label', text='12:00', text_color='white', text_opa='90%')
    assert n['text']['paint'] == {'rgb': 0xFFFEFA, 'a': 230}
    n = one('obj', width=10, height=10, styles='b_card')
    assert n['fill'] == {'role': 'surface', 'a': 255} and n['border']['paint'] == {'role': 'line', 'a': 255}
    # A label's background is transparent unless it has an opacity (a colour the logic gives it stays so); an
    # opacity alone is kept for the logic's colour.
    assert one('label', text='x', bg_color='white')['fill']['a'] == 0
    assert one('obj', width=10, height=10, bg_opa='40%')['fill'] == {'a': 102}


def test_children_inherit_the_text_style():
    n = one('button', width=100, height=40, text_color='0x112233', text_font='f30',
            checked={'text_color': '0x445566'},
            widgets=[{'label': dict(text='A')}, {'obj': dict(width=5, height=5, widgets=[{'label': dict(text='B')}])}])
    a, b = n['children'][0]['text'], n['children'][1]['children'][0]['text']
    assert a['font'] == b['font'] == 'f30'
    assert a['paint']['rgb'] == b['paint']['rgb'] == 0x112233 and b['checked']['rgb'] == 0x445566


def test_states_and_the_default_themes_disabled_grey():
    n = one('button', width=10, height=10, bg_color='0x000000', state={'disabled': True},
            pressed={'bg_color': '0x111111'})
    assert n['state'] == {'disabled': True} and n['states']['pressed']['fill']['rgb'] == 0x111111
    assert n['states']['disabled']['recolor'] == resolve.DISABLED_RECOLOR
    # A disabled style's own recolor_opa replaces the theme's grey (the tiles keep their own colours).
    n = one('button', width=10, height=10, disabled={'recolor_opa': 'TRANSP'})
    assert 'recolor' not in n['states'].get('disabled', {})
    assert 'states' not in one('obj', width=10, height=10)  # plain objects have no themed disabled look
    assert 'disabled' not in one('bar', width=10, height=10).get('states', {})  # nor bars
    assert one('button', width=10, height=10)['states']['pressed']['recolor'] == resolve.PRESSED_RECOLOR


def test_a_bar_or_slider_track_is_muted_unless_it_sets_an_opacity():
    assert one('bar', width=10, height=26, bg_color='0x123456')['fill'] == {'rgb': 0x123456, 'a': resolve.MUTED_OPA}
    assert one('slider', width=10, height=26, bg_color='0x123456', bg_opa='COVER')['fill']['a'] == 255


def test_borders_lines_and_touches():
    # A border colour at width 0 stays: the logic gives an occupied room its outline.
    assert one('obj', width=10, height=10, border_color='0x123456', border_width=0)['border']['width'] == 0
    line = one('line', points=[[0, 0], [5, 5], [10, 0]], line_width=3, align='RIGHT_MID', x=-12)
    assert (line['w'], line['h']) == (13, 8) and (line['x'], line['y']) == (375, 146)
    assert one('button', width=10, height=10)['hit'] == 0  # buttons take touches, as in LVGL
    assert 'hit' not in one('obj', width=10, height=10)
    assert one('obj', width=10, height=10, clickable=True, ext_click_area=12)['hit'] == 12
