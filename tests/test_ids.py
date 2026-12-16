"""Every id() the firmware's C++ and YAML lambdas name is declared somewhere in the configuration, and the
generated widgets don't declare one twice. A pane change that drops or renames a widget fails here, not in a
ten-minute compile."""
import re
from collections import Counter

import yaml

from conftest import ROOT

ID = re.compile(r'^\s*(?:-\s+)?id:\s*(?:!extend\s+)?([A-Za-z_]\w*)\s*$|[{,]\s*id:\s*([A-Za-z_]\w*)', re.M)
REF = re.compile(r'\bid\(([A-Za-z_]\w*)\)')
INCLUDE = re.compile(r'!include\s+\{file:\s*([\w/.-]+),\s*vars:\s*(\{.*\})\}')


def config_files():
    return [ROOT / 'tab5.yaml', *sorted((ROOT / 'packages').rglob('*.yaml')),
            *sorted((ROOT / 'generated' / 'packages').rglob('*.yaml'))]


def declared():
    names = set()
    for path in config_files():
        text = path.read_text()
        names |= {a or b for a, b in ID.findall(text)}
        for file, raw in INCLUDE.findall(text):  # templates included with vars: their ids with the vars filled in
            values = yaml.safe_load(raw.replace('"${', '"$${'))
            body = (path.parent / file).read_text()  # relative to the including file
            for key, value in values.items():
                body = body.replace('${' + key + '}', str(value))
            names |= {a or b for a, b in ID.findall(body)}
    return names


def test_every_referenced_id_is_declared():
    names = declared()
    missing = {}
    for path in [*config_files(), *sorted((ROOT / 'packages').glob('*.h')),
                 *sorted((ROOT / 'generated').rglob('*.h'))]:
        for ref in set(REF.findall(path.read_text())) - names:
            if '${' not in ref:
                missing.setdefault(ref, path.name)
    assert not missing, f'id() of undeclared ids: {missing}'


WIDGETS = {'obj', 'label', 'button', 'image', 'bar', 'slider', 'switch', 'arc', 'line', 'container'}


def test_generated_widget_ids_are_unique():
    counts = Counter()

    def walk(node, kind=None):
        if isinstance(node, dict):
            if kind in WIDGETS and isinstance(node.get('id'), str):
                counts[node['id']] += 1
            for key, value in node.items():
                walk(value, key)
        elif isinstance(node, list):
            for value in node:
                walk(value)
    for path in sorted((ROOT / 'generated' / 'packages' / 'panes').glob('*.yaml')):
        if path.name != 'definitions.yaml':  # the page list: !include of the panes
            walk(yaml.safe_load(path.read_text()))
    assert not [k for k, n in counts.items() if n > 1]
