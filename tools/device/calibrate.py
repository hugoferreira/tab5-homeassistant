# Colour calibration: switches the panel's calibration mode on and records every saved match until Ctrl-C (or Exit
# on the panel), then switches it off. python calibrate.py [matches.json]
#
# Each match is the patch's sRGB colour and the display steps (red and blue 0-31, green 0-63) that looked the same
# as the swatch sheet. The file is rewritten after every save; a patch saved again replaces its earlier match.
import asyncio
import functools
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from common import HOST, session  # noqa: E402

print = functools.partial(print, flush=True)  # noqa: A001  (the log may be a file, under nohup)
PATH = sys.argv[1] if len(sys.argv) > 1 else 'calibration/matches.json'


def load():
    try:
        with open(PATH) as f:
            return json.load(f)
    except FileNotFoundError:
        return {'panel': HOST, 'matches': {}}


def write(data):
    os.makedirs(os.path.dirname(PATH) or '.', exist_ok=True)
    with open(PATH + '.tmp', 'w') as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write('\n')
    os.replace(PATH + '.tmp', PATH)


async def main():
    data = load()
    async with session(awake=True) as p:
        mode, match = p.by['colour_calibration'].key, p.by['calibration_match'].key
        # The level the backlight actually shows: changing a brightness level meanwhile moves it.
        backlight = p.by.get('display_backlight')
        if backlight and backlight.key in p.states:
            data['backlight_percent'] = round(p.states[backlight.key].brightness * 100)
        p.switch('colour_calibration', True)
        try:
            last = p.states[match].state if match in p.states else None
            print(f'Recording to {PATH}; {len(data["matches"])} matches so far. Ctrl-C or Exit on the panel to stop.')
            await asyncio.sleep(2)
            while p.states.get(mode) is None or p.states[mode].state:
                await asyncio.sleep(0.3)
                value = p.states[match].state if match in p.states else None
                if not value or value == last:
                    continue
                last = value
                pid, srgb, steps = value.split(';')
                r, g, b = map(int, steps.split(','))
                shown = p.states.get(backlight.key) if backlight else None
                data['matches'][pid] = {'srgb': srgb, 'steps': [r, g, b], 'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
                                        **({'backlight_percent': round(shown.brightness * 100)} if shown else {})}
                write(data)
                print(f'{pid} {srgb} -> r{r} g{g} b{b}  ({len(data["matches"])} saved)')
            print('Calibration switched off on the panel.')
        finally:
            p.switch('colour_calibration', False)  # also on Ctrl-C, before the session puts the panel back
            await asyncio.sleep(0.5)
    write(data)


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        print(f'Stopped; matches are in {PATH}.')
