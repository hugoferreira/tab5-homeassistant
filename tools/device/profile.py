import asyncio, re, sys
sys.path.insert(0, __import__('os').path.dirname(__file__))
from common import connect
from aioesphomeapi import LogLevel
async def main():
    c, svc, by, states = await connect()
    sleep_was = states[by['sleep_mode'].key].state
    lines = []
    def on_log(msg):
        t = re.sub(r'\x1b\[[0-9;]*m', '', msg.message.decode(errors='replace'))
        if any(k in t for k in ('profile', 'runtime_stats:0', 'Partial redraw', 'took a long time')) and 'Total stats' not in t:
            lines.append(t)
    c.subscribe_logs(on_log, log_level=LogLevel.LOG_LEVEL_DEBUG)
    name, sleep, page, fest, night = sys.argv[1].split(':')
    c.switch_command(by['sleep_mode'].key, sleep == '1')
    await c.execute_service(svc['debug_show_page'], {'page': int(page)})
    await c.execute_service(svc['debug_daylight'], {'mode': int(night)})
    await c.execute_service(svc['debug_festivity'], {'name': fest})
    await asyncio.sleep(3); lines.clear(); await asyncio.sleep(62)
    print(f'===== {sys.argv[1]}')
    for l in lines: print(l[:400])
    await c.execute_service(svc['debug_festivity'], {'name': ''})
    await c.execute_service(svc['debug_daylight'], {'mode': -1})
    await c.execute_service(svc['debug_show_page'], {'page': 0})
    c.switch_command(by['sleep_mode'].key, sleep_was)
    await asyncio.sleep(1); await c.disconnect()
asyncio.run(main())
