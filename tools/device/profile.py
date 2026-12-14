# One CPU profile window on the panel: python profile.py name:sleep:page:fest:night
# sleep 0/1, page from 0, fest a festivity name (empty for the calendar), night -1 (the sun), 0 day, 1 night.
# Needs packages/profile.yaml in the firmware; prints the profile, runtime and redraw lines of about a minute.
import asyncio
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from aioesphomeapi import LogLevel  # noqa: E402
from common import session  # noqa: E402

KEEP = ('profile', 'runtime_stats:0', 'Partial redraw', 'took a long time')


async def main():
    name, sleep, page, fest, night = sys.argv[1].split(':')
    lines = []

    def on_log(msg):
        text = re.sub(r'\x1b\[[0-9;]*m', '', msg.message.decode(errors='replace'))
        if any(k in text for k in KEEP) and 'Total stats' not in text:
            lines.append(text)

    async with session(awake=sleep != '1') as p:
        p.c.subscribe_logs(on_log, log_level=LogLevel.LOG_LEVEL_DEBUG)
        p.switch('sleep_mode', sleep == '1')
        await p.call('debug_show_page', page=int(page))
        await p.call('debug_daylight', mode=int(night))
        await p.call('debug_festivity', name=fest)
        await asyncio.sleep(3)
        lines.clear()
        await asyncio.sleep(62)
    print(f'===== {sys.argv[1]}')
    for line in lines:
        print(line[:400])

asyncio.run(main())
