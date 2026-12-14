# Compares what LVGL drew with what the panel shows, after a few seconds of animation.
import asyncio, sys, urllib.request
sys.path.insert(0, __import__('os').path.dirname(__file__))
from common import connect, HOST, TMP
from PIL import Image, ImageChops
def get(path):
    return urllib.request.urlopen(f'http://{HOST}:8765{path}', timeout=30).read()
async def main():
    c, svc, by, states = await connect()
    sleep_was = states[by['sleep_mode'].key].state
    c.switch_command(by['sleep_mode'].key, sys.argv[1] == 'sleep')
    c.switch_command(by['screenshot_server'].key, True); await asyncio.sleep(1.5)
    await c.execute_service(svc['debug_show_page'], {'page': 0})
    await c.execute_service(svc['debug_daylight'], {'mode': 1})
    await c.execute_service(svc['debug_festivity'], {'name': 'nye'})
    for n in range(3):
        await asyncio.sleep(4)
        lv = await asyncio.to_thread(get, '/'); panel = await asyncio.to_thread(get, '/panel')
        open(f'{TMP}/lv_{n}.bmp', 'wb').write(lv); open(f'{TMP}/panel_{n}.bmp', 'wb').write(panel)
    await c.execute_service(svc['debug_festivity'], {'name': ''})
    await c.execute_service(svc['debug_daylight'], {'mode': -1})
    c.switch_command(by['sleep_mode'].key, sleep_was)
    c.switch_command(by['screenshot_server'].key, False)
    await asyncio.sleep(1); await c.disconnect()
    for n in range(3):
        a = Image.open(f'{TMP}/lv_{n}.bmp').convert('RGB')
        b = Image.open(f'{TMP}/panel_{n}.bmp').convert('RGB')
        print(n, 'lvgl', a.size, 'panel', b.size)
        # LVGL draws landscape; the panel is portrait. Try both rotations and report the closer one.
        best = min(((d, sum(ImageChops.difference(a, b.transpose(d)).convert('L').point(lambda v: 255 if v > 24 else 0).histogram()[255:]))
                    for d in (Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_270)), key=lambda t: t[1])
        print('   pixels differing by more than 24 levels:', best[1], 'of', a.size[0] * a.size[1], 'rotation', best[0].name)
        if n == 2:
            b.transpose(best[0]).save(f'{TMP}/panel_rot.png')
asyncio.run(main())
