"""Generate the Tab5 dashboard layout from one source.

Writes, relative to the repository root:
  packages/panes/*.yaml          six panes, the page list and the dialogs (LVGL top layer)
  packages/dashboard-ui.yaml     palette substitutions, fonts, images and the theme styles
  packages/dashboard-theme.h     the same palette for C++ (state chips, markers, power rows)

Every colour that changes between light and dark lives in a shared LVGL style ("role");
`apply_theme` rewrites those styles, so widgets never carry themed colours inline.
Run from the repository root:  python3 tools/lay_out_panes.py
"""
from pathlib import Path
import yaml

ROOT = Path('.')
PANES = ROOT / 'packages/panes'

LIGHT = dict(canvas='#F1EFE6', surface='#FFFEFA', ink='#1C2B25', muted='#4D6157', line='#D2D9CC', sage='#E3ECE0',
             sage_border='#C9D7C7', accent='#22523D', accent_ink='#22523D', neutral='#ECEFE6', dot='#9AA89F',
             switch_off='#C3CCC0', alert='#F2E0CC', alert_ink='#683511', open='#B4552D', open_chip='#F6DCCF',
             open_ink='#7A2E12', warm_chip='#F6EBCB', warm_ink='#6A4A0C', room='#FFFEFA', room_quiet='#F4F2EA',
             plan='#E3E7DC', occupied='#D6E8D6', teal='#2E6E73', teal_chip='#DCEBEC', disabled_ink='#52645B',
             tile_off='#ECEFE6', bar='#ECEFE6', rain='#3E7CB1', neutral_pressed='#D9E1D4')
DARK = dict(canvas='#111714', surface='#1A221E', ink='#E8EEE9', muted='#9DAEA4', line='#2D3933', sage='#1F3529',
            sage_border='#2F4A3B', accent='#3F8C64', accent_ink='#9ED8B4', neutral='#232C27', dot='#4A5852',
            switch_off='#3A4640', alert='#3B2919', alert_ink='#F0C597', open='#E07A4F', open_chip='#45231A',
            open_ink='#F5B29A', warm_chip='#352C17', warm_ink='#E8C46C', room='#1F2823', room_quiet='#19201C',
            plan='#141B17', occupied='#1D3B2B', teal='#7FC3C6', teal_chip='#1C3537', disabled_ink='#7D8C84',
            tile_off='#1E2622', bar='#2A342F', rain='#7DB2E0', neutral_pressed='#2E3A33')

# Shared styles: id -> {LVGL style property: palette key}.
ROLES = {
    'b_canvas': {'bg_color': 'canvas'}, 'b_card': {'bg_color': 'surface', 'border_color': 'line'},
    'b_surface': {'bg_color': 'surface'}, 'b_line': {'bg_color': 'line'}, 'b_neutral': {'bg_color': 'neutral'},
    'b_bar': {'bg_color': 'bar'}, 'b_dot': {'bg_color': 'dot'}, 'b_accent': {'bg_color': 'accent'},
    'b_ink': {'bg_color': 'ink', 'border_color': 'surface'}, 'b_sage': {'bg_color': 'sage'},
    'b_alert': {'bg_color': 'alert'}, 'b_alert_ink': {'bg_color': 'alert_ink'}, 'b_open': {'bg_color': 'open'},
    'b_warm_chip': {'bg_color': 'warm_chip'}, 'b_plan': {'bg_color': 'plan'}, 'b_room': {'bg_color': 'room'},
    'b_room_quiet': {'bg_color': 'room_quiet'}, 'b_occupied': {'bg_color': 'occupied', 'border_color': 'accent'},
    'b_tile': {'bg_color': 'surface', 'border_color': 'sage_border'}, 'b_tile_pressed': {'bg_color': 'neutral_pressed'},
    'b_tile_disabled': {'bg_color': 'tile_off', 'border_color': 'line'},
    'b_fan_on': {'bg_color': 'teal_chip', 'border_color': 'teal'}, 'b_switch_off': {'bg_color': 'switch_off'},
    'b_rain': {'bg_color': 'rain'}, 'border_plan': {'border_color': 'plan'}, 'border_dot': {'border_color': 'dot'},
    'border_accent': {'border_color': 'accent'},
    't_ink': {'text_color': 'ink'}, 't_muted': {'text_color': 'muted'}, 't_accent': {'text_color': 'accent_ink'},
    't_alert': {'text_color': 'alert_ink'}, 't_disabled': {'text_color': 'disabled_ink'}, 't_rain': {'text_color': 'rain'},
    'i_ink': {'image_recolor': 'ink'}, 'i_teal': {'image_recolor': 'teal'}, 'i_muted': {'image_recolor': 'muted'}, 'i_warm': {'image_recolor': 'warm_ink'},
    'i_dot': {'image_recolor': 'dot'}, 'i_alert': {'image_recolor': 'alert_ink'}, 'i_accent': {'image_recolor': 'accent_ink'},
    'a_track': {'arc_color': 'sage'},
}
FIXED = dict(gold='#F0C75E', amber='#E9A23B', amber_soft='#E9C99A', amber_text='#FFF6E6', brown='#2B2219',
             brown_line='#5A4A36', brown_raised='#3A2E20', brown_disabled='#8C7B66', tone_warm='#F5B963',
             tone_neutral='#F6E7C8', tone_cool='#DCE9F2', navy='#1F2A3A', navy_line='#4A5B78', tv_soft='#AFC0D8',
             tv_text='#F2F5FA', teal_dark='#1F4F53', teal_line='#4D8A8C', teal_soft='#A9CFCD', teal_text='#F2FAF9',
             teal_btn='#2E6E73', teal_disabled='#7FA7A8', ink_soft='#C9BE9E', cream='#FBF6E9', on_green='#B9CDBE',
             white='#FFFEFA', warm='#D97A3A', mustard='#D9A42E', sky_soft='#AFC4D8', sky_text='#F2F6FA',
             sky_chip='#2F5470', scrim='#1C2B25')
X = lambda name: '0x' + FIXED[name][1:]


# ------------------------------------------------------------------ widget helpers
def label(text, x=0, y=0, font='f22', role='t_ink', **kw):
    w = dict(x=x, y=y, text=text, text_font=font)
    if isinstance(role, list):
        w['styles'] = role
    elif role.startswith('0x'):
        w['text_color'] = role
    elif role in FIXED:
        w['text_color'] = X(role)
    elif role:
        w['styles'] = role
    w.update(kw)
    return {'label': w}


def box(x, y, w, h, styles=None, radius=0, children=(), **kw):
    o = dict(x=x, y=y, width=w, height=h, bg_opa='COVER', radius=radius, border_width=0, pad_all=0,
             clickable=False, scrollable=False)
    if styles:
        o['styles'] = styles
    o.update(kw)
    if children:
        o['widgets'] = list(children)
    return {'obj': o}


