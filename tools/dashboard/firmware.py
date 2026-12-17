"""generated/packages/dashboard-house.yaml: the firmware for the devices listed in house.yaml.

It holds the panel's command event, the Home Assistant sensors of the rooms, other lights, plugs and Doors &
Alerts items, the panel_contacts action, and bind_panes, which hands panes.h its lists at boot.
"""
from . import floorplan, journeys, panes, photos, tube
from .entities import AIR_FIELDS, AIR_ROOMS, COMMANDS, CONTACT_TIMES, FAN_SPEEDS, FORECAST_FIELDS, LEVELS, PLUG_FIELDS, TONES
from .house import HOUSE, shows, wid
from .panes import STATUS_SWITCHES, air_history_ids, alert_ids, forecast_ids, plug_ids, quality_ids, status_ids
from .ui import TAB5
from logic import comfort_logic, forecast_logic, panel_logic as L

# A widget on a pane the home leaves out doesn't exist: bound as nullptr, and C++ skips it.
on = lambda kind, name: f'id({name})' if name and shows(kind) else 'nullptr'
C_STR = lambda text: '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"' if text is not None else 'nullptr'


def commands():
    """Every event type the panel sends to Home Assistant (dashboard-state's send_panel_command)."""
    return ['refresh_info', *COMMANDS,
            *[f"plug_{p['key']}_{s}" for p in HOUSE['power']['plugs'] for s in ('on', 'off')]]


def include(file, **vars):
    body = ', '.join(f'{k}: {v}' for k, v in vars.items())
    return f'  - !include {{file: ../../packages/widgets/{file}.yaml, vars: {{{body}}}}}'  # from generated/packages


entity = lambda key: f'"${{dashboard_entity.{key}}}"'


def text_sensors():
    a = HOUSE['alerts']
    out = [include('ha-light', entity=entity(o['key']), widget=f'{wid(o)}_state', button=f'{wid(o)}_button')
           for o in HOUSE['lights']['others']] if shows('lights') else []  # the other lights show only there
    # Doors, windows and leaks feed Home's banner and the scene too: kept without the Doors & Alerts pane.
    out += [include('ha-contact', source=f"{i['key']}_source", entity=entity(i['key'])) for i in a['contacts'] + a['leaks']]
    out += [journeys.firmware()[1]] if journeys.JOURNEYS else []
    out += [photos.firmware()[0]] if photos.PHOTOS else []
    return out


def home_room(room):
    """The room on Home's temperature card updates that card too."""
    k, w = room['key'], wid(room)
    return [f'''  - platform: homeassistant
    id: {w}_temperature_source
    entity_id: {entity(f"{k}_temperature")}
    internal: true
    on_value:
      - lambda: |-
          const auto text = text_logic::degrees(x, std::isfinite(x), true);  // shared with the Tab M8
          tab5_dashboard::set_text({{id(home_temperature), {on('air', f'{w}_temperature')}}}, text.c_str());
          lv_arc_set_value(id(home_temp_arc), comfort_logic::temperature_arc(x, std::isfinite(x)));  // shared with the Tab M8''',
            f'''  - platform: homeassistant
    id: {w}_humidity_source
    entity_id: {entity(f"{k}_humidity")}
    internal: true
    on_value:
      - lambda: |-
          const auto text = text_logic::humidity(x, std::isfinite(x));  // shared with the Tab M8
          tab5_dashboard::label_text({on('air', f'{w}_humidity')}, text.c_str());
          lv_label_set_text(id(home_humidity), std::isfinite(x) ? (text + std::string(text_logic::HUMIDITY)).c_str() : "");''']


def sensors():
    out = []
    for room in HOUSE['rooms']:
        k, w = room['key'], wid(room)
        if k == HOUSE['home']['room']:
            out += home_room(room)
        elif shows('air'):  # the other rooms show only on Air & Comfort
            out += [include('ha-temperature', entity=entity(f'{k}_temperature'), widget=f'{w}_temperature'),
                    include('ha-humidity', entity=entity(f'{k}_humidity'), widget=f'{w}_humidity')]
        if 'quality' in room and shows('air'):
            q = room['quality']['key']
            out.append(f'''  - platform: homeassistant
    id: {quality_ids(room)['reading']}_source
    entity_id: {entity(f"{k}_{q}")}
    internal: true
    on_value:
      - script.execute: update_levels''')
    currency = HOUSE['power'].get('currency', '')
    out += [] if not shows('power') else [include('ha-number', entity=entity('grid_energy'), widget='grid_energy', prefix='""'),
            include('ha-number', entity=entity('grid_cost'), widget='grid_cost', prefix=f'"{currency}"')]
    out += [include('ha-watts', entity=entity(f"watts_{p['key']}"), widget=plug_ids(p)['value'])
            for p in HOUSE['power']['plugs']] if shows('power') else []
    out += [f'''  - platform: homeassistant
    id: {wid(b)}_source
    entity_id: {entity(b['key'])}
    internal: true
    on_value:
      - script.execute: refresh_alerts''' for b in HOUSE['alerts']['batteries']]
    return out


