"""The Tube pane: a schematic of the lines near home with live trains on the left, departure cards on the right.

Everything named here comes from house.yaml's `tube` section (checked in house.py). The map, its labels and the
cards' widgets are laid out here; packages/tube.h fills them: it places the trains, picks the card, counts down.
"""
import json
from pathlib import Path
from textwrap import indent

from . import tfl_feed
from .entities import NODE
from .house import HOUSE
from .ui import CONTENT, GAP, MARGIN, PILL_Y, box, card, columns, label, muted

TUBE = HOUSE.get('tube')
MAP_W, MAP_H, CARDS_W = 776, 520, 384
CARD_H, PEEK_GAP = 344, 16          # the active card, and the gap above the next one peeking below it
ROWS, ROW_Y, ROW_H = tfl_feed.CARD_ROWS, 74, 62      # trains per card, first row's top, row height
STATION_X = 124                     # tube.h moves the station button right of a longer line name
DIRS_X, DIR_W = 280, 40             # the direction switch: two halves
STATION_GAP, STATION_MIN_X = 8, 110  # around the station button; tube.h's leftmost place for it
STATION_TEXT = 40                   # the station button's width not taken by its label (inset and chevron)
MINS_X, UNIT_X = -48, -10           # the minutes and their unit, from the row's right; "Due" takes the unit's place
TRAINS = 24                         # train markers on the map, made by tube.h
PAGER_X, PAGER_Y, PAGER_H = 1238, 250, 44
LABEL_W = 220                       # the box a centred or right-aligned map label is set in
VIEWER = 'input_text.tab_m8_tube_view'
REPORT_EVENT = 'tab5_tube_report'


def viewer_active(entity, seconds=65):
    """A viewer sends unique heartbeats. Use HA's clock so a client clock cannot extend its lease."""
    return (f"states('{entity}').rsplit('|', 1)[-1] | int(0) > 0 and "
            f"0 <= as_timestamp(now()) - as_timestamp(states.{entity}.last_changed, 0) < {seconds}")


def areas():
    return columns(CONTENT, MAP_W, CARDS_W)


def map_label(text, x, y, align, font='f16', role='t_muted'):
    if align == 'left':
        return label(text, x, y, font, role)
    left = x - LABEL_W // 2 if align == 'centre' else x - LABEL_W
    return label(text, left, y, font, role, width=LABEL_W, text_align='CENTER' if align == 'centre' else 'RIGHT')


def line_layer(line, drawn):
    """One line, its ticks and station names, in a see-through layer that tube.h fades or hides as a whole."""
    colour = f"0x{line['colour']:06X}"
    points = [list(p) for p in drawn['path']]
    out = [{'line': dict(points=points, line_width=10, line_color=colour, line_rounded=True)}]
    if line.get('twin'):
        out.append({'line': dict(points=points, line_width=3, styles='l_surface', line_rounded=True)})
    for st in drawn['stations']:
        x, y = st['at']
        if 'tick' in st:
            dx, dy = st['tick']
            out.append({'line': dict(points=[[x, y], [round(x + 14 * dx), round(y + 14 * dy)]], line_width=4,
                                     line_color=colour)})
        if 'label' in st:
            out.append(map_label(st['name'], *st['label']))
    out += [map_label(text, x, y, align) for text, x, y, align in drawn.get('notes', [])]
    return box(0, 0, MAP_W, MAP_H, id=f"tube_line_{line['key']}", bg_opa='TRANSP', children=out)


