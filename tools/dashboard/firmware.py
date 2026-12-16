"""generated/packages/dashboard-house.yaml: the firmware for the devices listed in house.yaml.

It holds the panel's command event, the Home Assistant sensors of the rooms, other lights, plugs and Doors &
Alerts items, the panel_contacts action, and bind_panes, which hands panes.h its lists at boot.
"""
from . import floorplan, journeys, tube
from .entities import CONTACT_TIMES, FAN_SPEEDS, LEVELS, TONES
from .house import HOUSE, QUALITY, banner, shows, wid
from .panes import DAYS, HOURS, SCREENSAVER, THEMES, WX_ICONS

# A widget on a pane the home leaves out doesn't exist: bound as nullptr, and C++ skips it.
on = lambda kind, name: f'id({name})' if name and shows(kind) else 'nullptr'
C_STR = lambda text: '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"' if text is not None else 'nullptr'


def noun(name):
    """A name as it reads inside a sentence: 'Server' -> 'server', '3D printer' unchanged."""
    return name[0].lower() + name[1:] if name[:2].istitle() and name[1:2].islower() else name


def commands():
    """Every event type the panel sends to Home Assistant (dashboard-state's send_panel_command)."""
    main, others = HOUSE['lights']['main']['key'], HOUSE['lights']['others']
    return ['refresh_info', f'{main}_toggle', *[f'{main}_{p}' for p in LEVELS], *[f'{main}_{t}' for t in TONES],
            *[f"{o['key']}_toggle" for o in others], 'tv_play_pause',
            *[f'fan_{s}' for s in ('toggle', 'off', *FAN_SPEEDS)],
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
          const auto text = std::isfinite(x) ? str_sprintf("%.1f°", x) : std::string("--°");
          tab5_dashboard::set_text({{id(home_temperature), {on('air', f'{w}_temperature')}}}, text.c_str());
          lv_arc_set_value(id(home_temp_arc), std::isfinite(x) ? std::clamp<int>(std::lround(x * 10), 150, 300) : 150);''',
            f'''  - platform: homeassistant
    id: {w}_humidity_source
    entity_id: {entity(f"{k}_humidity")}
    internal: true
    on_value:
      - lambda: |-
          tab5_dashboard::label_text({on('air', f'{w}_humidity')}, std::isfinite(x) ? str_sprintf("%.0f %%", x).c_str() : "--");
          lv_label_set_text(id(home_humidity), std::isfinite(x) ? str_sprintf("%.0f %% humidity", x).c_str() : "");''']


def sensors():
    out = []
    for room in HOUSE['rooms']:
        k, w = room['key'], wid(room)
        if k == HOUSE['home']['room']:
            out += home_room(room)
        elif shows('air'):  # the other rooms show only on Air & Comfort
            out += [include('ha-number', entity=entity(f'{k}_temperature'), widget=f'{w}_temperature', format='"%.1f°"'),
                    include('ha-number', entity=entity(f'{k}_humidity'), widget=f'{w}_humidity', format='"%.0f %%"')]
        if 'quality' in room and shows('air'):
            q = room['quality']['key']
            out.append(f'''  - platform: homeassistant
    id: {w}_{q}_source
    entity_id: {entity(f"{k}_{q}")}
    internal: true
    on_value:
      - lvgl.label.update:
          id: {w}_{q}
          text: !lambda |-
            return std::isfinite(x) ? str_sprintf("{QUALITY[q][0]}", x) : std::string("--");
      - script.execute: update_levels''')
    currency = HOUSE['power'].get('currency', '')
    out += [] if not shows('power') else [include('ha-number', entity=entity('grid_energy'), widget='grid_energy', format='"%.2f"'),
            include('ha-number', entity=entity('grid_cost'), widget='grid_cost', format=f'"{currency}%.2f"')]
    out += [include('ha-watts', entity=entity(f"watts_{p['key']}"), widget=f'watts_{wid(p)}')
            for p in HOUSE['power']['plugs']] if shows('power') else []
    out += [f'''  - platform: homeassistant
    id: {wid(b)}_source
    entity_id: {entity(b['key'])}
    internal: true
    on_value:
      - script.execute: refresh_alert''' for b in HOUSE['alerts']['batteries']]
    return out


def binary_sensors():
    return ([tube.firmware()[0]] if tube.TUBE else []) + ([journeys.firmware()[0]] if journeys.JOURNEYS else []) + [f'''  - platform: homeassistant
    id: {p['key']}_presence
    entity_id: {entity(f"{p['key']}_presence")}
    internal: true
    on_state:
      - script.execute: refresh_presence''' for p in HOUSE['alerts']['presence']]


def contacts_action():
    """Home Assistant sends the time of each contact's and presence sensor's last change (CONTACT_TIMES)."""
    a = HOUSE['alerts']
    lines = [f"lv_label_set_text(id({wid(c)}_time), {c['key']}.c_str());" for c in a['contacts']] if shows('alerts') else []
    lines += [f"tab5_panes::set_since({i}, {p['key']}_presence);" for i, p in enumerate(a['presence'])]
    variables = ''.join(f'\n        {k}: string' for k in CONTACT_TIMES)
    body = ''.join(f'\n            {line}' for line in lines)
    return f'''api:
  actions:
    - action: panel_contacts
      variables:{variables}
      then:
        - lambda: |-{body}
        - script.execute: refresh_presence
        - logger.log: "Received contact and presence change times"''' + (chr(10) + tube.firmware()[1] if tube.TUBE else '') \
        + (chr(10) + journeys.firmware()[2] if journeys.JOURNEYS else '')


def controls_lines():
    """The main light's, purifier's and media player's controls, and the Status dialog's choices (panes.h)."""
    lights, air = shows('lights'), shows('air')
    ids = lambda names: ', '.join(f'id({n})' for n in names)
    levels = [f'light_level_{p}' for p in LEVELS] if lights else []
    tones = [f'light_tone_{t}' for t in TONES] if lights else []
    speeds = [f'fan_{k}_button' for k in FAN_SPEEDS] if air else []
    c = 'tab5_panes::s.controls'
    return [f'{c}.light = {{{ids(["home_lights_button", *(["tv_group_toggle"] if lights else []), *levels, *tones])}}};',
            f'{c}.levels = {{{ids(levels)}}};',
            f'{c}.tones = {{{ids(tones)}}};',
            f'{c}.fan = {{{ids(["home_fan_button", *(["fan_off_button"] if air else []), *speeds])}}};',
            f'{c}.speeds = {{{ids(speeds)}}};',
            f'{c}.fan_off = {on("air", "fan_off_button")};',
            f'{c}.media = {{{ids(["tv_play_button"] if lights else [])}}};',
            f'tab5_panes::s.labels = {{{on("forecast", "fc_condition")}, {on("forecast", "fc_now")}, '
            f'{on("forecast", "fc_wind")}, {on("forecast", "fc_humidity")}, {on("forecast", "fc_updated")}, '
            f'{on("air", "air_fan_state")}, {on("lights", "tv_brightness_value")}, {on("lights", "tv_tone_value")}, '
            f'{on("lights", "tv_group_state")}, {on("lights", "tv_group_toggle")}, {on("lights", "tv_media_state")}}};',
            f'{c}.savers = {{{ids(f"saver_{i}" for i in range(len(SCREENSAVER)))}}};',
            f'{c}.themes = {{{", ".join(f"{{id(theme_{t.lower()}), id(theme_{t.lower()}_icon)}}" for t, _ in THEMES)}}};']


def forecast_lines():
    """The Forecast pane's rows and Home's summary for forecast.h."""
    f = 'tab5_forecast::s'
    if not shows('forecast'):  # Home's summary line only
        return [f'{f}.w.home_line = id(today_forecast);', f'{f}.w.home_line_fs = id(today_forecast_fs);',
                f'{f}.bound = true;']
    out = [f'{f}.hours[{i}] = {{id(fc_h{i}_time), id(fc_h{i}_icon), id(fc_h{i}_temp), id(fc_h{i}_bar), id(fc_h{i}_rain)}};'
           for i in range(HOURS)]
    out += [f'{f}.days[{i}] = {{id(fc_d{i}_day), id(fc_d{i}_icon), id(fc_d{i}_rain), id(fc_d{i}_low), id(fc_d{i}_range), '
            f'id(fc_d{i}_high)}};' for i in range(DAYS)]
    out += [f'{f}.icons = {{{", ".join(f"{{{C_STR(n)}, id(img_wx_{n})->get_lv_image_dsc()}}" for n in WX_ICONS)}}};',
            f'{f}.w = {{id(today_forecast), id(today_forecast_fs), id(fc_summary), id(fc_rain), id(fc_daylight),',
            '                         id(fc_rain_caption), id(fc_updated), id(fc_now_marker)};',
            f'{f}.bound = true;']
    return out


def bind_lines():
    """The body of bind_panes: panes.h's lists, in house.yaml's order."""
    def ids(*names, kind='alerts'):
        return ', '.join(on(kind, n) for n in names)
    a, out = HOUSE['alerts'], []
    for p in HOUSE['power']['plugs'] if shows('power') else []:
        w = f'watts_{wid(p)}'
        out.append(f"tab5_panes::s.plugs.push_back({{{C_STR(p['key'])}, {C_STR(p['name'])}, {C_STR(noun(p['name']))}, "
                   f"{str(p.get('locked', False)).lower()}, id({w}_source), {ids(f'{w}_chip', f'{w}_icon', f'{w}_name', f'{w}_bar', w, kind='power')}}});")
    for p in a['presence']:
        room = floorplan.marker_ids('presence', p)
        plan = [f'{room}_tile', f'{room}_glow1', f'{room}_glow2', f'{room}_badge', f'{room}_person',
                f'{room}_presence_label'] if room else [None] * 6
        out.append(f"tab5_panes::s.presence.push_back({{id({p['key']}_presence), {ids(f'{wid(p)}_presence_state', f'{wid(p)}_presence_time', *plan)}}});")
    for c in a['contacts']:
        marks, door = floorplan.marker_ids('contacts', c) or ([], None)
        out.append(f"tab5_panes::s.contacts.push_back({{id({c['key']}_source), {C_STR(banner(c, 'contacts'))}, "
                   f"{ids(f'{wid(c)}_state')}, {{{ids(*marks)}}}, {ids(door and f'{door}_leaf', door and f'{door}_swing')}}});")
    for k in a['leaks']:
        marker = floorplan.marker_ids('leaks', k)
        offline = k.get('offline', f"{k['name']} leak detector offline")
        out.append(f"tab5_panes::s.leaks.push_back({{id({k['key']}_source), {C_STR(banner(k, 'leaks'))}, {C_STR(offline)}, "
                   f"{ids(f'{wid(k)}_state', marker, marker and f'{marker}_drop')}}});")
    for b in a['batteries']:
        out.append(f"tab5_panes::s.batteries.push_back({{id({wid(b)}_source), {C_STR(banner(b, 'batteries'))}, "
                   f"{float(b.get('low', 20))}f, {ids(wid(b))}}});")
    for room in HOUSE['rooms']:
        if 'quality' in room and shows('air'):
            q, w = room['quality']['key'], wid(room)
            out.append(f"tab5_panes::s.quality.push_back({{id({w}_{q}_source), tab5_panes::Measure::{QUALITY[q][1]}, "
                       f"id({w}_{q}_level)}});")
    out += [f"tab5_panes::s.switches.push_back(id({wid(o)}_button));" for o in HOUSE['lights']['others']
            if shows('lights')]
    out += [f'tab5_panes::s.links.push_back(id(link_{p["kind"]}));' for p in HOUSE['panes']]
    out += tube.bind_lines() if tube.TUBE else []
    out += journeys.bind_lines() if journeys.JOURNEYS else []
    out += controls_lines() + forecast_lines()
    out += [f'tab5_panes::s.w = {{{on("power", "watts_total")}, id(home_alert), id(home_alert_bar), {on("alerts", "alerts_count")}, id(plug_confirm),',
            '                   id(plug_confirm_title), id(plug_confirm_body), id(plug_confirm_ok_label)};',
            'tab5_panes::s.bound = true;  // last: panes.h ignores calls until its lists are in']
    return '\n'.join('          ' + line for line in out)


def house_yaml(notice):
    events = ''.join(f'\n      - {c}' for c in commands())
    entries = ([tube.firmware()[2]] if tube.TUBE else []) + ([journeys.firmware()[4]] if journeys.JOURNEYS else [])
    intervals = (chr(10) + 'interval:' + chr(10) + chr(10).join(entries) + chr(10)) if entries else ''
    return f'''# {notice}
# Source: house.yaml, through tools/dashboard/firmware.py.
esphome:
  includes: [packages/panes.h{', packages/tube.h' if tube.TUBE else ''}{', packages/journeys.h' if journeys.JOURNEYS else ''}]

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
{intervals}
script:
  # Hands panes.h the widgets and sensors of each listed device, at boot (home-assistant.yaml).
  - id: bind_panes
    then:
      - lambda: |-
{bind_lines()}{(chr(10) + journeys.firmware()[3]) if journeys.JOURNEYS else ''}
'''