def binary_sensors():
    return ([tube.firmware()[0]] if tube.TUBE else []) + ([journeys.firmware()[0]] if journeys.JOURNEYS else []) + [f'''  - platform: homeassistant
    id: {p['key']}_presence
    entity_id: {entity(f"{p['key']}_presence")}
    internal: true
    on_state:
      - script.execute: refresh_alerts''' for p in HOUSE['alerts']['presence']]


def contacts_action():
    """Home Assistant sends the time of each contact's and presence sensor's last change (CONTACT_TIMES), which
    alerts_logic words."""
    a = HOUSE['alerts']
    lines = [f"tab5_panes::set_changed({i}, {c['key']});" for i, c in enumerate(a['contacts'])]
    lines += [f"tab5_panes::set_since({i}, {p['key']}_presence);" for i, p in enumerate(a['presence'])]
    variables = ''.join(f'\n        {k}: int' for k in CONTACT_TIMES)  # seconds since 1970, 0 unknown
    body = ''.join(f'\n            {line}' for line in lines)
    return f'''api:
  actions:
    - action: panel_contacts
      variables:{variables}
      then:
        - lambda: |-{body}
        - script.execute: refresh_alerts
        - logger.log: "Received contact and presence change times"''' + (chr(10) + tube.firmware()[1] if tube.TUBE else '') \
        + (chr(10) + journeys.firmware()[2] if journeys.JOURNEYS else '') + chr(10) + forecast_action() \
        + chr(10) + plugs_action() + (chr(10) + air_action() if AIR_ROOMS else '')


def action_variables(fields):
    """An action's variables from entities.FORECAST_FIELDS or PLUG_FIELDS: name -> (ESPHome type, ...)."""
    return ''.join(f'\n        {name}: {spec[0]}' for name, spec in fields.items())


def forecast_action():
    """panel_forecast: Home Assistant's forecasts as they are (entities.FORECAST_FIELDS), read into forecast.h's
    forecast_logic.Forecast, each list where its field says."""
    lists = {'hours': ('hour_count', 'RAW_HOURS', 'h'), 'days': ('day_count', 'RAW_DAYS', 'd')}
    lines = ['if (!tab5_forecast::s.bound) return;', 'auto &f = tab5_forecast::s.f;']
    for array, (count, most, item) in lists.items():
        names = {name: target.split('.')[1] for name, (_, _, target) in FORECAST_FIELDS.items()
                 if target.startswith(array + '.')}
        lines += [f'f.{count} = tab5_forecast::count(forecast_logic::{most}, {", ".join(names)});',
                  f'for (int i = 0; i < f.{count}; i++) {{', f'  auto &{item} = f.{array}[i];',
                  *[f'  {item}.{field} = {name}[i];' for name, field in names.items()], '}']
    lines += [f'f.{target} = {name};' for name, (_, _, target) in FORECAST_FIELDS.items() if '.' not in target]
    lines += ['auto now = id(panel_time).now();',
              'tab5_forecast::apply(now.is_valid() ? now.hour * 60 + now.minute : -1, id(outside_temperature_source).state);']
    body = ''.join(f'\n            {line}' for line in lines)
    return f'''    # Sent by the Tab5 Dashboard automation: Home Assistant's hourly and daily forecasts as they are, and the sun's
    # times; forecast_logic works out what they show (forecast.h). A reading left out comes with its *_known false.
    - action: panel_forecast
      variables:{action_variables(FORECAST_FIELDS)}
      then:
        - lambda: |-{body}
        - globals.set: {{id: forecast_received, value: 'true'}}
        - logger.log: "Received the forecast"'''


