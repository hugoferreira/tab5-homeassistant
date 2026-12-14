# House configuration

`house.yaml` at the repository root describes the home the panel shows: its panes, rooms and devices, and the Home Assistant entity behind each. `make generate` builds from it the pane layouts, the firmware for the listed devices and the Home Assistant automation, so a plug, room or sensor is added or removed in one place. [`house.example.yaml`](../house.example.yaml) is a smaller home to start from; `TAB5_HOUSE=<file> make generate` builds from another file.

`tools/dashboard/house.py` checks the file before anything is generated and stops at the first problem, naming the key: an unknown key, an entity of the wrong domain, an icon with no picture, a plan coordinate that names no grid line, or more items than a pane has room for.

## What it generates

| File | From |
| --- | --- |
| `packages/panes/*.yaml` | Pane titles, names, counts, icons and the floor plan |
| `packages/dashboard-entities.yaml` | Every entity, as `${dashboard_entity.<key>}` substitutions |
| `packages/dashboard-house.yaml` | The listed devices' Home Assistant sensors, the panel's command event types, the `panel_contacts` action and `bind_panes` |
| `home-assistant/tab5-dashboard.yaml` | The automation's trigger lists, plug map and device routing |

The firmware's logic for listed devices is hand-written and generic, in [`packages/panes.h`](../packages/panes.h): the Power rows and plug taps, presence, the Home banner, the Doors & Alerts chips and plan markers, and the air-quality grades. `bind_panes` hands it its lists at boot; like the Home scene, it ignores calls until then.

## Keys

A `key` names an item in IDs, entity substitutions and panel commands: lower-case letters, digits and `_`. `id`, where given, replaces the key in widget IDs only. `icon` names a mask picture, `images/mask_<icon>.png`.

| Key | Holds | Limits |
| --- | --- | --- |
| `panes` | `kind` and `title` of each pane, in swipe order | All six kinds, in the order home, forecast, lights, air, power, alerts (the idle rotation and Home's links assume it) |
| `weather` | The `weather.` entity for Home's hero and Forecast | |
| `home.room` | The room on Home's temperature card (a key in `rooms`) | Its tiles are `lights.main` and the purifier |
| `lights.main` | The large control: `key`, `name`, `entity`. Its key names the commands (`tv_lights_50`) | Brightness 25–100 % and three white tones (`entities.py`) |
| `lights.others` | On/off rows under "Other lights": `key`, `name`, `entity` | 0 to 2 |
| `lights.media` | `name` and `entity` of the media player with the play button | |
| `purifier` | `name` (Home tile), `caption` (Air & Comfort card), `entity` (a `fan.`) | Off, low, medium, high |
| `rooms` | Air & Comfort cards: `key`, `name`, `icon`, `temperature`, `humidity`, optional `quality` | 1 to 4; `quality.key` is `pm` (PM2.5) or `co2` |
| `power` | `energy` and `cost` sensors for today, `currency`, and `plugs` | |
| `power.plugs` | Rows: `key`, `name`, `icon`, `power` (its power sensor), optional `locked` | 1 to 5; at most one locked |
| `alerts.presence` | `key`, `name`, `entity` (a `binary_sensor.`), optional `plan` | |
| `alerts.contacts` | Doors and windows: `key`, `name`, `entity`, optional `banner`, `plan` | |
| `alerts.leaks` | `key`, `name`, `entity`, optional `banner`, `offline`, `plan` | |
| `alerts.batteries` | `key`, `name`, `entity` (a `sensor.` in %), optional `low` (default 20) and `banner` | |
| `alerts.floorplan` | The floor plan; leave it out for a list alone | |

The Doors & Alerts list holds about nine items with all three headings; the generator stops if it would overflow.

Each plug is switched through the `switch.` entity on the same device as its power sensor; the automation finds it, so only the power sensor is mapped.

### The Home banner

The banner shows one sentence, the most pressing first: a leak (`banner`, default "Water detected: <name>"), then an open door or window that has a `banner`, then a battery at or below `low` (default "<name> battery low"), then an offline leak sensor (`offline`, default "<name> leak detector offline"). A contact without `banner` never shows there. The same lists set Yoshi's pose: any leak, any contact with a banner open, anyone present.

### The floor plan

Coordinates are pixels of the plan it was traced from (`images/floorplan-source.jpg` for this flat), multiplied by `scale` onto the card. `columns` and `rows` name grid lines so that neighbouring rooms share edges; any coordinate can be a number or such a name, and the smallest column and row are the plan's top-left corner.

- `rooms`, back to front: `box` [west, north, east, south], optional `name`, `key`, `look` (`quiet`, `room`, `inset`, `outdoor`), `label` ([x, y] from the top left, or `bottom`) and `glyph` (`images/glyph_<glyph>.png`). A room that a presence item names in `plan.room` lights up while occupied.
- `fixtures`: boxes drawn in the room colour (a kitchen counter).
- `doors`: [x1, y1, x2, y2] of doors without a sensor, drawn closed.
- On items: presence `plan: {room, at: [x, y]}` (the badge); contact `plan: {walls: [[x1, y1, x2, y2], …], swing: {hinge, leaf, arc}}` (bars on the walls, and for a door the leaf drawn open with its arc's start and end angles); leak `plan: {at: [x, y]}`.

## Not covered yet

- Panes cannot be left out or reordered; a home without a purifier or a media player still gets their controls.
- Layouts are for the Tab5's 1280 × 720 screen.
- A new kind of air-quality reading needs its format in `house.py` (`QUALITY`) and its grades in `panes.h`.
