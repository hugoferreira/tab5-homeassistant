# Yoshi in every pose, by day and by night, on one sheet: python pose_shots.py <out.png>
# A pose holds only until the next five-second refresh, so after sunset some tiles may show him asleep.
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from PIL import Image
from common import connect, shot, TMP
from dashboard import golden

CROP = (248, 480, 488, 620)  # around the door on the Home hero


async def main():
    poses = list(golden.POSES)
    c, svc, by, states = await connect()
    c.switch_command(by['sleep_mode'].key, False)
    c.switch_command(by['screenshot_server'].key, True)
    await asyncio.sleep(1.5)
    await c.execute_service(svc['debug_show_page'], {'page': 0})
    await c.execute_service(svc['debug_festivity'], {'name': 'none'})
    await c.execute_service(svc['debug_xmas'], {'mode': 0})
    tiles = []
    for night in (0, 1):
        await c.execute_service(svc['debug_daylight'], {'mode': night})
        await asyncio.sleep(1)
        for pose in poses:
            await c.execute_service(svc['debug_golden_pose'], {'pose': pose})
            await asyncio.sleep(1.2)
            await shot(f'{TMP}/pose.bmp')
            tiles.append(Image.open(f'{TMP}/pose.bmp').convert('RGB').crop(CROP))
    for name, args in [('debug_festivity', {'name': ''}), ('debug_xmas', {'mode': -1}), ('debug_daylight', {'mode': -1})]:
        await c.execute_service(svc[name], args)
    c.switch_command(by['screenshot_server'].key, False)
    w, h = CROP[2] - CROP[0], CROP[3] - CROP[1]
    sheet = Image.new('RGB', (w * len(poses), h * 2))
    for i, tile in enumerate(tiles):
        sheet.paste(tile, ((i % len(poses)) * w, (i // len(poses)) * h))
    sheet.save(sys.argv[1])
    await c.disconnect()
    print('ok')

asyncio.run(main())