def air_action():
    """panel_air: each charted room's air quality over the last 24 hours (entities.AIR_FIELDS), into panes.h."""
    lines = [f'tab5_panes::apply_air_history({i}, room{i}_values, room{i}_known, first_hour);'
             for i in range(len(AIR_ROOMS))]
    body = ''.join(f'\n            {line}' for line in lines)
    return f'''    # Sent by the Tab5 Dashboard automation: Home Assistant's hourly means of each charted room's air quality over
    # the last 24 hours; comfort_logic.history draws them under the room's card (panes.h).
    - action: panel_air
      variables:{action_variables(AIR_FIELDS)}
      then:
        - lambda: |-{body}
        - logger.log: "Received the air quality's history"'''


def plugs_action():
    """panel_plugs: each plug's relay, found in Home Assistant from its power sensor's device, and its state."""
    switches, states = PLUG_FIELDS
    return f'''    # Plug switches, resolved in Home Assistant from the devices of the power sensors (entities.PLUG_FIELDS).
    - action: panel_plugs
      variables:{action_variables(PLUG_FIELDS)}
      then:
        - lambda: |-
            std::string list;
            for (size_t i = 0; i < {switches}.size(); i++) {{
              list += (i ? ", " : "") + ({switches}[i].empty() ? std::string("(none)") : std::string({switches}[i])) + " " +
                      (i < {states}.size() ? std::string({states}[i]) : std::string("?"));
            }}
            ESP_LOGI("plugs", "Plug switches: %s", list.c_str());
            tab5_panes::set_plug_states({switches}, {states});
        - script.execute: update_power'''


def presets():
    """The preset buttons on the Lights and Air panes, in controls_logic's order (entities.LEVELS, TONES,
    FAN_SPEEDS), and the purifier's Off button: the firmware checks the one controls_logic chooses, as does the
    Tab M8. Empty where the home leaves the pane out."""
    lights, air = shows('lights'), shows('air')
    return dict(levels=[f'light_level_{p}' for p in LEVELS] if lights else [],
                tones=[f'light_tone_{t}' for t in TONES] if lights else [],
                speeds=[f'fan_{k}_button' for k in FAN_SPEEDS] if air else [],
                fan_off='fan_off_button' if air else None,
                fan_icon='home_fan_icon')  # spins while the purifier runs (controls_logic.fan_spins)


def control_groups():
    """The controls that start disabled and act only while their device can take them: each group's entity key,
    the text_logic rule on its state (switchable: on or off; media_active: playing or paused) and the widget ids.
    dashboard-sources.yaml enables them; the Tab M8 reads the same table from its bundle."""
    lights, p = shows('lights'), presets()
    return {'light': dict(entity='main_light', rule='switchable',
                          ids=['home_lights_button', *(['tv_group_toggle'] if lights else []), *p['levels'], *p['tones']]),
            'fan': dict(entity='purifier', rule='switchable',
                        ids=['home_fan_button', *([p['fan_off']] if p['fan_off'] else []), *p['speeds']]),
            'media': dict(entity='media', rule='media_active', ids=['tv_play_button'] if lights else []),
            # The other lights' switches, each by its own light (ha-light.yaml).
            **{f"light_{o['key']}": dict(entity=o['key'], rule='switchable', ids=[f'{wid(o)}_button'])
               for o in HOUSE['lights']['others'] if lights}}


