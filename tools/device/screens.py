# The README's captures: python screens.py <outdir>. Every pane in house.yaml's order (TAB5_HOUSE for another
# home) in the light and dark themes and in sleep mode, as <n>-<kind>-{light,dark,sleep}.png, then the Status
# dialog in both themes and the screensaver by day and by night. The panes show live data; Home Assistant asks TfL
# only while the Tube and Journeys panes show, so those panes wait for their first answer (a Journeys drive, which
# Waze times at most every 18 minutes, may still be waiting). With PHOTO set to a photo file and a home with
# house.yaml photos, also the photo screensaver showing it, as screensaver-photo.jpg (docs/adr/0001).
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import yaml  # noqa: E402
from PIL import Image  # noqa: E402
from common import TMP, session, shot  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from dashboard import photo_prepare  # noqa: E402

HOUSE = os.environ.get('TAB5_HOUSE', os.path.join(os.path.dirname(__file__), '..', '..', 'house.yaml'))
SETTLE = 2.5  # seconds for a page, theme or sleep change to draw
FIRST_ANSWER = {'tube': 40, 'journeys': 130}  # seconds to wait the first time a pane shows: TfL every 30 s and 2 min


async def save(path):
    await shot(f'{TMP}/tab5-screen.bmp')
    image = Image.open(f'{TMP}/tab5-screen.bmp').convert('RGB')
    image.save(path, quality=90) if path.endswith('.jpg') else image.save(path, optimize=True)  # a photo: JPEG
    print(path)


async def photo_screensaver(p, source, path):
    """The photo screensaver showing `source`, prepared as Home Assistant prepares it and posted against the panel's
    own request ahead of Home Assistant's answer, which the panel then refuses (one warning in Home Assistant's log)."""
    jpeg, taken = photo_prepare.prepare(source)
    request = lambda: getattr(p.states.get(p.by['photo_request'].key), 'state', None)
    before = request()
    p.switch('photo_screensaver', True)
    await p.call('debug_screensaver', show=True)
    for _ in range(100):
        await asyncio.sleep(0.05)
        if request() != before:
            break
    panel, code = request().split()
    await asyncio.to_thread(photo_prepare.post, panel, code, jpeg, taken)
    await asyncio.sleep(SETTLE)
    await save(path)
    await p.call('debug_screensaver', show=False)


async def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    with open(HOUSE) as f:
        kinds = [pane['kind'] for pane in yaml.safe_load(f)['panes']]
    async with session(screenshots=True) as p:
        for page, kind in enumerate(kinds):
            name = f'{out}/{page + 1}-{kind}'
            p.select('theme', 'Light')
            await p.call('debug_show_page', page=page)
            await asyncio.sleep(FIRST_ANSWER.get(kind, SETTLE))
            await save(f'{name}-light.png')
            p.select('theme', 'Dark')
            await asyncio.sleep(SETTLE)
            await save(f'{name}-dark.png')
            p.switch('sleep_mode', True)
            await asyncio.sleep(SETTLE)
            await save(f'{name}-sleep.png')
            p.switch('sleep_mode', False)
        await p.call('debug_show_page', page=0)
        for theme in ('Light', 'Dark'):
            p.select('theme', theme)
            await p.call('debug_status', show=True)
            await asyncio.sleep(SETTLE)
            await save(f'{out}/status-{theme.lower()}.png')
            await p.call('debug_status', show=False)
        # The screensaver looks the same in either theme; its scene follows the sun, so show it by day and by night.
        if 'photo_screensaver' in p.by:  # the scene, not photos
            p.switch('photo_screensaver', False)
        await p.call('debug_screensaver', show=True)
        # Yoshi's pose still follows the real sun (debug_daylight changes only the art).
        for daylight, tod in ((0, 'day'), (1, 'night')):
            await p.call('debug_daylight', mode=daylight)
            await asyncio.sleep(SETTLE)
            await save(f'{out}/screensaver-{tod}.png')
        await p.call('debug_daylight', mode=-1)
        await p.call('debug_screensaver', show=False)
        if os.environ.get('PHOTO') and 'photo_screensaver' in p.by:
            await photo_screensaver(p, os.environ['PHOTO'], f'{out}/screensaver-photo.jpg')
    print('ok')

if __name__ == '__main__':
    asyncio.run(main())
