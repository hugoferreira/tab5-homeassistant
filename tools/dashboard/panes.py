"""The panes in swipe order, and the dialogs on LVGL's top layer.

Names, counts and devices come from house.yaml (house.py); each pane function takes its 1-based position and returns its widgets; positions inside a card are
offsets from the card's corner, and cards come from splitting CONTENT with columns() and stack().
"""

from . import festive, floorplan, golden, journeys as journeys_pane, photos, sky, tube as tube_pane, ui, vector
from .entities import FAN_SPEEDS, LEVELS, TONES
from .house import HOUSE, HouseError, wid
from .theme import fixed
from logic import comfort_logic, controls_logic, panel_logic as L
from .ui import (CONTENT, CONTENT_H, H, W, TAB5, TAB_M8, art, MARGIN, GAP, PILL_H, PILL_Y, SUBTITLE_Y, LOOKS, Rect, box, button, caption, card, centered, frames,
                 anchor, check_only, chip, columns, dialog, fit, fixed_box, fixed_card, header, image, label, markers, muted,
                 row, rule, set_text, stack, switch, text_button, toggled, turning)


TITLES = {p['kind']: p['title'] for p in HOUSE['panes']}


def chrome(title, link, position, body, *extra):
    return [*header(title, link, *extra), *body, markers(position, len(PANES))]


def hero(r, st, height=None, keep=False):
    """Home's scene on a stage (sky.Stage): in the Home hero, or full screen as the screensaver. `r` is where it sits
    in pixels, as laid out for TAB5; positions inside it are hero units, turned into pixels by st.px. `height`, when
    taller than r: the scene's height on a larger screen. The ground and what stands on it keep their distance from
    the bottom, the clock, the weather text and the sky's sun, moon and clouds theirs from the top, and the sky
    stretches (ui.fit). `keep`: leave the anchors for the page to resolve (Home's card, as its pane grows). Back to
    front: hero_layers, Yoshi, then the text."""
    if keep:
        widgets = _hero(r, st)
        for widget in widgets:
            if 'anchor' not in next(iter(widget.values())):
                anchor(widget, v='bottom')
        return widgets
    return fit(_hero(r, st), (r.w, r.h), (r.w, height or r.h), default=('left', 'bottom'))


def _hero(r, st):
    x, y, P = r.x, r.y, st.px
    n = lambda id: id + st.suffix
    font = {'clock': 'f128', 'temperature': 'f64', 'condition': 'f26', 'forecast': 'f22'} if st is sky.CARD else \
        {'clock': 'f176', 'temperature': 'f88', 'condition': 'f36r', 'forecast': 'f30'}
    return [
        *hero_layers(r, st),
        # Visitors (yoshi.yaml): scene.h shows, moves and animates them. The toy lies behind Yoshi, the others in front.
        image(f'img_scene_toy_ball{st.suffix}', x, y, id=n('scene_toy'), hidden=True),
        {'animimg': dict(id=n('golden'), x=x + P(golden.AT[0]), y=y + P(golden.AT[1]), auto_start=True,  # by the door; set_pose
                         src=[f'img_golden_awake_{f}{st.suffix}' for f in golden.POSES['awake'][2]],
                         duration=f"{golden.POSES['awake'][3] * len(golden.POSES['awake'][2])}ms")},
        # Butterflies, in front of Yoshi: scene.h shows and moves them on his outings.
        layer(r, n('scene_butterflies'), [
            {'animimg': dict(id=n(f'scene_butterfly_{i}'), x=P(-40), y=0, duration=f'{golden.BUTTERFLY_MS + golden.BUTTERFLY_MS_STEP * i}ms', auto_start=True,
                             src=[f'img_scene_butterfly_0{st.suffix}', f'img_scene_butterfly_1{st.suffix}'],
                             image_recolor=colour, image_recolor_opa='COVER')}
            for i, colour in enumerate(golden.BUTTERFLY_COLOURS[:golden.BUTTERFLIES])]),
        image(f'img_scene_squirrel_0{st.suffix}', x, y, id=n('scene_squirrel'), hidden=True),
        image(f'img_scene_bird_0{st.suffix}', x, y, id=n('scene_bird'), hidden=True),
        # The f128 line box adds about 38 px above the digits and 4 px of side bearing: this puts the digits
        # themselves 36 px from the card's top and left edges.
        top(label('--:--', x + P(32), y + P(-2), font['clock'], 'white', id=n('clock_time'), text_opa=f'{sky.CLOCK_OPA}%')),
        top(label('--°', x + P(40), y + P(148), font['temperature'], 'white', id=n('outside_temperature'),
                  text_opa=f'{sky.WEATHER_OPA}%')),  # baseline on the forecast line's
        image(f'img_fest_hat_party{st.suffix}', x, y, id=n('golden_hat'), hidden=True),  # place_hat: party or witch's hat
        # place_weather_text moves these two right of the temperature, up to the rain beside the longest line.
        top(label('Waiting for weather', x + P(146), y + P(156), font['condition'], 'white', id=n('outside_condition'),
                  width=P(410), long_mode='DOT', text_opa=f'{sky.WEATHER_OPA}%')),
        top(label('Forecast unavailable', x + P(146), y + P(190), font['forecast'], role='on_green',
                  id=n('today_forecast'), width=P(410), long_mode='DOT', text_opa=f'{sky.WEATHER_OPA}%')),
    ]


def top(widget):
    """Keeps its distance from the top of the hero on a taller screen (hero's default is the bottom)."""
    return anchor(widget, v='top')


