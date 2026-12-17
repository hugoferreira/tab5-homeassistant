"""The Home Assistant entities the panel shows and controls, taken from house.yaml.

lay_out_panes.py writes ENTITIES into generated/packages/dashboard-entities.yaml (the firmware reads each as
${dashboard_entity.<key>}) and fills the ${...} placeholders of automation.yaml to make
generated/home-assistant/tab5-dashboard.yaml, the automation that answers the panel.
"""
import json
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
    for plug in h['power']['plugs']:
        out[f"watts_{plug['key']}"] = plug['power']
    for item in [*alerts['contacts'], *alerts['leaks'], *alerts['batteries']]:
        out[item['key']] = item['entity']
    for room in alerts['presence']:
        out[f"{room['key']}_presence"] = room['entity']
    return out


ENTITIES = _entities(HOUSE)

# Sources whose entity ID stays out of this public repository: key -> the entry in Home Assistant's secrets.yaml
# that names it. A meter's entity ID holds its serial number and supply number (MPAN). The panel reads only the
# rounded copy, sensor.tab5_<key>.
SECRET_SOURCES = {'grid_energy': 'tab5_grid_energy', 'grid_cost': 'tab5_grid_cost'}

# Numeric sensors the panel reads through a rounded copy (generated/home-assistant/tab5-sensors.yaml): Home Assistant sends the
# panel a state only when it changes, so a sensor that reports every few seconds in hundredths sends far less once
# rounded. Key prefix or suffix -> step. Most are rounded to what the panel shows; CO₂ and plug power, which drift
# by a few ppm or watts between readings, to coarser steps (measured 15 December 2026: whole watts saved nothing).
ROUNDING = {'_temperature': 0.1, '_humidity': 1, '_pm': 0.1, '_co2': 25, 'grid_energy': 0.01, 'grid_cost': 0.01,
            'watts_': 2}


def _step(key):
    return next((step for part, step in ROUNDING.items() if key.endswith(part) or key.startswith(part)), None)


ROUNDED = {key: _step(key) for key in [*ENTITIES, *SECRET_SOURCES] if _step(key) is not None}
# What the firmware subscribes to: the rounded copies in place of their sources. The automation keeps the sources.
PANEL_ENTITIES = {key: f'sensor.tab5_{key}' if key in ROUNDED else entity for key, entity in ENTITIES.items()} | \
    {key: f'sensor.tab5_{key}' for key in SECRET_SOURCES}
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


# How Home Assistant finds a plug's relay from its power sensor (plug_switches.jinja), for the Tab5 automation and the
# Tab M8's feed package alike. A switch named after the power sensor (`switch.<name>` or `switch.<name>_switch`)
# wins. Strict: otherwise only a device's single switch, never a guess among several (a child lock, an indicator
# light), so a tap never switches the wrong relay; a plug whose relay is named otherwise shows no switch.
PLUG_STRICT = True

# The states a toggle acts on: the automation and the Tab M8 skip it in any other.
SWITCHED = ['on', 'off']


def _commands(h):
    """The panel's device commands (event types) -> the Home Assistant action each runs: the entity, the action
    (domain.service), its data, and the states the entity must be in for it to run (empty: any with a value). The
    Tab5 automation (automation.yaml) and the Tab M8 (export.py, HaClient.java) both read this table."""
    from logic import text_logic  # the media player's states (text_logic.MEDIA_STATES), as the panels test them
    main, others = h['lights']['main'], h['lights']['others']
    fan, media = h['purifier']['entity'], h['lights']['media']['entity']
    out = {}

    def add(command, entity, action, states=(), **data):
        out[command] = dict(entity=entity, action=action, data=data, states=list(states))

    domain = lambda entity: entity.split('.', 1)[0]
    add(f"{main['key']}_toggle", main['entity'], f"{domain(main['entity'])}.toggle", SWITCHED)
    for percent in LEVELS:
        add(f"{main['key']}_{percent}", main['entity'], 'light.turn_on', brightness_pct=percent)
    for tone, kelvin in TONES.items():
        add(f"{main['key']}_{tone}", main['entity'], 'light.turn_on', color_temp_kelvin=kelvin)
    for light in others:
        add(f"{light['key']}_toggle", light['entity'], f"{domain(light['entity'])}.toggle", SWITCHED)
    add('tv_play_pause', media, 'media_player.media_play_pause', text_logic.MEDIA_STATES)
    add('fan_toggle', fan, 'fan.toggle', SWITCHED)
    add('fan_off', fan, 'fan.turn_off')
    for speed, percent in FAN_SPEEDS.items():
        add(f'fan_{speed}', fan, 'fan.turn_on', percentage=percent)
    return out


COMMANDS = _commands(HOUSE)

