# Whole panes in given themes: python pane_shots.py <outdir> <theme>:<page> ...
# theme Light or Dark; page from 0 (Home) in house.yaml's order. Writes <outdir>/<theme>-<page>.bmp.
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from common import session, shot  # noqa: E402


async def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    async with session(screenshots=True) as p:
        for arg in sys.argv[2:]:
            theme, page = arg.split(':')
            p.select('theme', theme)
            await p.call('debug_show_page', page=int(page))
            await asyncio.sleep(2.5)
            await shot(f'{out}/{theme.lower()}-{page}.bmp')
    print('ok')

asyncio.run(main())
