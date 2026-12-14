"""The Home Assistant entities the panel shows and controls: the one place to map them for another home.

lay_out_panes.py writes ENTITIES into packages/dashboard-entities.yaml (the firmware reads each as
${dashboard_entity.<key>}) and fills the ${...} placeholders of automation.yaml to make
home-assistant/tab5-dashboard.yaml, the automation that answers the panel.
"""
import re
from pathlib import Path

ENTITIES = {
    'weather': 'weather.forecast_home',
    'tv_lights': 'light.texas_instruments_cc2531_z_stack_home_1_2_build_20211115_tv_lights_zha_group_0x0002',
    'tv_shelf': 'light.wled',
    'office_shelf': 'light.shelf_light_3',
    'purifier': 'fan.purifier',
    'television': 'media_player.family_room_tv',
    'living_temperature': 'sensor.xiaomi_lywsd03mmc1_temperature',
    'living_humidity': 'sensor.xiaomi_lywsd03mmc1_humidity',
    'living_pm': 'sensor.ikea_of_sweden_vindstyrka_pm2_5',
    'office_temperature': 'sensor.alpstuga_air_quality_monitor_temperature',
    'office_humidity': 'sensor.alpstuga_air_quality_monitor_humidity',
    'office_co2': 'sensor.alpstuga_air_quality_monitor_carbon_dioxide',
    'bedroom_temperature': 'sensor.xiaomi_lywsd03mmc_z_temperature_3',
    'bedroom_humidity': 'sensor.xiaomi_lywsd03mmc_z_humidity_3',
    'grid_energy': 'sensor.octopus_energy_electricity_22l3110636_1200000025470_current_accumulative_consumption',
    'grid_cost': 'sensor.octopus_energy_electricity_22l3110636_1200000025470_current_accumulative_cost',
    'watts_tv': 'sensor.power_plug_4_power',
    'watts_server': 'sensor.tz3000_okaz9tjs_ts011f_power',
    'watts_hugo': 'sensor.power_plug_3_power',
    'watts_mafalda': 'sensor.power_plug_1_power',
    'watts_printer': 'sensor.power_plug_2_power',
    'entrance': 'binary_sensor.door_window_sensor_3eb3_opening',
    'office_door': 'binary_sensor.door_window_sensor_6866_opening',
    'office_window': 'binary_sensor.office_window_opening',
    'kitchen_window': 'binary_sensor.kitchen_window_opening_2',
    'kitchen_leak': 'binary_sensor.ikea_of_sweden_badring_water_leakage_sensor',
    'storage_leak': 'binary_sensor.ikea_of_sweden_badring_water_leakage_sensor_2',
    'office_door_battery': 'sensor.office_door_battery',
    'bedroom_presence': 'binary_sensor.sonoff_snzb_06p',
    'living_presence': 'binary_sensor.sonoff_snzb_06p_occupancy',
}
# Contacts and presence whose last change the automation sends to the panel's panel_contacts action, which takes
# one argument per key. Changing this list means changing that action too.
CONTACT_TIMES = ['entrance', 'office_door', 'office_window', 'kitchen_window', 'bedroom_presence', 'living_presence']
# The Power pane's plugs in row order: command key (plug_<key>_on/off) -> its power sensor in ENTITIES. The
# firmware's KEYS and event types in dashboard-state.yaml use the same keys in the same order.
PLUGS = {'tv': 'watts_tv', 'server': 'watts_server', 'hugo': 'watts_hugo', 'mafalda': 'watts_mafalda',
         'printer': 'watts_printer'}

TEMPLATE = Path(__file__).with_name('automation.yaml')
PLACEHOLDER = re.compile(r'\$\{(\w+)\}')


def entities_yaml(notice):
    lines = ''.join(f'    {key}: {entity}\n' for key, entity in ENTITIES.items())
    return f'# {notice}\n# Source: tools/dashboard/entities.py.\nsubstitutions:\n  dashboard_entity:\n{lines}'


def values():
    """Placeholder -> a string (replaced in place), a list or a dict (written as YAML lines at the placeholder's
    indent; the placeholder must stand alone on its line)."""
    keys = list(PLUGS)
    return {**ENTITIES,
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
