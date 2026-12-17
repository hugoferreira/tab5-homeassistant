"""The Journeys pane: one card per person, each row one way to work or home, laid out in time.

Everything named here comes from house.yaml's `journeys` section (checked in house.py). The cards and their rows are
laid out here. What they show is tools/logic/journeys_logic.py (each card's direction, the rows in order, each row's
bar from the segments Home Assistant sends: generated/home-assistant/tab5-journeys.yaml, built by ha_package below),
which packages/journeys.h applies to them.
"""
import json
from math import ceil
from pathlib import Path
from textwrap import indent

from . import journey_feed
from .entities import NODE
from .house import HOUSE, HouseError
from .entities import android_entities
from .tube import ANDROID_PANES, android_pane_trigger, android_shows
from .ui import CONTENT, GAP, MARGIN, PILL_Y, box, card, label, muted

JOURNEYS = HOUSE.get('journeys')
PEOPLE = JOURNEYS['people'] if JOURNEYS else []
CARD_GAP = 20
PAD_TOP, HEAD_H, HEAD_GAP, PAD_BOTTOM = 20, 44, 10, 16   # a card's header, then its rows
INSET = 28                          # the card's inner left and right edge
ROW_H, ROW_INSET = 76, 14           # a row, and how far its sage band reaches out past the card's inner edge
NAME_W, TRACK_W, TOTAL_W, COLUMN_GAP = 236, 710, 132, 24   # a row's three columns
TRACK_X = ROW_INSET + NAME_W + COLUMN_GAP                 # the bar, from the row's left
TOTAL_X = TRACK_X + TRACK_W + COLUMN_GAP
DIR_W = 104                         # each half of the To work / Home switch
SEGS = 10                           # segments in one row's bar, made by journeys.h; journeys_logic folds a longer trip's tail
SEG_GAP = 3                         # between segments
WALK_LINE, WALK_DASH, WALK_GAP = 6, 6, 5  # a walk: a rounded line this thick, dashed this long on and off
DIRECTIONS = (('W', 'To work'), ('H', 'Home'))