def fixed_box(x, y, w, h, color, radius=0, children=(), **kw):
    return box(x, y, w, h, None, radius, children, bg_color=X(color), **kw)


def card(x, y, w, h, children=(), **kw):
    kw.setdefault('border_width', 1)
    return box(x, y, w, h, kw.pop('styles', 'b_card'), 32, children, **kw)


def fixed_card(x, y, w, h, color, children=(), **kw):
    return fixed_box(x, y, w, h, color, 32, children, **kw)


def image(src, x=0, y=0, recolor=None, **kw):
    i = dict(x=x, y=y, src=src)
    if recolor:
        i['styles'] = recolor
        i['image_recolor_opa'] = 'COVER'
    i.update(kw)
    return {'image': i}


def hero(name, x, y, w, h, id=None):
    """A hero card stored as an alpha top strip, an opaque middle and an alpha bottom strip."""
    kids = [image(f'img_{name}_top', 0, 0, **({'id': f'{id}_top'} if id else {})),
            image(f'img_{name}_mid', 0, 32, **({'id': f'{id}_mid'} if id else {})),
            image(f'img_{name}_bot', 0, h - 32, **({'id': f'{id}_bot'} if id else {}))]
    return {'obj': dict(x=x, y=y, width=w, height=h, bg_opa='TRANSP', border_width=0, pad_all=0, radius=0,
                        clickable=False, scrollable=False, widgets=kids)}


def rule(x, y, w):
    return box(x, y, w, 1, 'b_line')


def command(cmd, optimistic=None):
    actions = []
    if optimistic:
        actions.append({'lambda': optimistic})
    actions.append({'script.execute': {'id': 'send_panel_command', 'command': cmd}})
    return actions


# Button looks. Themed ones use shared styles; the dark hero buttons keep fixed colours.
def look(name):
    if name == 'tile':
        return dict(styles='b_tile', radius=32, border_width=1, shadow_width=0, pressed={'styles': 'b_tile_pressed'},
                    disabled={'styles': 'b_tile_disabled', 'recolor_opa': 'TRANSP'})
    if name == 'choice_light':
        return dict(styles=['b_tile', 't_ink'], radius=18, border_width=1, shadow_width=0,
                    pressed={'styles': 'b_tile_pressed'})
    if name == 'choice_dark':
        return dict(radius=18, border_width=1, border_color=X('brown_line'), bg_color=X('brown'), bg_opa='COVER',
                    shadow_width=0, text_color=X('amber_text'), pressed={'bg_color': X('brown_raised')},
                    checked={'bg_color': X('gold'), 'border_color': X('gold'), 'text_color': X('brown')},
                    disabled={'text_color': X('brown_disabled'), 'border_color': X('brown_raised')})
    if name == 'choice_teal':
        return dict(radius=22, border_width=1, border_color=X('teal_line'), bg_color=X('teal_dark'), bg_opa='COVER',
                    shadow_width=0, text_color=X('teal_text'), pressed={'bg_color': X('teal_btn')},
                    checked={'bg_color': X('teal_text'), 'border_color': X('teal_text'), 'text_color': X('teal_dark')},
                    disabled={'text_color': X('teal_disabled')})
    if name == 'round_light':
        return dict(radius=36, border_width=0, bg_color=X('tv_text'), bg_opa='COVER', shadow_width=0,
                    pressed={'bg_color': X('tv_soft')}, disabled={'bg_color': X('navy_line')})
    raise KeyError(name)


def button(id, x, y, w, h, cmd, children=(), style='choice_light', optimistic=None, **kw):
    b = dict(id=id, x=x, y=y, width=w, height=h, pad_all=0, **look(style), state={'disabled': True},
             on_click=command(cmd, optimistic))
    b.update(kw)
    if children:
        b['widgets'] = list(children)
    return {'button': b}


def text_button(id, x, y, w, h, cmd, text, font='f22', style='choice_light', dot=None, optimistic=None):
    kids = [{'label': dict(align='CENTER', x=12 if dot else 0, text=text, text_font=font)}]
    if dot:
        kids.insert(0, fixed_box(26, 0, 18, 18, dot, 9, align='LEFT_MID', border_width=2,
                                 border_color=X('brown_line')))
    return button(id, x, y, w, h, cmd, kids, style=style, optimistic=optimistic)


def switch(id, x, y, w, h, cmd=None, dark=False, optimistic=None, **kw):
    if dark:
        s = dict(bg_color=X('brown_line'), bg_opa='COVER',
                 indicator={'bg_color': X('brown_line'), 'checked': {'bg_color': X('amber')}},
                 knob={'bg_color': X('amber_text'), 'pad_all': -5})
    else:
        s = dict(styles='b_switch_off', indicator={'styles': 'b_switch_off', 'checked': {'styles': 'b_accent'}},
                 knob={'bg_color': X('white'), 'pad_all': -5})
    s.update(id=id, x=x, y=y, width=w, height=h, disabled={'bg_opa': '50%'})
    if cmd:
        s['state'] = {'disabled': True}
        s['on_click'] = command(cmd, optimistic)
    s.update(kw)
    return {'switch': s}


def header(title, link, extra=()):
    pill = {'label': dict(id=link, align='TOP_RIGHT', x=-48, y=32, height=44, text='Connecting', text_font='f20m',
                          styles=['b_sage', 't_accent'], bg_opa='COVER', radius=22, pad_left=38, pad_right=18,
                          pad_top=10, widgets=[box(-22, 0, 12, 12, 'b_accent', 6, align='LEFT_MID')])}
    return [label(title, 48, 30, 'f36'), *extra, pill]


def markers(active, n=6):
    dots, x = [], 0
    for i in range(1, n + 1):
        w = 40 if i == active else 10
        dots.append(box(x, 0, w, 10, 'b_accent' if i == active else 'b_dot', 5))
        x += w + 12
    return {'obj': dict(align='BOTTOM_MID', y=-34, width=x - 12, height=10, bg_opa='TRANSP', border_width=0,
                        pad_all=0, clickable=False, scrollable=False, widgets=dots)}


def write(name, widgets):
    (PANES / f'{name}.yaml').write_text(yaml.safe_dump(widgets, sort_keys=False, allow_unicode=True, width=120))


def pending(target, text):
    return f'lv_label_set_text(id({target}), "{text}");'


# ------------------------------------------------------------------ Home
def reading_tile(i, caption, id):
    return box(36 + i * 233, 96, 221, 70, 'b_neutral', 18, [
        label(caption, 16, 9, 'f16', 't_muted'),
        label('--', 16, 32, 'f24', 't_ink', id=id),
    ])


