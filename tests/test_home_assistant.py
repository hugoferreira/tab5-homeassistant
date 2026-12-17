"""The generated Home Assistant templates, rendered with Jinja2 and the few Home Assistant filters they use."""
import ast
from datetime import datetime
import json
import re
from zoneinfo import ZoneInfo

import jinja2
import pytest
import yaml

from conftest import ROOT
from logic import journeys_logic
from dashboard import entities, journey_feed, journeys, tfl_feed, tube


def env():
    e = jinja2.Environment(extensions=['jinja2.ext.loopcontrols', 'jinja2.ext.do'])
    e.filters['regex_replace'] = lambda value, find='', replace='': re.sub(find, replace, value)
    e.filters['int'] = lambda value, default=0: int(value) if str(value).lstrip('-').isdigit() else default
    e.tests['match'] = lambda value, pattern: re.match(pattern, value) is not None
    e.tests['list'] = lambda value: isinstance(value, list)
    return e


def render(template, **variables):
    return yaml.safe_load(env().from_string(template).render(**variables))


@pytest.fixture
def tube_actions():
    path = ROOT / 'generated' / 'home-assistant' / 'tab5-tube.yaml'
    if not path.exists():
        pytest.skip('no Tube pane in this home')
    return yaml.safe_load(path.read_text())['automation'][0]['actions']


def test_tube_snapshot_matches_the_python_feed(tube_actions):
    """The generated template, rendered with stand-ins for Home Assistant's time functions, gives the rows
    tfl_feed.snapshot gives for the recorded Stratford replies."""
    capture = json.loads((ROOT / 'tests' / 'fixtures' / 'tfl-stratford.json').read_text())
    now = datetime.fromisoformat(capture['now'])
    plan = tfl_feed.sources(tube.TUBE)
    variables = next(a['variables'] for a in tube_actions if 'variables' in a and 'snapshot' in a['variables'])
    e = env()
    e.filters['float'] = lambda value, default=0.0: float(value) if re.fullmatch(r'-?\d+(\.\d+)?', str(value)) else default
    e.filters['int'] = jinja2.filters.do_int  # Home Assistant's int, which truncates a float
    e.tests['mapping'] = lambda value: isinstance(value, dict)
    london = ZoneInfo('Europe/London')

    def as_datetime(value, default=None):
        try:
            return datetime.fromisoformat(value.replace('Z', '+00:00'))
        except (TypeError, ValueError):
            return default

    context = {k: v for k, v in variables.items() if k not in ('snapshot', 'snapshot_time')}
    context.update(snapshot_time=now.timestamp(), as_datetime=as_datetime, as_timestamp=lambda dt: dt.timestamp(),
                   as_local=lambda dt: dt.replace(tzinfo=london))
    context.update({f'reply_{i}': capture['replies'][key] for i, key in enumerate(plan)})
    rendered = ast.literal_eval(e.from_string(variables['snapshot']).render(**context).strip())
    expected = tfl_feed.snapshot(plan, capture['replies'], now)
    assert rendered['valid']
    assert [[row[f] for row in rendered['rows']] for f in tfl_feed.FIELDS] == list(expected.values())
    assert rendered['rows']


@pytest.mark.parametrize('origin, command, sends', [
    ('panel', 'refresh_info', True), ('refresh', 'refresh_info', True), ('contacts', 'refresh_info', False),
    ('plugs', 'plug_states', True), ('panel', 'plug_tv_on', True), ('panel', 'fan_low', False),
])
def test_plugs_are_sent_only_when_they_matter(origin, command, sends):
    automation = yaml.safe_load((ROOT / 'generated' / 'home-assistant' / 'tab5-dashboard.yaml').read_text())
    template = automation['actions'][0]['variables']['plug_run']
    assert render(template, origin=origin, command=command) is sends


class HomeAssistantLoader(yaml.SafeLoader):
    """Reads Home Assistant's `!secret name` as the text `secret:name`."""


HomeAssistantLoader.add_constructor('!secret', lambda loader, node: f'secret:{loader.construct_scalar(node)}')


@pytest.fixture
def journey_package():
    path = ROOT / 'generated' / 'home-assistant' / 'tab5-journeys.yaml'
    if not path.exists():
        pytest.skip('no Journeys pane in this home')
    return yaml.load(path.read_text(), Loader=HomeAssistantLoader)


@pytest.fixture
def journey_automations(journey_package):
    return journey_package['automation']


def sent(automation):
    """The people an automation sends rows for, and its conversion's variables."""
    actions = automation['actions']
    shared = next(a['event_data'] for a in actions if a.get('event') == journeys.REPORT_EVENT)
    native = actions[-1]['then'][0]['data']
    assert shared == {k: v for k, v in native.items() if k != 'addresses'}  # the report names the place, not the address
    who = shared['who']
    return who, next(a['variables'] for a in actions if 'variables' in a and 'snapshot' in a['variables'])