def interchange(ic):
    font, role = ('f18m', 't_ink') if ic.get('main') else ('f16', 't_muted')
    if 'circle' in ic:
        x, y, r = ic['circle']
        shape = box(x - r, y - r, 2 * r, 2 * r, 'b_station', r, border_width=4)
    else:
        x, y, w, h = ic['box']
        shape = box(x, y, w, h, 'b_station', min(22, min(w, h) // 2), border_width=4)
    return [shape, map_label(ic['name'], *ic['label'], font=font, role=role)]


def chips():
    out, x = [], 20
    for i, line in enumerate(TUBE['lines']):
        colour = f"0x{line['colour']:06X}"
        marker = [box(10, 14, 24, 4, bg_color=colour), box(10, 22, 24, 4, bg_color=colour)] if line.get('twin') else \
            [box(10, 14, 24, 12, radius=6, bg_color=colour)]
        w = 50 + 9 * len(line['name'])
        out.append({'button': dict(id=f"tube_chip_{line['key']}", x=x, y=18, width=w, height=40, radius=20,
                                   styles='b_tile', border_width=1, shadow_width=0, pad_all=0,
                                   pressed={'styles': 'b_tile_pressed'},
                                   on_click=[{'lambda': f'tab5_tube::toggle_line({i});'}],
                                   widgets=[*marker, label(line['name'], 42, 0, 'f16m', id=f"tube_chip_{line['key']}_label",
                                                           align='LEFT_MID')])})
        x += w + 8
    return out


def departure_card(v, y):
    """Card view `v`: 0 is the active card, 1 the next one peeking below it (a tap opens it)."""
    active = v == 0
    taps = (lambda code: {'on_click': [{'lambda': code}]}) if active else (lambda code: {'clickable': False})
    p = f'tube_c{v}'
    rows = []
    for r in range(ROWS):
        rows.append(box(12, ROW_Y + ROW_H * r, CARDS_W - 24, ROW_H, radius=16, id=f'{p}_r{r}', bg_opa='TRANSP', children=[
            label('', 10, 7, 'f20m', id=f'{p}_r{r}_dest', width=232, long_mode='DOT'),
            muted('', 10, 35, 'f16', id=f'{p}_r{r}_note', width=232, long_mode='DOT'),
            label('', MINS_X, 6, 'f36', id=f'{p}_r{r}_mins', align='TOP_RIGHT'),
            muted('', UNIT_X, 26, 'f16', id=f'{p}_r{r}_unit', align='TOP_RIGHT'),
        ]))
    halves = [{'button': dict(id=f'{p}_dir{k}', x=DIR_W * k, y=0, width=DIR_W, height=42, radius=0, border_width=0,
                              shadow_width=0, pad_all=0, bg_opa='COVER', **taps(f'tab5_tube::set_direction({k});'),
                              widgets=[label('', 0, 0, 'f16m', id=f'{p}_dir{k}_label', align='CENTER')])}
              for k in range(2)]
    station = {'button': dict(id=f'{p}_station', x=STATION_X, y=20, width=DIRS_X - STATION_GAP - STATION_X, height=44, radius=14,
                              styles='b_tile', border_width=1, shadow_width=0, pad_all=0,
                              pressed={'styles': 'b_tile_pressed'}, **taps('tab5_tube::next_stop();'),
                              widgets=[label('', 12, 0, 'f16m', id=f'{p}_station_label', align='LEFT_MID',
                                             long_mode='DOT'),
                                       {'line': dict(points=[[0, 0], [5, 5], [10, 0]], line_width=3, styles='l_muted',
                                                     line_rounded=True, align='RIGHT_MID', x=-12)}])}
    return box(0, y, CARDS_W, CARD_H, 'b_card', 28, [
        box(22, 28, 6, 28, radius=3, id=f'{p}_bar'),
        box(28, 28, 4, 28, id=f'{p}_bar2', hidden=True),
        label('', 38, 29, 'f20m', id=f'{p}_name'),
        station,
        box(DIRS_X, 20, 2 * DIR_W + 2, 44, 'b_tile', 14, halves, border_width=1, clip_corner=True),
        *rows,
    ], id=f'{p}', border_width=1, **({} if active else {'clickable': True, 'on_click': [{'lambda': 'tab5_tube::open_peek();'}]}))


SLIDE = [{'lambda': 'lv_indev_wait_release(lv_indev_active());'}]


def body():
    left, right = areas()
    drawn = TUBE['map']['lines']
    by_key = {line['key']: line for line in TUBE['lines']}
    shade = {'neutral': 'b_neutral', 'sage': 'b_sage'}
    map_children = [
        *[box(a['at'][0] - a['r'], a['at'][1] - a['r'], 2 * a['r'], 2 * a['r'], shade[a['shade']], a['r'])
          for a in TUBE['map'].get('areas', [])],
        *[line_layer(by_key[key], d) for key, d in drawn.items()],
        *[w for ic in TUBE['map']['interchanges'] for w in interchange(ic)],
        # Trains go here (tube.h), then the chips over them.
        box(0, 0, MAP_W, left.h, id='tube_trains', bg_opa='TRANSP'),
        *chips(),
    ]
    pager = [{'button': dict(id=f'tube_page_{i}', x=PAGER_X, y=PAGER_Y + PAGER_H * i, width=36, height=PAGER_H,
                             bg_opa='TRANSP', border_width=0, shadow_width=0, pad_all=0,
                             on_click=[{'lambda': f'tab5_tube::pick({i});'}],
                             widgets=[box(0, 0, 10, 10, 'b_dot', 5, id=f'tube_dot_{i}', align='CENTER')])}
             for i in range(len(TUBE['cards']))]
    column = box(*right, id='tube_cards', bg_opa='TRANSP', clickable=True,
                 on_swipe_up=[*SLIDE, {'lambda': 'tab5_tube::next_card(1);'}],
                 on_swipe_down=[*SLIDE, {'lambda': 'tab5_tube::next_card(-1);'}],
                 on_swipe_left=[*SLIDE, {'script.execute': {'id': 'slide_pane', 'forward': True}}],
                 on_swipe_right=[*SLIDE, {'script.execute': {'id': 'slide_pane', 'forward': False}}],
                 children=[departure_card(0, 0), departure_card(1, CARD_H + PEEK_GAP)])
    return [card(left, map_children, id='tube_map'), column, *pager]


def updated():
    """Right of the title, left of the connection pill: when the trains were last heard of."""
    return label('Waiting for trains', -(MARGIN + 150 + GAP), PILL_Y, 'f20', 't_muted', id='tube_updated',
                 align='TOP_RIGHT', radius=22, pad_left=16, pad_right=16, pad_top=9, pad_bottom=9, bg_opa='TRANSP')


# ------------------------------------------------------------------ firmware (dashboard-house.yaml)
def _c(text):
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"'


def bind_lines():
    """bind_panes' lines for tube.h: lines and their map stations, stops, cards, the cards' widgets, the pager."""
    lines = {line['key']: i for i, line in enumerate(TUBE['lines'])}
    stops = {stop['key']: i for i, stop in enumerate(TUBE['stops'])}
    drawn = TUBE['map']['lines']
    out = ['tab5_tube::s.w = {id(tube_updated), id(tube_trains)};']
    for line in TUBE['lines']:
        k = line['key']
        d = drawn.get(k)
        path = ', '.join(f'{{{round(x)}, {round(y)}}}' for x, y in d['path']) if d else ''
        layer = f'id(tube_line_{k})' if d else 'nullptr'
        out += ['{',
                '  tab5_tube::Line l{};',
                f"  l.key = {_c(k)}; l.name = {_c(line['name'])}; l.colour = 0x{line['colour']:06X};",
                f"  l.twin = {str(line.get('twin', False)).lower()}; l.axis[0] = '{line['axis'][0]}'; l.axis[1] = '{line['axis'][1]}';",
                f'  l.path = {{{path}}};',
                f'  l.layer = {layer}; l.chip = id(tube_chip_{k}); l.chip_label = id(tube_chip_{k}_label);',
                '  tab5_tube::s.lines.push_back(l);',
                '}']
        out += [f"tab5_tube::add_station({lines[k]}, {_c(st['name'])}, {st['s']}f);" for st in (d or {}).get('stations', [])]
    for stop in TUBE['stops']:
        served = ', '.join(str(lines[k]) for k in stop['lines'])
        ends = ', '.join(f"{{{lines[k]}, '{v}'}}" for k, v in stop.get('ends', {}).items())
        out.append(f"tab5_tube::s.stops.push_back({{{_c(stop['key'])}, {_c(stop['name'])}, "
                   f"{_c(stop.get('short', stop['name']))}, {stop['walk']}, {{{served}}}, {{{ends}}}}});")
    out += [f"tab5_tube::s.cards.push_back({{{lines[c['line']]}, {stops[c['stop']]}, '{c['direction']}'}});"
            for c in TUBE['cards']]
    for v in range(2):
        p = f'tube_c{v}'
        out += ['{', '  tab5_tube::View v{};',
                f'  v.box = id({p}); v.bar = id({p}_bar); v.bar2 = id({p}_bar2); v.name = id({p}_name);',
                f'  v.station = id({p}_station); v.station_label = id({p}_station_label);',
                *[f'  v.dir[{k}] = id({p}_dir{k}); v.dir_label[{k}] = id({p}_dir{k}_label);' for k in range(2)],
                *[f'  v.rows[{r}] = {{id({p}_r{r}), id({p}_r{r}_dest), id({p}_r{r}_note), id({p}_r{r}_mins), id({p}_r{r}_unit)}};'
                  for r in range(ROWS)],
                '  tab5_tube::s.views.push_back(v);', '}']
    out += [f'tab5_tube::s.dots.push_back(id(tube_dot_{i}));' for i in range(len(TUBE['cards']))]
    first = TUBE['lines'][0]['key']
    out += [f'tab5_tube::make_markers({TRAINS}, lv_obj_get_style_text_font(id(tube_chip_{first}_label), LV_PART_MAIN));',
            '// The cards take their own up and down swipes, and pass left and right on (tube.py).',
            'lv_obj_set_gesture_bubble(id(tube_cards), false);',
            'tab5_tube::s.bound = true;']
    return out


def firmware():
    """(binary sensor, api action, interval) entries for dashboard-house.yaml."""
    sensor = '''  # On while the Tube pane shows: Home Assistant polls TfL only then (home-assistant/tab5-tube.yaml).
  - platform: template
    id: tube_shown
    # Read from the pane's flag rather than published on page changes, so that it is off from boot and Home
    # Assistant never sees it unknown (which would stop every poll until the pane next showed).
    lambda: return tab5_tube::s.shown;
    name: Tube Shown
    icon: mdi:subway-variant'''
    action = '''    # Sent by the Tab5 Tube automation: the next trains at each stop, line and direction.
    - action: panel_tube
      variables:
        stops: string[]
        lines: string[]
        dirs: string[]
        dests: string[]
        wheres: string[]
        secs: int[]
        vehicles: string[]
      then:
        - lambda: |-
            auto now = id(panel_time).now();
            tab5_tube::receive(stops, lines, dirs, dests, wheres, secs, vehicles,
                               now.is_valid() ? now.strftime("%H:%M") : std::string("--:--"));
            tab5_tube::render();'''
    other = '''  # Minutes count down and trains move on between updates.
  - interval: 10s
    then:
      - lambda: tab5_tube::tick();'''
    return sensor, action, other


# ------------------------------------------------------------------ Home Assistant (home-assistant/tab5-tube.yaml)


def ha_package(notice):
    """Generate the poll automation and inline its tested feed conversion."""
    plan = tfl_feed.sources(TUBE)
    calls = []
    replies = {}
    for index, (key, source) in enumerate(plan.items()):
        response = f'reply_{index}'
        calls += ['      - action: rest_command.tab5_tfl_feed',
                  '        continue_on_error: true',
                  f'        data: {{path: {json.dumps(source["path"].lstrip("/"))}}}',
                  f'        response_variable: {response}']
        replies[key] = response
    joined_replies = ', '.join(f"'{key}': {response} | default({{}})" for key, response in replies.items())
    feed_plan = '\n'.join(f'            {key}: {json.dumps({k: v for k, v in source.items() if k != "path"})}'
                          for key, source in plan.items())
    bindings = dict(cardinals=tfl_feed.CARDINALS, opposite=tfl_feed.OPPOSITE,
                    dest_suffix=tfl_feed.DEST_SUFFIX, platform_suffix=tfl_feed.PLATFORM_SUFFIX,
                    row_limit=tfl_feed.CARD_ROWS)
    variables = '\n'.join(f'          {key}: {json.dumps(value)}' for key, value in bindings.items())
    convert = indent(Path(__file__).with_name('tfl_feed.jinja').read_text().rstrip(), '            ')
    payload = '\n'.join(f'          {name}: "{{{{ snapshot.rows | map(attribute=\'{field}\') | list }}}}"'
                        for name, field in zip(tfl_feed.ACTION_FIELDS, tfl_feed.FIELDS))
    tab5_view = f"is_state('binary_sensor.{NODE}_tube_shown', 'on')"
    viewer = f'{tab5_view} or ({viewer_active(VIEWER)})'
    when = TUBE.get('when')
    condition = f'''
      - condition: template
        value_template: "{{{{ states('{when}') not in ['off', 'not_home', '0', 'unavailable', 'unknown'] }}}}"''' if when else ''
    return f'''# {notice}
# Sources: house.yaml and tools/dashboard/tfl_feed.jinja.
# Include this file as a Home Assistant package.
rest_command:
  tab5_tfl_feed:
    url: "https://api.tfl.gov.uk/{{{{ path }}}}"
    method: GET
    timeout: 5

automation:
  - id: tab5_tube
    alias: Tab5 Tube
    description: Refreshes one departure snapshot while a panel shows Tube.
    mode: single
    max_exceeded: silent  # a slow TfL reply can outlast the 30 s: skip that poll rather than warn
    triggers:
      - trigger: state
        entity_id: binary_sensor.{NODE}_tube_shown
        to: "on"
      - trigger: state
        entity_id: {VIEWER}
      - trigger: time_pattern
        seconds: "/30"
    conditions:
      - condition: template
        value_template: "{{{{ {viewer} }}}}"{condition}
      - condition: template
        value_template: >-
          {{{{ this.attributes.last_triggered is none or
               as_timestamp(now()) - as_timestamp(this.attributes.last_triggered) >= 29 }}}}
    actions:
{chr(10).join(calls)}
      - variables:
          feed_plan:
{feed_plan}
{variables}
          snapshot_time: "{{{{ as_timestamp(now()) }}}}"
          snapshot: >-
            {{%- set replies = {{{joined_replies}}} -%}}
{convert}
      # Keep polling healthy lines through a partial outage. If nothing
      # answered, let the previous snapshot age without refreshing its clock.
      - condition: template
        value_template: "{{{{ snapshot.valid }}}}"
      - condition: template
        value_template: "{{{{ {viewer} }}}}"{condition}
      - event: {REPORT_EVENT}
        event_data:
{payload}
      - if: "{{{{ {tab5_view} }}}}"
        then:
          - action: esphome.{NODE}_panel_tube
            data:
{indent(payload, '    ')}
'''
