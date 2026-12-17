"""The Tab5's photo screensaver (docs/adr/0001), for a home with house.yaml `photos`.

The panel asks for each photo on its Photo request sensor; Home Assistant's Tab5 Photos automation runs
photo_prepare.py, which posts the photo, prepared for the screen, to the panel (packages/photos.h). This module writes
the firmware's entities and binding (into dashboard-house.yaml), the numbers both sides use (dashboard-panes.h and the
script) and the Home Assistant package with the script.
"""
import json
import re
from pathlib import Path

from .entities import NODE
from .house import HOUSE, PHOTO_EVERY_S
from .ui import TAB5

PHOTOS = HOUSE.get('photos')
WIDTH, HEIGHT = TAB5.width, TAB5.height
PORT = 8766                  # where the panel takes uploads (the screenshot server is 8765)
MAX_BYTES = 1 << 20          # the largest upload it takes; a prepared photo is about 200 KB
EVERY_DEFAULT = PHOTOS.get('every_s', 30) if PHOTOS else 30
# The Tab M8's entities, under the same object ids (PanelDevice): the switch and the interval's choices.
SWITCH, SELECT, REQUEST = 'photo_screensaver', 'photo_interval', 'photo_request'
CHOICES = [(f'{s} s' if s < 60 else f'{s // 60} min', s) for s in PHOTO_EVERY_S]
REQUEST_ENTITY = f'sensor.{NODE}_{REQUEST}'
SCRIPT = 'tab5_photos.py'    # in Home Assistant's /config
SOURCE = Path(__file__).with_name('photo_prepare.py')


def header_lines():
    """The numbers the firmware shares with the widgets and the script, for dashboard-panes.h."""
    seconds = ', '.join(str(s) for _, s in CHOICES)
    return f'''inline constexpr int PHOTO_W = {WIDTH}, PHOTO_H = {HEIGHT};  // a prepared photo (photos.py)
inline constexpr int PHOTO_PORT = {PORT};
inline constexpr int PHOTO_MAX_BYTES = {MAX_BYTES};
inline constexpr int PHOTO_CHOICES = {len(CHOICES)};
inline constexpr int PHOTO_EVERY_S[PHOTO_CHOICES] = {{{seconds}}};  // the Photo interval's options, in order'''


def firmware():
    """(text sensor, switch, select, bind lines) for dashboard-house.yaml; None without photos."""
    if not PHOTOS:
        return None
    default = next(name for name, s in CHOICES if s == EVERY_DEFAULT)
    text = f'''  # The photo screensaver's request: the panel's address and a one-time code (packages/photos.h). Home
  # Assistant's Tab5 Photos automation answers it with a photo (generated/home-assistant/tab5-photos.yaml).
  - platform: template
    id: {REQUEST}
    name: Photo request
    icon: mdi:image-sync
    entity_category: diagnostic
    update_interval: never'''
    switch = f'''  # Photos from Home Assistant's media in place of the scene, as on the Android panels (the Status dialog's switch).
  - platform: template
    id: {SWITCH}
    name: Photo screensaver
    icon: mdi:image-multiple
    entity_category: config
    optimistic: true
    restore_mode: RESTORE_DEFAULT_OFF
    on_state:
      - lambda: tab5_photos::set_wanted(x);
      - script.execute: sync_status_controls'''
    select = f'''  # How long each photo shows; house.yaml photos.every_s before any choice.
  - platform: template
    id: {SELECT}
    name: Photo interval
    icon: mdi:timer-outline
    entity_category: config
    options: [{', '.join(f'"{name}"' for name, _ in CHOICES)}]
    initial_option: "{default}"
    optimistic: true
    restore_value: true
    on_value:
      - lambda: tab5_photos::set_every(tab5_layout::PHOTO_EVERY_S[i]);
      - script.execute: sync_status_controls'''
    bind = ['tab5_photos::bind(id(screensaver), id(photo_request),',
            '                  lv_obj_get_style_text_font(id(today_forecast_fs), LV_PART_MAIN),',
            '                  [] { lv_indev_wait_release(lv_indev_active()); id(leave_screensaver)->execute(); });',
            f'tab5_photos::set_wanted(id({SWITCH}).state);',
            f'if (auto i = id({SELECT}).active_index()) tab5_photos::set_every(tab5_layout::PHOTO_EVERY_S[*i]);']
    return text, switch, select, bind


def ha_package(notice):
    """The shell command and the automation that answer the panel's requests."""
    return f'''# {notice}
# Source: tools/dashboard/photos.py.
# The Tab5's photo screensaver (docs/adr/0001): when the panel asks on {REQUEST_ENTITY},
# {SCRIPT} prepares the next photo of {PHOTOS['folder']} for its screen and posts it to the panel.
# make import-ha installs this package and the script in /config; a new shell command loads only when Home Assistant
# restarts.
shell_command:
  tab5_photo: python3 /config/{SCRIPT} {{{{ request }}}}

automation:
  - id: tab5_photos
    alias: Tab5 Photos
    description: Prepare the next photo for the Tab5's photo screensaver and post it to the panel.
    mode: queued
    max: 2
    triggers:
      - trigger: state
        entity_id: {REQUEST_ENTITY}
        not_to: [unavailable, unknown]
    conditions:
      - condition: template
        value_template: "{{{{ trigger.to_state.state is match('^[0-9.]+:[0-9]+ [0-9a-f]{{32}}$') }}}}"
    actions:
      - action: shell_command.tab5_photo
        data:
          request: "{{{{ trigger.to_state.state }}}}"
        response_variable: result
        continue_on_error: true
      - if:
          - condition: template
            value_template: "{{{{ result is not defined or result.returncode | default(1) != 0 }}}}"
        then:
          - action: system_log.write
            data:
              logger: tab5_photos
              level: warning
              message: "Tab5 photo: {{{{ result.stderr | default('the shell command failed') if result is defined else 'the shell command failed' }}}}"
'''


def script(notice):
    """photo_prepare.py with this home's folder and the panel's numbers."""
    text = SOURCE.read_text()
    values = dict(FOLDER=json.dumps(PHOTOS['folder']), WIDTH=f'{WIDTH}, {HEIGHT}', MAX_BYTES=str(MAX_BYTES))
    for name, value in values.items():
        text, n = re.subn(rf'^({name}(?:, HEIGHT)? = )[^#\n]*?(\s*#|$)', lambda m: m[1] + value + m[2], text,
                          count=1, flags=re.M)
        assert n == 1, f'{SOURCE.name} has no {name} line'
    return f'# {notice}\n# Source: tools/dashboard/photo_prepare.py, through tools/dashboard/photos.py.\n' + text


def files(notice):
    if not PHOTOS:
        return {}
    return {'generated/home-assistant/tab5-photos.yaml': ha_package(notice),
            f'generated/home-assistant/{SCRIPT}': script(notice)}