# How often Home Assistant asks, in minutes, while the pane shows. TfL's Journey Planner can be asked every 2 minutes.
# Waze can't: Home Assistant's Waze integration assumes about 100 route requests per 2 hours per public address
# (ROUTING_REQUEST_QUOTA), shared with its own sensors. A drive asks once per stretch and once for the whole drive
# (journey_feed.drive), so the drives get WAZE_BUDGET requests per 2 hours for the times now; the usual times are
# kept for USUAL_HOURS.
TRANSIT_EVERY = 2
WAZE_BUDGET = 48
USUAL_HOURS = 3
STRETCHES = sum(p['drive']['stretches'] for p in PEOPLE if 'drive' in p)
DRIVE_ASKS = sum(p['drive']['stretches'] + 1 for p in PEOPLE if 'drive' in p)  # each poll's requests
DRIVE_EVERY = max(5, ceil(120 * DRIVE_ASKS / WAZE_BUDGET)) if STRETCHES else 0
# The drives' poll fires every DRIVE_TICK minutes (a divisor of 60) and goes ahead once DRIVE_EVERY - 1 have passed,
# so that it keeps an even DRIVE_EVERY across the hour.
DRIVE_TICK = max(d for d in (1, 2, 3, 4, 5, 6, 10, 12, 15, 20, 30) if d <= max(1, DRIVE_EVERY // 3))
# The Android panels' Journey Directions sensors, from their ESPHome devices (house.yaml android_panels): the same
# form as the Tab5's.
ANDROID_DIRECTIONS = android_entities('journey_directions')
# A swipe past Journeys on an Android panel should not start a lookup.
ANDROID_SETTLE_S = 2
REPORT_EVENT = 'tab5_journeys_report'
if DRIVE_EVERY > 30:
    raise HouseError(f'house.yaml: journeys: {STRETCHES} stretches of road would leave Waze asked only every '
                     f'{DRIVE_EVERY} minutes; use fewer stretches')


def rows(person):
    return person['transit']['routes'] if 'transit' in person else 1


def card_height(person):
    return PAD_TOP + HEAD_H + HEAD_GAP + ROW_H * rows(person) + PAD_BOTTOM


def check_fits():
    total = sum(card_height(p) for p in PEOPLE) + CARD_GAP * (len(PEOPLE) - 1)
    if total > CONTENT.h:
        raise HouseError(f'house.yaml: journeys: the cards are {total} px tall and the pane {CONTENT.h} px; '
                         'a transit card takes 90 px plus 76 a route, a drive 166')


# ------------------------------------------------------------------ the widgets' ids
# One source for the names: the layout below, journeys.h's binding (bind_lines) and the Tab M8 (export.py).
ROW_PARTS = ('name', 'line', 'fastest', 'note', 'track', 'captions', 'caption', 'total', 'unit', 'arrive')


def row_ids(c, r):
    p = f'jr_c{c}_r{r}'
    return dict(row=p, **{part: f'{p}_{part}' for part in ROW_PARTS})


def card_ids(c, person):
    p = f'jr_c{c}'
    return dict(card=p, subtitle=f'{p}_subtitle', dirs=[f'{p}_dir{k}' for k in range(2)],
                dir_labels=[f'{p}_dir{k}_label' for k in range(2)], rows=[row_ids(c, r) for r in range(rows(person))])


def ids():
    """Every widget the hosts address: the header, and each card in journeys_logic's order."""
    return dict(updated='journeys_updated', cards=[card_ids(c, person) for c, person in enumerate(PEOPLE)])


def row(c, r):
    """Row `r` of card `c`: name, Fastest tag and note on the left, the bar (journeys.h draws it), total and arrival."""
    n = row_ids(c, r)
    p = n['row']
    inner = CONTENT.w - 2 - 2 * INSET + 2 * ROW_INSET
    return box(INSET - ROW_INSET, PAD_TOP + HEAD_H + HEAD_GAP + ROW_H * r, inner, ROW_H, radius=18, id=p, bg_opa='TRANSP',
               children=[
        label('', ROW_INSET, 11, 'f20m', id=n['name'], width=NAME_W, long_mode='DOT'),
        box(ROW_INSET, 42, NAME_W, 24, styles='s_plain', id=n['line'], layout=dict(
            type='FLEX', flex_flow='ROW', flex_align_main='START', flex_align_cross='CENTER',
            flex_align_track='CENTER', pad_column=8), children=[
            label('Fastest', 0, 0, 'f16m', 'white', id=n['fastest'], styles='b_accent', bg_opa='COVER', radius=11,
                  pad_left=9, pad_right=9, pad_top=1, pad_bottom=1, hidden=True),
            # One line: a fixed height makes DOT cut the text rather than wrap it.
            muted('', 0, 0, 'f16', id=n['note'], flex_grow=1, height=21, long_mode='DOT'),
        ]),
        box(TRACK_X, 14, TRACK_W, 24, styles='s_plain', id=n['track']),
        box(TRACK_X, 43, TRACK_W, 22, styles='s_plain', id=n['captions'], children=[
            muted('', 0, 0, 'f16', id=n['caption'], width=TRACK_W, long_mode='DOT'),
        ]),
        box(TOTAL_X, 2, TOTAL_W, 46, styles='s_plain', layout=dict(
            type='FLEX', flex_flow='ROW', flex_align_main='END', flex_align_cross='END', flex_align_track='END',
            pad_column=4), children=[
            label('', 0, 0, 'f36', id=n['total']),
            muted('', 0, 0, 'f18', id=n['unit'], pad_bottom=6),
        ]),
        muted('', TOTAL_X, 48, 'f16', id=n['arrive'], width=TOTAL_W, text_align='RIGHT'),
    ])


def person_card(c, person, y):
    n = card_ids(c, person)
    w = CONTENT.w
    switch_x = w - 2 - INSET - 2 * DIR_W - 2
    halves = [{'button': dict(id=n['dirs'][k], x=DIR_W * k, y=0, width=DIR_W, height=42, radius=0, border_width=0,
                              shadow_width=0, pad_all=0, bg_opa='COVER',
                              on_click=[{'lambda': f'tab5_journeys::set_direction({c}, {k});\n'
                                                   'id(publish_journey_directions).execute();'}],
                              widgets=[label(text, 0, 0, 'f16m', id=n['dir_labels'][k], align='CENTER')])}
              for k, (_, text) in enumerate(DIRECTIONS)]
    head = box(INSET, PAD_TOP, switch_x - INSET - 16, HEAD_H, styles='s_plain', layout=dict(
        type='FLEX', flex_flow='ROW', flex_align_main='START', flex_align_cross='BASELINE', flex_align_track='CENTER',
        pad_column=14), children=[  # the name and the subtitle on one baseline (ui.on_baseline); the avatar centred
        box(0, 0, 40, 40, 'b_sage', 20, [label(person['name'][:1].upper(), 0, 0, 'f20m', 't_accent', align='CENTER')]),
        label(person['name'], 0, 0, 'f26m'),
        muted('', 0, 0, 'f18', id=n['subtitle'], flex_grow=1, long_mode='DOT'),
    ])
    return card((CONTENT.x, y, w, card_height(person)), [
        head,
        box(switch_x, PAD_TOP, 2 * DIR_W + 2, HEAD_H, 'b_tile', 14, halves, border_width=1, clip_corner=True),
        *[row(c, r) for r in range(rows(person))],
    ], id=n['card'])


def body():
    check_fits()
    out, y = [], CONTENT.y
    for c, person in enumerate(PEOPLE):
        out.append(person_card(c, person, y))
        y += card_height(person) + CARD_GAP
    return out


def updated():
    """Right of the title, left of the connection pill: the time the rows count from, or how stale they are."""
    return label('Waiting for journeys', -(MARGIN + 150 + GAP), PILL_Y, 'f20', 't_muted', id=ids()['updated'],
                 align='TOP_RIGHT', radius=22, pad_left=16, pad_right=16, pad_top=9, pad_bottom=9, bg_opa='TRANSP')


# ------------------------------------------------------------------ firmware (dashboard-house.yaml)
def bind_lines():
    """bind_panes' lines for journeys.h: each card's widgets, in journeys_logic's order; journeys_logic has the rest."""
    j = 'tab5_journeys'
    names = ids()
    out = [f"{j}::s.w = {{id({names['updated']})}};"]
    for n in names['cards']:
        out += ['{', f'  {j}::Person person{{}};', f"  person.subtitle = id({n['subtitle']});",
                *[f"  person.dir[{k}] = id({n['dirs'][k]}); person.dir_label[{k}] = id({n['dir_labels'][k]});"
                  for k in range(2)]]
        for q in n['rows']:
            out.append(f"  person.rows.push_back({{id({q['row']}), " + ', '.join(
                f'id({q[part]})' for part in ('name', 'fastest', 'note', 'track', 'captions', 'caption', 'total',
                                              'unit', 'arrive')) + '});')
        out += [f'  {j}::s.people.push_back(person);', '}']
    first = names['cards'][0]
    out += [f"{j}::make_segments(lv_obj_get_style_text_font(id({first['dir_labels'][0]}), LV_PART_MAIN),",
            f"                   lv_obj_get_style_text_font(id({first['rows'][0]['caption']}), LV_PART_MAIN));",
            f'{j}::s.bound = true;']
    return out


ACTION = journey_feed.ACTION_FIELDS
STRINGS = ('who', 'dirs', 'places', 'addresses', *(ACTION[f] for f in ('person', 'dir', 'name', 'note', 'caption')),
           ACTION['kind'], ACTION['label'])
NUMBERS = tuple(ACTION[f] for f in ('alert', 'segs', 'mins', 'usual'))


def firmware():
    """(binary sensor, text sensor, api action, script, interval) entries for dashboard-house.yaml."""
    sensor = '''  # On while the Journeys pane shows: Home Assistant asks TfL and Waze only then (generated/home-assistant/tab5-journeys.yaml).
  - platform: template
    id: journeys_shown
    # Read from the pane's flag rather than published on page changes, so that it is off from boot and Home
    # Assistant never sees it unknown (which would stop every poll until the pane next showed).
    lambda: return tab5_journeys::s.shown;
    name: Journeys Shown
    icon: mdi:map-marker-path'''
    text = '''  # The direction each Journeys card shows, W (to work) or H (home), in house.yaml's order: Home Assistant asks
  # only for those.
  - platform: template
    id: journey_directions
    name: Journey Directions
    icon: mdi:swap-horizontal'''
    variables = ''.join(f'\n        {name}: string[]' for name in STRINGS) + \
        ''.join(f'\n        {name}: int[]' for name in NUMBERS)
    action = f'''    # Sent by the Tab5 Journeys automation: each card's place and its ways there or back, segment by segment.
    - action: panel_journeys
      variables:{variables}
      then:
        - lambda: |-
            tab5_journeys::receive(who, dirs, places, addresses, {", ".join(STRINGS[4:9])},
                                   {ACTION["alert"]}, {ACTION["segs"]}, {ACTION["kind"]}, {ACTION["mins"]},
                                   {ACTION["label"]}, {ACTION["usual"]});
            tab5_journeys::render();'''
    script = '''  # Tells Home Assistant which way each Journeys card faces, when that changes.
  - id: publish_journey_directions
    then:
      - lambda: |-
          const auto dirs = tab5_journeys::directions();
          if (dirs != id(journey_directions).state) id(journey_directions).publish_state(dirs);'''
    interval = '''  # The clock in the header, arrival times and the noon switch to Home (journeys_logic.TICK_MS).
  - interval: ${journeys_tick}
    then:
      - lambda: |-
          auto now = id(panel_time).now();
          tab5_journeys::tick(now.is_valid() ? now.hour * 60 + now.minute : -1, now.is_valid() ? now.day_of_year : -1);
      - script.execute: publish_journey_directions'''
    return sensor, text, action, script, interval


# ------------------------------------------------------------------ Home Assistant (generated/home-assistant/tab5-journeys.yaml)
USUAL_SENSOR = 'sensor.tab5_journeys_usual_times'
# The drives' times now, per person and direction, with when Waze gave them: what a run sends while they are younger
# than DRIVE_EVERY - 1 minutes, so that the pane shows them as soon as it opens without asking Waze again.
DRIVE_SENSOR = 'sensor.tab5_journeys_drive_times'
DRIVE_EVENT = 'tab5_journeys_drive'
PEOPLE_BY_KEY = {p['key']: p for p in PEOPLE}


def _points(k):
    """Jinja: a drive's points on the way to work, home first: home, where each stretch but the last ends, and work.
    The stretches are in the person's secret (places), never in this repository."""
    return f"(['zone.home'] + (places.{k}.drive[:-1] | map(attribute='at') | list) + [places.{k}.at])"


def _throttle(people, gate):
    """The condition that a direction change turned one of `people`'s cards (and, for other triggers, `gate`)."""
    turned = ' or '.join(f'before[{i}:{i + 1}] != after[{i}:{i + 1}]' for i in (PEOPLE.index(p) for p in people))
    return f'''
      - condition: template
        value_template: >-
          {{%- if trigger.id == 'turned' -%}}
            {{%- set before = (trigger.from_state.state if trigger.from_state else '').split(' ') -%}}
            {{%- set after = trigger.to_state.state.split(' ') -%}}
            {{{{ {turned} }}}}
          {{%- else -%}}
            {{{{ {gate} }}}}
          {{%- endif -%}}'''


def _viewer_gate(tab5_view, drives, every):
    """Which panel's triggers count: the Tab5's own while it shows the pane, else the Android panels'. Their entries ask
    TfL at most every `every` minutes; the drives' only resend the kept times or ask Waze when they are old."""
    if drives:
        return f'''      # The Tab5's triggers while it shows the pane, the Android panels' otherwise. The drives' times are kept (DRIVE_SENSOR),
      # so an entry on either panel sends them at once; Waze is asked only when they are old.
      - condition: template
        value_template: >-
          {{{{ ({tab5_view} and trigger.id != 'viewer') or (not ({tab5_view}) and trigger.id != 'turned') }}}}'''
    return f'''      # Android panels' entries and direction taps share the normal request interval.
      # The Tab5 keeps its existing behaviour when both panels show this pane.
      - condition: template
        value_template: >-
          {{{{ ({tab5_view} and trigger.id != 'viewer') or
               (not ({tab5_view}) and trigger.id != 'turned' and
                (this.attributes.last_triggered is none or
                 as_timestamp(now()) - as_timestamp(this.attributes.last_triggered) >= {every * 60})) }}}}'''


def _automation(ident, alias, description, people, every, throttle, calls):
    """One automation: ask for `people`'s rows, convert the replies (journey_feed.jinja) and send them to the panel."""
    node = f'binary_sensor.{NODE}_journeys_shown'
    asked = f'sensor.{NODE}_journey_directions'
    tab5_view = f"states('{node}') == 'on'"
    viewer = f"{tab5_view} or {android_shows('journeys')}"
    drives = any('drive' in p for p in people)
    all_keys = [p['key'] for p in PEOPLE]
    keys = [p['key'] for p in people]
    places = '\n'.join(f'            {k}: !secret tab5_journey_{k}' for k in keys)
    from logic import journeys_logic  # it imports this module
    plan = journey_feed.sources(JOURNEYS, keys)
    replies = ', '.join(f"'{key}': {key} | default({{}})" for key in plan)
    bindings = dict(feed_plan=plan,
                    line_names={line['key']: line['name'] for line in JOURNEYS['all_lines']},
                    dest_suffix=journey_feed.DEST_SUFFIX, road_pattern=journey_feed.ROAD,
                    fine_service=list(journey_feed.FINE_SERVICE), words=journey_feed.WORDS,
                    traffic_percent=[journeys_logic.SLOW_PERCENT, journeys_logic.QUEUE_PERCENT])
    variables = '\n'.join(f'          {key}: {json.dumps(value, ensure_ascii=False)}' for key, value in bindings.items())
    # Each person and their drive's stretch names, from their secret.
    people_names = ', '.join(f"{{'key': '{p['key']}', 'drive': "
                             + (f"places.{p['key']}.drive | map(attribute='name') | list" if 'drive' in p else '[]')
                             + '}' for p in people)
    variables += f'\n          people: "{{{{ [{people_names}] }}}}"'
    convert = indent(Path(__file__).with_name('journey_feed.jinja').read_text().rstrip(), '            ')
    fields = {**{name: f'snapshot.options | map(attribute=\'{f}\') | list'
                 for f, name in ACTION.items() if f in journey_feed.OPTION_FIELDS},
              **{name: f'snapshot.segments | map(attribute=\'{f}\') | list'
                 for f, name in ACTION.items() if f in journey_feed.SEGMENT_FIELDS}}
    each = lambda pattern: '[' + ', '.join(pattern.format(k) for k in keys) + ']'  # one value per person
    fields = {'dirs': each('dirs.{}'), 'places': each('places.{}.place'), 'addresses': each('places.{}.address'),
              **fields}
    def payload(*, addresses):
        return '\n'.join([f'          who: {json.dumps(keys)}',
                          *[f'          {name}: "{{{{ {value} }}}}"' for name, value in fields.items()
                            if addresses or name != 'addresses']])
    when = JOURNEYS.get('when')
    condition = f'''
      - condition: template
        value_template: "{{{{ states('{when}') not in ['off', 'not_home', '0', 'unavailable', 'unknown'] }}}}"''' if when else ''
    noon = JOURNEYS['home_after_min']
    android_triggers = android_pane_trigger('journeys', f'''
        for: {{seconds: {ANDROID_SETTLE_S}}}
        id: viewer
      - trigger: state
        entity_id: {json.dumps(ANDROID_DIRECTIONS)}
        id: viewer''')
    # Without the Tab5 on the pane, the directions of the first Android panel that shows it.
    android_choice = ''.join(f"states('{d}') if is_state('{p}', 'journeys') else "
                             for p, d in zip(ANDROID_PANES, ANDROID_DIRECTIONS)) + "''"
    return f'''  - id: {ident}
    alias: {alias}
    description: {description}
    # A tap on a card's switch while a request is out waits for it rather than for the next poll.
    mode: queued
    max: 2
    max_exceeded: silent
    triggers:
      - trigger: state
        entity_id: {node}
        to: "on"
        id: shown
      - trigger: state
        entity_id: {asked}
        id: turned{android_triggers}
      - trigger: time_pattern
        minutes: "/{every}"
        id: poll
    conditions:
      - condition: template
        value_template: "{{{{ {viewer} }}}}"{condition}
{_viewer_gate(tab5_view, drives, every)}{throttle}
    actions:
      - variables:
          home: "{{{{ state_attr('zone.home', 'latitude') }}}},{{{{ state_attr('zone.home', 'longitude') }}}}"
          places:
{places}
          # The panel says which way each card faces; before it has, the time of day does.
          dirs: >-
            {{%- set choice = states('{asked}') if {tab5_view} else {android_choice} -%}}
            {{%- set asked = choice.split(' ') -%}}
            {{%- set auto = 'W' if now().hour * 60 + now().minute < {noon} else 'H' -%}}
            {{%- set keys = {json.dumps(all_keys)} -%}}
            {{{{ dict(zip(keys, (asked if asked | count == keys | count and asked | reject('in', ['W', 'H']) | list | count == 0
                                 else [auto] * keys | count))) }}}}
      - condition: template
        value_template: "{{{{ {viewer} }}}}"{condition}
{chr(10).join(calls)}
      - variables:
{variables}
          snapshot_time: "{{{{ as_timestamp(now()) }}}}"
          snapshot: >-
            {{%- set replies = {{{replies}}} -%}}
{convert}
      # If nothing answered, let the panel's previous rows age rather than clear them.
      - condition: template
        value_template: "{{{{ snapshot.valid }}}}"
      - condition: template
        value_template: "{{{{ {viewer} }}}}"{condition}
      - event: {REPORT_EVENT}
        event_data:
{payload(addresses=False)}
      - if: "{{{{ {tab5_view} }}}}"
        then:
          - action: esphome.{NODE}_panel_journeys
            data:
{indent(payload(addresses=True), '    ')}'''


def _transit_calls(people):
    """Each person's TfL searches (journey_feed.sources): the fastest trips, then the fastest through each `via`."""
    calls = []
    for key, source in journey_feed.sources(JOURNEYS, [p['key'] for p in people]).items():
        if source['kind'] != 'transit':
            continue
        k = source['person']
        start = f"{{{{ home if dirs.{k} == 'W' else places.{k}.at }}}}"
        end = f"{{{{ places.{k}.at if dirs.{k} == 'W' else home }}}}"
        via = source.get('via')
        path = journey_feed.transit_path('ORIGIN', 'DESTINATION', None if via is None else 'VIA')
        path = path.replace('ORIGIN', start).replace('DESTINATION', end).replace('VIA', f'{{{{ places.{k}.via[{via}] }}}}')
        calls += ['      - action: rest_command.tab5_tfl_journey',
                  '        continue_on_error: true',
                  f'        data: {{path: "{path}"}}',
                  f'        response_variable: {key}']
    return calls


# Waze reads its ends from these. A template that renders "51.5,-0.1" gives Home Assistant a pair of numbers, not
# text, which Waze's action refuses; input_text.set_value keeps the text rendered, and Waze then reads the entity's
# state (or, for "zone.home", that zone's place).
WAZE_ENDS = ('input_text.tab5_journeys_from', 'input_text.tab5_journeys_to')


def _waze(origin, destination, realtime, name, pad='      '):
    """One Waze request from `origin` to `destination` (Jinja expressions giving one of _points)."""
    calls = []
    for entity, point in zip(WAZE_ENDS, (origin, destination)):
        # A secret's "lat,lon" can reach the template as a pair of numbers too.
        calls += [f'{pad}- action: input_text.set_value',
                  f'{pad}  target: {{entity_id: {entity}}}',
                  f'{pad}  data: {{value: "{{%- set p = {point} -%}}{{{{ p if p is string else p | join(\',\') }}}}"}}']
    return calls + [f'{pad}- action: waze_travel_time.get_travel_times',
                    f'{pad}  continue_on_error: true',
                    f'{pad}  data: {{origin: {WAZE_ENDS[0]}, destination: {WAZE_ENDS[1]}, region: eu, '
                    f'realtime: {realtime}}}',
                    f'{pad}  response_variable: {name}']


def _drive_calls(people):
    """The usual times, both ways, when the kept ones (USUAL_SENSOR) are older than USUAL_HOURS; then the times now
    for the direction each card shows, from Waze when the kept ones (DRIVE_SENSOR) are older than DRIVE_EVERY - 1
    minutes. A poll with nothing old stops before either."""
    pad = '          '
    usual, times = [], []
    for p in people:
        k = p['key']
        for d in 'WH':
            for j in range(p['drive']['stretches']):
                a, b = (j, j + 1) if d == 'W' else (-j - 1, -j - 2)
                usual += _waze(f'{_points(k)}[{a}]', f'{_points(k)}[{b}]', 'false', f'usual_{k}_{d}_{j}', pad)
        times.append(f"'{k}': {{" + ', '.join(
            f"'{d}': [" + ', '.join(f'usual_{k}_{d}_{j} | default({{}})' for j in range(p['drive']['stretches'])) + ']'
            for d in 'WH') + '}')
    every = ' and '.join(f"usual_times.{p['key']}.{d} | select('number') | list | count == {p['drive']['stretches']}"
                         for p in people for d in 'WH')
    stale = f"as_timestamp(states('{USUAL_SENSOR}'), 0) < as_timestamp(now()) - {USUAL_HOURS * 3600}"
    calls = [
        '      - if:',
        '          - condition: template',
        f'            value_template: "{{{{ {stale} }}}}"',
        '        then:',
        *usual,
        f'{pad}- variables:',
        f'{pad}    usual_replies: "{{{{ {{{", ".join(times)}}} }}}}"',
        f'{pad}- variables:',
        f'{pad}    # Each stretch\'s quickest route, in minutes, or none (journey_feed.fastest).',
        f'{pad}    usual_times: >-',
        f'{pad}      {{%- set out = namespace(people={{}}) -%}}',
        f'{pad}      {{%- for key, ways in usual_replies.items() -%}}',
        f'{pad}        {{%- set way = namespace(times={{}}) -%}}',
        f'{pad}        {{%- for d, replies in ways.items() -%}}',
        f'{pad}          {{%- set mins = namespace(list=[]) -%}}',
        f'{pad}          {{%- for reply in replies -%}}',
        f"{pad}            {{%- set times = (reply.routes | map(attribute='duration') | select('number') | reject('boolean') | list) if reply is mapping and reply.get('routes') is list else [] -%}}",
        f'{pad}            {{%- set mins.list = mins.list + [times | min if times else none] -%}}',
        f'{pad}          {{%- endfor -%}}',
        f'{pad}          {{%- set way.times = dict(way.times, **{{d: mins.list}}) -%}}',
        f'{pad}        {{%- endfor -%}}',
        f'{pad}        {{%- set out.people = dict(out.people, **{{key: way.times}}) -%}}',
        f'{pad}      {{%- endfor -%}}',
        f'{pad}      {{{{ out.people }}}}',
        f'{pad}# Keep them only if every stretch answered, so that a failed refresh is tried again next time.',
        f'{pad}- if:',
        f'{pad}    - condition: template',
        f'{pad}      value_template: "{{{{ {every} }}}}"',
        f'{pad}  then:',
        f'{pad}    - event: tab5_journeys_usual',
        f'{pad}      event_data:',
        f'{pad}        times: "{{{{ usual_times }}}}"',
        f"{pad}    - wait_template: \"{{{{ as_timestamp(states('{USUAL_SENSOR}'), 0) > as_timestamp(now()) - 60 }}}}\"",
        f'{pad}      timeout: 10',
        f'{pad}      continue_on_timeout: true',
    ]
    fresh = {p['key']: _fresh(p['key']) for p in people}
    # A poll goes ahead only for a card whose times are old: the rest were sent when they were asked for.
    calls = ['      - condition: template',
             f"        value_template: \"{{{{ trigger.id != 'poll' or not ({' and '.join(fresh.values())}) }}}}\"",
             *calls]
    for p in people:
        k, n = p['key'], p['drive']['stretches']
        way = f"({_points(k)} if dirs.{k} == 'W' else {_points(k)} | reverse | list)"
        asks = []
        for j in range(n):
            asks += _waze(f'{way}[{j}]', f'{way}[{j + 1}]', 'true', f'{k}_{j}_now', pad)
        asks += _waze(f'{way}[0]', f'{way}[-1]', 'true', f'{k}_whole_now', pad)  # the whole drive, last
        replies = ', '.join([f'{k}_{j}_now | default({{}})' for j in range(n)] + [f'{k}_whole_now | default({{}})'])
        calls += [
            f'      # {p["name"]}: Waze only when the kept times for the way the card faces are old.',
            '      - if:',
            '          - condition: template',
            f'            value_template: "{{{{ not ({fresh[k]}) }}}}"',
            '        then:',
            *asks,
            f'{pad}- variables:',
            f'{pad}    # Each stretch\'s quickest route, then the whole drive\'s, in minutes, or none (journey_feed.fastest).',
            f'{pad}    {k}_now_mins: >-',
            f'{pad}      {{%- set out = namespace(list=[]) -%}}',
            f'{pad}      {{%- for reply in [{replies}] -%}}',
            f"{pad}        {{%- set times = (reply.routes | map(attribute='duration') | select('number') | reject('boolean') | list) if reply is mapping and reply.get('routes') is list else [] -%}}",
            f'{pad}        {{%- set out.list = out.list + [times | min if times else none] -%}}',
            f'{pad}      {{%- endfor -%}}',
            f'{pad}      {{{{ out.list }}}}',
            f'{pad}# Kept only if every stretch answered: a failed request leaves the times to age. Without the whole',
            f'{pad}# drive\'s, the stretches are shown as they are.',
            f'{pad}- if:',
            f'{pad}    - condition: template',
            f"{pad}      value_template: \"{{{{ {k}_now_mins[:{n}] | select('number') | list | count == {n} }}}}\"",
            f'{pad}  then:',
            f'{pad}    - variables:',
            f'{pad}        drive_stamp: "{{{{ as_timestamp(now()) }}}}"',
            f'{pad}    - event: {DRIVE_EVENT}',
            f'{pad}      event_data:',
            f'{pad}        stamp: "{{{{ drive_stamp }}}}"',
            f'{pad}        times: >-',
            f"{pad}          {{%- set kept = state_attr('{DRIVE_SENSOR}', 'times') or {{}} -%}}",
            f"{pad}          {{%- set mine = dict(kept.get('{k}') or {{}}, **{{dirs.{k}: {{'at': drive_stamp, 'mins': {k}_now_mins}}}}) -%}}",
            f"{pad}          {{{{ dict(kept, **{{'{k}': mine}}) }}}}",
            f"{pad}    - wait_template: \"{{{{ state_attr('{DRIVE_SENSOR}', 'stamp') == drive_stamp }}}}\"",
            f'{pad}      timeout: 10',
            f'{pad}      continue_on_timeout: true',
        ]
    calls += ['      - variables:',
              f"          drive_kept: \"{{{{ state_attr('{DRIVE_SENSOR}', 'times') or {{}} }}}}\"",
              '      # The kept times now, while fresh, in the shape of Waze replies for the conversion; older ones read as no',
              '      # reply, so that a failed request leaves the panel\'s rows to age.',
              '      - variables:']
    for p in people:
        k = p['key']
        kept = f"((drive_kept.get('{k}') or {{}}).get(dirs.{k}) or {{}}).get('mins') or []"
        calls.append(f"          {k}_now_kept: \"{{{{ ({kept}) if {_fresh(k, 'drive_kept')} else [] }}}}\"")
    calls.append('      - variables:')
    for p in people:
        k = p['key']
        for j, name in [(j, f'{k}_{j}_now') for j in range(p['drive']['stretches'])] + \
                [(p['drive']['stretches'], f'{k}_whole_now')]:
            got = f"({k}_now_kept[{j}:{j + 1}] | select('number') | list)"
            calls.append(f"          {name}: \"{{{{ {{'routes': [{{'duration': {got}[0]}}]}} if {got} else {{}} }}}}\"")
    calls += ['      - variables:',
              f"          usual_kept: \"{{{{ state_attr('{USUAL_SENSOR}', 'times') or {{}} }}}}\"",
              '      # The kept usual times, in the shape of Waze replies for the conversion.',
              '      - variables:']
    for p in people:
        k = p['key']
        for j in range(p['drive']['stretches']):
            kept = f"(((usual_kept.get('{k}') or {{}}).get(dirs.{k}) or [])[{j}:{j + 1}] | select('number') | list)"
            calls.append(f"          {k}_{j}_usual: \"{{{{ {{'routes': [{{'duration': {kept}[0]}}]}} if {kept} else {{}} }}}}\"")
    return calls


def _fresh(k, kept=None):
    """Jinja: whether person k's kept times now, for the way the card faces, are younger than DRIVE_EVERY - 1 minutes.
    `kept`: the variable holding DRIVE_SENSOR's times; by default, read from it."""
    kept = kept or f"(state_attr('{DRIVE_SENSOR}', 'times') or {{}})"
    at = f"(({kept}.get('{k}') or {{}}).get(dirs.{k}) or {{}}).get('at')"
    return f"{at} is number and {at} > as_timestamp(now()) - {(DRIVE_EVERY - 1) * 60}"


def ha_package(notice):
    """The automations that ask TfL and Waze for the directions the cards show, and their tested conversion."""
    transit = [p for p in PEOPLE if 'transit' in p]
    drives = [p for p in PEOPLE if 'drive' in p]
    automations = []
    if transit:
        automations.append(_automation(
            'tab5_journeys', 'Tab5 Journeys', 'Sends the Tab5 panel the transit routes to work or home while its '
            'Journeys pane shows.', transit, TRANSIT_EVERY,
            '\n      # Only a turn of one of these cards asks again before the next poll.' + _throttle(transit, 'true'),
            _transit_calls(transit)))
    if drives:
        throttle = '''
      # Only a turn of one of these cards runs it before the next poll.''' + _throttle(drives, 'true')
        automations.append(_automation(
            'tab5_journeys_drive', 'Tab5 Journeys drive', 'Sends the Tab5 panel each drive to work or home, stretch '
            'by stretch, while its Journeys pane shows.', drives, DRIVE_TICK, throttle, _drive_calls(drives)))
    rest = '''rest_command:
  tab5_tfl_journey:
    url: "https://api.tfl.gov.uk/{{ path }}"
    method: GET
    timeout: 10
''' if transit else ''
    template = '''
# Where Waze's requests start and end (journeys.py, WAZE_ENDS).
input_text:
  tab5_journeys_from:
    name: Tab5 journeys from
    max: 100
  tab5_journeys_to:
    name: Tab5 journeys to
    max: 100

# The drives' usual times (Waze without live traffic), both ways, kept between polls and restarts.
template:
  - triggers:
      - trigger: event
        event_type: tab5_journeys_usual
    sensor:
      - name: Tab5 journeys usual times
        unique_id: tab5_journeys_usual_times
        device_class: timestamp
        state: "{{ now().isoformat() }}"
        attributes:
          times: "{{ trigger.event.data.times }}"

# The drives' times now (Waze with live traffic), per person and direction with when they were asked, so that the
# pane shows them as soon as it opens.
  - triggers:
      - trigger: event
        event_type: tab5_journeys_drive
    sensor:
      - name: Tab5 journeys drive times
        unique_id: tab5_journeys_drive_times
        device_class: timestamp
        state: "{{ now().isoformat() }}"
        attributes:
          stamp: "{{ trigger.event.data.stamp }}"
          times: "{{ trigger.event.data.times }}"
''' if drives else ''
    newline = '\n'
    return f'''# {notice}
# Sources: house.yaml and tools/dashboard/journey_feed.jinja.
# Include this file as a Home Assistant package. It needs, in Home Assistant's secrets.yaml, one entry per person:
#   tab5_journey_<key>: {{place: <where they work>, address: <its street address>, at: "<latitude>,<longitude>"}}
# and the Waze Travel Time integration for the drives (docs/house-config.md#journeys).
{rest}{template}
automation:
{(newline * 2).join(automations)}
'''
