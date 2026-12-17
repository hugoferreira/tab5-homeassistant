"""The Tube pane: a schematic of the lines near home with live trains on the left, departure cards on the right.

Everything named here comes from house.yaml's `tube` section (checked in house.py). The map, its labels and the
cards' widgets are laid out here; what they show is tools/logic/tube_logic.py (which trains, the one to catch, where
each is on the map), which packages/tube.h applies to them.
"""
import json
from pathlib import Path
from textwrap import indent

from . import tfl_feed
from .entities import NODE, android_entities
from .house import HOUSE
from .ui import CONTENT, GAP, MARGIN, PILL_Y, box, card, columns, label, muted

TUBE = HOUSE.get('tube')
MAP_W, MAP_H, CARDS_W = 776, 520, 384
CARD_H, PEEK_GAP = 344, 16          # the active card, and the gap above the next one peeking below it
ROWS, ROW_Y, ROW_H = tfl_feed.CARD_ROWS, 74, 62      # trains per card, first row's top, row height
STATION_X = 124                     # tube.h moves the station button right of a longer line name
DIRS_X, DIR_W = 280, 40             # the direction switch: two halves
STATION_GAP, STATION_MIN_X = 8, 110  # around the station button; tube.h's leftmost place for it
STATION_NAME_GAP = 10               # tube.h keeps the station button this far right of a longer line name
MARKER_BORDER, ARROW_LINE = 3, 2    # a train marker's border, and its arrow's line
STATION_TEXT = 40                   # the station button's width not taken by its label (inset and chevron)
MINS_X, UNIT_X = -48, -10           # the minutes and their unit, from the row's right; "Due" takes the unit's place
TRAINS = 24                         # train markers on the map (tube_logic), made by tube.h
PAGER_X, PAGER_Y, PAGER_H = 1238, 250, 44
BAR_W, TWIN_BAR_W, BAR_RADIUS = 6, 4, 3  # a card's line mark: one rounded bar, or twin square ones
DOT, DOT_ACTIVE = 10, 36                  # a pager dot, and the active card's, tall
LABEL_W = 220                       # the box a centred or right-aligned map label is set in
# The Android panels' Pane sensors, from their ESPHome devices (house.yaml android_panels). Each is unavailable while
# its device is disconnected.
ANDROID_PANES = android_entities('pane')
REPORT_EVENT = 'tab5_tube_report'


def android_shows(pane):
    """Jinja: whether any Android panel shows `pane`."""
    return ' or '.join(f"is_state('{e}', '{pane}')" for e in ANDROID_PANES) or 'false'


def android_pane_trigger(pane, extra=''):
    """The automation's trigger on an Android panel showing `pane`, at a trigger list's indent; none without any."""
    return f'''
      - trigger: state
        entity_id: {json.dumps(ANDROID_PANES)}
        to: {pane}{extra}''' if ANDROID_PANES else ''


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
    return box(0, 0, MAP_W, MAP_H, id=line_ids(line)['layer'], bg_opa='TRANSP', children=out)


