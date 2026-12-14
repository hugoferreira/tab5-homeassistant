# Six frames of New Year's Eve fireworks at night, 0.35 s apart: burst_<n>.bmp in the temporary folder.
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from common import TMP, session, shot  # noqa: E402


async def main():
    async with session(screenshots=True) as p:
        await p.call('debug_show_page', page=0)
        await p.call('debug_daylight', mode=1)
        await p.call('debug_festivity', name='nye')
        await asyncio.sleep(3)
        for n in range(6):
            await shot(f'{TMP}/burst_{n}.bmp')
            await asyncio.sleep(0.35)
    print('ok')

asyncio.run(main())