def brightness_row(i, name, sub_text, key):
    y = 218 + 62 * i
    return [
        label(name, 36, y + 4, 'f22', 't_ink'),
        label(sub_text, 36, y + 32, 'f16', 't_muted'),
        {'slider': dict(id=f'{key}_slider', x=266, y=y + 22, width=366, height=10, min_value=5, max_value=100,
                        value=50, styles='b_bar', radius=5, indicator={'styles': 'b_accent', 'radius': 5},
                        knob={'styles': 'border_accent', 'bg_color': X('white'), 'bg_opa': 'COVER', 'border_width': 2,
                              'pad_all': 11, 'radius': 16},
                        on_value=[{'lambda': f'lv_label_set_text(id({key}_value), str_sprintf("%d %%", (int) x).c_str());\n'
                                             f'id(preview_backlight)->execute(x);'}],
                        on_release=[{'lambda': f'id(set_backlight_level)->execute("{key}", lv_slider_get_value(id({key}_slider)));'}])},
        label('-- %', -36, y + 12, 'f22', 't_ink', id=f'{key}_value', align='TOP_RIGHT'),
    ]


def theme_button(i, option, icon):
    return {'button': dict(id=f'theme_{option.lower()}', x=36 + i * 233, y=446, width=221, height=56,
                           **look('choice_light'),
                           checked={'styles': 'b_accent', 'border_color': X('white'), 'border_opa': 'TRANSP',
                                    'text_color': X('white')},
                           on_click=[{'lambda': f'id(choose_theme)->execute("{option}");'}],
                           widgets=[image(f'img_mask_{icon}', -36, 0, 'i_ink', align='CENTER', id=f'theme_{option.lower()}_icon'),
                                    {'label': dict(x=14, align='CENTER', text=option, text_font='f22')}])}


details = {'obj': dict(
    id='tab5_details', x=0, y=0, width=1280, height=720, bg_color=X('scrim'), bg_opa='45%', border_width=0,
    radius=0, pad_all=0, hidden=True, clickable=True, scrollable=False,
    on_click=[{'lvgl.widget.hide': 'tab5_details'}],
    widgets=[card(260, 76, 760, 580, [
        label('Status', 36, 24, 'f36'),
        {'button': dict(x=-36, y=24, align='TOP_RIGHT', width=120, height=52, **look('choice_light'),
                        on_click=[{'lvgl.widget.hide': 'tab5_details'}],
                        widgets=[{'label': dict(align='CENTER', text='Close', text_font='f22')}])},
        reading_tile(0, 'Wi-Fi', 'wifi_value'), reading_tile(1, 'Battery', 'battery_value'),
        reading_tile(2, 'Power', 'power_value'),
        label('SCREEN BRIGHTNESS', 36, 192, 'f16m', 't_muted'),
        *brightness_row(0, 'While in use', 'for 30 s after a touch', 'backlight_active'),
        *brightness_row(1, 'When idle', 'daytime', 'backlight_idle'),
        *brightness_row(2, 'At night', 'after sunset', 'backlight_night'),
        label('THEME', 36, 418, 'f16m', 't_muted'),
        theme_button(0, 'Auto', 'auto'), theme_button(1, 'Light', 'sun'), theme_button(2, 'Dark', 'moon'),
        label('Auto switches to dark at sunset and back at sunrise. From 02:00 to dawn the screen sleeps in red and sound is muted.',
              36, 516, 'f16', 't_muted', width=688, long_mode='WRAP'),
    ], clickable=True, shadow_width=48, shadow_opa='25%', shadow_color=X('scrim'))])}

status_button = {'button': dict(id='status_button', align='TOP_RIGHT', x=-196, y=32, width=132, height=44,
                                **look('choice_light'), pad_all=0,
                                on_click=[{'lvgl.widget.show': 'tab5_details'}],
                                widgets=[image('img_mask_sliders', 14, 0, 'i_ink', align='LEFT_MID'),
                                         {'label': dict(x=46, align='LEFT_MID', text='Status', text_font='f20m')}])}
status_button['button']['radius'] = 22
home_pill = header('Home', 'link_home', [label('Waiting for time', 168, 44, 'f22', 't_muted', id='clock_date',
                                               width=420, long_mode='DOT'), status_button])
TOGGLE_FAN = ('const bool on = !lv_obj_has_state(id(home_fan_switch), LV_STATE_CHECKED);\n'
              'tab5_dashboard::check(id(home_fan_switch), on);\n'
              'tab5_dashboard::check(id(home_fan_button), on);\n'
              'lv_label_set_text(id(home_fan_state), on ? "Turning on…" : "Turning off…");')
TOGGLE_LIGHTS = ('const bool on = !lv_obj_has_state(id(home_lights_button), LV_STATE_CHECKED);\n'
                 'tab5_dashboard::check(id(home_lights_button), on);\n'
                 'lv_label_set_text(id(home_lights_state), on ? "Turning on…" : "Turning off…");')
home = [
    *home_pill,
    hero('home_hero', 48, 100, 640, 520, id='home_hero'),
    image('img_moon_0', 500, 162, id='home_moon', hidden=True),
    label('--:--', 84, 120, 'f128', 'white', id='clock_time'),
    label('--°', 88, 284, 'f64', 'white', id='outside_temperature'),
    label('Waiting for weather', 248, 292, 'f26', 'white', id='outside_condition', width=400, long_mode='DOT'),
    label('Forecast unavailable', 248, 326, 'f22', 'on_green', id='today_forecast', width=420, long_mode='DOT'),
    card(712, 100, 520, 200, [
        label('Living Room', 32, 26, 'f24', 't_muted'),
        label('--°', 30, 56, 'f64', 't_ink', id='home_temperature'),
        label('', 32, 140, 'f22', 't_muted', id='home_humidity'),
        {'arc': dict(id='home_temp_arc', x=352, y=30, width=136, height=136, min_value=150, max_value=300,
                     value=150, start_angle=135, end_angle=45, adjustable=False, clickable=False, styles='a_track',
                     arc_width=16, arc_rounded=True, pad_all=0, bg_opa='TRANSP',
                     indicator={'arc_width': 16, 'arc_color': X('warm'), 'arc_rounded': True},
                     knob={'bg_opa': 'TRANSP', 'pad_all': 0})},
        image('img_thermo', 405, 64),
    ]),
    button('home_lights_button', 712, 324, 248, 222, 'tv_lights_toggle', [
        image('img_mask_lamp', 22, 22, 'i_muted'),
        label('TV Lights', 24, 132, 'f26m', 't_ink'),
        label('Waiting', 24, 170, 'f22', 't_muted', id='home_lights_state', width=200, long_mode='DOT'),
    ], style='tile', optimistic=TOGGLE_LIGHTS,
        checked={'styles': 'b_warm_chip', 'border_color': X('amber')}),
    button('home_fan_button', 984, 324, 248, 222, 'fan_toggle', [
        image('img_mask_fan', 22, 22, 'i_teal'),
        switch('home_fan_switch', -22, 26, 64, 36, align='TOP_RIGHT', clickable=False),
        label('Purifier', 24, 132, 'f26m', 't_ink'),
        label('Waiting', 24, 170, 'f22', 't_muted', id='home_fan_state', width=200, long_mode='DOT'),
    ], style='tile', optimistic=TOGGLE_FAN, checked={'styles': 'b_fan_on', 'border_width': 2}),
    box(712, 570, 520, 50, 'b_alert', 25, [
        image('img_mask_drop', 20, 0, 'i_alert', align='LEFT_MID'),
        label('Waiting', 54, 0, 'f20', 't_alert', id='home_alert', align='LEFT_MID', width=446, long_mode='DOT'),
    ], id='home_alert_bar', hidden=True),
    markers(1),
]
write('home', home)

