"""Re-import the generated Tab5 Dashboard automation and the Tube and Journeys packages into Home Assistant."""
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

import yaml
from yaml.nodes import MappingNode, ScalarNode, SequenceNode
from yaml.tokens import BlockEntryToken

from .ha_import_remote import CONFIG, DASHBOARD, PACKAGES, PHOTO_SCRIPT, digest

ROOT = Path(__file__).resolve().parents[1]


def ssh_command(secrets):
    host = secrets.get('ha_ssh_host')
    user = secrets.get('ha_ssh_user')
    port = secrets.get('ha_ssh_port', 22)
    if not isinstance(host, str) or not re.fullmatch(r'[A-Za-z0-9:][A-Za-z0-9_.:-]*', host):
        raise ValueError('Set ha_ssh_host to the Home Assistant SSH hostname or IP in secrets.yaml')
    if not isinstance(user, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.-]*', user):
        raise ValueError('Set ha_ssh_user to the Home Assistant SSH user in secrets.yaml')
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError('ha_ssh_port in secrets.yaml must be a port number')
    command = ['/usr/bin/ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8', '-p', str(port), '-l', user]
    if sys.platform == 'darwin':
        command += ['-o', 'UseKeychain=yes']
    if identity := secrets.get('ha_ssh_identity_file'):
        if not isinstance(identity, str):
            raise ValueError('ha_ssh_identity_file in secrets.yaml must be a file path')
        command += ['-o', 'IdentitiesOnly=yes', '-i', str(Path(identity).expanduser())]
    return command + ['--', host]


def keys(node):
    if not isinstance(node, MappingNode):
        return {}
    return {key.value: value for key, value in node.value if isinstance(key, ScalarNode)}


class HomeAssistantLoader(yaml.SafeLoader):
    """Reads a generated package, where `!secret name` stands for a value in Home Assistant's secrets.yaml."""


HomeAssistantLoader.add_constructor('!secret', lambda loader, node: loader.construct_scalar(node))


def includes_config(text, packages=()):
    """configuration.yaml with an include for each of `packages` (paths under /config) that it lacks, added as the
    last entries of its block of homeassistant.packages. A package it has already is left where it is."""
    root = keys(yaml.compose(text))
    block = keys(root.get('homeassistant')).get('packages')
    entries = keys(block)

    def includes(node, path):
        return isinstance(node, ScalarNode) and node.tag == '!include' and node.value == path

    if not includes(root.get('automation'), DASHBOARD):
        raise ValueError(f'Expected automation: !include {DASHBOARD} in Home Assistant configuration.yaml')
    missing = [p for p in packages if not any(includes(node, p) for node in entries.values())]
    if not missing:
        return text
    if not isinstance(block, MappingNode) or block.flow_style or not block.value:
        raise ValueError(f'Expected a block of homeassistant.packages entries to add {", ".join(missing)} to')
    indent = block.value[0][0].start_mark.column
    newline = '\r\n' if '\r\n' in text else '\n'
    end = text.find('\n', block.value[-1][1].end_mark.index)  # the end of the last entry's (last) line
    end = len(text) if end < 0 else end + 1
    lines = ''.join(' ' * indent + f'{Path(p).stem.replace("-", "_")}: !include {p}' + newline for p in missing)
    if end == len(text) and not text.endswith('\n'):
        lines = newline + lines
    updated = text[:end] + lines + text[end:]
    if not all(any(includes(n, p) for n in keys(keys(keys(yaml.compose(updated)).get('homeassistant'))
                                                  .get('packages')).values()) for p in packages):
        raise ValueError('Could not add the package includes to configuration.yaml')
    return updated


