import asyncio, sys
sys.path.insert(0, __import__('os').path.dirname(__file__))
from common import connect, shot, TMP
async def main():
    c, svc, by, states = await connect()
    sleep_was = states[by['sleep_mode'].key].state
    c.switch_command(by['sleep_mode'].key, False)
    c.switch_command(by['screenshot_server'].key, True); await asyncio.sleep(1.5)
    await c.execute_service(svc['debug_show_page'], {'page': 0})
    for arg in sys.argv[1:]:
        tod, fest = arg.split(':')
        await c.execute_service(svc['debug_daylight'], {'mode': 0 if tod == 'day' else 1})
        await c.execute_service(svc['debug_festivity'], {'name': '' if fest == 'calendar' else fest}); await asyncio.sleep(3)
        await shot(f'{TMP}/fest_{tod}_{fest}.bmp')
    await c.execute_service(svc['debug_festivity'], {'name': ''})
    await c.execute_service(svc['debug_daylight'], {'mode': -1})
    c.switch_command(by['sleep_mode'].key, sleep_was)
    c.switch_command(by['screenshot_server'].key, False)
    await asyncio.sleep(1); await c.disconnect(); print('ok')
asyncio.run(main())