# ------------------------------------------------------------------ Forecast
chips = []
for i, (caption, id) in enumerate([('Rain', 'fc_rain'), ('Wind', 'fc_wind'), ('Humidity', 'fc_humidity'),
                                    ('Daylight', 'fc_daylight')]):
    chips.append(fixed_box(84 + 200 * (i % 2), 438 + 82 * (i // 2), 188, 70, 'sky_chip', 18, [
        label(caption, 16, 9, 'f18', 'sky_soft'),
        label('--', 16, 33, 'f24', 'sky_text', id=id, width=164, long_mode='DOT'),
    ]))
hours = []
for i in range(12):
    col = box(24 + i * 54, 56, 50, 172, 'b_sage' if i == 0 else None, 20, [
        label('--', 0, 10, 'f20', 't_accent' if i == 0 else 't_muted', id=f'fc_h{i}_time', align='TOP_MID'),
        image('img_wx_cloud', 0, 36, id=f'fc_h{i}_icon', align='TOP_MID'),
        label('--', 0, 80, 'f24', 't_ink', id=f'fc_h{i}_temp', align='TOP_MID'),
        {'bar': dict(id=f'fc_h{i}_bar', y=114, width=10, height=26, align='TOP_MID', min_value=0, max_value=100,
                     value=0, styles='b_bar', radius=5, indicator={'styles': 'b_rain', 'radius': 5})},
        label('', 0, 146, 'f16', 't_muted', id=f'fc_h{i}_rain', align='TOP_MID'),
    ], bg_opa='COVER' if i == 0 else 'TRANSP')
    hours.append(col)
days = []
for i in range(7):
    y = 14 + 34 * i
    track = box(316, y + 13, 302, 8, 'b_bar', 4, [
        fixed_box(0, 0, 0, 8, 'mustard', 4, id=f'fc_d{i}_range'),
        *([box(0, -2, 12, 12, 'b_ink', 6, id='fc_now_marker', border_width=2, hidden=True)] if i == 0 else []),
    ], id=f'fc_d{i}_track')
    days += [
        label('--', 28, y + 4, 'f22', 't_ink', id=f'fc_d{i}_day'),
        image('img_wx_cloud', 126, y - 3, id=f'fc_d{i}_icon'),
        label('', 182, y + 8, 'f18', 't_muted', id=f'fc_d{i}_rain', width=70),
        label('', 262, y + 4, 'f22', 't_muted', id=f'fc_d{i}_low', width=40, text_align='RIGHT'),
        track,
        label('', 632, y + 4, 'f22', 't_ink', id=f'fc_d{i}_high', width=48),
    ]
forecast = [
    *header('Forecast', 'link_forecast', [label('Waiting for forecast', 222, 44, 'f22', 't_muted', id='fc_updated',
                                                width=400, long_mode='DOT')]),
    hero('forecast_hero', 48, 100, 460, 520),
    label('Today', 84, 130, 'f24', 'sky_soft'),
    label('--°', 80, 156, 'f128', 'sky_text', id='fc_now'),
    label('--', 84, 296, 'f26', 'sky_text', id='fc_condition', width=390, long_mode='DOT'),
    label('', 84, 332, 'f22', 'sky_soft', id='fc_summary', width=390, long_mode='DOT'),
    *chips,
    card(532, 100, 700, 236, [
        label('Next 12 hours', 24, 20, 'f22', 't_muted'),
        label('Rain', -24, 20, 'f22', 't_muted', id='fc_rain_caption', align='TOP_RIGHT'),
        *hours,
    ]),
    card(532, 360, 700, 260, days),
    markers(2),
]
write('forecast', forecast)

# ------------------------------------------------------------------ Lights & TV
def exclusive(prefix, values, chosen, extra=''):
    lines = [f'tab5_dashboard::check(id({prefix}{v}), {"true" if v == chosen else "false"});' for v in values]
    return '\n'.join(lines) + ('\n' + extra if extra else '')


LEVELS = [25, 50, 75, 100]
TONES = ['warm', 'neutral', 'cool']
levels = [text_button(f'light_level_{p}', 88 + 143 * i, 422, 131, 64, f'tv_lights_{p}', f'{p}%', style='choice_dark',
                      optimistic=exclusive('light_level_', LEVELS, p, pending('tv_brightness_value', f'{p}%')))
          for i, p in enumerate(LEVELS)]
tones = [text_button(f'light_tone_{t}', 88 + 184 * i, 532, 172, 56, f'tv_lights_{t}', t.title(), style='choice_dark',
                     dot=f'tone_{t}', optimistic=exclusive('light_tone_', TONES, t))
         for i, t in enumerate(TONES)]
shelf_rows = []
for i, (name, state, btn, cmd) in enumerate([('TV Shelf', 'tv_shelf_state', 'tv_shelf_button', 'tv_shelf_toggle'),
                                             ('Office Shelf', 'office_shelf_state', 'office_shelf_button',
                                              'office_shelf_toggle')]):
    y = 66 + 88 * i
    flip = (f'lv_label_set_text(id({state}), lv_obj_has_state(id({btn}), LV_STATE_CHECKED) '
            f'? "Turning on…" : "Turning off…");')
    shelf_rows += [
        box(28, y + 10, 56, 56, 'b_warm_chip', 28, [image('img_mask_bulb', 0, 0, 'i_warm', align='CENTER')]),
        label(name, 102, y + 10, 'f26m'),
        label('Waiting', 102, y + 44, 'f20', 't_muted', id=state),
        switch(btn, -28, y + 14, 88, 48, cmd, align='TOP_RIGHT', optimistic=flip),
    ]
    if i == 0:
        shelf_rows.append(rule(28, y + 84, 464))