def interchange(ic):
    font, role = ('f18m', 't_ink') if ic.get('main') else ('f16', 't_muted')
    if 'circle' in ic:
        x, y, r = ic['circle']
        shape = box(x - r, y - r, 2 * r, 2 * r, 'b_station', r, border_width=4)
    else:
        x, y, w, h = ic['box']
        shape = box(x, y, w, h, 'b_station', min(22, min(w, h) // 2), border_width=4)
    return [shape, map_label(ic['name'], *ic['label'], font=font, role=role)]


# ------------------------------------------------------------------ the widgets' ids
# One source for the names: the layout below, tube.h's binding (bind_lines) and the Tab M8 (export.py) all take them
# from here.
def line_ids(line):
    k = line['key']
    return dict(chip=f'tube_chip_{k}', label=f'tube_chip_{k}_label', layer=f'tube_line_{k}')


def view_ids(v):
    """Card view `v`'s widgets: 0 the active card, 1 the one peeking below."""
    p = f'tube_c{v}'
    return dict(card=p, bar=f'{p}_bar', bar2=f'{p}_bar2', name=f'{p}_name', station=f'{p}_station',
                station_label=f'{p}_station_label', dirs=[f'{p}_dir{k}' for k in range(2)],
                dir_labels=[f'{p}_dir{k}_label' for k in range(2)],
                rows=[dict(row=f'{p}_r{r}', dest=f'{p}_r{r}_dest', note=f'{p}_r{r}_note', mins=f'{p}_r{r}_mins',
                           unit=f'{p}_r{r}_unit') for r in range(ROWS)])


def ids():
    """Every widget the hosts address, in tube_logic's orders: lines, card views, pager dots and buttons."""
    return dict(updated='tube_updated', trains='tube_trains', cards='tube_cards',
                lines=[line_ids(line) for line in TUBE['lines']] if TUBE else [],
                views=[view_ids(v) for v in range(2)],
                dots=[f'tube_dot_{i}' for i in range(len(TUBE['cards']))] if TUBE else [],
                pages=[f'tube_page_{i}' for i in range(len(TUBE['cards']))] if TUBE else [])


def chips():
    out, x = [], 20
    for i, line in enumerate(TUBE['lines']):
        colour = f"0x{line['colour']:06X}"
        marker = [box(10, 14, 24, 4, bg_color=colour), box(10, 22, 24, 4, bg_color=colour)] if line.get('twin') else \
            [box(10, 14, 24, 12, radius=6, bg_color=colour)]
        w = 50 + 9 * len(line['name'])
        out.append({'button': dict(id=line_ids(line)['chip'], x=x, y=18, width=w, height=40, radius=20,
                                   styles='b_tile', border_width=1, shadow_width=0, pad_all=0,
                                   pressed={'styles': 'b_tile_pressed'},
                                   on_click=[{'lambda': f'tab5_tube::toggle_line({i});'}],
                                   widgets=[*marker, label(line['name'], 42, 0, 'f16m', id=line_ids(line)['label'],
                                                           align='LEFT_MID')])})
        x += w + 8
    return out


def departure_card(v, y):
    """Card view `v`: 0 is the active card, 1 the next one peeking below it (a tap opens it)."""
    active = v == 0
    taps = (lambda code: {'on_click': [{'lambda': code}]}) if active else (lambda code: {'clickable': False})
    n = view_ids(v)
    rows = []
    for r, row in enumerate(n['rows']):
        rows.append(box(12, ROW_Y + ROW_H * r, CARDS_W - 24, ROW_H, radius=16, id=row['row'], bg_opa='TRANSP', children=[
            label('', 10, 7, 'f20m', id=row['dest'], width=232, long_mode='DOT'),
            muted('', 10, 35, 'f16', id=row['note'], width=232, long_mode='DOT'),
            label('', MINS_X, 6, 'f36', id=row['mins'], align='TOP_RIGHT'),
            muted('', UNIT_X, 26, 'f16', id=row['unit'], align='TOP_RIGHT'),
        ]))
    halves = [{'button': dict(id=n['dirs'][k], x=DIR_W * k, y=0, width=DIR_W, height=42, radius=0, border_width=0,
                              shadow_width=0, pad_all=0, bg_opa='COVER', **taps(f'tab5_tube::set_direction({k});'),
                              widgets=[label('', 0, 0, 'f16m', id=n['dir_labels'][k], align='CENTER')])}
              for k in range(2)]
    station = {'button': dict(id=n['station'], x=STATION_X, y=20, width=DIRS_X - STATION_GAP - STATION_X, height=44, radius=14,
                              styles='b_tile', border_width=1, shadow_width=0, pad_all=0,
                              pressed={'styles': 'b_tile_pressed'}, **taps('tab5_tube::next_stop();'),
                              widgets=[label('', 12, 0, 'f16m', id=n['station_label'], align='LEFT_MID',
                                             long_mode='DOT'),
                                       {'line': dict(points=[[0, 0], [5, 5], [10, 0]], line_width=3, styles='l_muted',
                                                     line_rounded=True, align='RIGHT_MID', x=-12)}])}
    return box(0, y, CARDS_W, CARD_H, 'b_card', 28, [
        box(22, 28, BAR_W, 28, radius=BAR_RADIUS, id=n['bar']),
        box(22 + BAR_W, 28, TWIN_BAR_W, 28, id=n['bar2'], hidden=True),
        label('', 38, 29, 'f20m', id=n['name']),
        station,
        box(DIRS_X, 20, 2 * DIR_W + 2, 44, 'b_tile', 14, halves, border_width=1, clip_corner=True),
        *rows,
    ], id=n['card'], border_width=1, **({} if active else {'clickable': True, 'on_click': [{'lambda': 'tab5_tube::open_peek();'}]}))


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
        box(0, 0, MAP_W, left.h, id=ids()['trains'], bg_opa='TRANSP'),
        *chips(),
    ]
    names = ids()
    pager = [{'button': dict(id=names['pages'][i], x=PAGER_X, y=PAGER_Y + PAGER_H * i, width=36, height=PAGER_H,
                             bg_opa='TRANSP', border_width=0, shadow_width=0, pad_all=0,
                             on_click=[{'lambda': f'tab5_tube::pick({i});'}],
                             widgets=[box(0, 0, DOT, DOT, 'b_dot', DOT // 2, id=names['dots'][i], align='CENTER')])}
             for i in range(len(TUBE['cards']))]
    column = box(*right, id=names['cards'], bg_opa='TRANSP', clickable=True,
                 on_swipe_up=[*SLIDE, {'lambda': 'tab5_tube::next_card(1);'}],
                 on_swipe_down=[*SLIDE, {'lambda': 'tab5_tube::next_card(-1);'}],
                 on_swipe_left=[*SLIDE, {'script.execute': {'id': 'slide_pane', 'forward': True}}],
                 on_swipe_right=[*SLIDE, {'script.execute': {'id': 'slide_pane', 'forward': False}}],
                 children=[departure_card(0, 0), departure_card(1, CARD_H + PEEK_GAP)])
    return [card(left, map_children, id='tube_map'), column, *pager]


def updated():
    """Right of the title, left of the connection pill: when the trains were last heard of."""
    return label('Waiting for trains', -(MARGIN + 150 + GAP), PILL_Y, 'f20', 't_muted', id=ids()['updated'],
                 align='TOP_RIGHT', radius=22, pad_left=16, pad_right=16, pad_top=9, pad_bottom=9, bg_opa='TRANSP')


# ------------------------------------------------------------------ firmware (dashboard-house.yaml)
def bind_lines():
    """bind_panes' lines for tube.h: the widgets of each line, card view and pager dot; tube_logic has the rest."""
    drawn = TUBE['map']['lines']
    names = ids()
    out = [f"tab5_tube::s.w = {{id({names['updated']}), id({names['trains']})}};"]
    for line, n in zip(TUBE['lines'], names['lines']):  # in tube_logic's order
        layer = f"id({n['layer']})" if line['key'] in drawn else 'nullptr'
        out.append(f"tab5_tube::s.lines.push_back({{{layer}, id({n['chip']}), id({n['label']})}});")
    for n in names['views']:
        out += ['{', '  tab5_tube::View v{};',
                f"  v.box = id({n['card']}); v.bar = id({n['bar']}); v.bar2 = id({n['bar2']}); v.name = id({n['name']});",
                f"  v.station = id({n['station']}); v.station_label = id({n['station_label']});",
                *[f"  v.dir[{k}] = id({n['dirs'][k]}); v.dir_label[{k}] = id({n['dir_labels'][k]});" for k in range(2)],
                *[f"  v.rows[{r}] = {{id({w['row']}), id({w['dest']}), id({w['note']}), id({w['mins']}), id({w['unit']})}};"
                  for r, w in enumerate(n['rows'])],
                '  tab5_tube::s.views.push_back(v);', '}']
    out += [f'tab5_tube::s.dots.push_back(id({d}));' for d in names['dots']]
    out += [f"tab5_tube::make_markers(lv_obj_get_style_text_font(id({names['lines'][0]['label']}), LV_PART_MAIN));",
            '// The cards take their own up and down swipes, and pass left and right on (tube.py).',
            f"lv_obj_set_gesture_bubble(id({names['cards']}), false);",
            'tab5_tube::s.bound = true;']
    return out


def firmware():
    """(binary sensor, api action, interval) entries for dashboard-house.yaml."""
    sensor = '''  # On while the Tube pane shows: Home Assistant polls TfL only then (generated/home-assistant/tab5-tube.yaml).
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
                               now.is_valid() ? now.hour * 60 + now.minute : -1);
            tab5_tube::render();'''
    other = '''  # Minutes count down and trains move on between updates (tube_logic.TICK_MS).
  - interval: ${tube_tick}
    then:
      - lambda: tab5_tube::tick();'''
    return sensor, action, other


# ------------------------------------------------------------------ Home Assistant (generated/home-assistant/tab5-tube.yaml)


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
                    row_limit=tfl_feed.CARD_ROWS, cancelled=list(tfl_feed.CANCELLED),
                    planned=tfl_feed.PLANNED, planner=tfl_feed.PLANNER)
    variables = '\n'.join(f'          {key}: {json.dumps(value)}' for key, value in bindings.items())
    convert = indent(Path(__file__).with_name('tfl_feed.jinja').read_text().rstrip(), '            ')
    payload = '\n'.join(f'          {name}: "{{{{ snapshot.rows | map(attribute=\'{field}\') | list }}}}"'
                        for name, field in zip(tfl_feed.ACTION_FIELDS, tfl_feed.FIELDS))
    tab5_view = f"is_state('binary_sensor.{NODE}_tube_shown', 'on')"
    viewer = f'{tab5_view} or {android_shows("tube")}'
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
        to: "on"{android_pane_trigger('tube')}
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