def replace_dashboard(text, source):
    definition = yaml.safe_load(source)
    if not isinstance(definition, dict) or definition.get('alias') != 'Tab5 Dashboard' or 'id' in definition:
        raise ValueError('Expected the generated Tab5 Dashboard automation without an id')
    loader = yaml.SafeLoader(text)
    try:
        root = loader.get_single_node()
        if not isinstance(root, SequenceNode) or root.flow_style:
            raise ValueError(f'Expected a block list in {DASHBOARD}')
        matches = [i for i, node in enumerate(root.value)
                   if isinstance(alias := keys(node).get('alias'), ScalarNode) and alias.value == definition['alias']]
        if len(matches) != 1:
            raise ValueError(f'Expected one existing Tab5 Dashboard entry in {DASHBOARD}, found {len(matches)}')
        index = matches[0]
        node = root.value[index]
        automation_id = keys(node).get('id')
        if not isinstance(automation_id, ScalarNode) or not automation_id.value:
            raise ValueError('The existing Tab5 Dashboard automation needs an id')
        id_value = automation_id.value
        if sum(isinstance(key := keys(entry).get('id'), ScalarNode) and key.value == id_value
               for entry in root.value) != 1:
            raise ValueError('The Tab5 Dashboard automation id appears more than once')

        expected = {'id': id_value, **definition}
        try:
            if yaml.safe_dump(loader.construct_object(node, deep=True)) == yaml.safe_dump(expected):
                return text, id_value
        except yaml.constructor.ConstructorError:
            # An old entry can use !secret or other Home Assistant tags.
            pass

        if root.start_mark.column != 0:
            raise ValueError(f'Expected top-level list entries in {DASHBOARD} at column 1')
        starts = [token.start_mark.index for token in yaml.scan(text)
                  if isinstance(token, BlockEntryToken) and token.start_mark.column == 0]
        if len(starts) != len(root.value):
            raise ValueError(f'Could not locate the automation entries in {DASHBOARD}')
        start = starts[index]
        end = starts[index + 1] if index + 1 < len(starts) else root.end_mark.index
        # Preserve separators and comments between entries.
        entry = text[start:end].splitlines(keepends=True)
        while entry and (not entry[-1].strip() or entry[-1].lstrip().startswith('#')):
            end -= len(entry.pop())
        newline = '\r\n' if '\r\n' in text else '\n'
        replacement = '- id: ' + json.dumps(id_value, ensure_ascii=False) + newline
        replacement += ''.join(
            ('  ' + line if line else '') + newline for line in source.splitlines() if not line.startswith('#')
        )
        updated = text[:start] + replacement + text[end:]
        parsed = yaml.compose(updated)
        if len(parsed.value) != len(root.value) or yaml.safe_load(replacement) != [expected]:
            raise ValueError('Could not apply the generated Dashboard automation')
        return updated, id_value
    finally:
        loader.dispose()


def main():
    try:
        secrets = yaml.safe_load((ROOT / 'secrets.yaml').read_text())
        if not isinstance(secrets, dict):
            raise ValueError('Expected a mapping in secrets.yaml')
        remote = Path(__file__).with_name('ha_import_remote.py').read_text()
        command = ssh_command(secrets) + ['sudo -n python3 -c ' + shlex.quote(remote)]
        snapshot = json.loads(subprocess.check_output(command + ['snapshot'], timeout=30))

        source_dir = ROOT / 'generated' / 'home-assistant'
        dashboard, dashboard_id = replace_dashboard(snapshot[DASHBOARD], (source_dir / 'tab5-dashboard.yaml').read_text())
        updates, ids, rest_commands, needed, domains = {DASHBOARD: dashboard}, [dashboard_id], [], [], set()
        for name in PACKAGES:  # the packages this home generates (house.yaml)
            source = source_dir / Path(name).name
            if not source.exists():
                continue
            text = source.read_bytes().decode()
            package = yaml.load(text, Loader=HomeAssistantLoader)
            updates[name] = text
            ids += [automation['id'] for automation in package.get('automation', [])]
            domains |= set(package) & {'rest_command', 'template', 'input_text'}
            if 'shell_command' in package and text != snapshot[name]:  # loads only at start: say so when it changes
                domains.add('shell_command')
            rest_commands += list(package.get('rest_command', {}))
            needed += re.findall(r'!secret\s+([A-Za-z0-9_]+)', text)
        if (source_dir / PHOTO_SCRIPT).exists():
            updates[PHOTO_SCRIPT] = (source_dir / PHOTO_SCRIPT).read_bytes().decode()
        config = includes_config(snapshot[CONFIG], [name for name in PACKAGES if name in updates])
        if config != snapshot[CONFIG]:
            updates[CONFIG] = config
        payload = {
            'expected': {name: digest(value) for name, value in snapshot.items()},
            'files': updates,
            'ids': ids,
            'rest_commands': rest_commands,
            'secrets': sorted(set(needed)),
            'reload': [*sorted(domains), 'automation'],
        }
        subprocess.run(command + ['apply'], input=json.dumps(payload), text=True, check=True, timeout=300)
        return 0
    except subprocess.CalledProcessError as exc:
        print(f'Home Assistant import exited with status {exc.returncode}', file=sys.stderr)
    except subprocess.TimeoutExpired:
        print('Home Assistant import timed out. Check the live configuration before retrying.', file=sys.stderr)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as exc:
        # Parser errors can include lines from secrets.yaml or configuration.yaml.
        print(f'Home Assistant import: {exc if not isinstance(exc, yaml.YAMLError) else "invalid YAML"}',
              file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
