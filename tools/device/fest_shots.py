# Full screenshots of festivities: python fest_shots.py tod:fest ...  (tod: day or night; fest: a festivity name,
# or calendar). Writes fest_<tod>_<fest>.bmp in the temporary folder.
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from common import TMP, session, shot  # noqa: E402


async def main():
    async with session(screenshots=True) as p:
        await p.call('debug_show_page', page=0)
        for arg in sys.argv[1:]:
            tod, fest = arg.split(':')
            await p.call('debug_daylight', mode=0 if tod == 'day' else 1)
            await p.call('debug_festivity', name='' if fest == 'calendar' else fest)
            await asyncio.sleep(3)
            await shot(f'{TMP}/fest_{tod}_{fest}.bmp')
    print('ok')

asyncio.run(main())
