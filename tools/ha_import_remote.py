"""Run inside the Home Assistant SSH add-on, where the Supervisor token is available."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import NamedTemporaryFile, mkdtemp
from urllib.request import Request, urlopen

CONFIG = 'configuration.yaml'
DASHBOARD = 'automations.yaml'
TUBE = 'packages/tab5-tube.yaml'
FILES = (DASHBOARD, TUBE)
DIRECTORY = Path('/config')


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read_files(directory):
    return {name: (directory / name).read_bytes().decode() for name in (CONFIG, *FILES)}


def replace(path, text, expected):
    previous = path.lstat()
    if not stat.S_ISREG(previous.st_mode):
        raise ValueError(f'{path.name} must be a regular file')
    candidate = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix='.tab5-import-', delete=False) as file:
            candidate = Path(file.name)
            file.write(text.encode())
        os.chown(candidate, previous.st_uid, previous.st_gid)
        os.chmod(candidate, stat.S_IMODE(previous.st_mode))
        current = path.lstat()
        before = previous.st_dev, previous.st_ino, previous.st_ctime_ns
        after = current.st_dev, current.st_ino, current.st_ctime_ns
        # Check after staging, just before replacing the file.
        if before != after or path.read_bytes() != expected.encode():
            raise ValueError(f'{path.name} changed before replacement')
        os.replace(candidate, path)
    finally:
        if candidate is not None:
            candidate.unlink(missing_ok=True)

def checked_files(directory, expected):
    files = read_files(directory)
    for name, text in files.items():
        if digest(text) != expected[name]:
            raise ValueError(f'{name} changed during import')
    return files


def install(directory, payload, check, reload, verify):
    with (directory / '.tab5-import.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError('Another Tab5 import is running') from exc
        old = checked_files(directory, payload['expected'])
        files = payload['files']
        changed = [name for name in FILES if old[name] != files[name]]
        if changed:
            backup = Path(mkdtemp(prefix='.tab5-import-backup-', dir=directory))
            for name in FILES:
                (backup / Path(name).name).write_bytes(old[name].encode())
            print(f'Backup saved at {backup}', flush=True)
        else:
            print('Both YAML files match the repository', flush=True)

        written = []
        reload_started = False
        try:
            for name in changed:
                replace(directory / name, files[name], old[name])
                written.append(name)
            check()
            checksums = {CONFIG: digest(old[CONFIG]), **{name: digest(files[name]) for name in FILES}}
            checked_files(directory, checksums)
            reload_started = True
            reload()
            checked_files(directory, checksums)
            verify()
        except BaseException:
            for name in reversed(written):
                try:
                    replace(directory / name, old[name], files[name])
                    print(f'Restored {name}', file=sys.stderr)
                except (OSError, ValueError) as exc:
                    print(f'Could not restore {name}: {exc}. Its backup is in {backup}', file=sys.stderr)
            if written and reload_started:
                try:
                    reload()
                except (OSError, ValueError) as exc:
                    print(f'Could not reload the restored files: {exc}', file=sys.stderr)
            raise

def main():
    if sys.argv[1] == 'snapshot':
        print(json.dumps(read_files(DIRECTORY)))
        return

    payload = json.load(sys.stdin)
    token = Path('/run/s6/container_environment/SUPERVISOR_TOKEN').read_text().strip()
    api = 'http://supervisor/core/api/'

    def request(path, post=False):
        headers = {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'}
        with urlopen(Request(api + path, headers=headers, data=b'{}' if post else None), timeout=30) as response:
            return json.load(response)

    def check():
        subprocess.run(['/usr/bin/ha', 'core', 'check'], check=True, timeout=80,
                       env={**os.environ, 'SUPERVISOR_TOKEN': token})

    def reload():
        request('services/rest_command/reload', post=True)
        request('services/automation/reload', post=True)

    def verify():
        entities = request('states')
        services = request('services')
        for automation_id in payload['ids']:
            matches = [e for e in entities if e['entity_id'].startswith('automation.')
                       and e['attributes'].get('id') == automation_id and e['state'] in ('on', 'off')]
            if len(matches) != 1:
                raise ValueError(f'Automation {automation_id} did not load exactly once')
            match = matches[0]
            print(f"Loaded {match['entity_id']} ({match['state']})")
        commands = next((e['services'] for e in services if e['domain'] == 'rest_command'), {})
        if not set(payload['rest_commands']).issubset(commands):
            raise ValueError('The Tube REST commands did not load')

    install(DIRECTORY, payload, check, reload, verify)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f'Home Assistant import: {exc}', file=sys.stderr)
        sys.exit(1)