def as_datetime(value, default=None):
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return default


# Stand-ins for the people's secrets (Home Assistant's secrets.yaml, tab5_journey_<key>): where each works, the
# transit's via stops and the drive's stretches.
def places():
    out = {}
    for p in journeys.PEOPLE:
        place = dict(place=f"{p['name']}'s work", address='1 Example Street', at='51.5,-0.1')
        if 'transit' in p:
            place['via'] = ['940GZZLUBNK'] * p['transit']['via']
        else:
            n = p['drive']['stretches']
            place['drive'] = [dict(name=f'A{j + 1} stretch', at=f'51.{j},0.{j}') for j in range(n - 1)] + \
                [dict(name='Town')]
        out[p['key']] = place
    return out


def stretch_names():
    return {k: [s['name'] for s in v['drive']] for k, v in places().items() if 'drive' in v}


def snapshot(replies, now, directions, who):
    return journey_feed.snapshot(journeys.JOURNEYS, replies, now, directions, who, stretch_names())


def convert(variables, replies, directions, now):
    london = ZoneInfo('Europe/London')
    context = {k: v for k, v in variables.items() if k not in ('snapshot', 'snapshot_time')}
    context['people'] = ast.literal_eval(env().from_string(variables['people']).render(places=places()).strip())
    context.update(replies, dirs=directions, snapshot_time=now.timestamp(), as_datetime=as_datetime,
                   as_timestamp=lambda dt: dt.timestamp(), as_local=lambda dt: dt.replace(tzinfo=london))
    return ast.literal_eval(journey_env().from_string(variables['snapshot']).render(**context).strip())


def arrays(rendered):
    fields = journey_feed.ACTION_FIELDS
    got = {fields[f]: [o[f] for o in rendered['options']] for f in journey_feed.OPTION_FIELDS}
    got.update({fields[f]: [s[f] for s in rendered['segments']] for f in journey_feed.SEGMENT_FIELDS})
    return got


def journey_env():
    e = env()
    e.filters['regex_findall'] = lambda value, find='': re.findall(find, value)
    e.filters['float'] = lambda value, default=0.0: float(value) if re.fullmatch(r'-?\d+(\.\d+)?', str(value).strip()) \
        else default
    e.filters['int'] = jinja2.filters.do_int
    e.tests['mapping'] = lambda value: isinstance(value, dict)
    return e


@pytest.mark.parametrize('direction, drop, rows, whole', [
    ('W', (), 4, None), ('H', (), 4, None), ('W', ('mafalda_trips', 'hugo_3_now'), 2, 64.2),
    ('H', ('hugo_0_usual', 'mafalda_via_0'), 4, None), ('W', (), 4, 64.2), ('H', ('hugo_0_usual',), 4, 151.7)])
def test_journeys_snapshot_matches_the_python_feed(journey_automations, direction, drop, rows, whole):
    """Each automation's template, rendered with stand-ins for Home Assistant's time functions, gives the arrays
    journey_feed.snapshot gives its people for the same replies, with some of them missing, and with or without the
    whole drive's time."""
    capture = json.loads((ROOT / 'tests' / 'fixtures' / 'journeys.json').read_text())
    now = datetime.fromisoformat(capture['now'])
    replies = {k: v for k, v in capture['replies'].items() if k not in drop}
    if whole is not None:
        replies.update({f"{p['key']}_whole_now": {'routes': [{'duration': whole}]} for p in journeys.PEOPLE
                        if 'drive' in p})
    directions = {p['key']: direction for p in journeys.PEOPLE}
    options = 0
    for automation in journey_automations:
        who, variables = sent(automation)
        rendered = convert(variables, replies, directions, now)
        assert rendered['valid']
        assert arrays(rendered) == snapshot(replies, now, directions, who)
        assert {o['person'] for o in rendered['options']} <= set(who)
        options += len(rendered['options'])
    assert options == rows


def test_journeys_snapshot_is_invalid_when_nothing_answered(journey_automations):
    directions = {p['key']: 'W' for p in journeys.PEOPLE}
    for automation in journey_automations:
        who, variables = sent(automation)
        assert convert(variables, {}, directions, datetime.now()) == {'valid': False, 'options': [], 'segments': []}
        assert journey_feed.snapshot(journeys.JOURNEYS, {}, datetime.now(), directions, who) is None


