# Follows the panel's log from the moment it comes back after a flash: python boot_log.py [seconds] [--until-safe]
# Reconnects as soon as the API answers and prints the build time, then every log line, including ESPHome's crash
# report from the previous boot. Resolve its addresses with the ELF of the build that crashed (debugging.md).
# The build time must match the last compile's (.esphome/build/*/build_info.json, the newest): an older one means the
# new firmware reset before safe mode marked it good and the bootloader rolled back, or the upload never happened.
# With --until-safe it stops once safe mode calls the boot successful (exit 0), or on a crash report, a rollback or
# the wrong build, or when the time runs out (exit 1).
import asyncio, glob, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__))
import aioesphomeapi
from aioesphomeapi import LogLevel
from common import HOST, KEY


FAILED = ('CRASH DETECTED', 'OTA rollback detected')
PASSED = 'Boot seems successful'
ROOT = os.path.join(os.path.dirname(__file__), '..', '..')


def expected_build():
    """The build time of the most recent compile, as the device reports its own; None without a build."""
    infos = glob.glob(os.path.join(ROOT, '.esphome', 'build', '*', 'build_info.json'))
    if not infos:
        return None
    with open(max(infos, key=os.path.getmtime)) as f:
        return json.load(f).get('build_time_str')


async def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    until_safe = '--until-safe' in sys.argv
    span = float(args[0]) if args else 90
    t0 = time.time()
    verdict = None
    expected = expected_build()

    def on_log(message):
        nonlocal verdict
        line = re.sub(r'\x1b\[[0-9;]*m', '', message.message.decode(errors='replace'))
        print(f'{time.time() - t0:6.1f} {line}', flush=True)
        if any(f in line for f in FAILED):
            verdict = 1
        elif PASSED in line and verdict is None:
            verdict = 0

    while time.time() - t0 < span:
        c = aioesphomeapi.APIClient(HOST, 6053, None, noise_psk=KEY)
        try:
            await asyncio.wait_for(c.connect(login=True), 3)
        except Exception:
            await asyncio.sleep(0.3)
            continue
        info = await c.device_info()
        print(f'{time.time() - t0:.1f}s connected, built {info.compilation_time}', flush=True)
        if expected and info.compilation_time != expected:
            print(f'not the last build ({expected}): rolled back, or the upload did not happen', flush=True)
            verdict = 1
        c.subscribe_logs(on_log, log_level=LogLevel.LOG_LEVEL_DEBUG, dump_config=False)
        while time.time() - t0 < span and not (until_safe and verdict is not None):
            await asyncio.sleep(1)
            try:
                await asyncio.wait_for(c.device_info(), 3)
            except Exception:
                print(f'{time.time() - t0:.1f}s lost the connection', flush=True)
                break
        try:
            await c.disconnect()
        except Exception:
            pass
        if until_safe and verdict is not None:
            break
    if until_safe:
        print('boot ' + ('successful' if verdict == 0 else 'FAILED: crash, rollback, wrong build or no word from safe mode'))
        sys.exit(0 if verdict == 0 else 1)

asyncio.run(main())
