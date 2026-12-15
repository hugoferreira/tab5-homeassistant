"""The Home Assistant entities the panel shows and controls, taken from house.yaml.

lay_out_panes.py writes ENTITIES into packages/dashboard-entities.yaml (the firmware reads each as
${dashboard_entity.<key>}) and fills the ${...} placeholders of automation.yaml to make
home-assistant/tab5-dashboard.yaml, the automation that answers the panel.
"""
import math
import re
from pathlib import Path

from .house import HOUSE


def _entities(h):
    """Substitution key -> entity ID, in the order dashboard-entities.yaml lists them."""
    lights, alerts = h['lights'], h['alerts']
    out = {'weather': h['weather']}
    # The main light, the purifier and the media player have one place each on the panes: keyed by role.
    out['main_light'] = lights['main']['entity']
    for light in lights['others']:
        out[light['key']] = light['entity']
    out['purifier'], out['media'] = h['purifier']['entity'], lights['media']['entity']
    for room in h['rooms']:
        out[f"{room['key']}_temperature"] = room['temperature']
        out[f"{room['key']}_humidity"] = room['humidity']
        if 'quality' in room:
            out[f"{room['key']}_{room['quality']['key']}"] = room['quality']['entity']
    out['grid_energy'], out['grid_cost'] = h['power']['energy'], h['power']['cost']
    for plug in h['power']['plugs']:
        out[f"watts_{plug['key']}"] = plug['power']
    for item in [*alerts['contacts'], *alerts['leaks'], *alerts['batteries']]:
        out[item['key']] = item['entity']
    for room in alerts['presence']:
        out[f"{room['key']}_presence"] = room['entity']
    return out


ENTITIES = _entities(HOUSE)

# Numeric sensors the panel reads through a rounded copy (home-assistant/tab5-sensors.yaml): Home Assistant sends the
# panel a state only when it changes, so a sensor that reports every few seconds in hundredths sends far less once
# rounded. Key prefix or suffix -> step. Most are rounded to what the panel shows; CO₂ and plug power, which drift
# by a few ppm or watts between readings, to coarser steps (measured 15 December 2026: whole watts saved nothing).
ROUNDING = {'_temperature': 0.1, '_humidity': 1, '_pm': 0.1, '_co2': 25, 'grid_energy': 0.01, 'grid_cost': 0.01,
            'watts_': 2}


def _step(key):
    return next((step for part, step in ROUNDING.items() if key.endswith(part) or key.startswith(part)), None)


ROUNDED = {key: _step(key) for key in ENTITIES if _step(key) is not None}
# What the firmware subscribes to: the rounded copies in place of their sources. The automation keeps the sources.
PANEL_ENTITIES = {key: f'sensor.tab5_{key}' if key in ROUNDED else entity for key, entity in ENTITIES.items()}
# Contacts and presence whose last change the automation sends to the panel's panel_contacts action, which takes
# one argument per key. Changing this list means changing that action too.
CONTACT_TIMES = [c['key'] for c in HOUSE['alerts']['contacts']] + \
    [f"{p['key']}_presence" for p in HOUSE['alerts']['presence']]
# The Power pane's plugs in row order: command key (plug_<key>_on/off) -> its power sensor in ENTITIES. The
# firmware's KEYS and event types in dashboard-state.yaml use the same keys in the same order.
PLUGS = {p['key']: f"watts_{p['key']}" for p in HOUSE['power']['plugs']}

# The main light's brightness steps (%) and white tones (kelvin), and the purifier's speeds (%): the panes have a
# button for each, checked for the step nearest the device's state.
LEVELS = [25, 50, 75, 100]
TONES = {'warm': 2300, 'neutral': 3100, 'cool': 4000}
FAN_SPEEDS = {'low': 33, 'medium': 67, 'high': 100}


def _node():
    """The ESPHome node's name as Home Assistant prefixes its entities and actions (tab5.yaml's device_name, with
    hyphens as underscores): event.<node>_panel_command, esphome.<node>_panel_forecast."""
    text = (Path(__file__).resolve().parents[2] / 'tab5.yaml').read_text()
    return re.search(r'^\s+device_name:\s*"?([\w-]+)', text, re.M)[1].replace('-', '_')


NODE = _node()

TEMPLATE = Path(__file__).with_name('automation.yaml')
PLACEHOLDER = re.compile(r'\$\{(\w+)\}')