@pytest.mark.parametrize('statuses, note', [
    ([{'statusSeverity': 18, 'statusSeverityDescription': 'No Issues'}], None),
    ([{'statusSeverity': 19, 'statusSeverityDescription': 'Information'}], None),
    ([{'statusSeverity': 10}, {'statusSeverity': 6, 'statusSeverityDescription': 'Severe Delays'},
      {'statusSeverity': 9, 'statusSeverityDescription': 'Minor Delays'}], 'severe delays'),
])
def test_journeys_alert_only_on_trouble_and_the_worst(journey_automations, statuses, note):
    """No Issues and Information are no alert; of several statuses, the worst (lowest severity) is shown."""
    capture = json.loads((ROOT / 'tests' / 'fixtures' / 'journeys.json').read_text())
    now = datetime.fromisoformat(capture['now'])
    replies = json.loads(json.dumps(capture['replies']))
    route = next(k for k, v in journey_feed.sources(journeys.JOURNEYS).items() if v['kind'] == 'transit')
    content = replies[route]['content']
    ride = next(leg for leg in content['journeys'][0]['legs'] if leg['mode']['id'] != 'walking')
    line = ride['routeOptions'][0]['lineIdentifier']['id']
    content['lines'] = [{'id': line, 'lineStatuses': statuses}]
    directions = {p['key']: 'W' for p in journeys.PEOPLE}
    automation = next(a for a in journey_automations if route.split('_')[0] in sent(a)[0])
    who, variables = sent(automation)
    expected = snapshot(replies, now, directions, who)
    assert arrays(convert(variables, replies, directions, now)) == expected
    first = journey_feed.transit(3, [content], 'W', now.timestamp(),
                                 {x['key']: x['name'] for x in journeys.JOURNEYS['all_lines']})[0]
    assert first['alert'] == (1 if note else 0)
    assert note is None or first['note'].endswith(': ' + note)


@pytest.mark.parametrize('asked, minute, expected', [
    ('W H', 600, ['W', 'H']), ('H H', 600, ['H', 'H']), ('unknown', 600, ['W', 'W']),
    ('W', journeys.JOURNEYS['home_after_min'] + 60, ['H', 'H']),  # an hour after home_after
    ('W X', 600, ['W', 'W']),
])
def test_journey_directions_follow_the_panel_or_the_time(journey_automations, asked, minute, expected):
    template = journey_automations[0]['actions'][0]['variables']['dirs']

    class Now:
        hour, minute_ = divmod(minute, 60)

    now = Now()
    now.minute = now.minute_
    keys = [p['key'] for p in journeys.PEOPLE]
    # Off the Tab5, the directions of the Android panel showing the pane (the last); the others' are not read.
    androids = list(zip(journeys.ANDROID_PANES, journeys.ANDROID_DIRECTIONS))
    for native in (True, False):
        values = {f'binary_sensor.{journeys.NODE}_journeys_shown': 'on' if native else 'off',
                  f'sensor.{journeys.NODE}_journey_directions': asked if native else 'unknown'}
        for i, (pane, directions) in enumerate(androids):
            shows = not native and i == len(androids) - 1
            values[pane] = 'journeys' if shows else 'home'
            values[directions] = asked if shows else ' '.join(['H'] * len(keys))
        rendered = render(template.replace('states(', 'state_of('), state_of=values.get,
                          is_state=lambda e, v: values.get(e) == v, now=lambda: now, zip=zip)
        assert rendered == dict(zip(keys, expected if native or androids else ['W' if minute < 960 else 'H'] * 2))


def test_drive_entries_on_either_panel_run_at_once(drive_automation):
    """The drives' times are kept, so the M8 showing the pane runs the automation whenever it opens it; each panel's
    triggers count only while it is the one showing."""
    template = drive_automation['conditions'][-2]['value_template']
    for native, trigger, runs in ((False, 'viewer', True), (False, 'poll', True), (False, 'turned', False),
                                  (True, 'viewer', False), (True, 'turned', True), (True, 'shown', True)):
        context = dict(trigger=dict(id=trigger), states=lambda _: 'on' if native else 'off')
        assert render(template, **context) is runs


@pytest.fixture
def drive_automation(journey_automations):
    automation = next((a for a in journey_automations if a['id'] == 'tab5_journeys_drive'), None)
    if automation is None:
        pytest.skip('no drives in this home')
    return automation


@pytest.mark.parametrize('trigger, runs', [
    ('poll', True), ('shown', True), ('turned-drive', True), ('turned-other', False),
])
def test_a_drive_runs_on_its_own_card_turning(drive_automation, trigger, runs):
    template = drive_automation['conditions'][-1]['value_template']
    drive = next(i for i, p in enumerate(journeys.PEOPLE) if 'drive' in p)
    before, after = ['W'] * len(journeys.PEOPLE), ['W'] * len(journeys.PEOPLE)
    after[drive if trigger == 'turned-drive' else (drive + 1) % len(after)] = 'H'
    if trigger == 'turned-other' and len(after) == 1:
        pytest.skip('one person only')
    state = lambda text: type('State', (), {'state': ' '.join(text)})
    context = dict(trigger=dict(id=trigger.split('-')[0], from_state=state(before), to_state=state(after)))
    assert env().from_string(template).render(**context).strip() == str(runs)