lights = [
    *header('Lights & TV', 'link_lights'),
    hero('lights_hero', 48, 100, 640, 520),
    label('TV Lights', 88, 134, 'f26', 'amber_soft'),
    label('--', 86, 164, 'f96', 'amber_text', id='tv_brightness_value'),
    label('Waiting', 88, 276, 'f24', 'amber_soft', id='tv_group_state'),
    label('--', 88, 276, 'f24', 'amber_soft', id='tv_tone_value', hidden=True),
    switch('tv_group_toggle', 532, 268, 120, 64, 'tv_lights_toggle', dark=True,
           optimistic='lv_label_set_text(id(tv_group_state), lv_obj_has_state(id(tv_group_toggle), LV_STATE_CHECKED) '
                      '? "Turning on…" : "Turning off…");'),
    label('Brightness', 88, 392, 'f20', 'amber_soft'),
    *levels,
    label('White tone', 88, 502, 'f20', 'amber_soft'),
    *tones,
    card(712, 100, 520, 252, [label('Other lights', 28, 24, 'f24', 't_muted'), *shelf_rows]),
    fixed_card(712, 376, 520, 244, 'navy', [
        image('img_tv_art', 292, 28),
        label('Family Room TV', 28, 26, 'f24', 'tv_soft'),
        label('Waiting', 28, 62, 'f36', 'tv_text', id='tv_media_state', width=256, long_mode='DOT'),
        button('tv_play_button', 28, 146, 72, 72, 'tv_play_pause', [image('img_play', 3, 0, align='CENTER')],
               style='round_light'),
    ]),
    markers(3),
]
write('lights', lights)

# ------------------------------------------------------------------ Air & Comfort
def room(x, name, art, prefix, caption, metric, level):
    kids = [
        label(name, 28, 24, 'f24', 't_muted'),
        image(art, -22, 22, 'i_teal', align='TOP_RIGHT'),
        label('--°', 26, 100, 'f64', 't_ink', id=f'{prefix}_temperature'),
        label('Humidity', 28, 196, 'f22', 't_muted'),
        label('--', -28, 196, 'f22', 't_ink', id=f'{prefix}_humidity', align='TOP_RIGHT'),
        rule(28, 236, 324),
    ]
    if metric:
        kids += [label(caption, 28, 254, 'f22', 't_muted'),
                 label('--', 28 + 14 * len(caption) + 14, 252, 'f18m', ['b_neutral', 't_muted'], id=level,
                       bg_opa='COVER', radius=14, pad_left=12, pad_right=12, pad_top=2, pad_bottom=2),
                 label('--', -28, 254, 'f22', 't_ink', id=metric, align='TOP_RIGHT')]
    else:
        kids.append(label('No air-quality sensor', 28, 254, 'f20', 't_muted'))
    return card(x, 100, 380, 300, kids)


MODES = [('fan_off', 'Off'), ('fan_low', 'Low'), ('fan_medium', 'Medium'), ('fan_high', 'High')]
modes = [text_button(f'{c}_button', 592 + 143 * i, 58, 131, 80, c, t, font='f24', style='choice_teal',
                     optimistic=exclusive('', [f'{m}_button' for m, _ in MODES], f'{c}_button',
                                          pending('air_fan_state', 'Off' if c == 'fan_off' else f'{t}…')))
         for i, (c, t) in enumerate(MODES)]
air = [
    *header('Air & Comfort', 'link_air'),
    room(48, 'Living Room', 'img_mask_sofa_room', 'living', 'PM2.5', 'living_pm', 'living_pm_level'),
    room(450, 'Office', 'img_mask_desk_room', 'office', 'CO₂', 'office_co2', 'office_co2_level'),
    room(852, 'Bedroom', 'img_mask_bed_room', 'bedroom', '', None, None),
    fixed_card(48, 424, 1184, 196, 'teal_dark', [
        hero('purifier_art', 0, 0, 300, 196),
        label('Living Room Purifier · Core 200S', 270, 48, 'f20', 'teal_soft'),
        label('Waiting', 270, 80, 'f48', 'teal_text', id='air_fan_state'),
        *modes,
    ]),
    markers(4),
]
write('air', air)

# ------------------------------------------------------------------ Power
rows = []
for i, (name, id, icon) in enumerate([('TV', 'watts_tv', 'img_mask_dev_tv'),
                                      ('Server', 'watts_server', 'img_mask_dev_server'),
                                      ('Hugo’s desk', 'watts_hugo', 'img_mask_dev_bolt'),
                                      ('Mafalda’s desk', 'watts_mafalda', 'img_mask_dev_bolt'),
                                      ('3D printer', 'watts_printer', 'img_mask_dev_printer')]):
    y = 100 + 76 * i
    # The device chip is the plug's on/off control; the server plug is locked (double tap asks to confirm).
    taps = {'on_click': [{'lambda': f'id(plug_tap)->execute({i}, false);'}]}
    if id == 'watts_server':
        taps['on_double_click'] = [{'lambda': f'id(plug_tap)->execute({i}, true);'}]
    rows += [
        box(32, y, 52, 52, 'b_warm_chip', 16, [image(icon, 0, 0, 'i_warm', align='CENTER', id=f'{id}_icon')],
            id=f'{id}_chip', clickable=True, ext_click_area=12, pressed={'bg_opa': '60%'}, **taps),
        label(name, 100, y + 11, 'f24', 't_ink', id=f'{id}_name'),
        {'bar': dict(id=f'{id}_bar', x=300, y=y + 17, width=240, height=18, min_value=0, max_value=100, value=0,
                     styles='b_bar', radius=9, indicator={'bg_color': X('mustard'), 'radius': 9})},
        label('--', -32, y + 9, 'f26m', 't_ink', id=id, align='TOP_RIGHT'),
    ]
    if id == 'watts_server':
        rows.append(box(70, y + 34, 24, 24, ['b_card', 'border_plan'], 12, [image('img_mask_lock', 0, 0, 'i_muted', align='CENTER')],
                        border_width=2))
power = [
    *header('Power', 'link_power'),
    hero('power_hero', 48, 100, 460, 520),
    label('Grid today', 84, 134, 'f24', 'ink_soft'),
    label('--', 82, 226, 'f96', 'cream', id='grid_energy'),
    label('kWh used', 84, 336, 'f26', 'ink_soft'),
    label('--', 82, 382, 'f64', 'gold', id='grid_cost'),
    label('so far today', 84, 460, 'f22', 'ink_soft'),
    card(532, 100, 700, 520, [
        label('Live device power', 32, 32, 'f24', 't_muted'),
        label('--', -32, 18, 'f48', 't_ink', id='watts_total', align='TOP_RIGHT'),
        *rows,
    ]),
    markers(5),
]
write('power', power)

