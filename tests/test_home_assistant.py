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
from dashboard import journey_feed, journeys, tfl_feed, tube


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
    path = ROOT / 'home-assistant' / 'tab5-tube.yaml'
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
    automation = yaml.safe_load((ROOT / 'home-assistant' / 'tab5-dashboard.yaml').read_text())
    template = automation['actions'][0]['variables']['plug_run']
    assert render(template, origin=origin, command=command) is sends


class HomeAssistantLoader(yaml.SafeLoader):
    """Reads Home Assistant's `!secret name` as the text `secret:name`."""


HomeAssistantLoader.add_constructor('!secret', lambda loader, node: f'secret:{loader.construct_scalar(node)}')


@pytest.fixture
def journey_actions():
    path = ROOT / 'home-assistant' / 'tab5-journeys.yaml'
    if not path.exists():
        pytest.skip('no Journeys pane in this home')
    return yaml.load(path.read_text(), Loader=HomeAssistantLoader)['automation'][0]['actions']


def journey_env():
    e = env()
    e.filters['regex_findall'] = lambda value, find='': re.findall(find, value)
    e.filters['float'] = lambda value, default=0.0: float(value) if re.fullmatch(r'-?\d+(\.\d+)?', str(value).strip()) \
        else default
    e.filters['int'] = jinja2.filters.do_int
    e.tests['mapping'] = lambda value: isinstance(value, dict)
    return e


@pytest.mark.parametrize('direction, drop', [('W', ()), ('H', ()), ('W', ('mafalda_1', 'hugo_3_now')),
                                             ('H', ('hugo_0_usual',))])
def test_journeys_snapshot_matches_the_python_feed(journey_actions, direction, drop):
    """The generated template, rendered with stand-ins for Home Assistant's time functions, gives the arrays
    journey_feed.snapshot gives for the same replies, with some of them missing."""
    capture = json.loads((ROOT / 'tests' / 'fixtures' / 'journeys.json').read_text())
    now = datetime.fromisoformat(capture['now'])
    replies = {k: v for k, v in capture['replies'].items() if k not in drop}
    directions = {p['key']: direction for p in journeys.PEOPLE}
    variables = next(a['variables'] for a in journey_actions if 'variables' in a and 'snapshot' in a['variables'])
    london = ZoneInfo('Europe/London')

    def as_datetime(value, default=None):
        try:
            return datetime.fromisoformat(value.replace('Z', '+00:00'))
        except (TypeError, ValueError):
            return default

    context = {k: v for k, v in variables.items() if k not in ('snapshot', 'snapshot_time')}
    context.update(replies, dirs=directions, snapshot_time=now.timestamp(), as_datetime=as_datetime,
                   as_timestamp=lambda dt: dt.timestamp(), as_local=lambda dt: dt.replace(tzinfo=london))
    rendered = ast.literal_eval(journey_env().from_string(variables['snapshot']).render(**context).strip())
    expected = journey_feed.snapshot(journeys.JOURNEYS, replies, now, directions)
    assert rendered['valid']
    fields = journey_feed.ACTION_FIELDS
    got = {fields[f]: [o[f] for o in rendered['options']] for f in journey_feed.OPTION_FIELDS}
    got.update({fields[f]: [s[f] for s in rendered['segments']] for f in journey_feed.SEGMENT_FIELDS})
    assert got == expected
    assert len(got['opt_people']) == len(journeys.PEOPLE[0]['transit']) + 1 - (1 if 'hugo_3_now' in drop else 0) \
        - (1 if 'mafalda_1' in drop else 0)


def test_journeys_snapshot_is_invalid_when_nothing_answered(journey_actions):
    variables = next(a['variables'] for a in journey_actions if 'variables' in a and 'snapshot' in a['variables'])
    context = {k: v for k, v in variables.items() if k not in ('snapshot', 'snapshot_time')}
    context.update(dirs={p['key']: 'W' for p in journeys.PEOPLE}, snapshot_time=0.0)
    rendered = ast.literal_eval(journey_env().from_string(variables['snapshot']).render(**context).strip())
    assert rendered == {'valid': False, 'options': [], 'segments': []}
    assert journey_feed.snapshot(journeys.JOURNEYS, {}, datetime.now(), context['dirs']) is None


@pytest.mark.parametrize('asked, minute, expected', [
    ('W H', 600, ['W', 'H']), ('H H', 600, ['H', 'H']), ('unknown', 600, ['W', 'W']), ('W', 900, ['H', 'H']),
    ('W X', 600, ['W', 'W']),
])
def test_journey_directions_follow_the_panel_or_the_time(journey_actions, asked, minute, expected):
    template = journey_actions[0]['variables']['dirs']

    class Now:
        hour, minute_ = divmod(minute, 60)

    now = Now()
    now.minute = now.minute_
    rendered = render(template.replace('states(', 'state_of('), state_of=lambda entity: asked, now=lambda: now, zip=zip)
    assert rendered == dict(zip([p['key'] for p in journeys.PEOPLE], expected))