def controls_lines():
    """The main light's, purifier's and media player's controls, and the Status dialog's choices (panes.h)."""
    ids = lambda names: ', '.join(f'id({n})' for n in names)
    c, status, groups, p = 'tab5_panes::s.controls', status_ids(TAB5), control_groups(), presets()
    return [*[f'{c}.{name} = {{{ids(groups[name]["ids"])}}};' for name in ('light', 'fan', 'media')],
            f'{c}.levels = {{{ids(p["levels"])}}};',
            f'{c}.tones = {{{ids(p["tones"])}}};',
            f'{c}.speeds = {{{ids(p["speeds"])}}};',
            f'{c}.fan_off = {on("air", "fan_off_button")};',
            f'{c}.fan_icon = id({p["fan_icon"]});',
            # its first frame, to rest on: an animimg shows no picture until it is first started
            f'{c}.fan_rest = id(img_mask_fan)->get_lv_image_dsc();',
            f'lv_image_set_src(id({p["fan_icon"]}), {c}.fan_rest);',
            'tab5_panes::s.labels = {' + ''.join(f'{on("forecast", forecast_ids()[k])}, ' for k in
                                                ('condition', 'now', 'humidity', 'updated')) +
            f'{on("air", "air_fan_state")}, {on("lights", "tv_brightness_value")}, {on("lights", "tv_tone_value")}, '
            f'{on("lights", "tv_group_state")}, {on("lights", "tv_group_toggle")}, {on("lights", "tv_media_state")}}};',
            f'{c}.savers = {{{ids(status["savers"])}}};',
            f'{c}.themes = {{{", ".join(f"{{id({t["button"]}), id({t["icon"]})}}" for t in status["themes"])}}};',
            # panel_logic's brightness levels, in its order: the setting, its slider and its value
            f'{c}.brightness = {{{{' + ', '.join(f'{{id(backlight_{k}), id({level["slider"]}), id({level["value"]})}}'
                                                  for k, level in zip(L.BRIGHTNESS_KEYS, status['levels'])) + '}};',
            f'{c}.status_switches = {{{", ".join(f"{{id({STATUS_SWITCHES[w["switch"]][2]}), id({w["switch"]})}}" for w in status["switches"].values())}}};',
            *([f'{c}.photo_interval = id({photos.SELECT});',
               f'{c}.photo_every = {{{ids(status["photo_every"]["buttons"])}}};'] if 'photo_every' in status else [])]


def forecast_lines():
    """The Forecast pane's rows and Home's summary for forecast.h."""
    f = 'tab5_forecast::s'
    if not shows('forecast'):  # Home's summary line only
        return [f'{f}.w.home_line = id(today_forecast);', f'{f}.w.home_line_fs = id(today_forecast_fs);',
                f'{f}.bound = true;']
    n = forecast_ids()
    out = [f'{f}.hours[{i}] = {{' + ', '.join(f'id({h[k]})' for k in ('time', 'icon', 'temp', 'bar', 'rain')) + '};'
           for i, h in enumerate(n['hours'])]
    out += [f'{f}.days[{i}] = {{' + ', '.join(f'id({d[k]})' for k in ('day', 'icon', 'rain', 'low', 'range', 'high')) + '};'
            for i, d in enumerate(n['days'])]
    out += [f'{f}.icons = {{{", ".join(f"id(img_wx_{n})->get_lv_image_dsc()" for n in forecast_logic.ICON_NAMES)}}};',
            f'{f}.w = {{id(today_forecast), id(today_forecast_fs), ' + ', '.join(
                f'id({n[k]})' for k in ('summary', 'rain', 'rain_caption', 'updated', 'now_marker')) + '};',
            # the wind's compass and the sun's arc, in forecast.h's Wind and Sun order
            f'{f}.wind = {{' + ', '.join(f'id({n["wind"][k]})' for k in ('speed', 'unit', 'below', 'needle')) + '};',
            f'{f}.sun = {{' + ', '.join(f'id({n["sun"][k]})' for k in ('title', 'time', 'other', 'band', 'curve', 'night',
                                                                    'horizon', 'dot')) + '};',
            f'{f}.bound = true;']
    return out