def drive_context(kept, direction, trigger='shown'):
    """What the drive's templates see: DRIVE_SENSOR's times `kept` ({person: {direction: minutes ago}}), the card
    facing `direction`, 08:00 now."""
    now = datetime(2026, 12, 15, 8, 0)
    person = next(p for p in journeys.PEOPLE if 'drive' in p)
    k, n = person['key'], person['drive']['stretches']
    times = {who: {d: {'at': now.timestamp() - ago * 60, 'mins': [10 + j for j in range(n + 1)]}  # the whole drive last
                   for d, ago in ways.items()}
             for who, ways in kept.items()}
    attrs = {(journeys.DRIVE_SENSOR, 'times'): times}
    return k, n, dict(trigger=dict(id=trigger), dirs={k: direction}, now=lambda: now,
                      as_timestamp=lambda dt: dt.timestamp(), state_attr=lambda e, a: attrs.get((e, a)))


@pytest.mark.parametrize('trigger, ago, asks', [
    ('poll', None, True), ('poll', 30, True), ('poll', 10, False), ('shown', 10, False), ('shown', 30, True),
    ('turned', 10, False), ('turned', None, True),
])
def test_waze_is_asked_only_when_the_kept_times_are_old(drive_automation, trigger, ago, asks):
    """Waze is asked at most every DRIVE_EVERY minutes for each way a card faces; a poll with fresh times stops."""
    actions = drive_automation['actions']
    person = next(p for p in journeys.PEOPLE if 'drive' in p)
    k = person['key']
    kept = {} if ago is None else {k: {'W': ago, 'H': 1}}
    _, _, context = drive_context(kept, 'W', trigger)
    poll = next(a for a in actions if 'condition' in a and 'poll' in a['value_template'])['value_template']
    ask = next(a for a in actions if 'if' in a and 'drive_times' in a['if'][0]['value_template'])
    goes_on = env().from_string(poll).render(**context).strip() == 'True'
    calls = env().from_string(ask['if'][0]['value_template']).render(**context).strip() == 'True'
    assert (goes_on and calls) is asks
    assert goes_on is (trigger != 'poll' or asks)


def test_drive_times_are_kept_whole_and_read_back_while_fresh(drive_automation):
    actions = drive_automation['actions']
    ask = next(a for a in actions if 'if' in a and 'drive_times' in a['if'][0]['value_template'])['then']
    k, n, context = drive_context({}, 'H')
    gathered = next(a for a in ask if 'variables' in a and f'{k}_now_mins' in a['variables'])
    replies = {f'{k}_{j}_now': {'routes': [{'duration': 10.4 + j}, {'duration': 9.0 + j}]} for j in range(n)}
    replies[f'{k}_whole_now'] = {'routes': [{'duration': 40.0}]}
    mins = ast.literal_eval(journey_env().from_string(gathered['variables'][f'{k}_now_mins']).render(**replies).strip())
    assert mins == [9.0 + j for j in range(n)] + [40.0]  # the stretches, then the whole drive
    keep = next(a for a in ask if 'if' in a)
    kept = lambda m: env().from_string(keep['if'][0]['value_template']).render(**{f'{k}_now_mins': m}).strip()
    assert kept(mins) == 'True'
    assert kept(mins[:-1] + [None]) == 'True'  # without the whole drive's time, the stretches are kept as they are
    assert kept([None] + mins[1:]) == 'False'
    # A new answer for one way keeps the other way's.
    event = next(a for a in keep['then'] if 'event' in a)
    assert event['event'] == journeys.DRIVE_EVENT
    _, _, context = drive_context({k: {'W': 5}}, 'H')
    merged = ast.literal_eval(env().from_string(event['event_data']['times']).render(
        **context, drive_stamp=123.0, **{f'{k}_now_mins': mins}).strip())
    assert merged[k]['H'] == {'at': 123.0, 'mins': mins} and merged[k]['W']['mins'] == [10 + j for j in range(n + 1)]
    # Read back as Waze replies while younger than DRIVE_EVERY - 1 minutes; older ones read as no reply.
    kept_at = next(i for i, a in enumerate(actions) if 'variables' in a and f'{k}_now_kept' in a['variables'])
    for ago, expected in ((5, 10), (30, None)):
        _, _, context = drive_context({k: {'H': ago}}, 'H')
        context['drive_kept'] = context['state_attr'](journeys.DRIVE_SENSOR, 'times')
        got = ast.literal_eval(env().from_string(actions[kept_at]['variables'][f'{k}_now_kept']).render(**context).strip())
        reply = ast.literal_eval(env().from_string(actions[kept_at + 1]['variables'][f'{k}_0_now']).render(
            **{f'{k}_now_kept': got}).strip())
        assert reply == ({'routes': [{'duration': expected}]} if expected else {})
        whole = ast.literal_eval(env().from_string(actions[kept_at + 1]['variables'][f'{k}_whole_now']).render(
            **{f'{k}_now_kept': got}).strip())
        assert whole == ({'routes': [{'duration': 10 + n}]} if expected else {})
    # Times kept before the whole drive was asked for: the stretches alone, so no whole drive.
    old = ast.literal_eval(env().from_string(actions[kept_at + 1]['variables'][f'{k}_whole_now']).render(
        **{f'{k}_now_kept': [10 + j for j in range(n)]}).strip())
    assert old == {}


