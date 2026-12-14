# Hero crops for the docs: python doc_shots.py <outdir> kind:tod:value ...  (kind: sky | fest)
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from common import connect, shot, TMP
from PIL import Image
async def main():
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    c, svc, by, states = await connect()
    sleep_was = states[by['sleep_mode'].key].state
    c.switch_command(by['sleep_mode'].key, False)
    c.switch_command(by['screenshot_server'].key, True); await asyncio.sleep(1.5)
    await c.execute_service(svc['debug_show_page'], {'page': 0})
    for arg in sys.argv[2:]:
        kind, tod, value = arg.split(':')
        await c.execute_service(svc['debug_daylight'], {'mode': 0 if tod == 'day' else 1})
        if kind == 'sky':
            await c.execute_service(svc['debug_xmas'], {'mode': 0})
            await c.execute_service(svc['debug_festivity'], {'name': 'none'})
            await c.execute_service(svc['debug_sky'], {'state': value})
        else:
            await c.execute_service(svc['debug_sky'], {'state': 'sunny' if tod == 'day' else 'clear-night'})
            await c.execute_service(svc['debug_xmas'], {'mode': 1 if value == 'christmas' else 0})
            await c.execute_service(svc['debug_festivity'], {'name': 'none' if value == 'christmas' else value})
        await asyncio.sleep(2.0)
        best, best_score = None, -1
        for _ in range(8 if value in ('nye', 'bonfire') else 1):  # fireworks: keep the frame with the most sparks
            await c.execute_service(svc['debug_golden_pose'], {'pose': 'awake' if tod == 'day' else 'asleep'})
            await asyncio.sleep(0.5)
            await shot(f'{TMP}/doc.bmp')
            im = Image.open(f'{TMP}/doc.bmp').convert('RGB').crop((48, 100, 688, 620))
            sky = im.crop((40, 30, 640, 320)).convert('L')
            score = sum(1 for v in sky.get_flattened_data() if v > 120) if value in ('nye', 'bonfire') else 0
            if score > best_score:
                best, best_score = im, score
            await asyncio.sleep(0.3)
        best.resize((400, 325), Image.LANCZOS).save(f'{out}/{tod}-{value}.png', optimize=True)
    for name, args in [('debug_festivity', {'name': ''}), ('debug_xmas', {'mode': -1}), ('debug_daylight', {'mode': -1}),
                       ('debug_sky', {'state': 'cloudy'})]:
        await c.execute_service(svc[name], args)
    c.switch_command(by['sleep_mode'].key, sleep_was)
    c.switch_command(by['screenshot_server'].key, False)
    await asyncio.sleep(1); await c.disconnect(); print('ok')
asyncio.run(main())
