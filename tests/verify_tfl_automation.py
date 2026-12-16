"""Replay the generated package in an isolated Home Assistant Core installation."""
import asyncio
from collections import Counter
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from aiohttp import web
from homeassistant import bootstrap, loader
from homeassistant.core import HomeAssistant
from homeassistant.util import dt
import yaml

from tools.dashboard.house import HOUSE, ROOT
from tools.dashboard.tfl_feed import snapshot, sources

CAPTURE = json.loads((Path(__file__).parent / 'fixtures' / 'tfl-stratford.json').read_text())
NOW = datetime.fromisoformat(CAPTURE['now'])
PLAN = sources(HOUSE['tube'])


async def verify(config_dir, fixture_server):
    config = yaml.safe_load((ROOT / 'generated' / 'home-assistant' / 'tab5-tube.yaml').read_text())
    config['rest_command']['tab5_tfl_feed']['url'] = fixture_server + '/{{ path }}'
    config['homeassistant'] = {'time_zone': 'Europe/London'}
    hass = HomeAssistant(config_dir)
    loader.async_setup(hass)
    assert await bootstrap.async_from_config_dict(config, hass) is hass

    delivered = []

    async def send(call):
        delivered.append(dict(call.data))

    hass.services.async_register('esphome', 'm5stack_tab5_panel_tube', send)
    assert hass.services.has_service('rest_command', 'tab5_tfl_feed')
    await hass.async_start()
    await hass.async_block_till_done()
    return hass, delivered


async def main():
    paths = {source['path']: key for key, source in PLAN.items()}
    replies = deepcopy(CAPTURE['replies'])
    requests = []

    async def serve(request):
        key = paths.get(request.path_qs)
        assert key, f'Unexpected TfL request path {request.path_qs}'
        requests.append(key)
        reply = replies.get(key, {'status': 503, 'content': []})
        return web.json_response(reply['content'], status=reply['status'])

    app = web.Application()
    app.router.add_get('/{path:.*}', serve)
    runner = web.AppRunner(app)
    try:
        await runner.setup()
        await web.TCPSite(runner, '127.0.0.1', 0).start()
        address, port = runner.addresses[0]
        with TemporaryDirectory() as config_dir:
            hass, delivered = await verify(config_dir, f'http://{address}:{port}')
            try:
                async def trigger():
                    await hass.services.async_call(
                        'automation', 'trigger', {'entity_id': 'automation.tab5_tube', 'skip_condition': False},
                        blocking=True,
                    )
                    await hass.async_block_till_done()

                with patch.object(dt, 'now', return_value=dt.as_local(NOW)):
                    hass.states.async_set('zone.home', '1')
                    hass.states.async_set('binary_sensor.m5stack_tab5_tube_shown', 'off')
                    await trigger()
                    assert not requests and not delivered, 'Polled an inactive pane'
                    hass.states.async_set('zone.home', '0')
                    hass.states.async_set('binary_sensor.m5stack_tab5_tube_shown', 'on')
                    await trigger()
                    assert not requests and not delivered, 'Polled with nobody home'

                    hass.states.async_set('zone.home', '1')
                    await trigger()
                    expected = snapshot(PLAN, replies, NOW)
                    actual = [dict(Counter(payload['lines'])) for payload in delivered]
                    assert delivered == [expected], f'Payload differed from Python: {requests=}, {actual=}'
                    assert Counter(requests) == Counter(PLAN.keys())
                    counts = Counter(delivered[-1]['lines'])
                    print(f'Exact ESPHome action payload for {sum(counts.values())} rows: {dict(counts)}')

                    del replies['stratford_journey_jubilee']
                    await trigger()
                    assert len(delivered) == 2 and delivered[-1] == snapshot(PLAN, replies, NOW)
                    print('A failed Journey Planner feed preserves healthy lines')

                    replies.clear()
                    await trigger()
                    assert len(delivered) == 2, 'Replaced the snapshot after all requests failed'
                    print('A full outage suppresses delivery')
            finally:
                await hass.async_stop()
    finally:
        await runner.cleanup()


if __name__ == '__main__':
    asyncio.run(main())