def test_usual_times_are_kept_whole_and_read_back(drive_automation):
    actions = drive_automation['actions']
    refresh = next(a for a in actions if 'if' in a)['then']
    person = next(p for p in journeys.PEOPLE if 'drive' in p)
    k, n = person['key'], person['drive']['stretches']
    replies = {f'usual_{k}_{d}_{j}': {'routes': [{'duration': 10.4 + j}, {'duration': 9.0 + j}]}
               for d in 'WH' for j in range(n)}
    collected = ast.literal_eval(env().from_string(refresh[-3]['variables']['usual_replies']).render(**replies))
    times = ast.literal_eval(env().from_string(refresh[-2]['variables']['usual_times']).render(
        usual_replies=collected).strip())
    assert times == {k: {d: [9.0 + j for j in range(n)] for d in 'WH'}}
    keep = refresh[-1]['if'][0]['value_template']
    assert env().from_string(keep).render(usual_times=times).strip() == 'True'
    times[k]['H'][0] = None
    assert env().from_string(keep).render(usual_times=times).strip() == 'False'
    # Read back as Waze replies, in the direction the card faces; nothing kept reads as no reply.
    reads = actions[[i for i, a in enumerate(actions) if 'variables' in a and f'{k}_0_usual' in a['variables']][0]]
    for kept, direction, expected in (({k: {'W': [5, 6], 'H': [7]}}, 'H', 7), ({}, 'W', None)):
        got = ast.literal_eval(env().from_string(reads['variables'][f'{k}_0_usual']).render(
            usual_kept=kept, dirs={k: direction}).strip())
        assert got == ({'routes': [{'duration': expected}]} if expected else {})


def test_transit_asks_again_only_when_its_own_card_turns(journey_automations):
    automation = next((a for a in journey_automations if a['id'] == 'tab5_journeys'), None)
    drive = next((i for i, p in enumerate(journeys.PEOPLE) if 'drive' in p), None)
    if automation is None or drive is None:
        pytest.skip('needs a transit and a drive card')
    template = automation['conditions'][-1]['value_template']
    state = lambda text: type('State', (), {'state': text})
    before = ['W'] * len(journeys.PEOPLE)
    for turned, asks in ((drive, False), ((drive + 1) % len(before), True)):
        after = list(before)
        after[turned] = 'H'
        trigger = dict(id='turned', from_state=state(' '.join(before)), to_state=state(' '.join(after)))
        assert env().from_string(template).render(trigger=trigger).strip() == str(asks)
    assert env().from_string(template).render(trigger=dict(id='poll')).strip() == 'True'


def test_transit_rows_are_the_quickest_different_ways(journey_automations):
    """All of a person's searches pooled: the soonest trip of each way (the lines it rides), soonest first, at most
    `routes` of them; a later trip the same way and a slower fourth way are left out."""
    capture = json.loads((ROOT / 'tests' / 'fixtures' / 'journeys.json').read_text())
    now = datetime.fromisoformat(capture['now'])
    replies = capture['replies']
    contents = [replies[k]['content'] for k in ('mafalda_trips', 'mafalda_via_0', 'mafalda_via_1')]
    names = {x['key']: x['name'] for x in journeys.JOURNEYS['all_lines']}
    rows = journey_feed.transit(3, contents, 'W', now.timestamp(), names)
    assert [r['name'] for r in rows] == ['DLR + District', 'Central', 'DLR + Central']
    assert rows[1]['alert'] == 1 and rows[1]['note'] == 'Central: minor delays'
    assert rows[0]['note'].startswith('08:') and ' from ' in rows[0]['note']
    four = journey_feed.transit(3 + 1, contents, 'W', now.timestamp(), names)
    assert [r['name'] for r in four][3:] == ['Elizabeth']
    directions = {p['key']: 'W' for p in journeys.PEOPLE}
    automation = next(a for a in journey_automations if 'mafalda' in sent(a)[0])
    who, variables = sent(automation)
    assert arrays(convert(variables, replies, directions, now)) == \
        snapshot(replies, now, directions, who)