def bind_lines():
    """The body of bind_panes: panes.h's lists, in house.yaml's order."""
    def ids(*names, kind='alerts'):
        return ', '.join(on(kind, n) for n in names)
    a, out = HOUSE['alerts'], []
    # The room card's arc is drawn with its picture, blue to orange to red (images/render.py temp_ring): ESPHome's
    # YAML has no arc image, so it is set here.
    out.append(f'lv_obj_set_style_arc_image_src(id({panes.TEMP_ARC_ID}), id({panes.TEMP_RING})->get_lv_image_dsc(), '
               'LV_PART_INDICATOR);')
    for p in HOUSE['power']['plugs'] if shows('power') else []:
        n = plug_ids(p)
        out.append(f"tab5_panes::s.plugs.push_back({{{C_STR(p['name'])}, id({n['value']}_source), "
                   f"{ids(n['chip'], n['icon'], n['name'], n['bar'], n['value'], kind='power')}}});")
    for p in a['presence']:
        n, plan = alert_ids('presence', p), floorplan.plan_ids('presence', p) or {}
        parts = [plan.get(k) for k in ('tile', 'glow1', 'glow2', 'badge', 'person', 'label')]
        out.append(f"tab5_panes::s.presence.push_back({{id({p['key']}_presence), {ids(n['chip'], n['time'], *parts)}}});")
    for c in a['contacts']:
        n, plan = alert_ids('contacts', c), floorplan.plan_ids('contacts', c) or dict(bars=[], leaf=None, swing=None)
        out.append(f"tab5_panes::s.contacts.push_back({{id({c['key']}_source), {ids(n['chip'])}, "
                   f"{{{ids(*plan['bars'])}}}, {ids(plan['leaf'], plan['swing'], n['time'])}}});")
    for k in a['leaks']:
        plan = floorplan.plan_ids('leaks', k) or {}
        out.append(f"tab5_panes::s.leaks.push_back({{id({k['key']}_source), "
                   f"{ids(alert_ids('leaks', k)['chip'], plan.get('marker'), plan.get('drop'))}}});")
    for b in a['batteries']:
        out.append(f"tab5_panes::s.batteries.push_back({{id({wid(b)}_source), {ids(alert_ids('batteries', b)['chip'])}}});")
    for room in HOUSE['rooms']:
        if 'quality' in room and shows('air'):
            q, n = room['quality']['key'], quality_ids(room)
            out.append(f"tab5_panes::s.quality.push_back({{id({n['reading']}_source), {comfort_logic.measure_of(q)}, "
                       f"id({n['reading']}), id({n['level']})}});  // comfort_logic's measure {q}")
    for room in AIR_ROOMS:  # their histories, in panel_air's order
        n = air_history_ids(room)
        out.append(f"tab5_panes::s.histories.push_back({{{comfort_logic.measure_of(room['quality']['key'])}, "
                   f"id({n['peak']}), {{{', '.join(f'id({b})' for b in n['bars'])}}}, "
                   f"{{{', '.join(f'id({k})' for k in n['ticks'])}}}}});")
    out += [f"tab5_panes::s.switches.push_back(id({wid(o)}_button));" for o in HOUSE['lights']['others']
            if shows('lights')]
    out += [f'tab5_panes::s.links.push_back(id(link_{p["kind"]}));' for p in HOUSE['panes']]
    out += tube.bind_lines() if tube.TUBE else []
    out += journeys.bind_lines() if journeys.JOURNEYS else []
    out += controls_lines() + forecast_lines()
    out += photos.firmware()[3] if photos.PHOTOS else []
    out += [f'tab5_panes::s.w = {{{on("power", "watts_total")}, id(home_alert), id(home_alert_bar), {on("alerts", "alerts_count")}, id(plug_confirm),',
            '                   id(plug_confirm_title), id(plug_confirm_body), id(plug_confirm_ok_label)};',
            'tab5_panes::s.bound = true;  // last: panes.h ignores calls until its lists are in']
    return '\n'.join('          ' + line for line in out)


def house_yaml(notice):
    events = ''.join(f'\n      - {c}' for c in commands())
    entries = ([tube.firmware()[2]] if tube.TUBE else []) + ([journeys.firmware()[4]] if journeys.JOURNEYS else [])
    intervals = (chr(10) + 'interval:' + chr(10) + chr(10).join(entries) + chr(10)) if entries else ''
    photo = photos.firmware()
    photo_settings = f'''
switch:
{photo[1]}

select:
{photo[2]}
''' if photo else ''
    return f'''# {notice}
# Source: house.yaml, through tools/dashboard/firmware.py.
esphome:
  includes: [generated/logic/alerts_logic.h, generated/logic/power_logic.h, generated/logic/comfort_logic.h, generated/logic/controls_logic.h, packages/panes.h{', generated/logic/tube_logic.h, packages/tube.h' if tube.TUBE else ''}{', generated/logic/journeys_logic.h, packages/journeys.h' if journeys.JOURNEYS else ''}]

event:
  - platform: template
    id: panel_command
    name: Panel Command
    event_types:{events}

text_sensor:
{chr(10).join(text_sensors()) or '  []'}

sensor:
{chr(10).join(sensors()) or '  []'}

binary_sensor:
{chr(10).join(binary_sensors()) or '  []'}

{contacts_action()}
{intervals}{photo_settings}
script:
  # Hands panes.h the widgets and sensors of each listed device, at boot (home-assistant.yaml).
  - id: bind_panes
    then:
      - lambda: |-
{bind_lines()}{(chr(10) + journeys.firmware()[3]) if journeys.JOURNEYS else ''}
'''
