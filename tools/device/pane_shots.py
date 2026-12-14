# Captures panes in given themes: python pane_shots.py <outdir> <theme>:<page> ...   (theme Light/Dark, page from 0 in house.yaml's order)
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from common import connect, shot
async def main():
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    c, svc, by, states = await connect()
    prev = states[by['theme'].key].state or 'Auto'
    sleep_was = states[by['sleep_mode'].key].state
    c.switch_command(by['sleep_mode'].key, False)
    c.switch_command(by['screenshot_server'].key, True); await asyncio.sleep(1.5)
    for arg in sys.argv[2:]:
        theme, page = arg.split(':')
        c.select_command(by['theme'].key, theme)
        await c.execute_service(svc['debug_show_page'], {'page': int(page)}); await asyncio.sleep(2.5)
        await shot(f'{out}/{theme.lower()}-{page}.bmp')
    await c.execute_service(svc['debug_show_page'], {'page': 0})
    c.select_command(by['theme'].key, prev)
    c.switch_command(by['sleep_mode'].key, sleep_was)
    c.switch_command(by['screenshot_server'].key, False)
    await asyncio.sleep(1); await c.disconnect(); print('ok, theme back to', prev)
asyncio.run(main())