# Dialogs sit on LVGL's top layer: above every pane, and drags inside them never reach a pane's swipe.
plug_confirm = {'obj': dict(
    id='plug_confirm', x=0, y=0, width=1280, height=720, bg_color=X('scrim'), bg_opa='45%', border_width=0,
    radius=0, pad_all=0, hidden=True, clickable=True, scrollable=False,
    on_click=[{'lvgl.widget.hide': 'plug_confirm'}],
    widgets=[card(370, 196, 540, 328, [
        box(36, 36, 56, 56, 'b_warm_chip', 18, [image('img_mask_dev_server', 0, 0, 'i_warm', align='CENTER')]),
        label('Turn off the server?', 112, 46, 'f36', id='plug_confirm_title'),
        label('The server plug is locked. Turning it off cuts power to everything plugged into it.',
              36, 120, 'f22', 't_muted', id='plug_confirm_body', width=468, long_mode='WRAP'),
        # Cancel is the default: the filled button, on the right, where the thumb lands.
        {'button': dict(id='plug_confirm_ok', x=36, y=-36, align='BOTTOM_LEFT', width=222, height=64,
                        **look('choice_light'),
                        on_click=[{'lvgl.widget.hide': 'plug_confirm'},
                                  {'lambda': 'id(plug_toggle)->execute(id(plug_confirm_index));'}],
                        widgets=[{'label': dict(id='plug_confirm_ok_label', align='CENTER', text='Turn off',
                                                text_font='f22', styles='t_alert')}])},
        {'button': dict(id='plug_confirm_cancel', x=-36, y=-36, align='BOTTOM_RIGHT', width=222, height=64,
                        radius=32, border_width=0, shadow_width=0, styles='b_accent', pressed={'bg_opa': '80%'},
                        on_click=[{'lvgl.widget.hide': 'plug_confirm'}],
                        widgets=[{'label': dict(align='CENTER', text='Cancel', text_font='f22',
                                                text_color=X('white'))}])},
    ], clickable=True, shadow_width=48, shadow_opa='25%', shadow_color=X('scrim'))])}
write('dialogs', [details, plug_confirm])


# ------------------------------------------------------------------ Doors & Alerts: floor plan on one grid
# Room edges in the source plan's pixels (images/floorplan-source.jpg), snapped to shared grid lines.
PLAN_S, PLAN_X, PLAN_Y, GUTTER = 0.75, 34, 56, 6
COLS = dict(west=160, ensuite=300, bed=410, corr_w=545, corr_e=612, bath_w=668, office_w=808, living_e=902, east=1052)
ROWS = dict(north=318, hall_n=465, ensuite_s=575, hall_s=548, south=792)


def px(x, y):
    return PLAN_X + (x - COLS['west']) * PLAN_S, PLAN_Y + (y - ROWS['north']) * PLAN_S


def cell(x1, y1, x2, y2):
    (a, b), (c, d) = px(x1, y1), px(x2, y2)
    g = GUTTER / 2
    return round(a + g), round(b + g), round(c - a - GUTTER), round(d - b - GUTTER)


ROOMS = [  # name, cell, styles, glyph, label position, extra
    (None, (COLS['corr_w'], ROWS['north'], COLS['corr_e'], ROWS['hall_s']), 'b_room_quiet', None, None, {}),
    ('Hall', (COLS['bed'], ROWS['hall_n'], COLS['office_w'], ROWS['hall_s']), 'b_room_quiet', None, (14, 18), {}),
    (None, (COLS['corr_e'], ROWS['north'], COLS['bath_w'], ROWS['hall_n']), 'b_room_quiet', None, None, {}),
    ('Bathroom', (COLS['bath_w'], ROWS['north'], COLS['office_w'], ROWS['hall_n']), 'b_room', 'bath', (14, 10), {}),
    ('Office', (COLS['office_w'], ROWS['north'], COLS['east'], ROWS['hall_s']), 'b_room', 'desk', (14, 10), {}),
    ('Bedroom 1', (COLS['west'], ROWS['hall_n'], COLS['bed'], ROWS['south']), 'b_occupied', None, ('bottom', 14), {'id': 'bedroom_tile', 'border_width': 2}),
    ('En-suite', (COLS['west'], ROWS['hall_n'], COLS['ensuite'], ROWS['ensuite_s']), ['b_room', 'border_plan'], None, (14, 10), {'border_width': 4}),
    ('Kitchen & Living', (COLS['bed'], ROWS['hall_s'], COLS['living_e'], ROWS['south']), ['b_room', 'border_accent'], 'sofa', (14, 10), {'id': 'living_tile', 'border_width': 0}),
    ('Balcony', (COLS['living_e'], ROWS['hall_s'], COLS['east'], ROWS['south']), 'border_dot', 'plant', (14, 10), {'border_width': 2, 'bg_opa': 'TRANSP'}),
]


def room_tile(name, edges, styles, glyph, at, extra):
    x, y, w, h = cell(*edges)
    kids = []
    if name:
        if at[0] == 'bottom':
            kids.append(label(name, at[1], -10, 'f18', 't_muted', align='BOTTOM_LEFT'))
        else:
            kids.append(label(name, at[0], at[1], 'f18', 't_muted'))
    if glyph:
        kids.append(image(f'img_glyph_{glyph}', -12, -10, 'i_dot', align='BOTTOM_RIGHT'))
    return box(x, y, w, h, styles, 12, kids, **extra)


