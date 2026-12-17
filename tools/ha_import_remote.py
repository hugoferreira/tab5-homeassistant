"""Run inside the Home Assistant SSH add-on, where the Supervisor token is available."""
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import NamedTemporaryFile, mkdtemp
from urllib.request import Request, urlopen

CONFIG = 'configuration.yaml'
DASHBOARD = 'automations.yaml'
TUBE = 'packages/tab5-tube.yaml'
JOURNEYS = 'packages/tab5-journeys.yaml'
SENSORS = 'packages/tab5-sensors.yaml'
PHOTOS = 'packages/tab5-photos.yaml'
PACKAGES = (SENSORS, TUBE, JOURNEYS, PHOTOS)
PHOTO_SCRIPT = 'tab5_photos.py'  # run by the photos package's shell command (docs/adr/0001)
FILES = (DASHBOARD, *PACKAGES, PHOTO_SCRIPT)
SECRETS = 'secrets.yaml'
DIRECTORY = Path('/config')


def digest(text):
    """A file's checksum; a missing file (None) has one of its own."""
    return hashlib.sha256(text.encode()).hexdigest() if text is not None else 'missing'


def read_files(directory):
    """The configuration and the Tab5 files; a package not installed yet reads as None."""
    files = {CONFIG: (directory / CONFIG).read_bytes().decode()}
    for name in FILES:
        path = directory / name
        files[name] = path.read_bytes().decode() if name == DASHBOARD or path.exists() or path.is_symlink() else None
    return files


def missing_secrets(directory, names):
    """The names in `names` that secrets.yaml doesn't define. Only names leave this machine, never values."""
    path = directory / SECRETS
    text = path.read_text() if path.exists() else ''
    return [name for name in names if not re.search(rf'^{re.escape(name)}\s*:', text, re.M)]


def create(path, text):
    """Write a file that must not exist yet, all at once."""
    candidate = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix='.tab5-import-', delete=False) as file:
            candidate = Path(file.name)
            file.write(text.encode())
        os.chmod(candidate, 0o644)
        os.link(candidate, path)  # fails if the file appeared meanwhile
    except FileExistsError as exc:
        raise ValueError(f'{path.name} changed before replacement') from exc
    finally:
        if candidate is not None:
            candidate.unlink(missing_ok=True)


def remove(path, expected):
    """Take away a file this import created, unless it was edited since."""
    if path.read_bytes() != expected.encode():
        raise ValueError(f'{path.name} changed before removal')
    path.unlink()


def replace(path, text, expected):
    """Put `text` where `expected` is now; None on either side creates or removes the file."""
    if expected is None:
        return create(path, text)
    if text is None:
        return remove(path, expected)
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
        # A package the panel never imported is expected to be absent.
        if digest(text) != expected.get(name, digest(None)):
            raise ValueError(f'{name} changed during import')
    return files


def install(directory, payload, check, reload, verify):
    with (directory / '.tab5-import.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError('Another Tab5 import is running') from exc
        old = checked_files(directory, payload['expected'])
        if missing := missing_secrets(directory, payload.get('secrets', [])):
            raise ValueError(f'Add {", ".join(missing)} to Home Assistant\'s {SECRETS} first (docs/house-config.md)')
        files = {name: payload['files'].get(name, old[name]) for name in (CONFIG, *FILES)}
        changed = [name for name in (CONFIG, *FILES) if old[name] != files[name]]
        if changed:
            backup = Path(mkdtemp(prefix='.tab5-import-backup-', dir=directory))
            for name in (CONFIG, *FILES):
                if old[name] is not None:
                    (backup / Path(name).name).write_bytes(old[name].encode())
            print(f'Backup saved at {backup}', flush=True)
        else:
            print('The YAML files match the repository', flush=True)

        written = []
        reload_started = False
        try:
            for name in changed:
                replace(directory / name, files[name], old[name])
                written.append(name)
            check()
            checksums = {name: digest(files[name]) for name in (CONFIG, *FILES)}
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
        available = {entry['domain']: entry['services'] for entry in request('services')}
        for domain in payload.get('reload', ['rest_command', 'automation']):
            if 'reload' in available.get(domain, {}):
                request(f'services/{domain}/reload', post=True)
            else:  # an integration set up for the first time loads only at start
                print(f'Restart Home Assistant to load the new {domain} configuration', flush=True)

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
            raise ValueError('The Tab5 REST commands did not load')

    install(DIRECTORY, payload, check, reload, verify)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f'Home Assistant import: {exc}', file=sys.stderr)
        sys.exit(1)