# The panel_forecast action's fields, in order: name -> (ESPHome type, the automation's Jinja value, where forecast.h
# puts it: `hours.<field>` and `days.<field>` per entry of forecast_logic.Forecast, else a Forecast field). A
# reading Home Assistant leaves out is sent as 0 with its `*_known` flag false, and forecast_logic shows it unknown.
# firmware.py writes the action and its lambda, entities.py the automation's call: a change here changes both,
# which Home Assistant and the firmware must take together (AGENTS.md).
FORECAST_FIELDS = {
    'hour_minutes': ('int[]', 'hour_data.minutes', 'hours.minute'),
    'hour_conditions': ('string[]', 'hour_data.conditions', 'hours.condition'),
    'hour_temps': ('float[]', 'hour_data.temps', 'hours.temp'),
    'hour_temps_known': ('bool[]', 'hour_data.temps_known', 'hours.temp_known'),
    'hour_rain': ('float[]', 'hour_data.rain', 'hours.rain'),
    'hour_rain_known': ('bool[]', 'hour_data.rain_known', 'hours.rain_known'),
    'hour_percent': ('bool', 'hour_data.percent', 'percent'),
    'day_offsets': ('int[]', 'day_data.offsets', 'days.offset'),
    'day_weekdays': ('int[]', 'day_data.weekdays', 'days.weekday'),
    'day_conditions': ('string[]', 'day_data.conditions', 'days.condition'),
    'day_lows': ('float[]', 'day_data.lows', 'days.low'),
    'day_highs': ('float[]', 'day_data.highs', 'days.high'),
    'day_known': ('bool[]', 'day_data.known', 'days.known'),
    'day_rain': ('float[]', 'day_data.rain', 'days.rain'),
    'day_rain_known': ('bool[]', 'day_data.rain_known', 'days.rain_known'),
    'day_percent': ('bool', 'day_data.percent', 'day_percent'),
    'sunrise': ('int', 'sunrise_min | int', 'sunrise'),
    'sunset': ('int', 'sunset_min | int', 'sunset'),
}
# The rooms whose air quality the Air & Comfort pane charts over the last 24 hours (comfort_logic.history), in
# house.yaml's order, and the panel_air action's fields: name -> (ESPHome type, the automation's Jinja value). Each
# room's hourly means, oldest first, 0 with its known flag false for an hour Home Assistant has none.
AIR_ROOMS = [r for r in HOUSE['rooms'] if 'quality' in r and r['quality'].get('chart', True)] \
    if any(p['kind'] == 'air' for p in HOUSE['panes']) else []  # quality.chart: false shows the reading only
AIR_FIELDS = {'first_hour': ('int', 'air_data.first'),
              **{name: spec for i in range(len(AIR_ROOMS)) for name, spec in (
                  (f'room{i}_values', ('float[]', f'air_data.means[{i}]')),  # not .values: a dict's method
                  (f'room{i}_known', ('bool[]', f'air_data.known[{i}]')))}}
# The panel_plugs action's fields: name -> (ESPHome type, the automation's Jinja value). Each a list in PLUGS' order:
# the relay found for the plug ('' none) and its state ('missing' without a relay).
PLUG_FIELDS = {
    'switches': ('string[]', """{% set found = namespace(entities=[]) %}
{% for key in plug_keys %}
  {% set found.entities = found.entities + [plug_switches[key]] %}
{% endfor %}
{{ found.entities }}"""),
    'states': ('string[]', """{% set found = namespace(states=[]) %}
{% for key in plug_keys %}
  {% set entity = plug_switches[key] %}
  {% set found.states = found.states + [states(entity) if entity else 'missing'] %}
{% endfor %}
{{ found.states }}"""),
}


def _node():
    """The ESPHome node's name as Home Assistant prefixes its entities and actions (tab5.yaml's device_name, with
    hyphens as underscores): event.<node>_panel_command, esphome.<node>_panel_forecast."""
    text = (Path(__file__).resolve().parents[2] / 'tab5.yaml').read_text()
    return re.search(r'^\s+device_name:\s*"?([\w-]+)', text, re.M)[1].replace('-', '_')


NODE = _node()

# The Android panels' ESPHome devices (house.yaml android_panels): the object ids PanelDevice gives the sensors Home
# Assistant's Tube and Journeys automations read (the bundle carries them, export.py), and their entity ids, which
# Home Assistant makes from each device's area and name (entity_prefix) and the object id.
ANDROID_PANELS = HOUSE.get('android_panels', [])
ANDROID_OBJECT_IDS = dict(pane='pane', journey_directions='journey_directions')


def android_entities(key, domain='sensor'):
    """Each Android panel's entity for one of ANDROID_OBJECT_IDS, in house.yaml's order; none without any."""
    return [f"{domain}.{p['entity_prefix']}_{ANDROID_OBJECT_IDS[key]}" for p in ANDROID_PANELS]

TEMPLATE = Path(__file__).with_name('automation.yaml')
PLUG_LOOKUP = Path(__file__).with_name('plug_switches.jinja').read_text().rstrip().replace(
    '${plug_strict}', 'true' if PLUG_STRICT else 'false')
PLACEHOLDER = re.compile(r'\$\{(\w+)\}')


def entities_yaml(notice):
    lines = ''.join(f'    {key}: {entity}\n' for key, entity in PANEL_ENTITIES.items())
    zone = HOUSE.get('timezone', 'Europe/London')
    return (f'# {notice}\n# Source: tools/dashboard/entities.py.\nsubstitutions:\n  house_timezone: {zone}\n'
            f'  dashboard_entity:\n{lines}')