def hero_layers(r, st):
    """Home's hero, back to front (see sky.py): the sky and its stars, the weather in the sky, the landscape, then
    what lies on the land and the near rain or snow. The weather starts hidden; update_daylight and update_sky choose what shows."""
    x, y, P = r.x, r.y, st.px
    n = lambda id: id + st.suffix

    def disc(id, cx, cy, rad, **kw):
        return box(x + P(cx) - P(rad), y + P(cy) - P(rad), 2 * P(rad), 2 * P(rad), radius=P(rad), id=n(id), hidden=True,
                   bg_color=sky.SUN_COLOUR, **kw)

    masks = sky.masks(st)

    def mask(id, src):
        mx, my = st.box(*masks[src][0], 0, 0)[:2]
        return image(f'img_{src}{st.suffix}', x + mx, y + my, id=n(id), hidden=True, image_recolor_opa='COVER')

    def star(sx, sy, d, opa):
        d = max(2, P(d))
        return box(P(sx) - d // 2, P(sy) - d // 2, d, d, radius=d // 2, bg_color=0xF3F1DE, bg_opa=f'{round(opa / 2.55)}%')

    def puddle(i, px, py, pw, ph):
        pw, ph = P(pw), P(ph)
        return box(x + P(px), y + P(py), pw, ph, radius=ph // 2, id=n(f'sky_puddle_{i}'), hidden=True, bg_opa='55%',
                   children=[box(pw // 5, ph // 4, pw * 2 // 5, P(3), radius=1, bg_color=0xDCEBF5, bg_opa='60%')])

    return [
        anchor(box(x, y, r.w, r.h, radius=st.radius, id=n('home_sky'), bg_color=sky.SKY['day']), v='stretch'),
        anchor(box(x, y, r.w, P(sky.STAR_COVER_H), id=n('sky_stars'), hidden=True, bg_opa='TRANSP',
                   children=[star(*s) for s in st.stars]), v='stretch', inner=('left', 'scale')),
        top(image(f'img_moon_0{st.suffix}', x + P(510), y + P(28), id=n('home_moon'), hidden=True)),  # beside the clock
        top(disc('sky_halo', *sky.HALO, bg_opa=f'{sky.HALO_OPA}%')), top(disc('sky_sun', *sky.SUN['clear'])),
        *[top(mask(f'sky_{c}', f'sky_puff_{c}')) for c in ('back', 'front', 'far')],
        mask('sky_rain', 'sky_rain'), mask('sky_snow', 'sky_snow'), mask('sky_bolt', 'sky_bolt'),
        *festive_sky(r, st),
        image(f'img_home_land{st.suffix}', x, y + P(st.land_y), id=n('home_land')),  # transparent above the hills; update() swaps it at night
        *[box(x + P(fx), y + P(fy), P(fw), P(18), radius=P(9), id=n(f'sky_fog_{i}'), hidden=True, bg_opa='26%')
          for i, (fx, fy, fw) in enumerate(st.fog)],
        mask('sky_roof_snow', 'sky_roof_snow'),
        *[mask(f'sky_pine_snow_{i}', f'sky_pine_snow_{i}') for i in range(len(st.pines))],
        *[puddle(i, *p) for i, p in enumerate(st.puddles)],
        mask('sky_rain_near', 'sky_rain_near'), mask('sky_snow_near', 'sky_snow_near'),  # in front of the land
        xmas_lights(r, st),
        *festive_land(r, st)]


def layer(r, id, children):
    """A hidden, see-through container the size of the hero."""
    return box(r.x, r.y, r.w, r.h, id=id, hidden=True, bg_opa='TRANSP', children=children)


def festive_sky(r, st):
    """Festivities behind the landscape (festive.py): fireworks, São João's lanterns, Halloween's bats.
    update_festivity shows them and the 80 ms interval in scene.yaml moves them."""
    P, n = st.px, lambda id: id + st.suffix
    # One object per burst: its sparks are drawn by a draw callback (scene.h), centred in the square,
    # with room below for the sparks' fall.
    span = 2 * (festive.BURST_R + festive.SPARK)
    burst = lambda i: box(0, 0, P(span), P(span + festive.SPARK_FALL), id=n(f'fest_burst_{i}'), hidden=True,
                          bg_opa='TRANSP')
    bat = lambda i: {'animimg': dict(id=n(f'fest_bat_{i}'), x=P(-60), y=0,
                                     src=[f'img_fest_bat_0{st.suffix}', f'img_fest_bat_1{st.suffix}'],
                                     duration='300ms', auto_start=True, image_recolor=0x0B0D14,
                                     image_recolor_opa='COVER')}
    return [layer(r, n('fest_fireworks'), [burst(i) for i in range(festive.FIREWORKS)]),
            layer(r, n('fest_lanterns'), [image(f'img_fest_lantern{st.suffix}', P(-40), 0) for _ in range(festive.LANTERNS)]),
            layer(r, n('fest_bats'), [bat(i) for i in range(festive.BATS)])]


def festive_land(r, st):
    """Festivities on the land, over the landscape (festive.py); update_festivity shows the day's layer."""
    P, n, s = st.px, lambda id: id + st.suffix, st.suffix
    wires, flags = festive.bunting()
    ew, eh = P(festive.EGG[0]), P(festive.EGG[1])
    window = P(festive.WINDOW)

    def night_glow(id, cx, cy, d, colour, opa):  # a soft glow: a faint core with a wide shadow of its colour
        return box(P(cx) - P(8), P(cy) - P(8), P(16), P(16), radius=P(8), id=n(id), hidden=True, bg_color=colour,
                   bg_opa='25%', shadow_color=colour, shadow_width=P(d), shadow_spread=P(d) // 6, shadow_opa=opa)
    sx, sy, sw, sh = festive.SIGN
    bx, by, bw, bh = festive.BIRTHDAY_SIGN
    sign_font = 'f20m' if st is sky.CARD else 'f26m'
    line = lambda wire: {'line': dict(points=[[P(px), P(py)] for px, py in wire], line_width=P(2),
                                      line_color=sky.XMAS_WIRE, line_opa=f'{sky.XMAS_WIRE_OPA}%', line_rounded=True)}
    eggs = festive.eggs(st)
    return [
        layer(r, n('fest_saojoao'), [
            *[line(wire) for wire in wires],
            *[image(f'img_fest_flag{s}', P(fx), P(fy), image_recolor=colour, image_recolor_opa='COVER')
              for fx, fy, colour in flags]]),
        layer(r, n('fest_easter'), [
            box(P(ex) - ew // 2, P(ey) - eh // 2, ew, eh, radius=ew // 2, bg_color=colour,
                children=[box(0, eh // 2 - P(2), ew, P(3), bg_color=0xFFFEFA, bg_opa='55%')])
            for (ex, ey), colour in zip(eggs, festive.EGG_COLOURS * 2)]),
        layer(r, n('fest_halloween'), [
            *[box(P(wx), P(wy), window, window, radius=P(6), bg_color=0xF08A2E, children=[
                box(window // 2 - P(2), 0, P(5), window, id=n(f'fest_bar_v{i}'), bg_color=0xFFFEFA),
                box(0, window // 2 - P(2), window, P(5), id=n(f'fest_bar_h{i}'), bg_color=0xFFFEFA)])
              for i, (wx, wy) in enumerate(festive.WINDOWS)],
            night_glow('fest_pumpkin_glow', festive.PUMPKIN_AT[0] + 17, festive.PUMPKIN_AT[1] + 18, 50, 0xF0A040, '45%'),
            image(f'img_fest_pumpkin{s}', P(festive.PUMPKIN_AT[0]), P(festive.PUMPKIN_AT[1]), id=n('fest_pumpkin'))]),
        layer(r, n('fest_bonfire'), [
            night_glow('fest_bonfire_glow', festive.BONFIRE_AT[0] + 22, festive.BONFIRE_AT[1] + 30, 90, 0xF07A2E, '50%'),
            {'animimg': dict(id=n('fest_flames'), x=P(festive.BONFIRE_AT[0]), y=P(festive.BONFIRE_AT[1]),
                             src=[f'img_fest_bonfire_0{s}', f'img_fest_bonfire_1{s}'], duration='500ms', auto_start=True)}]),
        layer(r, n('fest_valentine'), [image(f'img_fest_heart{s}', P(wx + 10), P(wy + 11), image_recolor=0xE85A7A,
                                             image_recolor_opa='COVER') for wx, wy in festive.WINDOWS]),
        layer(r, n('fest_confetti'), [  # New Year's Day and birthdays
            box(P(cx), P(cy), P(cw), P(ch), bg_color=colour) for cx, cy, cw, ch, colour in festive.confetti(st)]),
        layer(r, n('fest_newyear'), [
            box(P(sx), P(sy), P(sw), P(sh), radius=P(6), bg_color=0xC0392B, children=[
                label('2027', 0, 0, sign_font, 'white', id=n('fest_year'), align='CENTER')])]),
        layer(r, n('fest_birthday'), [
            image(f'img_fest_balloons{s}', P(festive.BALLOONS_AT[0]), P(festive.BALLOONS_AT[1])),
            box(P(bx), P(by), P(bw), P(bh), radius=P(6), bg_color=festive.BIRTHDAY_SIGN_COLOUR, children=[
                label('', 0, 0, sign_font, 'white', id=n('fest_name'), align='CENTER')])]),
        # The anniversary's petals: scene.h moves them every 80 ms while they show.
        layer(r, n('fest_petals'), [image(f'img_fest_petal{s}', P(-40), 0, image_recolor=colour, image_recolor_opa='COVER')
                                    for _, colour in zip(range(festive.PETALS), festive.PETAL_COLOURS * festive.PETALS)]),
    ]


def xmas_lights(r, st):
    """Christmas lights on the roof and the front pines, 1-30 December (update_xmas; twinkle in scene.h).
    Children in order: the wires, the bulbs (the twinkle counts on this), the stars."""
    P = st.px
    wires, bulbs, stars = sky.xmas()
    bulb, star = P(sky.BULB), P(sky.STAR)
    return box(r.x, r.y, r.w, r.h, id='xmas' + st.suffix, hidden=True, bg_opa='TRANSP', children=[
        *[{'line': dict(points=[[P(px), P(py)] for px, py in wire], line_width=P(2), line_color=sky.XMAS_WIRE,
                        line_opa=f'{sky.XMAS_WIRE_OPA}%', line_rounded=True)} for wire in wires],
        *[box(P(bx) - bulb // 2, P(by) - bulb // 2, bulb, bulb, radius=bulb // 2, bg_color=colour, shadow_color=colour,
              shadow_width=P(sky.XMAS_GLOW), shadow_opa=f'{sky.XMAS_GLOW_OPA}%') for bx, by, colour in bulbs],
        *[image(f'img_xmas_star{st.suffix}', P(sx) - star // 2, P(sy) - star // 2, image_recolor=0xF0C75E,
                image_recolor_opa='COVER') for sx, sy in stars]])


def screensaver(viewport=TAB5):
    """Full screen. Both displays use the same 1280-wide picture and sprite coordinates."""
    if viewport not in (TAB5, TAB_M8):
        raise ValueError(f'No screensaver layout for {viewport}')
    children = hero(Rect(0, 0, W, H), sky.FULL, viewport.height)
    return box(0, 0, viewport.width, viewport.height, id='screensaver', hidden=True, clickable=True, bg_opa='TRANSP',
               on_press=[{'lambda': 'lv_indev_wait_release(lv_indev_active());'},
                         {'script.execute': 'leave_screensaver'}],
               children=children)


# The room card's temperature arc: its box, width and ends (LVGL degrees, clockwise from 3 o'clock). images/render.py
# draws its picture (temp_ring) to the same geometry.
TEMP_ARC_SIZE, TEMP_ARC_WIDTH, TEMP_ARC_START, TEMP_ARC_END = 136, 16, 135, 45
# The arc and the picture its indicator is drawn with: firmware.bind_lines sets it, the Tab M8's export binds the same.
TEMP_ARC_ID, TEMP_RING = 'home_temp_arc', 'img_temp_ring'


def home(position):
    room_name = next(r['name'] for r in HOUSE['rooms'] if r['key'] == HOUSE['home']['room'])
    main_light, purifier = HOUSE['lights']['main'], HOUSE['purifier']
    left, right = columns(CONTENT, 640, 520)
    room, controls, alert = stack(right, 200, 222, 50)
    lights, fan = columns(controls, 248, 248)
    status = {'button': dict(id='status_button', align='TOP_RIGHT', x=-(MARGIN + 124 + GAP), y=PILL_Y, width=132,
                             height=PILL_H, **{**LOOKS['choice_light'], 'radius': PILL_H // 2}, pad_all=0,
                             on_click=[{'script.execute': 'show_build_info'}, {'lvgl.widget.show': 'tab5_details'}],
                             widgets=[image('img_mask_sliders', 14, 0, 'i_ink', align='LEFT_MID'),
                                      {'label': dict(x=46, align='LEFT_MID', text='Status', text_font='f20m')}])}
    tile_text = lambda name, state: [label(name, 24, 132, 'f26m'),
                                     muted('Waiting', 24, 170, id=state, width=200, long_mode='DOT')]
    # Where the pane grows (ui.GROWS), the hero keeps its own anchors (the sky stretches, the ground stays at the
    # bottom) and everything else grows with its share of the height, its contents keeping their size.
    grow = lambda widget: anchor(widget, v='grow', inner=('left', 'scale'))
    return chrome(TITLES['home'], 'link_home', position, [
        *hero(left, sky.CARD, keep=True),
        # A double tap on the hero shows it full screen.
        grow(box(*left, id='hero_touch', bg_opa='TRANSP', clickable=True,
                 on_double_click=[{'script.execute': 'enter_screensaver'}])),
        grow(card(room, [
            muted(room_name, 32, 26, 'f24'),
            label('--°', 30, 56, 'f64', id='home_temperature'),
            muted('', 32, 140, id='home_humidity'),
            # The indicator is drawn with the temp_ring picture (bind_panes sets it: ESPHome's YAML has no arc image),
            # blue to orange to red along it; comfort_logic.temperature_arc says how far round a reading reaches.
            {'arc': dict(id=TEMP_ARC_ID, x=352, y=30, width=TEMP_ARC_SIZE, height=TEMP_ARC_SIZE, min_value=0,
                         max_value=comfort_logic.TEMP_ARC, value=0, start_angle=TEMP_ARC_START, end_angle=TEMP_ARC_END,
                         adjustable=False, clickable=False, styles='a_track', arc_width=TEMP_ARC_WIDTH, arc_rounded=True,
                         pad_all=0, bg_opa='TRANSP',
                         indicator={'arc_width': TEMP_ARC_WIDTH, 'arc_color': fixed('temp_ok'), 'arc_rounded': True},
                         knob={'bg_opa': 'TRANSP', 'pad_all': 0})},
            image('img_thermo', 405, 64),
        ])),
        grow(button('home_lights_button', *lights, f"{main_light['key']}_toggle",
               [image('img_mask_lamp', 22, 22, 'i_muted'), *tile_text(main_light['name'], 'home_lights_state')],
               style='tile', optimistic=toggled('home_lights_button', 'home_lights_state'),
               checked={'styles': 'b_warm_chip', 'border_color': fixed('amber')})),
        grow(button('home_fan_button', *fan, 'fan_toggle',
               [frames(['img_mask_fan', 'img_mask_fan_1'], 22, 22, controls_logic.SPIN_MS, 'i_teal', id='home_fan_icon'),
                switch('home_fan_switch', -22, 26, 64, 36, align='TOP_RIGHT', clickable=False),
                *tile_text(purifier['name'], 'home_fan_state')],
               style='tile', optimistic=toggled('home_fan_switch', 'home_fan_state', also=['home_fan_button']),
               checked={'styles': 'b_fan_on', 'border_width': 2})),
        grow(box(*alert, 'b_alert', alert.h // 2, [
            image('img_mask_drop', 20, 0, 'i_alert', align='LEFT_MID'),
            label('Waiting', 54, 0, 'f20', 't_alert', id='home_alert', align='LEFT_MID', width=alert.w - 74,
                  long_mode='DOT'),
        ], id='home_alert_bar', hidden=True)),
    ], label('Waiting for time', 168, SUBTITLE_Y, role='t_muted', id='clock_date', width=420, long_mode='DOT'),
        status)


DAYS = 6  # today and the next five days; the weather provider did not always supply a seventh
HOURS = 12  # the next twelve hours
TRACK = 302  # the week's range bars: the track's width
WX_ICONS = 'cloud sun part rain moon mooncloud snow fog storm'.split()  # the automation's icon names; cloud: unknown


FORECAST_HOUR = ('time', 'icon', 'temp', 'bar', 'rain')
FORECAST_DAY = ('day', 'icon', 'rain', 'low', 'range', 'track', 'high')


GAUGE_W = GAUGE_H = 188  # the wind's compass and the sun's arc on the Forecast card: square, on every screen


def wind_gauge(x, y, n):
    """The wind's compass: a dial of ticks and the four points, the needle from where the wind comes from through the
    speed in the middle to where it goes, and the gusts underneath (forecast_logic.dial sets the needle and words)."""
    d = vector.DIAL
    # the ticks and the four points, and the needle, are pictures (vector.dial_face, wind_needle): only the needle's
    # turn to the bearing is drawn at run time
    dial = box((GAUGE_W - d) // 2, 20, d, d, bg_opa='TRANSP', children=[
        image('img_dial_face', 0, 0),
        image('img_wind_needle', 0, 0, id=n['needle'], hidden=True),
        label('--', 0, -6, 'f26', 'sky_text', id=n['speed'], align='CENTER'),
        label('', 0, 14, 'f16', 'sky_soft', id=n['unit'], align='CENTER'),
    ])
    return fixed_box(x, y, GAUGE_W, GAUGE_H, 'sky_chip', 18, [
        label('Wind', 16, 9, 'f18', 'sky_soft'),
        dial,
        label('', 0, -8, 'f16', 'sky_soft', id=n['below'], align='BOTTOM_MID'),  # at the bottom by its alignment
    ])


def sun_gauge(x, y, n):
    """The sun's arc: the next sunrise or sunset, its height through the day as a curve across the band with the
    horizon and the dot at the time now, and the other event underneath (forecast_logic.sun sets them)."""
    from logic import forecast_logic as F  # it imports this module
    band_y, band_h = 78, GAUGE_H - 78 - 30
    assert (vector.SUN_W, vector.SUN_H, vector.SUN_PAD) == (GAUGE_W, band_h, F.SUN_PAD), 'the curve fits its band'
    # The curve is a picture in the daylight colour, slid so its peak is at noon. Below the horizon a box of the
    # gauge's own colour dims it to the night's (0.3 of sky_text over sky_chip, from 0.85): over the gauge's colour
    # the box changes nothing else.
    band = box(0, band_y, GAUGE_W, band_h, id=n['band'], bg_opa='TRANSP', children=[
        image('img_sun_curve', 0, 0, id=n['curve'], hidden=True),
        box(0, 0, GAUGE_W, band_h, id=n['night'], hidden=True, bg_color=fixed('sky_chip'), bg_opa='65%'),
        box(0, 0, GAUGE_W, 1, id=n['horizon'], hidden=True, bg_color=fixed('sky_soft'), bg_opa='45%'),
        box(0, 0, 12, 12, radius=6, id=n['dot'], hidden=True, bg_color=fixed('sky_text'), border_width=2,
            border_color=fixed('sky_chip')),
    ])
    return fixed_box(x, y, GAUGE_W, GAUGE_H, 'sky_chip', 18, [
        label('Daylight', 16, 9, 'f18', 'sky_soft', id=n['title']),
        label('--', 16, 26, 'f36', 'sky_text', id=n['time']),
        band,
        label('', 0, -8, 'f16', 'sky_soft', id=n['other'], align='BOTTOM_MID'),
    ])


def forecast_ids():
    """The Forecast pane's widgets: one source for its layout, forecast.h's binding and the Tab M8."""
    return dict(hours=[{part: f'fc_h{i}_{part}' for part in FORECAST_HOUR} for i in range(HOURS)],
                days=[{part: f'fc_d{i}_{part}' for part in FORECAST_DAY} for i in range(DAYS)],
                now='fc_now', condition='fc_condition', summary='fc_summary', rain='fc_rain',
                humidity='fc_humidity', rain_caption='fc_rain_caption', updated='fc_updated', now_marker='fc_now_marker',
                # the wind's compass and the sun's arc (forecast_logic.dial and sun)
                wind={part: f'fc_wind_{part}' for part in ('speed', 'unit', 'below', 'needle')},
                sun={part: f'fc_sun_{part}' for part in ('title', 'time', 'other', 'band', 'curve', 'night', 'horizon',
                                                         'dot')})


def quality_ids(room):
    """An Air & Comfort card's air-quality reading and grade chip, or None for a room without a sensor."""
    if 'quality' not in room:
        return None
    reading = f"{wid(room)}_{room['quality']['key']}"
    return dict(reading=reading, level=f'{reading}_level')


def forecast(position):
    n = forecast_ids()
    left, right = columns(CONTENT, 460, 700)
    hours, week = stack(right, 236, 260)
    x, y = left.x + 36, left.y
    hero_art = vector.ARTS['forecast_hero']
    # Where the pane grows (ui.GROWS): the hero's picture stays at the top over a box of its colour that stretches,
    # the tiles stay at its bottom; the hourly and weekly cards grow with their share, each hour's column filling its
    # card and its parts (the rain bar included) growing with it, the days spreading.
    # One line each, the name on the left and the value on the right; the last 36 px from the card's bottom
    tiles = [anchor(fixed_box(x + 200 * i, y + 436, 188, 48, 'sky_chip', 18, [
        label(name, 16, 0, 'f18', 'sky_soft', align='LEFT_MID'),
        label('--', -16, 0, 'f24', 'sky_text', id=id, align='RIGHT_MID'),
    ]), v='bottom') for i, (name, id) in enumerate([('Rain', n['rain']), ('Humidity', n['humidity'])])]
    # square on every screen: where the card grows they stay just above the small tiles
    gauges = [anchor(widget, v='bottom') for widget in (wind_gauge(x, y + 236, n['wind']),
                                                         sun_gauge(x + 200, y + 236, n['sun']))]
    hour = lambda i: anchor(box(24 + i * 54, 56, 50, 172, 'b_sage' if i == 0 else None, 20, [  # the first is now
        label('--', 0, 10, 'f20', 't_accent' if i == 0 else 't_muted', id=n['hours'][i]['time'], align='TOP_MID'),
        image('img_wx_cloud', 0, 36, id=n['hours'][i]['icon'], align='TOP_MID'),
        label('--', 0, 80, 'f24', id=n['hours'][i]['temp'], align='TOP_MID'),
        {'bar': dict(id=n['hours'][i]['bar'], y=114, width=10, height=26, align='TOP_MID', min_value=0, max_value=100,
                     value=0, styles='b_bar', radius=5, indicator={'styles': 'b_rain', 'radius': 5})},
        muted('', 0, 146, 'f16', id=n['hours'][i]['rain'], align='TOP_MID'),
    ], bg_opa='COVER' if i == 0 else 'TRANSP'), v='stretch', inner=('left', 'grow'))

    def day(i):  # day, icon, rain, low, the range bar on the week's scale (today's marks now), high
        y, d = 15 + 40 * i, n['days'][i]
        now = [box(0, -2, 12, 12, 'b_ink', 6, id=n['now_marker'], border_width=2, hidden=True)] if i == 0 else []
        return [label('--', 28, y + 4, id=d['day']),
                image('img_wx_cloud', 126, y - 3, id=d['icon']),
                muted('', 182, y + 8, 'f18', id=d['rain'], width=70),
                muted('', 262, y + 4, id=d['low'], width=40, text_align='RIGHT'),
                box(316, y + 13, TRACK, 8, 'b_bar', 4, [fixed_box(0, 0, 0, 8, 'mustard', 4, id=d['range']), *now],
                    id=d['track']),
                label('', 632, y + 4, id=d['high'], width=48)]
    return chrome(TITLES['forecast'], 'link_forecast', position, [
        anchor(box(*left, radius=hero_art.radius, bg_color=f'0x{hero_art.background:06X}'), v='stretch'),
        art('forecast_hero', left),
        # The f128 line box puts the digits 37 px below its top and 5 px right of its left: this puts them 36 px from
        # the card's top and left (measured on the Tab5).
        label('--°', x - 5, y - 1, 'f128', 'sky_text', id=n['now']),
        label('--', x, y + 139, 'f26', 'sky_text', id=n['condition'], width=390, long_mode='DOT'),
        label('', x, y + 175, role='sky_soft', id=n['summary'], width=390, long_mode='DOT'),
        *gauges,
        *tiles,
        anchor(card(hours, [muted('Next 12 hours', 24, 20),
                            muted('Rain', -24, 20, id=n['rain_caption'], align='TOP_RIGHT'),
                            *map(hour, range(HOURS))]), v='grow'),
        anchor(card(week, [w for i in range(DAYS) for w in day(i)]), v='grow', inner=('left', 'scale')),
    ], muted('Waiting for forecast', 222, SUBTITLE_Y, id=n['updated'], width=400, long_mode='DOT'))


def lights(position):
    left, right = columns(CONTENT, 640, 520)
    shelves, tv = stack(right, 252, 244)
    x, y = left.x + 40, left.y
    choices_w = left.w - 2 * 40  # the brightness and tone rows keep the hero's 40 px inset on both sides
    levels, tones = LEVELS, list(TONES)
    amber = lambda text, dy, font='f20', **kw: label(text, x, y + dy, font, 'amber_soft', **kw)
    main, others, media = HOUSE['lights']['main'], HOUSE['lights']['others'], HOUSE['lights']['media']
    shelf_rows = []
    for i, light in enumerate(others):
        name, key = light['name'], wid(light)
        sy, state, btn = 66 + 88 * i, f'{key}_state', f'{key}_button'
        shelf_rows += [
            box(28, sy + 10, 56, 56, 'b_warm_chip', 28, [image('img_mask_bulb', 0, 0, 'i_warm', align='CENTER')]),
            label(name, 102, sy + 10, 'f26m'),
            muted('Waiting', 102, sy + 44, 'f20', id=state),
            switch(btn, -28, sy + 14, 88, 48, f"{light['key']}_toggle", align='TOP_RIGHT', optimistic=turning(state, btn)),
            *([rule(28, sy + 84, shelves.w - 56)] if i < len(others) - 1 else []),
        ]
    # Where the pane grows (ui.GROWS): the hero is drawn taller, the lamp at its top and its light to the bottom; the
    # light's name, brightness, state and switch stay at the top, its choices at the bottom; the cards on the right
    # grow with their share, their rows spreading, the TV's play button at its card's bottom.
    bottom = lambda widgets: [anchor(w, v='bottom') for w in widgets]
    return chrome(TITLES['lights'], 'link_lights', position, [
        anchor(art('lights_hero', left), v='stretch'),
        amber(main['name'], 34, 'f26'),
        label('--', x - 2, y + 64, 'f96', 'amber_text', id='tv_brightness_value'),
        amber('Waiting', 176, 'f24', id='tv_group_state'),
        amber('--', 176, 'f24', id='tv_tone_value', hidden=True),
        switch('tv_group_toggle', x + 444, y + 168, 120, 64, f"{main['key']}_toggle", dark=True,
               optimistic=turning('tv_group_state', 'tv_group_toggle')),
        *bottom([
            amber('Brightness', 292),
            *[text_button(f'light_level_{p}', *r, f"{main['key']}_{p}", f'{p}%', style='choice_dark',
                          optimistic=check_only('light_level_', levels, p, set_text('tv_brightness_value', f'{p}%')))
              for r, p in zip(row(Rect(x, y + 322, choices_w, 64), len(levels)), levels)],
            amber('White tone', 402),
            *[text_button(f'light_tone_{t}', *r, f"{main['key']}_{t}", t.title(), style='choice_dark',
                          dot=f'tone_{t}', optimistic=check_only('light_tone_', tones, t))
              for r, t in zip(row(Rect(x, y + 432, choices_w, 64), len(tones)), tones)],
        ]),
        anchor(card(shelves, [muted('Other lights', 28, 24, 'f24'), *shelf_rows]), v='grow', inner=('left', 'scale')),
        anchor(fixed_card(tv, 'navy', [
            art('tv_art', Rect(292, 28, 200, 140)),
            label(media['name'], 28, 26, 'f24', 'tv_soft'),
            label('Waiting', 28, 62, 'f36', 'tv_text', id='tv_media_state', width=256, long_mode='DOT'),
            anchor(button('tv_play_button', 28, 146, 72, 72, 'tv_play_pause', [image('img_play', 3, 0, align='CENTER')],
                          style='round_light'), v='bottom'),
        ]), v='grow'),
    ])


def air_history_ids(room):
    """A room's air quality over the last 24 hours, under its card (comfort_logic.history): its peak, bars and hours'
    labels; None for a room without a sensor. One source for the layout, panes.h's binding and the Tab M8."""
    if 'quality' not in room:
        return None
    w = f"{wid(room)}_{room['quality']['key']}_history"
    return dict(peak=f'{w}_peak', bars=[f'{w}_{i}' for i in range(comfort_logic.HOURS)],
                ticks=[f'{w}_tick_{k}' for k in range(comfort_logic.TICKS)])


def air(position):
    # Two rows: the rooms' cards, and under them a history for each room with an air-quality sensor and, last, the
    # purifier: three columns for a home with two such rooms and a third.
    rooms_row, lower = stack(CONTENT, 260, 236)
    modes = [('fan_off', 'Off'), *[(f'fan_{k}', k.capitalize()) for k in FAN_SPEEDS]]

    def room(r, name, art, prefix, metric_name='', metric=None):
        quality = [muted(metric_name, 28, 206),  # the grade chip follows the caption (about 14 px a character)
                   chip('--', 28 + 14 * (len(metric_name) + 1), ui.level_with(206, 'f22', 'f18m', 2), 'f18m', ['b_neutral', 't_muted'], (12, 2), 14,
                        id=metric['level']),
                   label('--', -28, 206, id=metric['reading'], align='TOP_RIGHT')] if metric else \
            [muted('No air-quality sensor', 28, 206, 'f20')]
        return card(r, [muted(name, 28, 22, 'f24'),
                        image(art, -22, 20, 'i_teal', align='TOP_RIGHT'),
                        label('--°', 26, 52, 'f64', id=f'{prefix}_temperature'),
                        muted('Humidity', 28, 150),
                        label('--', -28, 150, id=f'{prefix}_humidity', align='TOP_RIGHT'),
                        rule(28, 188, r.w - 56), *quality])

    def history(r, entry):
        n, x, pitch = air_history_ids(entry), 24, (r.w - 48) // comfort_logic.HOURS
        x += (r.w - 48 - pitch * comfort_logic.HOURS) // 2
        bar_w, top, bar_h = pitch - 4, 62, 124
        # Where the pane grows (ui.GROWS), the bars stretch into the taller card; the hours stay under them.
        bars = [anchor({'bar': dict(id=n['bars'][i], x=x + pitch * i, y=top, width=bar_w, height=bar_h, min_value=0,
                                    max_value=100, value=0, styles='b_bar', radius=3,
                                    indicator={'bg_color': fixed('teal_line'), 'radius': 3})}, v='stretch')
                for i in range(comfort_logic.HOURS)]
        ticks = [anchor(muted('--', x + pitch * comfort_logic.TICK_EVERY * k, top + bar_h + 8, 'f16', id=n['ticks'][k]),
                        v='bottom') for k in range(comfort_logic.TICKS)]
        # f22: the font with the subscript in "CO₂" (build.FONTS' extras)
        return card(r, [muted(f"{entry['quality']['label']} · 24 hours", 24, 20, 'f22'),
                        label(comfort_logic.NO_HISTORY, -24, 22, 'f20', id=n['peak'], align='TOP_RIGHT'),
                        *bars, *ticks])

    def purifier(r):
        buttons = row(Rect(24, 124, r.w - 48, 42), 2) + row(Rect(24, 178, r.w - 48, 42), 2)
        return fixed_card(r, 'teal_dark', [
            # its own size at the top right: the card's width follows the number of charted rooms, and its colour is
            # the art's background; drawn taller where the pane grows
            anchor(art('purifier_art', Rect(0, 0, r.w, r.h), align='top_right'), v='stretch'),
            # the caption's first part ("Living Room Purifier"): the drawing takes the rest of the line
            label(HOUSE['purifier']['caption'].split(' · ')[0], 24, 22, 'f20', 'teal_soft', width=r.w - 48 - 116,
                  long_mode='DOT'),
            label('Waiting', 24, 52, 'f48', 'teal_text', id='air_fan_state'),
            *[anchor(text_button(f'{c}_button', *b, c, t, font='f24', style='choice_teal',
                                 optimistic=check_only('', [f'{m}_button' for m, _ in modes], f'{c}_button',
                                                       set_text('air_fan_state', 'Off' if c == 'fan_off' else f'{t}…'))),
                     v='bottom') for b, (c, t) in zip(buttons, modes)],
        ])

    specs = [(r['name'], f"img_mask_{r['icon']}", wid(r),
              *((r['quality']['label'], quality_ids(r)) if 'quality' in r else ()))
             for r in HOUSE['rooms']]
    gap = 22
    width, spare = divmod(rooms_row.w - gap * (len(specs) - 1), len(specs))
    rooms = zip(columns(rooms_row, *[width + (i < spare) for i in range(len(specs))], gap=gap), specs)
    sensed = [r for r in HOUSE['rooms'] if 'quality' in r and r['quality'].get('chart', True)]  # entities.AIR_ROOMS
    count = len(sensed) + 1
    width, spare = divmod(lower.w - gap * (count - 1), count)
    cells = columns(lower, *[width + (i < spare) for i in range(count)], gap=gap)
    # Where the pane grows (ui.GROWS): the rooms' cards keep their size at the top, the row under them stretches.
    return chrome(TITLES['air'], 'link_air', position, [
        *[room(r, *spec) for r, spec in rooms],
        *[anchor(history(cell, entry), v='stretch') for cell, entry in zip(cells, sensed)],
        anchor(purifier(cells[-1]), v='stretch'),
    ])


def power_history_ids():
    """The last 24 hours' strip under the Power pane: one source for its layout and the Tab M8."""
    from logic import power_logic as W  # it imports this module
    return dict(title='power_history_title', total='power_history_total',
                bars=[f'power_hour_{i}' for i in range(W.HOURS)], ticks=[f'power_tick_{k}' for k in range(W.TICKS)])


def power_history():
    """The energy taken from the grid each of the last 24 hours (power_logic.history), a bar an hour, oldest first, in
    the room the Power pane gains where it grows (ui.where_grown)."""
    from logic import power_logic as W
    n, h = power_history_ids(), ui.grown_room('power')
    x0, pitch, bar_w, bar_h = 220, 39, 27, h - 49  # the bars after the words; their hours below them
    bars = [{'bar': dict(id=n['bars'][i], x=x0 + pitch * i, y=16, width=bar_w, height=bar_h, min_value=0,
                         max_value=100, value=0, styles='b_bar', radius=6,
                         indicator={'bg_color': fixed('mustard'), 'radius': 6})} for i in range(W.HOURS)]
    ticks = [muted('--', x0 + pitch * W.TICK_EVERY * k, 16 + bar_h + 4, 'f16', id=n['ticks'][k])
             for k in range(W.TICKS)]
    strip = card(Rect(CONTENT.x, CONTENT.y + CONTENT_H - h, CONTENT.w, h), [
        muted(W.HISTORY_TITLE, 24, 18, 'f20', id=n['title']),
        label('--', 24, 48, 'f26m', id=n['total']),
        *bars, *ticks,
    ])
    return ui.where_grown(strip)


def plug_ids(plug):
    """A Power row's widgets: its watts (value), chip, icon, name and bar. One source for the layout, panes.h's binding
    and the Tab M8."""
    w = f'watts_{wid(plug)}'
    return dict(value=w, chip=f'{w}_chip', icon=f'{w}_icon', name=f'{w}_name', bar=f'{w}_bar')


def alert_ids(group, item):
    """A Doors & Alerts row's chip and, for presence and contacts, the time beside its name (None for the others)."""
    w = wid(item)
    if group == 'presence':
        return dict(chip=f'{w}_presence_state', time=f'{w}_presence_time')
    if group == 'contacts':
        return dict(chip=f'{w}_state', time=f'{w}_time')
    return dict(chip=f'{w}_state' if group == 'leaks' else w, time=None)


def power(position):
    left, right = columns(CONTENT, 460, 700)
    x, y = left.x + 36, left.y
    soft = lambda text, dy, font: label(text, x, y + dy, font, 'ink_soft')
    rows = []
    for i, plug in enumerate(HOUSE['power']['plugs']):
        name, n, icon = plug['name'], plug_ids(plug), plug['icon']
        ry, locked = 100 + 76 * i, plug.get('locked', False)  # the device chip switches the plug
        tap = lambda double: [{'lambda': f'id(plug_tap)->execute({i}, {str(double).lower()});'}]
        rows += [
            box(32, ry, 52, 52, 'b_warm_chip', 16, [image(f'img_mask_{icon}', 0, 0, 'i_warm', align='CENTER',
                                                          id=n['icon'])],
                id=n['chip'], clickable=True, ext_click_area=12, pressed={'bg_opa': '60%'}, on_click=tap(False),
                **({'on_double_click': tap(True)} if locked else {})),
            label(name, 100, ry + 11, 'f24', id=n['name']),
            {'bar': dict(id=n['bar'], x=300, y=ry + 17, width=240, height=18, min_value=0, max_value=100, value=0,
                         styles='b_bar', radius=9, indicator={'bg_color': fixed('mustard'), 'radius': 9})},
            label('--', -32, ry + 9, 'f26m', id=n['value'], align='TOP_RIGHT'),
            *([box(70, ry + 34, 24, 24, ['b_card', 'border_plan'], 12,  # lock badge on the chip's corner
                   [image('img_mask_lock', 0, 0, 'i_muted', align='CENTER')], border_width=2)] if locked else []),
        ]
    return chrome(TITLES['power'], 'link_power', position, [
        *([power_history()] if 'power' in ui.GROWS.get(TAB_M8, ()) else []),  # where the pane grows: fit_page
        art('power_hero', left),
        soft('Grid today', 34, 'f24'),
        # the figures 40 px below their heading, as the cost is below "kWh used" (their line boxes add 30 px above)
        label('--', x - 2, y + 74, 'f96', 'cream', id='grid_energy'),
        soft('kWh used', 184, 'f26'),
        label('--', x - 2, y + 230, 'f64', 'gold', id='grid_cost'),
        soft('so far today', 308, 'f22'),
        card(right, [muted('Live device power', 32, 32, 'f24'),
                     label('--', -32, 18, 'f48', id='watts_total', align='TOP_RIGHT'), *rows]),
    ])


def alerts(position):
    # The floor plan on the left and the list beside it, or the list alone for a home without a plan.
    plan, listing = columns(CONTENT, 736, 424) if floorplan.PLAN else (None, CONTENT)
    a = HOUSE['alerts']
    sections = [  # (heading, rows): name, small text, its ids
        ('PRESENCE', [(p['name'], '--', alert_ids('presence', p)) for p in a['presence']]),
        ('DOORS AND WINDOWS', [(c['name'], '--', alert_ids('contacts', c)) for c in a['contacts']]),
        ('LEAKS AND BATTERIES', [(k['name'], 'leak', alert_ids('leaks', k)) for k in a['leaks']]
         + [(b['name'], 'battery', alert_ids('batteries', b)) for b in a['batteries']]),
    ]
    sections = [(heading, rows) for heading, rows in sections if rows]
    rows, y = [], 8
    for heading, entries in sections:
        rows.append(muted(heading, 24, y + 10, 'f16m'))
        y += 32
        for i, (name, sub, n) in enumerate(entries):
            state = n['chip']
            small = muted(sub, 0, 0, 'f16', **({'id': n['time']} if n['time'] else {}),
                          align_to={'id': f'{state}_name', 'align': 'OUT_RIGHT_BOTTOM', 'x': 8, 'y': -3})
            del small['label']['x'], small['label']['y']  # placed by align_to
            rows += [label(name, 24, y + 9, id=f'{state}_name'), small,
                     chip('--', -24, ui.level_with(y + 9, 'f22', 'f18m', 3), 'f18m', ['b_neutral', 't_muted'], (12, 3), 15, id=state, align='TOP_RIGHT'),
                     *([rule(24, y + 41, listing.w - 48)] if i < len(entries) - 1 else [])]
            y += 42
    if y > listing.h:
        raise HouseError(f'house.yaml: alerts: the list is {y} px tall and its card {listing.h} px; '
                         'it holds about nine items with all three headings')
    return chrome(TITLES['alerts'], 'link_alerts', position, [
        *([card(plan, floorplan.widgets(), styles='b_plan', border_width=0)] if plan else []),
        card(listing, rows),
    ], chip('', 316, PILL_Y + 6, 'f20m', ['b_alert', 't_alert'], (16, 6), 18, id='alerts_count', hidden=True))


def tube(position):
    return chrome(TITLES['tube'], 'link_tube', position, tube_pane.body(), tube_pane.updated())


def journeys(position):
    return chrome(TITLES['journeys'], 'link_journeys', position, journeys_pane.body(), journeys_pane.updated())


# (file and id stem, title, builder): page `<stem>_page`, pill `link_<stem>`, YAML `panes/<stem>.yaml`.
BUILDERS = dict(home=home, forecast=forecast, lights=lights, air=air, power=power, alerts=alerts, tube=tube,
                journeys=journeys)
PANES = [(p['kind'], p['title'], BUILDERS[p['kind']]) for p in HOUSE['panes']]


# ------------------------------------------------------------------ dialogs (top layer)
# The screensaver's delays and the themes, as their selects (dashboard-ui.yaml) and the Status dialog offer them:
# panel_logic's, which both panels run.
SCREENSAVER = list(L.SCREENSAVER_NAMES)
# The photo screensaver: how long each photo shows (house.PHOTO_EVERY_S), as Status offers it.
PHOTO_EVERY = photos.CHOICES
THEMES = list(zip(L.THEME_NAMES, L.THEME_ICONS))


# The Status dialog, on both panels: the tablet's state on top; the brightness levels on the left; the theme, the
# screensaver delay and the switches on the right. The Tab M8 draws the same tree (panel/tools/export.py) and binds its
# controls by id; its extras are the tiles and switches only it has, and actions in the title row.
STATUS_TILES = {TAB5: [('Wi-Fi', 'wifi_value', None), ('Battery', 'battery_value', None),
                       ('Power', 'power_value', None), ('Home Assistant', 'ha_value', None)],
                TAB_M8: [('Wi-Fi', 'wifi_value', None), ('Battery', 'battery_value', None),
                         ('Home Assistant', 'ha_value', 'ha_tile'), ('ESPHome device', 'device_value', 'device_tile')]}
STATUS_SWITCHES = {  # id: (label, explanation, the entity's switch on the firmware)
    'status_rotation': (L.SWITCH_NAMES[L.SWITCH_ROTATION],
                        f'Home, then Home and Forecast in turn, after {L.ROTATE_AFTER_MS // 60000} min',
                        L.SWITCH_IDS[L.SWITCH_ROTATION]),
    'status_sleep': (L.SWITCH_NAMES[L.SWITCH_SLEEP], f'{L.SLEEP_FROM_HOUR:02d}:00 until dawn: red, and sound muted',
                     L.SWITCH_IDS[L.SWITCH_SLEEP]),
    'status_motion': ('Brighten on camera motion', 'While idle and plugged in; nothing is recorded', None),
    'status_presence': ('Wake on presence', 'When someone comes into the room, screen off', None),
    'status_photos': ('Photo screensaver', "Photos from Home Assistant's media instead of the scene", photos.SWITCH),
}
# The Tab5 offers the photo screensaver for a home with house.yaml photos (docs/adr/0001); the Tab M8 hides it without.
STATUS_EXTRAS = {TAB5: dict(switches=['status_rotation', 'status_sleep', *(['status_photos'] if photos.PHOTOS else [])],
                            photo_every=bool(photos.PHOTOS), actions=[]),
                 TAB_M8: dict(switches=['status_rotation', 'status_sleep', 'status_motion', 'status_presence',
                                        'status_photos'],
                              photo_every=True,
                              actions=[('status_android', 'Android settings'), ('status_calibration', 'Colour calibration'),
                                       ('status_screensaver', 'Show screensaver')])}


def status_ids(viewport=TAB5):
    """The Status dialog's widgets on a panel: one source for its layout, bind_panes and the Tab M8
    (StatusDialog.java). Tiles, switches and actions are keyed by what they are: `wifi`, `rotation`, `android`."""
    extras = STATUS_EXTRAS[viewport]
    return dict(root='tab5_details', close='status_close',
                tiles={value.removesuffix('_value'): dict(value=value, tap=tap) for _, value, tap in STATUS_TILES[viewport]},
                levels=[dict(slider=f'backlight_{k}_slider', value=f'backlight_{k}_value') for k in L.BRIGHTNESS_KEYS],
                themes=[dict(button=f'theme_{option.lower()}', icon=f'theme_{option.lower()}_icon') for option, _ in THEMES],
                savers=[f'saver_{i}' for i in range(len(SCREENSAVER))],
                switches={id.removeprefix('status_'): dict(switch=id, label=f'{id}_label', note=f'{id}_note')
                          for id in extras['switches']},
                actions={id.removeprefix('status_'): id for id, _ in extras['actions']},
                **(dict(photo_every=dict(label='photo_every_label', buttons=[f'photo_every_{i}' for i in range(len(PHOTO_EVERY))]))
                   if extras.get('photo_every') else {}))


def status_dialog(viewport=TAB5):
    """The Status dialog's tree for a panel (TAB5 or TAB_M8)."""
    extras, n = STATUS_EXTRAS[viewport], status_ids(viewport)
    # as tall as its longer column: the brightness rows on the left, the switches on the right
    r = centered(1180, max(222 + 66 * L.BRIGHTNESS_LEVELS + (88 if extras.get('photo_every') else 0),
                           398 + 62 * len(extras['switches'])) + 24,
                 height=viewport.height)
    inset, gap = 36, 12
    half = (r.w - 2 * inset - inset) // 2
    left, right = inset, inset + half + inset
    hide = lambda id: {'lvgl.widget.hide': id}
    choice = dict(**LOOKS['choice_light'], checked={'styles': 'b_accent', 'border_color': fixed('white'),
                                                     'border_opa': 'TRANSP', 'text_color': fixed('white')})

    def tile(i, name, value, tap):
        w = (r.w - 2 * inset - 3 * gap) // 4
        children = [muted(name, 16, 9, 'f16'), label('--', 16, 32, 'f24', id=value, width=w - 52, long_mode='DOT')]
        if tap:
            return {'button': dict(id=tap, x=inset + i * (w + gap), y=96, width=w, height=70, styles='b_neutral',
                                   radius=18, border_width=0, shadow_width=0, pad_all=0,
                                   widgets=children + [muted('>', -16, 0, 'f24', align='RIGHT_MID')])}
        return box(inset + i * (w + gap), 96, w, 70, 'b_neutral', 18, children)

    def brightness(i):  # previews while dragged, stores on release
        ids, y = n['levels'][i], 222 + 66 * i
        slider_x, value_w = left + 236, 76
        return [label(L.BRIGHTNESS_LABELS[i], left, y), muted(L.BRIGHTNESS_WHEN[i], left, y + 28, 'f16'),
                {'slider': dict(id=ids['slider'], x=slider_x, y=y + 18, width=half - 236 - value_w - 16,
                                height=10, min_value=L.BRIGHTNESS_MIN, max_value=L.BRIGHTNESS_MAX,
                                value=L.BRIGHTNESS_DEFAULTS[i], styles='b_bar', radius=5,
                                indicator={'styles': 'b_accent', 'radius': 5},
                                knob={'styles': 'border_accent', 'bg_color': fixed('white'), 'bg_opa': 'COVER',
                                      'border_width': 2, 'pad_all': 11, 'radius': 16},
                                on_value=[{'lambda': f'lv_label_set_text(id({ids["value"]}), text_logic::level((int) x)'
                                                     f'.c_str());\nid(preview_backlight)->execute(x);'}],
                                on_release=[{'lambda': f'id(set_backlight_level)->execute({i}, '
                                                       f'lv_slider_get_value(id({ids["slider"]})));'}])},
                label('-- %', left + half - value_w, y + 10, id=ids['value'], width=value_w,
                      text_align='RIGHT')]

    def theme(i, option, icon):
        w = (half - 2 * gap) // 3
        return {'button': dict(id=n['themes'][i]['button'], x=right + i * (w + gap), y=218, width=w, height=56, **choice,
                               on_click=[{'lambda': f'id(choose_theme)->execute("{option}");'}],
                               widgets=[image(f'img_mask_{icon}', -36, 0, 'i_ink', align='CENTER',
                                              id=n['themes'][i]['icon']), caption(option, x=14)])}

    def saver(i, option):
        w = (half - 3 * gap) // 4
        return {'button': dict(id=n['savers'][i], x=right + i * (w + gap), y=318, width=w, height=52, **choice,
                               on_click=[{'lambda': f'id(choose_screensaver)->execute("{option}");'}],
                               widgets=[caption(option)])}

    def photo_every():  # under the brightness rows: the photo screensaver's interval (the Tab M8 binds it by id)
        y, w = 222 + 66 * L.BRIGHTNESS_LEVELS + 8, (half - 3 * gap) // 4
        ids = n['photo_every']
        return [muted('PHOTO EVERY', left, y, 'f16m', id=ids['label']),
                *[{'button': dict(id=ids['buttons'][i], x=left + i * (w + gap), y=y + 28, width=w, height=52, **choice,
                                  **({'on_click': [{'lambda': f'id({photos.SELECT}).make_call().set_option("{name}")'
                                                              '.perform();'}]} if viewport == TAB5 else {}),
                                  widgets=[caption(name)])} for i, (name, _) in enumerate(PHOTO_EVERY)]]

    def toggle(i, id):
        name, note, entity = STATUS_SWITCHES[id]
        ids, y = n['switches'][id.removeprefix('status_')], 398 + 62 * i
        on_value = ([{'lambda': f'if (x) id({entity}).turn_on(); else id({entity}).turn_off();'}] if entity else [])
        # Its words have ids too: the Tab M8 hides a switch it cannot offer with them (StatusDialog.shown)
        return [label(name, right, y, id=ids['label']),
                muted(note, right, y + 28, 'f16', width=half - 90, long_mode='DOT', id=ids['note']),
                switch(ids['switch'], right + half - 64, y + 6, 64, 36, **({'on_value': on_value} if on_value else {}))]

    def action(i, id, text):  # along the title row, right to left from Close
        x = -inset - 120 - gap - i * (200 + gap)
        return {'button': dict(id=id, x=x, y=24, align='TOP_RIGHT', width=200, height=52, styles='t_accent',
                               bg_opa='TRANSP', border_width=0, shadow_width=0, radius=26,
                               widgets=[caption(text, 'f20')])}

    return dialog(n['root'], r, height=viewport.height, children=[
        label('Status', inset, 24, 'f36'),
        *([muted('', 180, 30, 'f16', id='build_info')] if viewport == TAB5 else []),  # commit, build time, free PSRAM
        {'button': dict(id=n['close'], x=-inset, y=24, align='TOP_RIGHT', width=120, height=52,
                        **LOOKS['choice_light'], on_click=[hide(n['root'])], widgets=[caption('Close')])},
        *[action(i, id, text) for i, (id, text) in enumerate(extras['actions'])],
        *[tile(i, *t) for i, t in enumerate(STATUS_TILES[viewport])],
        muted('SCREEN BRIGHTNESS', left, 192, 'f16m'),
        *[w for i in range(L.BRIGHTNESS_LEVELS) for w in brightness(i)],
        muted('THEME', right, 192, 'f16m'),
        *[theme(i, *t) for i, t in enumerate(THEMES)],
        muted('SCREENSAVER AFTER', right, 292, 'f16m'),
        *[saver(i, option) for i, option in enumerate(SCREENSAVER)],
        *[w for i, id in enumerate(extras['switches']) for w in toggle(i, id)],
        *(photo_every() if extras.get('photo_every') else []),
    ])


def dialogs():
    confirm, inset = centered(540, 328), 36
    hide = lambda id: {'lvgl.widget.hide': id}

    # The confirmation for the locked plug (the first plug's words when none is locked; it never opens then).
    locked = next((p for p in HOUSE['power']['plugs'] if p.get('locked')), HOUSE['power']['plugs'][0])
    lock_name = locked['name'].lower()

    return [
        status_dialog(),
        dialog('plug_confirm', confirm, [  # texts and action are set when it opens (plug_tap)
            box(inset, inset, 56, 56, 'b_warm_chip', 18,
                [image(f"img_mask_{locked['icon']}", 0, 0, 'i_warm', align='CENTER')]),
            label(f'Turn off the {lock_name}?', 112, 46, 'f36', id='plug_confirm_title'),
            muted(f'The {lock_name} plug is locked. Turning it off cuts power to everything plugged into it.', inset, 120,
                  id='plug_confirm_body', width=confirm.w - 2 * inset, long_mode='WRAP'),
            {'button': dict(id='plug_confirm_ok', x=inset, y=-inset, align='BOTTOM_LEFT', width=222, height=64,
                            **LOOKS['choice_light'],  # the action: outlined, on the left
                            on_click=[hide('plug_confirm'),
                                      {'lambda': 'id(plug_toggle)->execute(id(plug_confirm_index));'}],
                            widgets=[caption('Turn off', id='plug_confirm_ok_label', styles='t_alert')])},
            {'button': dict(id='plug_confirm_cancel', x=-inset, y=-inset, align='BOTTOM_RIGHT', width=222, height=64,
                            radius=32, border_width=0, shadow_width=0, styles='b_accent', pressed={'bg_opa': '80%'},
                            on_click=[hide('plug_confirm')],  # Cancel: the filled default, where the thumb lands
                            widgets=[caption('Cancel', text_color=fixed('white'))])},
        ]),
        screensaver(),
        # Shown while an over-the-air update writes flash (tab5.yaml's ota triggers), so the panel doesn't look hung.
        # Yoshi is the full-screen frame, scaled up the rest of the way to 3x by show_update_screen.
        box(0, 0, 1280, 720, id='update_screen', hidden=True, bg_color=0x000000, children=[
            image('img_golden_asleep_0_fs', 0, -80, id='update_yoshi', align='CENTER'),
            label('Updating', 0, 130, 'f48', 'white', align='CENTER'),
            label('Starting', 0, 196, 'f24', 'on_green', id='update_progress', align='CENTER'),
        ]),
    ]
