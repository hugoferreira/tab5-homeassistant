"""The panes in swipe order, and the dialogs on LVGL's top layer.

Names, counts and devices come from house.yaml (house.py); each pane function takes its 1-based position and returns its widgets; positions inside a card are
offsets from the card's corner, and cards come from splitting CONTENT with columns() and stack().
"""
from . import festive, floorplan, golden, sky, tube as tube_pane
from .entities import LEVELS, TONES
from .house import HOUSE, HouseError, wid
from .theme import fixed
from .ui import (CONTENT, art, MARGIN, GAP, RADIUS, PILL_H, PILL_Y, SUBTITLE_Y, LOOKS, Rect, box, button, caption, card, centered,
                 check_only, chip, columns, dialog, fixed_box, fixed_card, header, image, label, markers, muted,
                 rule, set_text, stack, switch, text_button, toggled, turning)


TITLES = {p['kind']: p['title'] for p in HOUSE['panes']}


def chrome(title, link, position, body, *extra):
    return [*header(title, link, *extra), *body, markers(position, len(PANES))]


def hero_layers(r):
    """Home's hero, back to front (see sky.py): the sky and its stars, the weather in the sky, the landscape, then
    what lies on the land. The weather starts hidden; update_daylight and update_sky choose what shows."""
    x, y = r.x, r.y

    def disc(id, cx, cy, r, **kw):
        return box(x + cx - r, y + cy - r, 2 * r, 2 * r, radius=r, id=id, hidden=True, bg_color=0xF0C75E, **kw)

    def mask(id, src, bx, by):
        return image(f'img_{src}', x + bx, y + by, id=id, hidden=True, image_recolor_opa='COVER')

    return [
        box(x, y, r.w, r.h, radius=RADIUS, id='home_sky', bg_color=sky.SKY['day']),
        box(x, y, r.w, sky.STAR_COVER_H, id='sky_stars', hidden=True, bg_opa='TRANSP', children=[
            box(sx - d // 2, sy - d // 2, d, d, radius=d // 2, bg_color=0xF3F1DE, bg_opa=f'{round(opa / 2.55)}%')
            for sx, sy, d, opa in sky.STARS]),
        image('img_moon_0', x + 510, y + 28, id='home_moon', hidden=True),  # beside the clock, top right
        disc('sky_halo', *sky.HALO, bg_opa='14%'), disc('sky_sun', *sky.SUN['clear']),
        *[mask(f'sky_{n}', f'sky_puff_{n}', *sky.puff_box(n)[:2]) for n in ('back', 'front', 'far')],
        mask('sky_rain', 'sky_rain', *sky.RAIN[:2]), mask('sky_snow', 'sky_snow', *sky.SNOW[:2]),
        mask('sky_bolt', 'sky_bolt', *sky.BOLT[:2]),
        *festive_sky(r),
        image('img_home_land', x, y + sky.LAND_Y, id='home_land'),  # transparent above the hills; update() swaps it at night
        *[box(x + fx, y + fy, fw, 18, radius=9, id=f'sky_fog_{i}', hidden=True, bg_opa='26%')
          for i, (fx, fy, fw) in enumerate(sky.FOG)],
        mask('sky_roof_snow', 'sky_roof_snow', *sky.ROOF_SNOW[:2]),
        *[mask(f'sky_pine_snow_{i}', f'sky_pine_snow_{i}', *sky.pine_snow_box(i)[:2]) for i in range(len(sky.PINES))],
        *[box(x + px, y + py, pw, ph, radius=ph // 2, id=f'sky_puddle_{i}', hidden=True, bg_opa='55%',
              children=[box(pw // 5, ph // 4, pw * 2 // 5, 3, radius=1, bg_color=0xDCEBF5, bg_opa='60%')])
          for i, (px, py, pw, ph) in enumerate(sky.PUDDLES)],
        xmas_lights(r),
        *festive_land(r)]


def layer(r, id, children):
    """A hidden, see-through container the size of the hero."""
    return box(r.x, r.y, r.w, r.h, id=id, hidden=True, bg_opa='TRANSP', children=children)


def festive_sky(r):
    """Festivities behind the landscape (festive.py): fireworks, São João's lanterns, Halloween's bats.
    update_festivity shows them and the 80 ms interval in dashboard-state moves them."""
    # One object per burst: its sparks are drawn by a draw callback (dashboard-state), centred in the square,
    # with room below for the sparks' fall.
    span = 2 * (festive.BURST_R + festive.SPARK)
    burst = lambda i: box(0, 0, span, span + festive.SPARK_FALL, id=f'fest_burst_{i}', hidden=True, bg_opa='TRANSP')
    bat = lambda i: {'animimg': dict(id=f'fest_bat_{i}', x=-60, y=0, src=['img_fest_bat_0', 'img_fest_bat_1'],
                                     duration='300ms', auto_start=True, image_recolor=0x0B0D14,
                                     image_recolor_opa='COVER')}
    return [layer(r, 'fest_fireworks', [burst(i) for i in range(festive.FIREWORKS)]),
            layer(r, 'fest_lanterns', [image('img_fest_lantern', -40, 0) for _ in range(festive.LANTERNS)]),
            layer(r, 'fest_bats', [bat(i) for i in range(festive.BATS)])]


def festive_land(r):
    """Festivities on the land, over the landscape (festive.py); update_festivity shows the day's layer."""
    wires, flags = festive.bunting()
    ew, eh = festive.EGG
    def night_glow(id, cx, cy, d, colour, opa):  # a soft glow: a faint core with a wide shadow of its colour
        return box(cx - 8, cy - 8, 16, 16, radius=8, id=id, hidden=True, bg_color=colour, bg_opa='25%',
                   shadow_color=colour, shadow_width=d, shadow_spread=d // 6, shadow_opa=opa)
    sx, sy, sw, sh = festive.SIGN
    return [
        layer(r, 'fest_saojoao', [
            *[{'line': dict(points=[list(p) for p in wire], line_width=2, line_color=sky.XMAS_WIRE, line_opa='70%',
                            line_rounded=True)} for wire in wires],
            *[image('img_fest_flag', fx, fy, image_recolor=colour, image_recolor_opa='COVER') for fx, fy, colour in flags]]),
        layer(r, 'fest_easter', [
            box(ex - ew // 2, ey - eh // 2, ew, eh, radius=ew // 2, bg_color=colour,
                children=[box(0, eh // 2 - 2, ew, 3, bg_color=0xFFFEFA, bg_opa='55%')])
            for (ex, ey), colour in zip(festive.EGGS, festive.EGG_COLOURS)]),
        layer(r, 'fest_halloween', [
            *[box(wx, wy, festive.WINDOW, festive.WINDOW, radius=6, bg_color=0xF08A2E, children=[
                box(festive.WINDOW // 2 - 2, 0, 5, festive.WINDOW, id=f'fest_bar_v{i}', bg_color=0xFFFEFA),
                box(0, festive.WINDOW // 2 - 2, festive.WINDOW, 5, id=f'fest_bar_h{i}', bg_color=0xFFFEFA)])
              for i, (wx, wy) in enumerate(festive.WINDOWS)],
            night_glow('fest_pumpkin_glow', festive.PUMPKIN_AT[0] + 17, festive.PUMPKIN_AT[1] + 18, 50, 0xF0A040, '45%'),
            image('img_fest_pumpkin', *festive.PUMPKIN_AT, id='fest_pumpkin')]),
        layer(r, 'fest_bonfire', [
            night_glow('fest_bonfire_glow', festive.BONFIRE_AT[0] + 22, festive.BONFIRE_AT[1] + 30, 90, 0xF07A2E, '50%'),
            {'animimg': dict(id='fest_flames', x=festive.BONFIRE_AT[0], y=festive.BONFIRE_AT[1],
                             src=['img_fest_bonfire_0', 'img_fest_bonfire_1'], duration='500ms', auto_start=True)}]),
        layer(r, 'fest_valentine', [image('img_fest_heart', wx + 10, wy + 11, image_recolor=0xE85A7A,
                                          image_recolor_opa='COVER') for wx, wy in festive.WINDOWS]),
        layer(r, 'fest_newyear', [
            *[box(cx, cy, cw, ch, bg_color=colour) for cx, cy, cw, ch, colour in festive.confetti()],
            box(sx, sy, sw, sh, radius=6, bg_color=0xC0392B, children=[
                label('2027', 0, 0, 'f20m', 'white', id='fest_year', align='CENTER')])]),
    ]


def xmas_lights(r):
    """Christmas lights on the roof and the front pines, 1-30 December (update_xmas; twinkle in dashboard-state).
    Children in order: the wires, the bulbs (the twinkle counts on this), the stars."""
    wires, bulbs, stars = sky.xmas()
    half = sky.BULB // 2
    return box(r.x, r.y, r.w, r.h, id='xmas', hidden=True, bg_opa='TRANSP', children=[
        *[{'line': dict(points=[list(p) for p in wire], line_width=2, line_color=sky.XMAS_WIRE, line_opa='70%',
                        line_rounded=True)} for wire in wires],
        *[box(bx - half, by - half, sky.BULB, sky.BULB, radius=half, bg_color=colour, shadow_color=colour,
              shadow_width=10, shadow_opa='60%') for bx, by, colour in bulbs],
        *[image('img_xmas_star', sx - sky.STAR // 2, sy - sky.STAR // 2, image_recolor=0xF0C75E,
                image_recolor_opa='COVER') for sx, sy in stars]])


def home(position):
    room_name = next(r['name'] for r in HOUSE['rooms'] if r['key'] == HOUSE['home']['room'])
    main_light, purifier = HOUSE['lights']['main'], HOUSE['purifier']
    left, right = columns(CONTENT, 640, 520)
    room, controls, alert = stack(right, 200, 222, 50)
    lights, fan = columns(controls, 248, 248)
    x, y = left.x, left.y
    status = {'button': dict(id='status_button', align='TOP_RIGHT', x=-(MARGIN + 124 + GAP), y=PILL_Y, width=132,
                             height=PILL_H, **{**LOOKS['choice_light'], 'radius': PILL_H // 2}, pad_all=0,
                             on_click=[{'lvgl.widget.show': 'tab5_details'}],
                             widgets=[image('img_mask_sliders', 14, 0, 'i_ink', align='LEFT_MID'),
                                      {'label': dict(x=46, align='LEFT_MID', text='Status', text_font='f20m')}])}
    tile_text = lambda name, state: [label(name, 24, 132, 'f26m'),
                                     muted('Waiting', 24, 170, id=state, width=200, long_mode='DOT')]
    return chrome(TITLES['home'], 'link_home', position, [
        *hero_layers(left),
        {'animimg': dict(id='golden', x=x + 232, y=y + 415, auto_start=True,  # by the door; set_golden_pose
                         src=[f'img_golden_awake_{f}' for f in golden.POSES['awake'][2]],
                         duration=f"{golden.POSES['awake'][3] * len(golden.POSES['awake'][2])}ms")},
        # The f128 line box adds about 38 px above the digits and 4 px of side bearing: this puts the digits
        # themselves 36 px from the card's top and left edges.
        label('--:--', x + 32, y - 2, 'f128', 'white', id='clock_time'),
        label('--°', x + 40, y + 148, 'f64', 'white', id='outside_temperature'),  # baseline on the forecast line's
        image('img_fest_hat_party', x, y, id='golden_hat', hidden=True),  # place_hat: party or witch's hat
        # place_weather_text moves these two right of the temperature, up to the rain beside the longest line.
        label('Waiting for weather', x + 146, y + 156, 'f26', 'white', id='outside_condition', width=410,
              long_mode='DOT'),
        label('Forecast unavailable', x + 146, y + 190, role='on_green', id='today_forecast', width=410,
              long_mode='DOT'),
        card(room, [
            muted(room_name, 32, 26, 'f24'),
            label('--°', 30, 56, 'f64', id='home_temperature'),
            muted('', 32, 140, id='home_humidity'),
            {'arc': dict(id='home_temp_arc', x=352, y=30, width=136, height=136, min_value=150, max_value=300,
                         value=150, start_angle=135, end_angle=45, adjustable=False, clickable=False,  # 15–30 °C
                         styles='a_track', arc_width=16, arc_rounded=True, pad_all=0, bg_opa='TRANSP',
                         indicator={'arc_width': 16, 'arc_color': fixed('warm'), 'arc_rounded': True},
                         knob={'bg_opa': 'TRANSP', 'pad_all': 0})},
            image('img_thermo', 405, 64),
        ]),
        button('home_lights_button', *lights, f"{main_light['key']}_toggle",
               [image('img_mask_lamp', 22, 22, 'i_muted'), *tile_text(main_light['name'], 'home_lights_state')],
               style='tile', optimistic=toggled('home_lights_button', 'home_lights_state'),
               checked={'styles': 'b_warm_chip', 'border_color': fixed('amber')}),
        button('home_fan_button', *fan, 'fan_toggle',
               [image('img_mask_fan', 22, 22, 'i_teal'),
                switch('home_fan_switch', -22, 26, 64, 36, align='TOP_RIGHT', clickable=False),
                *tile_text(purifier['name'], 'home_fan_state')],
               style='tile', optimistic=toggled('home_fan_switch', 'home_fan_state', also=['home_fan_button']),
               checked={'styles': 'b_fan_on', 'border_width': 2}),
        box(*alert, 'b_alert', alert.h // 2, [
            image('img_mask_drop', 20, 0, 'i_alert', align='LEFT_MID'),
            label('Waiting', 54, 0, 'f20', 't_alert', id='home_alert', align='LEFT_MID', width=alert.w - 74,
                  long_mode='DOT'),
        ], id='home_alert_bar', hidden=True),
    ], label('Waiting for time', 168, SUBTITLE_Y, role='t_muted', id='clock_date', width=420, long_mode='DOT'),
        status)


def forecast(position):
    left, right = columns(CONTENT, 460, 700)
    hours, week = stack(right, 236, 260)
    x, y = left.x + 36, left.y
    tiles = [fixed_box(x + 200 * (i % 2), y + 338 + 82 * (i // 2), 188, 70, 'sky_chip', 18, [
        label(name, 16, 9, 'f18', 'sky_soft'),
        label('--', 16, 33, 'f24', 'sky_text', id=id, width=164, long_mode='DOT'),
    ]) for i, (name, id) in enumerate([('Rain', 'fc_rain'), ('Wind', 'fc_wind'), ('Humidity', 'fc_humidity'),
                                        ('Daylight', 'fc_daylight')])]
    hour = lambda i: box(24 + i * 54, 56, 50, 172, 'b_sage' if i == 0 else None, 20, [  # the first column is now
        label('--', 0, 10, 'f20', 't_accent' if i == 0 else 't_muted', id=f'fc_h{i}_time', align='TOP_MID'),
        image('img_wx_cloud', 0, 36, id=f'fc_h{i}_icon', align='TOP_MID'),
        label('--', 0, 80, 'f24', id=f'fc_h{i}_temp', align='TOP_MID'),
        {'bar': dict(id=f'fc_h{i}_bar', y=114, width=10, height=26, align='TOP_MID', min_value=0, max_value=100,
                     value=0, styles='b_bar', radius=5, indicator={'styles': 'b_rain', 'radius': 5})},
        muted('', 0, 146, 'f16', id=f'fc_h{i}_rain', align='TOP_MID'),
    ], bg_opa='COVER' if i == 0 else 'TRANSP')

    def day(i):  # day, icon, rain, low, the range bar on the week's scale (today's marks now), high
        y = 14 + 34 * i
        now = [box(0, -2, 12, 12, 'b_ink', 6, id='fc_now_marker', border_width=2, hidden=True)] if i == 0 else []
        return [label('--', 28, y + 4, id=f'fc_d{i}_day'),
                image('img_wx_cloud', 126, y - 3, id=f'fc_d{i}_icon'),
                muted('', 182, y + 8, 'f18', id=f'fc_d{i}_rain', width=70),
                muted('', 262, y + 4, id=f'fc_d{i}_low', width=40, text_align='RIGHT'),
                box(316, y + 13, 302, 8, 'b_bar', 4, [fixed_box(0, 0, 0, 8, 'mustard', 4, id=f'fc_d{i}_range'), *now],
                    id=f'fc_d{i}_track'),
                label('', 632, y + 4, id=f'fc_d{i}_high', width=48)]
    return chrome(TITLES['forecast'], 'link_forecast', position, [
        art('forecast_hero', left),
        label('Today', x, y + 30, 'f24', 'sky_soft'),
        label('--°', x - 4, y + 56, 'f128', 'sky_text', id='fc_now'),
        label('--', x, y + 196, 'f26', 'sky_text', id='fc_condition', width=390, long_mode='DOT'),
        label('', x, y + 232, role='sky_soft', id='fc_summary', width=390, long_mode='DOT'),
        *tiles,
        card(hours, [muted('Next 12 hours', 24, 20),
                     muted('Rain', -24, 20, id='fc_rain_caption', align='TOP_RIGHT'),
                     *map(hour, range(12))]),
        card(week, [w for i in range(7) for w in day(i)]),
    ], muted('Waiting for forecast', 222, SUBTITLE_Y, id='fc_updated', width=400, long_mode='DOT'))


def lights(position):
    left, right = columns(CONTENT, 640, 520)
    shelves, tv = stack(right, 252, 244)
    x, y = left.x + 40, left.y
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
    return chrome(TITLES['lights'], 'link_lights', position, [
        art('lights_hero', left),
        amber(main['name'], 34, 'f26'),
        label('--', x - 2, y + 64, 'f96', 'amber_text', id='tv_brightness_value'),
        amber('Waiting', 176, 'f24', id='tv_group_state'),
        amber('--', 176, 'f24', id='tv_tone_value', hidden=True),
        switch('tv_group_toggle', x + 444, y + 168, 120, 64, f"{main['key']}_toggle", dark=True,
               optimistic=turning('tv_group_state', 'tv_group_toggle')),
        amber('Brightness', 292),
        *[text_button(f'light_level_{p}', x + 143 * i, y + 322, 131, 64, f"{main['key']}_{p}", f'{p}%',
                      style='choice_dark',
                      optimistic=check_only('light_level_', levels, p, set_text('tv_brightness_value', f'{p}%')))
          for i, p in enumerate(levels)],
        amber('White tone', 402),
        *[text_button(f'light_tone_{t}', x + 184 * i, y + 432, 172, 56, f"{main['key']}_{t}", t.title(),
                      style='choice_dark', dot=f'tone_{t}', optimistic=check_only('light_tone_', tones, t))
          for i, t in enumerate(tones)],
        card(shelves, [muted('Other lights', 28, 24, 'f24'), *shelf_rows]),
        fixed_card(tv, 'navy', [
            art('tv_art', Rect(292, 28, 200, 140)),
            label(media['name'], 28, 26, 'f24', 'tv_soft'),
            label('Waiting', 28, 62, 'f36', 'tv_text', id='tv_media_state', width=256, long_mode='DOT'),
            button('tv_play_button', 28, 146, 72, 72, 'tv_play_pause', [image('img_play', 3, 0, align='CENTER')],
                   style='round_light'),
        ]),
    ])


def air(position):
    rooms_row, purifier = stack(CONTENT, 300, 196)
    modes = [('fan_off', 'Off'), ('fan_low', 'Low'), ('fan_medium', 'Medium'), ('fan_high', 'High')]

    def room(r, name, art, prefix, metric_name='', metric=None):
        quality = [muted(metric_name, 28, 254),  # the grade chip follows the caption (about 14 px a character)
                   chip('--', 28 + 14 * (len(metric_name) + 1), 252, 'f18m', ['b_neutral', 't_muted'], (12, 2), 14,
                        id=f'{metric}_level'),
                   label('--', -28, 254, id=metric, align='TOP_RIGHT')] if metric else \
            [muted('No air-quality sensor', 28, 254, 'f20')]
        return card(r, [muted(name, 28, 24, 'f24'),
                        image(art, -22, 22, 'i_teal', align='TOP_RIGHT'),
                        label('--°', 26, 100, 'f64', id=f'{prefix}_temperature'),
                        muted('Humidity', 28, 196),
                        label('--', -28, 196, id=f'{prefix}_humidity', align='TOP_RIGHT'),
                        rule(28, 236, r.w - 56), *quality])
    specs = [(r['name'], f"img_mask_{r['icon']}", wid(r),
              *((r['quality']['label'], f"{wid(r)}_{r['quality']['key']}") if 'quality' in r else ()))
             for r in HOUSE['rooms']]
    gap = 22
    width, spare = divmod(rooms_row.w - gap * (len(specs) - 1), len(specs))
    rooms = zip(columns(rooms_row, *[width + (i < spare) for i in range(len(specs))], gap=gap), specs)
    return chrome(TITLES['air'], 'link_air', position, [
        *[room(r, *spec) for r, spec in rooms],
        fixed_card(purifier, 'teal_dark', [
            art('purifier_art', Rect(0, 0, 300, purifier.h)),
            label(HOUSE['purifier']['caption'], 270, 48, 'f20', 'teal_soft'),
            label('Waiting', 270, 80, 'f48', 'teal_text', id='air_fan_state'),
            *[text_button(f'{c}_button', 592 + 143 * i, 58, 131, 80, c, t, font='f24', style='choice_teal',
                          optimistic=check_only('', [f'{m}_button' for m, _ in modes], f'{c}_button',
                                                set_text('air_fan_state', 'Off' if c == 'fan_off' else f'{t}…')))
              for i, (c, t) in enumerate(modes)],
        ]),
    ])


def power(position):
    left, right = columns(CONTENT, 460, 700)
    x, y = left.x + 36, left.y
    soft = lambda text, dy, font: label(text, x, y + dy, font, 'ink_soft')
    rows = []
    for i, plug in enumerate(HOUSE['power']['plugs']):
        name, id, icon = plug['name'], f'watts_{wid(plug)}', plug['icon']
        ry, locked = 100 + 76 * i, plug.get('locked', False)  # the device chip switches the plug
        tap = lambda double: [{'lambda': f'id(plug_tap)->execute({i}, {str(double).lower()});'}]
        rows += [
            box(32, ry, 52, 52, 'b_warm_chip', 16, [image(f'img_mask_{icon}', 0, 0, 'i_warm', align='CENTER',
                                                          id=f'{id}_icon')],
                id=f'{id}_chip', clickable=True, ext_click_area=12, pressed={'bg_opa': '60%'}, on_click=tap(False),
                **({'on_double_click': tap(True)} if locked else {})),
            label(name, 100, ry + 11, 'f24', id=f'{id}_name'),
            {'bar': dict(id=f'{id}_bar', x=300, y=ry + 17, width=240, height=18, min_value=0, max_value=100, value=0,
                         styles='b_bar', radius=9, indicator={'bg_color': fixed('mustard'), 'radius': 9})},
            label('--', -32, ry + 9, 'f26m', id=id, align='TOP_RIGHT'),
            *([box(70, ry + 34, 24, 24, ['b_card', 'border_plan'], 12,  # lock badge on the chip's corner
                   [image('img_mask_lock', 0, 0, 'i_muted', align='CENTER')], border_width=2)] if locked else []),
        ]
    return chrome(TITLES['power'], 'link_power', position, [
        art('power_hero', left),
        soft('Grid today', 34, 'f24'),
        label('--', x - 2, y + 126, 'f96', 'cream', id='grid_energy'),
        soft('kWh used', 236, 'f26'),
        label('--', x - 2, y + 282, 'f64', 'gold', id='grid_cost'),
        soft('so far today', 360, 'f22'),
        card(right, [muted('Live device power', 32, 32, 'f24'),
                     label('--', -32, 18, 'f48', id='watts_total', align='TOP_RIGHT'), *rows]),
    ])


def alerts(position):
    # The floor plan on the left and the list beside it, or the list alone for a home without a plan.
    plan, listing = columns(CONTENT, 736, 424) if floorplan.PLAN else (None, CONTENT)
    a = HOUSE['alerts']
    sections = [  # (heading, rows): name, small text, ID stem, chip suffix, small text's suffix
        ('PRESENCE', [(p['name'], '--', f'{wid(p)}_presence', '_state', '_time') for p in a['presence']]),
        ('DOORS AND WINDOWS', [(c['name'], '--', wid(c), '_state', '_time') for c in a['contacts']]),
        ('LEAKS AND BATTERIES', [(k['name'], 'leak', wid(k), '_state', None) for k in a['leaks']]
         + [(b['name'], 'battery', wid(b), '', None) for b in a['batteries']]),
    ]
    sections = [(heading, rows) for heading, rows in sections if rows]
    rows, y = [], 8
    for heading, entries in sections:
        rows.append(muted(heading, 24, y + 10, 'f16m'))
        y += 32
        for i, (name, sub, key, chip_suffix, sub_suffix) in enumerate(entries):
            state = key + chip_suffix
            small = muted(sub, 0, 0, 'f16', **({'id': key + sub_suffix} if sub_suffix else {}),
                          align_to={'id': f'{state}_name', 'align': 'OUT_RIGHT_BOTTOM', 'x': 8, 'y': -3})
            del small['label']['x'], small['label']['y']  # placed by align_to
            rows += [label(name, 24, y + 9, id=f'{state}_name'), small,
                     chip('--', -24, y + 8, 'f18m', ['b_neutral', 't_muted'], (12, 3), 15, id=state, align='TOP_RIGHT'),
                     *([rule(24, y + 41, listing.w - 48)] if i < len(entries) - 1 else [])]
            y += 42
    if y > listing.h:
        raise HouseError(f'house.yaml: alerts: the list is {y} px tall and its card {listing.h} px; '
                         'it holds about nine items with all three headings')
    return chrome(TITLES['alerts'], 'link_alerts', position, [
        *([card(plan, floorplan.widgets(), styles='b_plan', border_width=0)] if plan else []),
        card(listing, rows),
    ], chip('', 316, 38, 'f20m', ['b_alert', 't_alert'], (16, 6), 18, id='alerts_count', hidden=True))


def tube(position):
    return chrome(TITLES['tube'], 'link_tube', position, tube_pane.body(), tube_pane.updated())


# (file and id stem, title, builder): page `<stem>_page`, pill `link_<stem>`, YAML `panes/<stem>.yaml`.
BUILDERS = dict(home=home, forecast=forecast, lights=lights, air=air, power=power, alerts=alerts, tube=tube)
PANES = [(p['kind'], p['title'], BUILDERS[p['kind']]) for p in HOUSE['panes']]


# ------------------------------------------------------------------ dialogs (top layer)
def dialogs():
    status, confirm, inset = centered(760, 580, y=76), centered(540, 328), 36
    col = lambda i: inset + 233 * i  # three columns: reading tiles and theme buttons
    hide = lambda id: {'lvgl.widget.hide': id}

    def brightness(i, name, sub, key):  # previews while dragged, stores on release
        y = 218 + 62 * i
        return [label(name, inset, y + 4), muted(sub, inset, y + 32, 'f16'),
                {'slider': dict(id=f'{key}_slider', x=266, y=y + 22, width=366, height=10, min_value=5, max_value=100,
                                value=50, styles='b_bar', radius=5, indicator={'styles': 'b_accent', 'radius': 5},
                                knob={'styles': 'border_accent', 'bg_color': fixed('white'), 'bg_opa': 'COVER',
                                      'border_width': 2, 'pad_all': 11, 'radius': 16},
                                on_value=[{'lambda': f'lv_label_set_text(id({key}_value), str_sprintf("%d %%", (int) x)'
                                                     f'.c_str());\nid(preview_backlight)->execute(x);'}],
                                on_release=[{'lambda': f'id(set_backlight_level)->execute("{key}", '
                                                       f'lv_slider_get_value(id({key}_slider)));'}])},
                label('-- %', -inset, y + 12, id=f'{key}_value', align='TOP_RIGHT')]

    # The confirmation for the locked plug (the first plug's words when none is locked; it never opens then).
    locked = next((p for p in HOUSE['power']['plugs'] if p.get('locked')), HOUSE['power']['plugs'][0])
    lock_name = locked['name'].lower()

    def theme(i, option, icon):
        key = option.lower()
        return {'button': dict(id=f'theme_{key}', x=col(i), y=446, width=221, height=56, **LOOKS['choice_light'],
                               checked={'styles': 'b_accent', 'border_color': fixed('white'), 'border_opa': 'TRANSP',
                                        'text_color': fixed('white')},
                               on_click=[{'lambda': f'id(choose_theme)->execute("{option}");'}],
                               widgets=[image(f'img_mask_{icon}', -36, 0, 'i_ink', align='CENTER',
                                              id=f'theme_{key}_icon'), caption(option, x=14)])}
    return [
        dialog('tab5_details', status, [
            label('Status', inset, 24, 'f36'),
            {'button': dict(x=-inset, y=24, align='TOP_RIGHT', width=120, height=52, **LOOKS['choice_light'],
                            on_click=[hide('tab5_details')], widgets=[caption('Close')])},
            *[box(col(i), 96, 221, 70, 'b_neutral', 18, [muted(name, 16, 9, 'f16'), label('--', 16, 32, 'f24', id=id)])
              for i, (name, id) in enumerate([('Wi-Fi', 'wifi_value'), ('Battery', 'battery_value'),
                                              ('Power', 'power_value')])],
            muted('SCREEN BRIGHTNESS', inset, 192, 'f16m'),
            *[w for i, row in enumerate([('While in use', 'for 30 s after a touch', 'backlight_active'),
                                         ('When idle', 'daytime', 'backlight_idle'),
                                         ('At night', 'after sunset', 'backlight_night')])
              for w in brightness(i, *row)],
            muted('THEME', inset, 418, 'f16m'),
            *[theme(i, *t) for i, t in enumerate([('Auto', 'auto'), ('Light', 'sun'), ('Dark', 'moon')])],
            muted('Auto switches to dark at sunset and back at sunrise. From 02:00 to dawn the screen sleeps in red '
                  'and sound is muted.', inset, 516, 'f16', width=status.w - 2 * inset, long_mode='WRAP'),
        ]),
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
        # Shown while an over-the-air update writes flash (tab5.yaml's ota triggers), so the panel doesn't look hung.
        box(0, 0, 1280, 720, id='update_screen', hidden=True, bg_color=0x000000, children=[
            image('img_golden_asleep_0', 0, -80, id='update_yoshi', align='CENTER'),
            label('Updating', 0, 130, 'f48', 'white', align='CENTER'),
            label('Starting', 0, 196, 'f24', 'on_green', id='update_progress', align='CENTER'),
        ]),
    ]
