# Compares what LVGL drew with what the panel shows, after a few seconds of animation: python panel_check.py
# [awake|sleep]. Home at night with New Year's Eve fireworks; three pairs of captures, each a moment apart, so
# moving sparks can differ by a few hundred pixels while anything stale differs by far more.
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from PIL import Image, ImageChops  # noqa: E402
from common import TMP, session, shot  # noqa: E402


async def main():
    async with session(screenshots=True, awake=sys.argv[1:] != ['sleep']) as p:
        p.switch('sleep_mode', sys.argv[1:] == ['sleep'])
        # The LVGL capture is uncorrected; compare like with like.
        corrected = 'colour_correction' in p.by and p.states.get(p.by['colour_correction'].key)
        corrected = bool(corrected and corrected.state)
        if corrected:
            p.switch('colour_correction', False)
        await p.call('debug_show_page', page=0)
        await p.call('debug_daylight', mode=1)
        await p.call('debug_festivity', name='nye')
        for n in range(3):
            await asyncio.sleep(4)
            await shot(f'{TMP}/lv_{n}.bmp')
            await shot(f'{TMP}/panel_{n}.bmp', panel=True)
        if corrected:
            p.switch('colour_correction', True)
    for n in range(3):
        a = Image.open(f'{TMP}/lv_{n}.bmp').convert('RGB')
        b = Image.open(f'{TMP}/panel_{n}.bmp').convert('RGB')
        print(n, 'lvgl', a.size, 'panel', b.size)
        # LVGL draws landscape; the panel is portrait. Try both rotations and report the closer one.
        best = min(((d, ImageChops.difference(a, b.transpose(d)).convert('L').point(lambda v: 255 if v > 24 else 0)
                     .histogram()[255]) for d in (Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_270)),
                   key=lambda t: t[1])
        print('   pixels differing by more than 24 levels:', best[1], 'of', a.size[0] * a.size[1], 'rotation', best[0].name)
        if n == 2:
            b.transpose(best[0]).save(f'{TMP}/panel_rot.png')

asyncio.run(main())
