import asyncio, re, urllib.request, aioesphomeapi
import os
# Device scripts for captures and profiling. TAB5_HOST overrides the address; the API key comes from secrets.yaml.
import tempfile
HOST = os.environ.get('TAB5_HOST', '192.168.20.86')
SECRETS = os.path.join(os.path.dirname(__file__), '..', '..', 'secrets.yaml')
KEY = re.search(r'api_encryption_key:\s*"?([^"\n]+)', open(SECRETS).read()).group(1)
TMP = tempfile.gettempdir()
async def connect():
    c = aioesphomeapi.APIClient(HOST, 6053, None, noise_psk=KEY)
    await c.connect(login=True)
    ents, services = await c.list_entities_services()
    states = {}
    c.subscribe_states(lambda s: states.__setitem__(s.key, s))
    await asyncio.sleep(1.5)
    return c, {s.name: s for s in services}, {e.object_id: e for e in ents}, states
async def shot(path):
    data = await asyncio.to_thread(lambda: urllib.request.urlopen(f'http://{HOST}:8765/', timeout=30).read())
    open(path, 'wb').write(data)