def wall_bar(id, x1, y1, x2, y2, t=10):
    """A door or window marker centred on a wall line (between two cells)."""
    (a, b), (c, d) = px(x1, y1), px(x2, y2)
    if abs(d - b) < 1:
        return box(round(a), round(b - t / 2), round(c - a), t, ['b_dot', 'border_plan'], t // 2 + 1, id=id, border_width=3)
    return box(round(a - t / 2), round(b), t, round(d - b), ['b_dot', 'border_plan'], t // 2 + 1, id=id, border_width=3)


def swing(prefix, hinge, leaf_to, start, end):
    """An open door: the leaf at right angles to the wall and its quarter-circle swing (hidden while closed)."""
    (hx_, hy_), (lx, ly) = px(*hinge), px(*leaf_to)
    r = round(max(abs(lx - hx_), abs(ly - hy_)))
    if abs(ly - hy_) < 1:
        leaf = box(round(min(hx_, lx)), round(hy_ - 5), r, 10, 'b_open', 5, id=f'{prefix}_leaf', hidden=True)
    else:
        leaf = box(round(hx_ - 5), round(min(hy_, ly)), 10, r, 'b_open', 5, id=f'{prefix}_leaf', hidden=True)
    arc = {'arc': dict(id=f'{prefix}_swing', x=round(hx_ - r), y=round(hy_ - r), width=2 * r, height=2 * r,
                       start_angle=start, end_angle=end, value=0, min_value=0, max_value=100, adjustable=False,
                       clickable=False, hidden=True, arc_width=2, arc_opa='70%', arc_color='0x' + LIGHT['open'][1:], bg_opa='TRANSP',
                       pad_all=0, indicator={'arc_opa': 'TRANSP'}, knob={'bg_opa': 'TRANSP', 'pad_all': 0})}
    return [leaf, arc]


def door(x1, y1, x2, y2, t=10):
    """A door without a sensor: drawn like a closed sensor door, in the same green and thickness."""
    (a, b), (c, d) = px(x1, y1), px(x2, y2)
    if abs(d - b) < 1:
        return box(round(a), round(b - t / 2), round(c - a), t, ['b_accent', 'border_plan'], t // 2 + 1, border_width=3)
    return box(round(a - t / 2), round(b), t, round(d - b), ['b_accent', 'border_plan'], t // 2 + 1, border_width=3)


def sensor(id, x, y):
    cx, cy = px(x, y)
    return box(round(cx - 18), round(cy - 18), 36, 36, ['b_neutral', 'border_dot'], 18,
               [image('img_mask_drop', 0, 0, 'i_dot', align='CENTER', id=f'{id}_drop')], id=id, border_width=2)


def presence(prefix, x, y):
    cx, cy = (round(v) for v in px(x, y))
    return [
        box(cx - 60, cy - 60, 120, 120, 'b_accent', 60, id=f'{prefix}_glow1', bg_opa='14%', hidden=True),
        box(cx - 38, cy - 38, 76, 76, 'b_accent', 38, id=f'{prefix}_glow2', bg_opa='22%', hidden=True),
        box(cx - 22, cy - 22, 44, 44, ['b_surface', 'border_dot'], 22,
            [image('img_mask_person', 0, 0, 'i_dot', align='CENTER', id=f'{prefix}_person')],
            id=f'{prefix}_badge', border_width=2, bg_opa='TRANSP'),
        label('--', cx - 70, cy + 28, 'f16', 't_muted', id=f'{prefix}_presence_label', width=140, text_align='CENTER'),
    ]


legend, lx = [], 34
for caption, role, width, round_dot in [('Closed', 'b_accent', 55, False), ('Open', 'b_open', 42, False),
                                        ('Leak', 'b_alert_ink', 36, False), ('Offline', 'b_dot', 56, False),
                                        ('Someone there', 'b_accent', 115, True)]:
    legend += [box(lx, 482 if round_dot else 484, 14 if round_dot else 18, 14 if round_dot else 10, role,
                   7 if round_dot else 5, **({'bg_opa': '40%'} if round_dot else {})),
               label(caption, lx + 26, 478, 'f18', 't_muted')]
    lx += 26 + width + 24

kx, ky = px(424, 606)
kx2, ky2 = px(452, 778)
plan = card(48, 100, 736, 520, [
    *[room_tile(*r) for r in ROOMS],
    box(round(kx), round(ky), round(kx2 - kx), round(ky2 - ky), 'b_neutral', 8),
    door(745, ROWS['hall_n'], 800, ROWS['hall_n']),          # bathroom
    door(185, ROWS['ensuite_s'], 240, ROWS['ensuite_s']),    # en-suite
    door(COLS['bed'], 478, COLS['bed'], 536),               # hall to bedroom 1
    wall_bar('entrance_door_marker', 550, ROWS['north'], 608, ROWS['north']),
    *swing('entrance_door', (550, ROWS['north']), (550, ROWS['north'] + 58), 0, 90),
    wall_bar('office_door_marker', COLS['office_w'], 487, COLS['office_w'], 540),
    *swing('office_door', (COLS['office_w'], 540), (COLS['office_w'] + 53, 540), 270, 0),
    wall_bar('office_window_marker', COLS['east'], 336, COLS['east'], 392),
    wall_bar('office_window_marker2', COLS['east'], 460, COLS['east'], 516),
    wall_bar('kitchen_window_marker', 548, ROWS['south'], 632, ROWS['south']),
    sensor('kitchen_sink_marker', 478, 700),
    sensor('storage_marker', 640, 392),
    *presence('bedroom', 285, 650),
    *presence('living', 690, 660),
    *legend,
], styles='b_plan', border_width=0)


def section(text, y):
    return label(text, 24, y + 10, 'f16m', 't_muted')


def row(name, sub, chip, y, sub_id=None, last=False):
    name_id = f'{chip}_name'
    out = [label(name, 24, y + 9, 'f22', 't_ink', id=name_id),
           label(sub, 8, -3, 'f16', 't_muted', **({'id': sub_id} if sub_id else {}),
                 align_to={'id': name_id, 'align': 'OUT_RIGHT_BOTTOM', 'x': 8, 'y': -3}),
           label('--', -24, y + 8, 'f18m', ['b_neutral', 't_muted'], id=chip, align='TOP_RIGHT', bg_opa='COVER',
                 radius=15, pad_left=12, pad_right=12, pad_top=3, pad_bottom=3)]
    out[1]['label'].pop('x'); out[1]['label'].pop('y')
    if not last:
        out.append(rule(24, y + 41, 376))
    return out


y = 8
listing = [section('PRESENCE', y)]; y += 32
listing += row('Bedroom 1', '--', 'bedroom_presence_state', y, 'bedroom_presence_time'); y += 42
listing += row('Kitchen & Living', '--', 'living_presence_state', y, 'living_presence_time', last=True); y += 42
listing.append(section('DOORS AND WINDOWS', y)); y += 32
for i, (name, base) in enumerate([('Entrance Door', 'entrance_door'), ('Office Door', 'office_door'),
                                   ('Office Window', 'office_window'), ('Kitchen Window', 'kitchen_window')]):
    listing += row(name, '--', f'{base}_state', y, f'{base}_time', last=i == 3); y += 42
listing.append(section('LEAKS AND BATTERIES', y)); y += 32
listing += row('Kitchen sink', 'leak', 'kitchen_leak_state', y); y += 42
listing += row('Storage cabinet', 'leak', 'storage_leak_state', y); y += 42
listing += row('Office Door', 'battery', 'office_door_battery', y, last=True); y += 42
assert y <= 520, y

alerts = [
    *header('Doors & Alerts', 'link_alerts', [
        label('', 316, 38, 'f20m', ['b_alert', 't_alert'], id='alerts_count', bg_opa='COVER', radius=18,
              pad_left=16, pad_right=16, pad_top=6, pad_bottom=6, hidden=True)]),
    plan,
    card(808, 100, 424, 520, listing),
    markers(6),
]
write('alerts', alerts)

# ------------------------------------------------------------------ pages
pages = []
for i, (pid, file, title) in enumerate([('home_page', 'home', 'Home'), ('forecast_page', 'forecast', 'Forecast'),
                                        ('lights_page', 'lights', 'Lights & TV'), ('air_page', 'air', 'Air & Comfort'),
                                        ('power_page', 'power', 'Power'), ('alerts_page', 'alerts', 'Doors & Alerts')]):
    pages.append(f'''- <<: *swipe
  id: {pid}
  on_load:
    - logger.log: "Pane loaded: {title}"
  widgets: !include {file}.yaml''')
swipe = '''- &swipe
  styles: b_canvas
  bg_opa: COVER
  pad_all: 0
  clickable: true
  scrollable: false
  on_swipe_left:
    - lambda: lv_indev_wait_release(lv_indev_active());
    - script.execute: {id: slide_pane, forward: true}
  on_swipe_right:
    - lambda: lv_indev_wait_release(lv_indev_active());
    - script.execute: {id: slide_pane, forward: false}
'''
first = pages[0].replace('- <<: *swipe\n', '')
(PANES / 'definitions.yaml').write_text(swipe + first.replace('  id:', '  id:', 1) + '\n' + '\n'.join(pages[1:]) + '\n')

# ------------------------------------------------------------------ dashboard-ui.yaml and dashboard-theme.h
def hx(c):
    return '0x' + c[1:].upper()


styles = []
for rid, props in ROLES.items():
    styles.append(f'    - id: {rid}\n' + ''.join(f'      {p}: {hx(LIGHT[k])}\n' for p, k in props.items()))
apply_lines = []
for rid, props in ROLES.items():
    for p, k in props.items():
        apply_lines.append(f'            lv_style_set_{p}(id({rid}), lv_color_hex(dark ? {hx(DARK[k])} : {hx(LIGHT[k])}));')

import json
FONT_TEXT = json.dumps(''.join(chr(c) for c in range(32, 127)) + '°µ³£·’–…', ensure_ascii=False)[1:-1]
images = []
for name in ['home_hero', 'home_night', 'lights_hero', 'power_hero', 'forecast_hero', 'purifier_art']:
    images += [(f'img_{name}_top', f'{name}_top', 'alpha'), (f'img_{name}_mid', f'{name}_mid', None),
               (f'img_{name}_bot', f'{name}_bot', 'alpha')]
images += [('img_tv_art', 'tv_art', None), ('img_thermo', 'icon_thermo', 'alpha'), ('img_play', 'icon_play', 'alpha')]
images += [(f'img_moon_{i}', f'moon_{i}', 'alpha') for i in range(8)]
images += [(f'img_wx_{w}', f'wx_{w}', 'alpha') for w in ['sun', 'part', 'cloud', 'rain', 'moon', 'mooncloud', 'snow', 'fog', 'storm']]
images += [(f'img_{m}', m, 'mask') for m in ['mask_lamp', 'mask_fan', 'mask_bulb', 'mask_drop', 'mask_person',
                                             'mask_sofa_room', 'mask_desk_room', 'mask_bed_room', 'mask_dev_bolt',
                                             'mask_dev_tv', 'mask_dev_server', 'mask_dev_printer', 'mask_sliders',
                                             'mask_auto', 'mask_sun', 'mask_moon', 'mask_lock']]
images += [(f'img_glyph_{g}', f'glyph_{g}', 'mask') for g in ['sofa', 'desk', 'bath', 'plant']]
# Masks are alpha only: GRAYSCALE with an alpha channel becomes LVGL A8, recoloured by the theme.
KIND = {'alpha': 'type: RGB565, transparency: alpha_channel', None: 'type: RGB565',
        'mask': 'type: GRAYSCALE, transparency: alpha_channel'}
image_yaml = '\n'.join(f'  - {{id: {iid}, file: "${{images}}/{f}.png", {KIND[t]}}}' for iid, f, t in images)

(ROOT / 'packages/dashboard-ui.yaml').write_text(f'''# Generated by tools/lay_out_panes.py: edit the generator, not this file.
substitutions:
  images: images

font:
  - &outfit
    id: f18
    file: {{type: gfonts, family: Outfit, weight: 400}}
    size: 18
    bpp: 4
    glyphs: ["{FONT_TEXT}"]
  - {{<<: *outfit, id: f16, size: 16}}
  - {{<<: *outfit, id: f20, size: 20}}
  - {{<<: *outfit, id: f22, size: 22, extras: [{{file: {{type: gfonts, family: Noto Sans, weight: 400}}, glyphs: ["₂"]}}]}}
  - {{<<: *outfit, id: f24, size: 24}}
  - {{<<: *outfit, id: f26, size: 26}}
  - &outfit_medium
    <<: *outfit
    id: f18m
    file: {{type: gfonts, family: Outfit, weight: 500}}
  - {{<<: *outfit_medium, id: f16m, size: 16}}
  - {{<<: *outfit_medium, id: f20m, size: 20}}
  - {{<<: *outfit_medium, id: f26m, size: 26}}
  - {{<<: *outfit_medium, id: f36, size: 36, file: {{type: gfonts, family: Outfit, weight: 600}}}}
  - {{<<: *outfit_medium, id: f48, size: 48}}
  - {{<<: *outfit_medium, id: f64, size: 64}}
  - {{<<: *outfit_medium, id: f96, size: 96, glyphs: ["0123456789.,%-– "]}}
  - {{<<: *outfit_medium, id: f128, size: 128, glyphs: ["0123456789:-°"]}}

image:
{image_yaml}

lvgl:
  id: home_panel
  displays: [tab5_display]
  default_font: f22
  buffer_size: 100%
  full_refresh: true
  page_wrap: true
  style_definitions:
{"".join(styles)}
  pages: !include panes/definitions.yaml
  top_layer:
    widgets: !include panes/dialogs.yaml

script:
  # Rewrites every themed style, then repaints the colours set from C++ (chips, markers, power rows).
  - id: apply_theme
    parameters:
      dark: bool
    then:
      - lambda: |-
          tab5_dashboard::dark_mode = dark;
{chr(10).join(apply_lines)}
          lv_obj_report_style_change(nullptr);
      - script.execute: repaint_dynamic
''')

keys = list(LIGHT)
enum = ',\n  '.join(k.upper() for k in keys)
(ROOT / 'packages/dashboard-theme.h').write_text(f'''// Generated by tools/lay_out_panes.py: edit the generator, not this file.
#pragma once

#include <cstdint>

namespace tab5_dashboard {{

enum Shade : uint8_t {{
  {enum}
}};

inline constexpr uint32_t LIGHT[] = {{{', '.join(hx(LIGHT[k]) for k in keys)}}};
inline constexpr uint32_t DARK[] = {{{', '.join(hx(DARK[k]) for k in keys)}}};

inline bool dark_mode = false;

inline uint32_t c(Shade shade) {{ return dark_mode ? DARK[shade] : LIGHT[shade]; }}

}}  // namespace tab5_dashboard
''')
print('generated')