@pytest.mark.parametrize('at', ['52.2,0.1', (52.2, 0.1)])
def test_waze_ends_render_as_text(journey_automations, at):
    """Waze gets entity ids, never a template: Home Assistant reads a rendered "lat,lon" as a pair of numbers, which
    Waze's action refuses. The input_text values are "zone.home" or "lat,lon", whichever form the secret arrives in."""
    def walk(actions):
        for a in actions:
            yield a
            for key in ('then', 'else'):
                yield from walk(a.get(key) or [])
    drive = next(a for a in journey_automations if a['id'] == 'tab5_journeys_drive')
    actions = list(walk(drive['actions']))
    waze = [a for a in actions if a.get('action') == 'waze_travel_time.get_travel_times']
    assert waze and all((a['data']['origin'], a['data']['destination']) == journeys.WAZE_ENDS for a in waze)
    secrets = places()
    for value in secrets.values():
        value['at'] = at
        for stretch in value.get('drive', [])[:-1]:
            stretch['at'] = tuple(float(x) for x in stretch['at'].split(','))  # a "lat,lon" read as numbers
    values = {env().from_string(a['data']['value']).render(places=secrets, dirs={k: d for k in secrets}).strip()
              for a in actions if a.get('action') == 'input_text.set_value' for d in 'WH'}
    assert 'zone.home' in values and '52.2,0.1' in values and '51.1,0.1' in values
    assert all(v == 'zone.home' or re.fullmatch(r'-?\d+\.\d+,-?\d+(\.\d+)?', v) for v in values)


@pytest.mark.parametrize('reading, shown', [('613.4', {25: '625', 2: '614', 1: '613', 0.1: '613.4', 0.01: '613.4'}),
                                            ('0.456', {25: '0', 2: '0', 1: '0', 0.1: '0.5', 0.01: '0.46'})])
def test_rounded_sensors_copy_their_source(reading, shown):
    """Each rounded copy reads its source and keeps the places the panel shows; the panel subscribes to the copy."""
    from dashboard import entities

    class Loader(yaml.SafeLoader):  # `!secret name` as the name, as tools/import_home_assistant.py reads it
        pass
    Loader.add_constructor('!secret', lambda loader, node: loader.construct_scalar(node))
    package = yaml.load((ROOT / 'generated' / 'home-assistant' / 'tab5-sensors.yaml').read_text(), Loader)
    sensors = {s['unique_id']: dict(s, variables=block.get('variables', {}))
               for block in package['template'] for s in block['sensor']}
    assert set(sensors) == {f'tab5_{k}' for k in entities.ROUNDED}
    e = env()
    e.filters['float'] = lambda value, default=0.0: float(value)
    e.filters['round'] = lambda value, places=0: int(round(value)) if places == 0 else round(value, places)
    e.filters['int'] = int
    for key, step in entities.ROUNDED.items():
        sensor = sensors[f'tab5_{key}']
        # A secret source's entity ID reaches the template as a variable, its value the secret's name here.
        source = entities.SECRET_SOURCES[key] if key in entities.SECRET_SOURCES else entities.ENTITIES[key]
        assert key not in entities.SECRET_SOURCES or sensor['variables'][key] == source
        assert entities.PANEL_ENTITIES[key] == f'sensor.tab5_{key}'
        state = e.from_string(sensor['state']).render(
            **sensor['variables'], states=lambda entity: reading if entity == source else 'unknown')
        assert state == shown[step], key


