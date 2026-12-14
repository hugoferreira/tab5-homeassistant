"""The Tube pane: a schematic of the lines near home with live trains on the left, departure cards on the right.

Everything named here comes from house.yaml's `tube` section (checked in house.py). The map, its labels and the
cards' widgets are laid out here; packages/tube.h fills them: it places the trains, picks the card, counts down.
"""
from .entities import NODE
from .house import HOUSE
from .ui import CONTENT, GAP, MARGIN, PILL_Y, box, card, columns, label, muted

TUBE = HOUSE.get('tube')
MAP_W, MAP_H, CARDS_W = 776, 520, 384
CARD_H, PEEK_GAP = 344, 16          # the active card, and the gap above the next one peeking below it
ROWS, ROW_Y, ROW_H = 4, 74, 62      # trains per card, first row's top, row height
STATION_X = 124                     # tube.h moves the station button right of a longer line name
DIRS_X, DIR_W = 280, 40             # the direction switch: two halves
STATION_GAP, STATION_MIN_X = 8, 110  # around the station button; tube.h's leftmost place for it
STATION_TEXT = 40                   # the station button's width not taken by its label (inset and chevron)
MINS_X, UNIT_X = -48, -10           # the minutes and their unit, from the row's right; "Due" takes the unit's place
TRAINS = 24                         # train markers on the map, made by tube.h
PAGER_X, PAGER_Y, PAGER_H = 1238, 250, 44
LABEL_W = 220                       # the box a centred or right-aligned map label is set in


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
    """(binary sensors, api actions, other top-level YAML) for dashboard-house.yaml."""
    sensor = '''  # On while the Tube pane shows: Home Assistant polls TfL only then (home-assistant/tab5-tube.yaml).
  - platform: template
    id: tube_shown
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
    other = '''interval:
  # Minutes count down and trains move on between updates.
  - interval: 10s
    then:
      - lambda: tab5_tube::tick();'''
    return sensor, action, other


# ------------------------------------------------------------------ Home Assistant (home-assistant/tab5-tube.yaml)


def ha_package(notice):
    """A Home Assistant package: the REST command that asks TfL, and the automation that sends the panel its
    trains. One request per stop (TfL's Line/{lines}/Arrivals/{stop}), every 30 s while the pane shows."""
    lines = {line['key']: line for line in TUBE['lines']}
    stops = TUBE['stops']
    when = TUBE.get('when')
    calls = []
    for stop in stops:
        calls += ["      - action: rest_command.tab5_tfl_arrivals",
                  "        continue_on_error: true",
                  f"        data: {{lines: \"{','.join(stop['lines'])}\", stop: {stop['naptan']}}}",
                  f"        response_variable: reply_{stop['key']}"]
    replies = ', '.join(f"'{s['key']}': reply_{s['key']} | default({{}})" for s in stops)
    stop_table = ''.join(f"\n            {s['key']}: {{naptan: {s['naptan']}, ends: {dict(s.get('ends', {}))}}}"
                         for s in stops)
    direction_table = ''.join(f"\n            {k}: {dict(l.get('directions', {}))}" for k, l in lines.items())
    condition = f'''
      - condition: template
        value_template: "{{{{ states('{when}') not in ['off', 'not_home', '0', 'unavailable', 'unknown'] }}}}"''' \
        if when else ''
    return f'''# {notice}
# Source: house.yaml (tube), through tools/dashboard/tube.py.
#
# A Home Assistant package for the Tube pane: save it in the packages folder (homeassistant: packages:) or copy
# the rest_command and the automation into your configuration. TfL's API needs no key for this much use; for a
# key, add "?app_key=..." to the URL from secrets.yaml.
rest_command:
  tab5_tfl_arrivals:
    url: "https://api.tfl.gov.uk/Line/{{{{ lines }}}}/Arrivals/{{{{ stop }}}}"
    method: GET
    timeout: 10

automation:
  - id: tab5_tube
    alias: Tab5 Tube
    description: Sends the Tab5 panel the next trains at its stops while its Tube pane shows.
    mode: single
    max_exceeded: silent  # a slow TfL reply can outlast the 30 s: skip that poll rather than warn
    triggers:
      - trigger: state
        entity_id: binary_sensor.{NODE}_tube_shown
        to: "on"
      - trigger: time_pattern
        seconds: "/30"
    conditions:
      - condition: state
        entity_id: binary_sensor.{NODE}_tube_shown
        state: "on"{condition}
    actions:
{chr(10).join(calls)}
      - variables:
          replies: "{{{{ {{{replies}}} }}}}"
          stops:{stop_table}
          # Direction from the platform's name ("Westbound - Platform 1"), else from TfL's inbound or outbound.
          directions:{direction_table}
          # Per stop, line and direction, the next {ROWS} trains, leaving out those that end at the stop.
          trains: >-
            {{% set out = namespace(rows=[], seen={{}}) %}}
            {{% for key, stop in stops.items() %}}
              {{% set reply = replies[key] %}}
              {{% set items = reply.content if reply is mapping and reply.status | default(0) == 200
                 and reply.content is list else [] %}}
              {{% for p in items | sort(attribute='timeToStation') %}}
                {{% set platform = p.platformName | default('') %}}
                {{% set dir = stop.ends.get(p.lineId, '')
                   or ('W' if 'Westbound' in platform else 'E' if 'Eastbound' in platform
                       else 'N' if 'Northbound' in platform else 'S' if 'Southbound' in platform
                       else directions.get(p.lineId, {{}}).get(p.direction | default(''), '')) %}}
                {{% set feed = key ~ '|' ~ p.lineId ~ '|' ~ dir %}}
                {{% set count = out.seen.get(feed, 0) %}}
                {{% if dir and count < {ROWS} and p.destinationNaptanId | default('') != stop.naptan %}}
                  {{% set out.seen = dict(out.seen, **{{feed: count + 1}}) %}}
                  {{% set out.rows = out.rows + [{{'stop': key, 'line': p.lineId, 'dir': dir,
                     'dest': (p.destinationName | default(p.towards | default('')))
                             | regex_replace(' (Underground|DLR|Rail) Station$', ''),
                     'where': p.currentLocation | default(''), 'secs': p.timeToStation | int(0),
                     'vehicle': p.vehicleId | default('')}}] %}}
                {{% endif %}}
              {{% endfor %}}
            {{% endfor %}}
            {{{{ out.rows }}}}
          answered: "{{{{ replies.values() | selectattr('status', 'defined') | selectattr('status', 'eq', 200) | list | count }}}}"
      # Nothing answered: send nothing, so the panel says how long it has been.
      - condition: template
        value_template: "{{{{ answered | int > 0 }}}}"
      - action: esphome.{NODE}_panel_tube
        data:
          stops: "{{{{ trains | map(attribute='stop') | list }}}}"
          lines: "{{{{ trains | map(attribute='line') | list }}}}"
          dirs: "{{{{ trains | map(attribute='dir') | list }}}}"
          dests: "{{{{ trains | map(attribute='dest') | list }}}}"
          wheres: "{{{{ trains | map(attribute='where') | list }}}}"
          secs: "{{{{ trains | map(attribute='secs') | list }}}}"
          vehicles: "{{{{ trains | map(attribute='vehicle') | list }}}}"
'''
