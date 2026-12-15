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
| `home-assistant/tab5-tube.yaml` | With a Tube pane: the TfL request and the automation that sends the panel its trains |

The firmware's logic for listed devices is hand-written and generic, in [`packages/panes.h`](../packages/panes.h): the Power rows and plug taps, presence, the Home banner, the Doors & Alerts chips and plan markers, and the air-quality grades. `bind_panes` hands it its lists at boot; like the Home scene, it ignores calls until then.

## Keys

A `key` names an item in IDs, entity substitutions and panel commands: lower-case letters, digits and `_`. `id`, where given, replaces the key in widget IDs only. `icon` names a mask picture, `images/mask_<icon>.png`.

| Key | Holds | Limits |
| --- | --- | --- |
| `panes` | `kind` and `title` of each pane, in swipe order: `home`, `forecast`, `lights`, `air`, `power`, `alerts`, `tube` | `home` first; any of the others, each at most once, in any order. The idle rotation alternates Home with Forecast when there is one |
| `weather` | The `weather.` entity for Home's hero and Forecast | |
| `timezone` | The clock's time zone (an IANA name, such as `Europe/London`): the clock, the festivities' dates and the sleep schedule | Optional; `Europe/London` when left out |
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
| `scene` | When Yoshi goes to bed and gets up on the Home scene: `bedtime` and `wake` (`'HH:MM'`, quoted; default `'22:00'` and `'07:00'`). Birthdays and anniversaries are in `secrets.yaml` ([Festivities](festivities.md#the-households-celebrations)) | Optional |
| `tube` | The Tube pane: `lines`, `stops`, `cards`, `map`, optional `when` | Only with a `tube` pane; 1 to 8 cards |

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

### Tube

The Tube pane shows TfL's live arrivals at the stops listed here, on a schematic drawn from `map`. Its logic is [`packages/tube.h`](../packages/tube.h); `bind_panes` hands it the lines, stops and cards at boot.

- `lines`: `key` is TfL's line id (`central`, `elizabeth`, `dlr`, `london-overground`...), `name`, `colour`, `axis` (`WE` or `NS`: the two directions a card's switch offers), optional `twin` (drawn as twin bars, as TfL's map draws the DLR and the Overground) and `directions`. A train's direction comes from its platform's name ("Westbound - Platform 3"); where the name carries none, `directions: {inbound: W, outbound: E}` says which way TfL's `inbound` and `outbound` run at your stops.
- `stops`: `key`, `name` (as on the map), optional `short` (on the card), `naptan` (TfL's stop id: one per mode, so Stratford is `940GZZLUSTD` for the Underground, `910GSTFD` for the Elizabeth line), `lines` it serves, `walk` (minutes from home; 0 for no "Leave in" hint) and `ends`: at a stop where a line starts, the one direction it runs (`{jubilee: W}`). Trains that end at the stop are left out.
- `cards`: `line`, `stop` and `direction` of each card, in swipe order. On the panel a card's stop cycles through the stops that serve its line, and its direction turns round; neither is kept across a restart.
- `map`, in the pixels of the map card (776 × 520): `areas` (soft discs behind the interchanges: `at`, `r`, `shade` neutral or sage), `lines` (back to front: a `path` of [x, y] points and the `stations` on it, each `at` a point on the path, with an optional `tick` direction [dx, dy] and `label` [x, y, left|centre|right], y the text's top; `notes` are extra labels [text, x, y, align]) and `interchanges` (drawn over the lines: `box` [x, y, w, h] or `circle` [x, y, r], `label`, `main` for a bold name).

A train is placed from TfL's `currentLocation`: "At X" at X, "Between X and Y" half way, "Left X" just past X towards the stop, "At Platform" at the stop. Station names are matched without case, the longest first; a train at a station not on the map is listed on its card but not drawn. Each train's arrow points along the path towards its stop, or, at the stop, the way its direction runs.

`home-assistant/tab5-tube.yaml` is a Home Assistant package: a `rest_command` that asks TfL's `Line/{lines}/Arrivals/{stop}` (no key needed for this much use) and an automation that, while the panel's **Tube Shown** sensor is on and `when` (a zone above 0, or an entity that is on or home) allows, asks for each stop every 30 seconds and sends the panel as many trains per stop, line and direction as a card has rows (four). Put it in Home Assistant's packages folder, or copy its two parts into your configuration.

## Not covered yet

- A pane left out keeps its section in `house.yaml`: Home still shows the main light, purifier and alerts from it. A home without a purifier or a media player still gets their controls on Home.
- Text is English, and dates are formatted the English way, whatever the time zone.
- TfL's arrivals for the Elizabeth line and the DLR have not been checked against these settings: their platform names may carry no direction, so `directions` may need adjusting from live data.
- Layouts are for the Tab5's 1280 × 720 screen.
- A new kind of air-quality reading needs its format in `house.py` (`QUALITY`) and its grades in `panes.h`.
