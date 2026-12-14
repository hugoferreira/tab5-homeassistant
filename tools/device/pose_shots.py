# Yoshi in every pose, by day and by night, on one sheet: python pose_shots.py <out.png>
# A pose holds only until the next five-second refresh, so after sunset some tiles may show him asleep.
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from PIL import Image
from common import TMP, session, shot
from dashboard import golden

CROP = (248, 480, 488, 620)  # around the door on the Home hero


async def main():
    poses = list(golden.POSES)
    async with session(screenshots=True) as p:
        tiles = await capture(p, poses)
    w, h = CROP[2] - CROP[0], CROP[3] - CROP[1]
    sheet = Image.new('RGB', (w * len(poses), h * 2))
    for i, tile in enumerate(tiles):
        sheet.paste(tile, ((i % len(poses)) * w, (i // len(poses)) * h))
    sheet.save(sys.argv[1])
    print('ok')


async def capture(p, poses):
    c, svc = p.c, p.svc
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
    return tiles

asyncio.run(main())
