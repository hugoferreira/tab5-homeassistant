"""The generated Home Assistant templates, rendered with Jinja2 and the few Home Assistant filters they use."""
import re

import jinja2
import pytest
import yaml

from conftest import ROOT
from dashboard import tube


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


def arrival(line, secs, platform='', destination='Somewhere Underground Station', dest_naptan='X', where='At Here'):
    return dict(lineId=line, timeToStation=secs, platformName=platform, destinationName=destination,
                destinationNaptanId=dest_naptan, currentLocation=where, vehicleId=f'v{secs}', direction='inbound')


def test_tube_trains(tube_actions):
    variables = next(a['variables'] for a in tube_actions if 'variables' in a and 'trains' in a['variables'])
    stops = {k: v for k, v in yaml.safe_load(yaml.safe_dump(variables['stops'])).items()}
    directions = variables['directions']
    key, stop = next(iter(stops.items()))
    line = next(l['key'] for l in tube.TUBE['lines'] if l['key'] not in stop['ends'])
    items = [arrival(line, 60 * i, 'Westbound - Platform 1') for i in range(1, tube.ROWS + 3)]
    items.append(arrival(line, 30, 'Westbound - Platform 1', dest_naptan=stop['naptan']))  # ends here: left out
    replies = {k: {} for k in stops}
    replies[key] = {'status': 200, 'content': items}
    rows = render(variables['trains'], stops=stops, replies=replies, directions=directions)
    assert len(rows) == tube.ROWS  # no more than a card shows, per stop, line and direction
    assert [r['secs'] for r in rows] == [60 * i for i in range(1, tube.ROWS + 1)]
    assert {r['dir'] for r in rows} == {'W'} and rows[0]['dest'] == 'Somewhere'


@pytest.mark.parametrize('origin, command, sends', [
    ('panel', 'refresh_info', True), ('refresh', 'refresh_info', True), ('contacts', 'refresh_info', False),
    ('plugs', 'plug_states', True), ('panel', 'plug_tv_on', True), ('panel', 'fan_low', False),
])
def test_plugs_are_sent_only_when_they_matter(origin, command, sends):
    automation = yaml.safe_load((ROOT / 'home-assistant' / 'tab5-dashboard.yaml').read_text())
    template = automation['actions'][0]['variables']['plug_run']
    assert render(template, origin=origin, command=command) is sends