def test_the_forecast_is_sent_as_it_is_and_forecast_logic_reads_it():
    """The automation's lists, rendered from Home Assistant's forecasts with stand-ins for its time functions, read
    into forecast_logic as forecast.h reads them: past hours and yesterday dropped, icons and rain worked out there."""
    from logic import forecast_logic as O
    automation = yaml.safe_load((ROOT / 'generated' / 'home-assistant' / 'tab5-dashboard.yaml').read_text())
    refresh = next(c for c in automation['actions'][1]['choose'] if 'refresh_info' in c['conditions'])
    steps = next(s for s in refresh['sequence'] if 'then' in s)['then']
    variables = next(s['variables'] for s in steps if 'variables' in s and 'hour_data' in s['variables'])
    data = next(s['data'] for s in steps if s.get('action', '').endswith('_panel_forecast'))
    london = ZoneInfo('Europe/London')
    now = datetime(2026, 12, 16, 9, 20, tzinfo=london)

    class Now:
        def __call__(self):
            return now

    hours = [dict(datetime=f'2026-12-16T{8 + i:02d}:00:00+00:00', condition=c, temperature=7.0 + i,
                  precipitation_probability=r) for i, (c, r) in enumerate([
                      ('rainy', 90), ('windy', 10), ('hail', 20), ('sunny', 45), ('partlycloudy', 0)])]
    days = [dict(datetime=f'2026-12-{15 + i}T00:00:00+00:00', condition='cloudy', temperature=9.0 + i, templow=3.0,
                 precipitation=1.5) for i in range(3)]
    # A reading the provider leaves out is sent as 0 and marked unknown, not shown as 0.
    del hours[4]['temperature'], days[2]['templow'], days[2]['precipitation']
    weather = automation['actions'][1]['choose'][0]['sequence'][-1]['then'][0]['target']['entity_id']
    e = env()
    e.filters['float'] = lambda value, default=0.0: float(value) if isinstance(value, (int, float)) else default
    e.filters['int'] = jinja2.filters.do_int
    context = dict(hourly={weather: {'forecast': hours}}, daily={weather: {'forecast': days}}, now=Now(),
                   as_datetime=lambda value: datetime.fromisoformat(value),
                   as_local=lambda dt: dt.astimezone(london),
                   state_attr=lambda entity, name: {'next_rising': '2026-12-16T08:01:00+00:00',
                                                   'next_setting': '2026-12-16T15:50:00+00:00'}[name])
    for name in ('hours_raw', 'days_raw', 'sunrise_min', 'sunset_min', 'hour_data', 'day_data'):
        text = e.from_string(variables[name]).render(**context).strip()
        context[name] = ast.literal_eval(text) if name not in ('sunrise_min', 'sunset_min') else int(text)
    sent = {k: (lambda t: ast.literal_eval(t) if t[:1] in '[-0123456789' or t in ('True', 'False') else t)(
        e.from_string(v).render(**context).strip()) for k, v in data.items()}
    assert sent['hour_conditions'][1] == 'windy' and sent['hour_percent'] is True and sent['day_percent'] is False
    assert sent['day_offsets'] == [-1, 0, 1] and sent['day_weekdays'] == [1, 2, 3]
    assert sent['sunrise'] == 8 * 60 + 1 and sent['sunset'] == 15 * 60 + 50
    f = O.Forecast()
    f.hour_count = len(sent['hour_minutes'])
    for i in range(f.hour_count):
        h = f.hours[i]
        h.minute, h.condition = sent['hour_minutes'][i], sent['hour_conditions'][i]
        h.temp, h.temp_known = sent['hour_temps'][i], sent['hour_temps_known'][i]
        h.rain, h.rain_known = sent['hour_rain'][i], sent['hour_rain_known'][i]
    f.day_count = len(sent['day_offsets'])
    for i in range(f.day_count):
        d = f.days[i]
        d.offset, d.weekday, d.condition = sent['day_offsets'][i], sent['day_weekdays'][i], sent['day_conditions'][i]
        d.low, d.high, d.known = sent['day_lows'][i], sent['day_highs'][i], sent['day_known'][i]
        d.rain, d.rain_known = sent['day_rain'][i], sent['day_rain_known'][i]
    f.percent, f.day_percent, f.sunrise, f.sunset, f.now = (sent['hour_percent'], sent['day_percent'], sent['sunrise'],
                                                          sent['sunset'], now.hour * 60 + now.minute)
    O.update(f)
    assert [f.hour[i].time for i in range(4)] == ['Now', '10', '11', '12']  # 08:00 is over
    assert [O.ICON_NAMES[f.hour[i].icon] for i in range(4)] == ['cloud', 'snow', 'sun', 'part']
    assert f.rain_chip == '45% · 11:00' and f.day[0].day == 'Today' and f.day[0].rain == '1.5'
    assert f.home_line == 'High 10° · Low 3° · Rain at 11:00'
    assert sent['hour_temps'][4] == 0 and sent['hour_temps_known'] == [True] * 4 + [False]
    assert sent['day_known'] == [True, True, False] and sent['day_rain_known'] == [True, True, False]
    assert f.hour[3].temp == O.NONE and f.day[1].low == '' and f.day[1].rain == ''
    assert set(sent) == set(entities.FORECAST_FIELDS)


def test_device_commands_come_from_one_table():
    """The automation runs entities.COMMANDS as it is, with the states each needs (the Tab M8's export reads the same
    table), and wakes on a plug crossing power_logic's idle threshold."""
    from logic import power_logic, text_logic
    automation = yaml.safe_load((ROOT / 'generated' / 'home-assistant' / 'tab5-dashboard.yaml').read_text())
    assert automation['actions'][0]['variables']['device_commands'] == entities.COMMANDS
    assert entities.COMMANDS['tv_play_pause']['states'] == text_logic.MEDIA_STATES
    thresholds = [t.get('below', t.get('above')) for t in automation['triggers'] if t.get('id') == 'plugs']
    assert thresholds[:2] == [power_logic.ACTIVE_W] * 2
    # Every command the panel can send, and nothing else, is one the table or the plugs handle.
    from dashboard import firmware
    assert set(firmware.commands()) == {'refresh_info', *entities.COMMANDS,
                                        *[f'plug_{k}_{s}' for k in entities.PLUGS for s in ('on', 'off')]}