def entities_yaml(notice):
    lines = ''.join(f'    {key}: {entity}\n' for key, entity in PANEL_ENTITIES.items())
    zone = HOUSE.get('timezone', 'Europe/London')
    return (f'# {notice}\n# Source: tools/dashboard/entities.py.\nsubstitutions:\n  house_timezone: {zone}\n'
            f'  dashboard_entity:\n{lines}')


def values():
    """Placeholder -> a string (replaced in place), a list or a dict (written as YAML lines at the placeholder's
    indent; the placeholder must stand alone on its line)."""
    keys = list(PLUGS)
    main, others = HOUSE['lights']['main'], HOUSE['lights']['others']
    levels = {f"{main['key']}_{p}": p for p in LEVELS}
    tones = {f"{main['key']}_{t}": k for t, k in TONES.items()}
    toggles = {f"{main['key']}_toggle": '"{{ light_group }}"', **{f"{o['key']}_toggle": o['entity'] for o in others}}
    commands = [f"{main['key']}_toggle", *levels, *tones, *list(toggles)[1:], 'tv_play_pause',
                *[f'fan_{s}' for s in ('toggle', 'off', *FAN_SPEEDS)]]
    inline = lambda d: '{' + ', '.join(f'{k}: {v}' for k, v in d.items()) + '}'
    return {'weather': HOUSE['weather'],
            'light_group': main['entity'], 'media': HOUSE['lights']['media']['entity'],
            'fan': HOUSE['purifier']['entity'], 'node': NODE,
            'speed': inline({f'fan_{k}': v for k, v in FAN_SPEEDS.items()}),
            'device_commands': repr(commands), 'brightness': inline(levels), 'tone': inline(tones),
            'toggles': toggles,
            'contact_entity_ids': [ENTITIES[k] for k in CONTACT_TIMES],
            'contact_entities': {k: ENTITIES[k] for k in CONTACT_TIMES},
            'contact_data': {k: f'"{{{{ contact_times.{k} }}}}"' for k in CONTACT_TIMES},
            'plug_entity_ids': [ENTITIES[s] for s in PLUGS.values()],
            'plug_sensors': {k: ENTITIES[s] for k, s in PLUGS.items()},
            'plug_keys': repr(keys),
            'plug_pattern': '|'.join(keys)}


def automation_yaml(notice):
    filled = values()
    out = [f'# {notice}', '# Source: tools/dashboard/entities.py and tools/dashboard/automation.yaml.']
    for line in TEMPLATE.read_text().splitlines()[2:]:  # without the template's own comment
        whole = PLACEHOLDER.fullmatch(line.strip())
        value = filled[whole[1]] if whole else None
        indent = line[:len(line) - len(line.lstrip())]
        if isinstance(value, list):
            out += [f'{indent}- {v}' for v in value]
        elif isinstance(value, dict):
            out += [f'{indent}{k}: {v}' for k, v in value.items()]
        else:
            out.append(PLACEHOLDER.sub(lambda m: str(filled[m[1]]), line))
    return '\n'.join(out) + '\n'


def sensors_package(notice):
    """Template sensors, each a source in ENTITIES rounded to ROUNDED's step; the firmware reads these."""
    out = [f'# {notice}', '# Source: tools/dashboard/entities.py (ROUNDED).',
           '# Include this file as a Home Assistant package before flashing a panel that reads these sensors.',
           '# Each copies one sensor, rounded to what the panel shows, so that Home Assistant sends the panel only',
           '# the changes it can show.', 'template:', '  - sensor:']
    for key, step in ROUNDED.items():
        source = ENTITIES[key]
        places = max(0, -math.floor(math.log10(step) + 1e-9))  # 0.01 -> 2, 0.1 -> 1, 2 -> 0
        reading = f"states('{source}') | float(0)"
        if step != 10 ** -places:  # a coarser step than the places: to the nearest multiple
            reading = f"(({reading}) / {step}) | round(0) * {step}"
        value = f"({reading}) | round({places})" + (' | int' if places == 0 else '')
        out += [f'      - name: Tab5 {key.replace("_", " ")}',
                f'        unique_id: tab5_{key}',
                f'        state: "{{{{ {value} }}}}"',
                f'        availability: "{{{{ has_value(\'{source}\') and states(\'{source}\') | is_number }}}}"']
    return '\n'.join(out) + '\n'
