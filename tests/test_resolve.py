"""tools/dashboard/resolve.py: the generator's trees as the Tab M8 paints them, with LVGL's meaning."""
import pytest
from PIL import Image

from conftest import ROOT
from dashboard import build, panes, resolve, ui, vector

IMAGES = {'img_' + name: stem for name, stem, _ in build.IMAGES}


def image_size(key):
    if art := vector.variant(key):  # drawn for a screen where it grows
        return art.w, art.h
    with Image.open(ROOT / 'images' / (IMAGES[key] + '.png')) as picture:
        return picture.size


def one(kind, size=(400, 300), **props):
    return resolve.resolve([{kind: props}], size, image_size)[0]


@pytest.mark.parametrize('index', range(len(panes.PANES)))
def test_every_pane_resolves(index):
    """A property the generator starts using that the other panel cannot draw fails here, before it reaches it. On
    each screen, as fit_page places it: an anchor left unresolved fails too."""
    kind, _, generate = panes.PANES[index]
    for viewport in (ui.TAB5, ui.TAB_M8):
        resolve.resolve(ui.fit_page(generate(index + 1), viewport, kind), (viewport.width, viewport.height), image_size)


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


def touch_areas(nodes, ox=0, oy=0, clip=(-10 ** 6, 10 ** 6)):
    """Every touch area in a resolved tree, in the screen's coordinates and clipped, as LVGL clips them, to the
    bounds of every parent: (id, top, bottom)."""
    for n in nodes:
        x, y = ox + n.get('x', 0), oy + n.get('y', 0)
        if 'hit' in n and n.get('h') is not None:
            top, bottom = max(clip[0], y - n['hit']), min(clip[1], y + n['h'] + n['hit'])
            if bottom > top:
                yield n.get('id', n['kind']), top, bottom
        pad = n.get('pad') or [0, 0, 0, 0]
        if 'row' not in n and n.get('h') is not None:
            inner = (max(clip[0], y), min(clip[1], y + n['h']))
            yield from touch_areas(n.get('children', []), x + pad[0], y + pad[1], inner)


@pytest.mark.parametrize('viewport', [ui.TAB5, ui.TAB_M8], ids=['tab5', 'tab_m8'])
def test_nothing_in_the_swipe_strip_takes_a_touch(viewport):
    """The strip at the bottom, ui.SWIPE_MM tall on every screen, is where a swipe starts without touching a
    widget: the pager's dots sit there and nothing takes a touch. The header and the content keep their stripes."""
    strip = viewport.height - ui.swipe_h(viewport)
    assert ui.middle(viewport).y + ui.middle(viewport).h == strip
    for index, (kind, _, generate) in enumerate(panes.PANES):
        widgets = ui.fit_page(generate(index + 1), viewport, kind)
        nodes = resolve.resolve(widgets, (viewport.width, viewport.height), image_size)
        inside = [(i, top, bottom) for i, top, bottom in touch_areas(nodes) if bottom > strip]
        assert not inside, f'{kind}: {inside} reach into the swipe strip at y {strip}'
        pager = nodes[-1]
        assert pager['y'] >= strip and pager['y'] + pager['h'] <= viewport.height, (kind, pager)


def test_home_grows_into_the_m8s_middle():
    """On the Tab M8 Home fills its middle: the hero's sky stretches with its ground at the bottom, the cards on the
    right grow with their share and keep their gaps in proportion, and the alert strip stays a pill."""
    index = [kind for kind, _, _ in panes.PANES].index('home')
    generate = panes.PANES[index][2]
    m = ui.middle(ui.TAB_M8)
    nodes = {n.get('id'): n for n in resolve.resolve(ui.fit_page(generate(index + 1), ui.TAB_M8, 'home'),
                                                    (1280, 800), image_size) if n.get('id')}
    sky, touch, alert = nodes['home_sky'], nodes['hero_touch'], nodes['home_alert_bar']
    assert (sky['y'], sky['h']) == (m.y, m.h) == (touch['y'], touch['h'])
    assert alert['y'] + alert['h'] == m.y + m.h and alert['radius'] == alert['h'] // 2
    assert nodes['home_land']['y'] + image_size(nodes['home_land']['image']['src'])[1] == m.y + m.h