def test_the_air_quality_history_is_sent_hour_by_hour_and_comfort_logic_draws_it():
    """The automation's lists from recorder.get_statistics' response (its rows' starts as datetimes), one hour per
    entry, oldest first, an hour without a mean unknown; read into comfort_logic.history as panes.h reads them."""
    from datetime import timedelta
    from logic import comfort_logic as C
    if not entities.AIR_ROOMS:
        pytest.skip('this home charts no air quality')
    automation = yaml.safe_load((ROOT / 'generated' / 'home-assistant' / 'tab5-dashboard.yaml').read_text())
    refresh = next(c for c in automation['actions'][1]['choose'] if 'refresh_info' in c['conditions'])
    steps = next(s for s in refresh['sequence'] if 'then' in s)['then']
    air = next(s for s in steps if 'if' in s and 'air' in str(s['then']))['then']
    query = next(s for s in air if s.get('action') == 'recorder.get_statistics')
    variables = next(s['variables'] for s in air if 'variables' in s)
    data = next(s['data'] for s in air if s.get('action', '').endswith('_panel_air'))
    ids = query['data']['statistic_ids']
    london = ZoneInfo('Europe/London')
    now = datetime(2026, 12, 17, 6, 40, tzinfo=london)
    start = now.replace(minute=0) - timedelta(hours=24)
    rows = [dict(start=(start + timedelta(hours=i)).astimezone(ZoneInfo('UTC')), mean=2.0 + i)
            for i in range(24) if i != 5]  # no mean for the sixth hour
    rows.append(dict(start=start - timedelta(hours=1), mean=99.0))  # outside the 24 hours: left out
    e = env()
    e.filters['float'] = lambda value, default=0.0: float(value) if isinstance(value, (int, float)) else default
    context = dict(now=lambda: now, timedelta=timedelta, as_datetime=datetime.fromisoformat,
                   as_local=lambda dt: dt.astimezone(london),
                   air_stats={'statistics': {ids[0]: rows}})  # the second room has no statistics
    air_data = ast.literal_eval(e.from_string(variables['air_data']).render(**context).strip())
    sent = {k: ast.literal_eval(e.from_string(v).render(air_data=air_data).strip()) for k, v in data.items()}
    assert set(sent) == set(entities.AIR_FIELDS)
    assert sent['first_hour'] == 6 and len(sent['room0_values']) == 24
    assert sent['room0_known'] == [i != 5 for i in range(24)] and sent['room0_values'][23] == 25.0
    assert sent['room1_known'] == [False] * 24
    h = C.History()
    h.measure, h.first = C.measure_of(entities.AIR_ROOMS[0]['quality']['key']), sent['first_hour']
    for i in range(C.HOURS):
        h.value[i], h.known[i] = sent['room0_values'][i], sent['room0_known'][i]
    C.history(h)
    assert h.bar[23] == 100 and h.bar[5] == 0 and h.tick[0] == '06'


# Waze's answers on 17 December 2026: the stretches add up to 103.7 minutes, the whole drive 60.7; the A406 at 1.06
# of its usual time rounded, scaled, to 5 over 4, and showed slow.
SEEN = ([9.3, 15.4, 7.5, 28.6, 27.5, 15.3], [8.5, 12.2, 7.1, 28.4, 27.9, 14.4])


@pytest.mark.parametrize('whole, seen', [(64.2, None), (151.7, None), (None, None), (60.7, SEEN), (None, SEEN)])
def test_a_drive_adds_up_to_the_whole_drive_and_keeps_its_traffic(whole, seen):
    """Waze's stretches add up to more than its whole drive: scaled to the whole, the blocks add up to it (rounded as
    they add up), and each block's time now over its usual time stays as Waze gave it."""
    person = next(p for p in journeys.PEOPLE if 'drive' in p)
    k, n = person['key'], person['drive']['stretches']
    nows, usuals = seen or ([8.4, 13.65, 7.2, 28.6, 27.7, 15.1], [8.5, 12.2, 7.1, 28.35, 27.9, 14.45])
    nows, usuals = nows[:n] + [10.0] * max(0, n - 6), usuals[:n] + [10.0] * max(0, n - 6)
    replies = {f'{k}_{j}_now': {'routes': [{'duration': m}]} for j, m in enumerate(nows)}
    replies.update({f'{k}_{j}_usual': {'routes': [{'duration': m}]} for j, m in enumerate(usuals)})
    if whole is not None:
        replies[f'{k}_whole_now'] = {'routes': [{'duration': whole}]}
    segs = journey_feed.drive(person, replies, [f'S{j}' for j in range(n)])['segments']
    assert sum(s['mins'] for s in segs) == round(whole if whole is not None else sum(nows))
    scale = whole / sum(nows) if whole is not None else 1
    for s, now, usual in zip(segs, nows, usuals):
        assert abs(s['mins'] - now * scale) < 1
        # The panels' colour, in whole minutes, is the colour of Waze's own times.
        expected = journeys_logic.traffic(journeys_logic.Seg(mins=round(now * 100), usual=round(usual * 100)))
        assert journeys_logic.traffic(journeys_logic.Seg(mins=s['mins'], usual=s['usual'])) == expected, s