def values():
    """Placeholder -> a string (replaced in place), a list or a dict (written as YAML lines at the placeholder's
    indent; the placeholder must stand alone on its line; a value of several lines is written as a folded block)."""
    from logic import forecast_logic, power_logic  # forecast_logic reads panes.py, which reads this module
    keys = list(PLUGS)
    return {'weather': HOUSE['weather'], 'forecast_hours': forecast_logic.RAW_HOURS, 'forecast_days': forecast_logic.RAW_DAYS,
            'forecast_refresh_min': forecast_logic.REFRESH_MIN, 'node': NODE,
            'device_commands': {k: json.dumps(v) for k, v in COMMANDS.items()},
            'forecast_data': {name: f'"{{{{ {value} }}}}"' for name, (_, value, _) in FORECAST_FIELDS.items()},
            'plug_data': {name: value for name, (_, value) in PLUG_FIELDS.items()},
            'plug_active_w': power_logic.ACTIVE_W,
            'contact_entity_ids': [ENTITIES[k] for k in CONTACT_TIMES],
            'contact_entities': {k: ENTITIES[k] for k in CONTACT_TIMES},
            'contact_data': {k: f'"{{{{ contact_times.{k} }}}}"' for k in CONTACT_TIMES},
            'plug_entity_ids': [ENTITIES[s] for s in PLUGS.values()],
            'plug_sensors': {k: ENTITIES[s] for k, s in PLUGS.items()},
            'plug_lookup': PLUG_LOOKUP,
            'plug_keys': json.dumps(keys),
            'plug_pattern': '|'.join(keys),
            'air_count': len(AIR_ROOMS), 'air_hours': 24,
            'air_entities': [ENTITIES[f"{r['key']}_{r['quality']['key']}"] for r in AIR_ROOMS] or ['none'],
            'air_entity_list': json.dumps([ENTITIES[f"{r['key']}_{r['quality']['key']}"] for r in AIR_ROOMS]),
            'air_data': {name: f'"{{{{ {value} }}}}"' for name, (_, value) in AIR_FIELDS.items()}}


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
            for k, v in value.items():
                v = str(v)
                out += [f'{indent}{k}: >-', *(f'{indent}  {part}' for part in v.splitlines())] if '\n' in v \
                    else [f'{indent}{k}: {v}']
        elif isinstance(value, str) and '\n' in value:
            out += [indent + part for part in value.splitlines()]
        else:
            out.append(PLACEHOLDER.sub(lambda m: str(filled[m[1]]), line))
    return '\n'.join(out) + '\n'


def _rounded_sensor(key, source):
    """One rounded copy; `source` is a quoted entity ID or the name of a template variable that holds one."""
    step = ROUNDED[key]
    places = max(0, -math.floor(math.log10(step) + 1e-9))  # 0.01 -> 2, 0.1 -> 1, 2 -> 0
    reading = f"states({source}) | float(0)"
    if step != 10 ** -places:  # a coarser step than the places: to the nearest multiple
        reading = f"(({reading}) / {step}) | round(0) * {step}"
    value = f"({reading}) | round({places})" + (' | int' if places == 0 else '')
    return [f'      - name: Tab5 {key.replace("_", " ")}',
            f'        unique_id: tab5_{key}',
            f'        state: "{{{{ {value} }}}}"',
            f'        availability: "{{{{ has_value({source}) and states({source}) | is_number }}}}"']


def sensors_package(notice):
    """Template sensors, each a source rounded to ROUNDED's step; the firmware reads these. A source in
    SECRET_SOURCES is named only in Home Assistant's secrets.yaml, and `!secret` stands for a whole value, never
    part of a template: its copy is trigger-based, the entity ID a trigger's and a variable's whole value."""
    out = [f'# {notice}', '# Source: tools/dashboard/entities.py (ROUNDED).',
           '# Include this file as a Home Assistant package before flashing a panel that reads these sensors.',
           '# Each copies one sensor, rounded to what the panel shows, so that Home Assistant sends the panel only',
           '# the changes it can show.']
    secret = [key for key in ROUNDED if key in SECRET_SOURCES]
    if secret:
        out += ['# Needs, in Home Assistant\'s secrets.yaml, the entity ID of each of: ' +
                ', '.join(SECRET_SOURCES[k] for k in secret) + '.']
    out += ['template:', '  - sensor:']
    for key in ROUNDED:
        if key not in SECRET_SOURCES:
            out += _rounded_sensor(key, f"'{ENTITIES[key]}'")
    if secret:
        out += ['  - triggers:', '      - trigger: homeassistant', '        event: start',
                '      - trigger: event', '        event_type: event_template_reloaded']
        out += [line for k in secret for line in
                ('      - trigger: state', f'        entity_id: !secret {SECRET_SOURCES[k]}')]
        out += ['    variables:'] + [f'      {k}: !secret {SECRET_SOURCES[k]}' for k in secret]
        out += ['    sensor:'] + [line for k in secret for line in _rounded_sensor(k, k)]
    return '\n'.join(out) + '\n'
