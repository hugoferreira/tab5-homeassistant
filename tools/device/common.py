"""Shared by the device scripts: the connection to the panel, its screenshots, and a session that puts the panel
back as it was (theme, sleep mode, screenshot server, debug overrides, page) however the script ends.

TAB5_HOST sets the panel's address (default m5stack-tab5.local); the API key comes from secrets.yaml."""
import asyncio
import os
import signal
import tempfile
import urllib.request
from contextlib import asynccontextmanager
from dataclasses import dataclass

import aioesphomeapi
import yaml

HOST = os.environ.get('TAB5_HOST', 'm5stack-tab5.local')
SECRETS = os.path.join(os.path.dirname(__file__), '..', '..', 'secrets.yaml')
TMP = tempfile.gettempdir()


def _key():
    try:
        with open(SECRETS) as f:
            return str(yaml.safe_load(f)['api_encryption_key'])
    except (OSError, KeyError, TypeError) as e:
        raise SystemExit(f'No api_encryption_key in {os.path.normpath(SECRETS)} ({e}): see secrets.example.yaml')


KEY = _key()


async def connect(timeout=10):
    """The API client, the actions by name, the entities by object id, and their states (kept current)."""
    c = aioesphomeapi.APIClient(HOST, 6053, None, noise_psk=KEY)
    await asyncio.wait_for(c.connect(login=True), timeout)
    ents, services = await c.list_entities_services()
    states = {}
    c.subscribe_states(lambda s: states.__setitem__(s.key, s))
    by = {e.object_id: e for e in ents}
    for _ in range(50):  # the first states arrive within a second or so
        if all(by[k].key in states for k in ('sleep_mode', 'theme') if k in by):
            break
        await asyncio.sleep(0.1)
    return c, {s.name: s for s in services}, by, states


async def shot(path, panel=False):
    """The LVGL frame (or with panel=True the panel's framebuffer) as a BMP. Needs the Screenshot server on."""
    url = f'http://{HOST}:8765/' + ('panel' if panel else '')
    data = await asyncio.to_thread(lambda: urllib.request.urlopen(url, timeout=30).read())
    with open(path, 'wb') as f:
        f.write(data)


@dataclass
class Panel:
    c: aioesphomeapi.APIClient
    svc: dict
    by: dict
    states: dict

    async def call(self, action, **data):
        if action not in self.svc:
            raise SystemExit(f'{action} is missing: build the firmware with packages/debug-screenshot.yaml')
        await self.c.execute_service(self.svc[action], data)

    def switch(self, name, on):
        self.c.switch_command(self.by[name].key, on)

    def select(self, name, option):
        self.c.select_command(self.by[name].key, option)


@asynccontextmanager
async def session(screenshots=False, awake=True):
    """A connected Panel. awake: sleep mode off meanwhile; screenshots: the Screenshot server on meanwhile."""
    c, svc, by, states = await connect()
    p = Panel(c, svc, by, states)
    # Ctrl-C or a kill (SIGTERM) cancels the script, so the finally below still puts the panel back.
    loop, task = asyncio.get_running_loop(), asyncio.current_task()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, task.cancel)
    sleep_was = states[by['sleep_mode'].key].state if by['sleep_mode'].key in states else False
    theme_was = states[by['theme'].key].state if by['theme'].key in states else 'Auto'
    photos = by.get('photo_screensaver')  # a home with house.yaml photos
    photos_were = states[photos.key].state if photos is not None and photos.key in states else None
    try:
        if awake:
            p.switch('sleep_mode', False)
        if screenshots:
            p.switch('screenshot_server', True)
            await asyncio.sleep(1.5)
        yield p
    finally:
        try:
            for action, data in [('debug_screensaver', {'show': False}), ('debug_festivity', {'name': ''}),
                                 ('debug_xmas', {'mode': -1}), ('debug_daylight', {'mode': -1}), ('debug_sky', {'state': ''}),
                                 ('debug_show_page', {'page': 0})]:
                if action in svc:
                    await c.execute_service(svc[action], data)
            p.select('theme', theme_was)
            p.switch('sleep_mode', sleep_was)
            if photos_were is not None:
                p.switch('photo_screensaver', photos_were)
            if screenshots:
                p.switch('screenshot_server', False)
            await asyncio.sleep(1)
        finally:
            await c.disconnect()
            for sig in (signal.SIGINT, signal.SIGTERM):
                loop.remove_signal_handler(sig)
