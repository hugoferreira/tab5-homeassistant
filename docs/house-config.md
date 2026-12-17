# House configuration

`house.yaml` at the repository root describes the home the panel shows: its panes, rooms and devices, and the Home Assistant entity behind each. `make generate` builds from it the pane layouts, the firmware for the listed devices and the Home Assistant automation, so a plug, room or sensor is added or removed in one place. [`house.example.yaml`](../house.example.yaml) is a smaller home to start from; `TAB5_HOUSE=<file> make generate` builds from another file.

`tools/dashboard/house.py` checks the file before anything is generated and stops at the first problem, naming the key: an unknown key, an entity of the wrong domain, an icon with no picture, a plan coordinate that names no grid line, or more items than a pane has room for.

## What it generates

| File | From |
| --- | --- |
| `generated/packages/panes/*.yaml` | Pane titles, names, counts, icons and the floor plan |
| `generated/packages/dashboard-entities.yaml` | Every entity, as `${dashboard_entity.<key>}` substitutions |
| `generated/packages/dashboard-house.yaml` | The listed devices' Home Assistant sensors, the panel's command event types, the `panel_contacts` action and `bind_panes` |
| `generated/home-assistant/tab5-dashboard.yaml` | The automation's trigger lists, plug map and device routing |
| `generated/home-assistant/tab5-sensors.yaml` | The rounded copies of the room, energy and plug sensors that the panel reads (below) |
| `generated/home-assistant/tab5-tube.yaml` | With a Tube pane: the TfL request and the automation that sends the panel its trains |
| `generated/home-assistant/tab5-journeys.yaml` | With a Journeys pane: the TfL and Waze requests and the automation that sends the panel each person's routes |

The panel reads the rooms' temperature, humidity and air quality, the energy meter and the plugs' power through `sensor.tab5_<key>`, template sensors in `generated/home-assistant/tab5-sensors.yaml` that copy each `house.yaml` entity rounded (`ROUNDING` in `tools/dashboard/entities.py`): temperature and PM2.5 to 0.1, humidity to 1, energy and cost to 0.01, as the panel shows them; CO₂ to 25 ppm and plug power to 2 W, since those drift by a few units between readings and whole watts saved nothing. Home Assistant sends the panel a state only when it changes, and some of these sensors report every few seconds in hundredths: measured on 15 December 2026, the raw CO₂, server plug and energy sensors alone sent about 250 updates an hour. Install the package (`make import-ha`) before flashing a panel that reads it, or those values show `--`. The automation still reads the source entities.

An energy meter's entity ID holds the meter's serial number and its supply number (MPAN), so today's energy and cost sensors are not in `house.yaml`: Home Assistant's `secrets.yaml` names them, and the package copies them to `sensor.tab5_grid_energy` and `sensor.tab5_grid_cost` (`entities.SECRET_SOURCES`). Since `!secret` stands only for a whole value, never part of a template, those two copies are trigger-based: they update when either source changes, when Home Assistant starts and when templates reload. `tests/test_house.py` fails if `house.yaml` or a generated file holds an entity ID with a run of ten or more digits.

```yaml
tab5_grid_energy: sensor.<meter>_current_accumulative_consumption
tab5_grid_cost: sensor.<meter>_current_accumulative_cost
```

The logic for listed devices is generic. The Power rows and plug taps are [`power_logic.py`](../tools/logic/power_logic.py); presence, the Home banner and the Doors & Alerts chips and plan markers are [`alerts_logic.py`](../tools/logic/alerts_logic.py), both shared with the Tab M8 and reading the devices from this file. Air quality's readings and grades are [`comfort_logic.py`](../tools/logic/comfort_logic.py). [`packages/panes.h`](../packages/panes.h) applies all three. `bind_panes` hands it its widgets at boot; like the Home scene, it ignores calls until then.

## Keys

A `key` names an item in IDs, entity substitutions and panel commands: lower-case letters, digits and `_`. `id`, where given, replaces the key in widget IDs only. `icon` names a mask picture, `images/mask_<icon>.png`.

| Key | Holds | Limits |
| --- | --- | --- |
| `panes` | `kind` and `title` of each pane, in swipe order: `home`, `forecast`, `lights`, `air`, `power`, `alerts`, `tube`, `journeys` | `home` first; any of the others, each at most once, in any order. The idle rotation alternates Home with Forecast when there is one |
| `weather` | The `weather.` entity for Home's hero and Forecast | |
| `timezone` | The clock's time zone (an IANA name, such as `Europe/London`): the clock, the festivities' dates and the sleep schedule | Optional; `Europe/London` when left out |
| `home.room` | The room on Home's temperature card (a key in `rooms`) | Its tiles are `lights.main` and the purifier |
| `home.temperature` | The room card's arc, °C: `cold`, `ok` and `hot` (default 20, 25 and 30). The arc runs from as far below `cold` as `ok` is above it, up to `hot`: blue up to `cold`, then to orange at `ok` and red at `hot` (`comfort_logic.temperature_arc`) | Optional; rising |
| `home.wake` | Presence sensors (keys in `alerts.presence`) whose change from clear to occupied wakes the Tab M8's screen (its **Wake on presence** setting) | Optional; none when left out, and the setting is hidden |
| `android_panels` | The Android panels (the [Tab M8 repository](../../tab%20m8/panel/README.md)'s app), one ESPHome device each, built for each with `panel/build.sh <key>`: `key` (the build's name for it: `m8`, `portal`), `node` (its node name, `tab-m8`), `name` (as Home Assistant shows it), `entity_prefix`, the start Home Assistant gives its entity ids (from the device's area and name: `living_room_tab_m8`), `board` (`tb300fu`) and `model` (ESPHome's project name, `maker.model`: `Lenovo.Tab M8`). Keys, nodes and prefixes are each one panel's. The Tube and Journeys automations watch every panel's Pane and Journey Directions sensors (`sensor.<entity_prefix>_pane`, `sensor.<entity_prefix>_journey_directions`): either running a pane keeps it polled, and off the Tab5 the cards face the way the first panel showing Journeys asks. A panel's build takes its identity and those object ids from here. Renaming a device in Home Assistant changes its prefix | Optional; without it the automations serve the Tab5 alone, and no Android panel can be built |
| `photos` | The photo screensaver on every panel (Status → Photo screensaver): `folder`, a folder of Home Assistant's media, starting with its `media_dirs` key (`local/Photos`; a NAS's share added under Settings → System → Storage as media is mounted under `/media`, which `media_dirs` must list: `nas: /media` gives `nas/<share name>/...`), and `every_s`, each panel's default for how long a photo shows: one of the choices the panels offer in Status and Home Assistant, 10, 30, 60 or 300 (default 30). The Android panels list it and download its photos through Home Assistant's media source, with their own Home Assistant token. For the Tab5, `make generate` writes `generated/home-assistant/tab5-photos.yaml` (the Tab5 Photos automation and `shell_command.tab5_photo`) and `tab5_photos.py`, which prepares each photo for the screen in Home Assistant and posts it to the panel ([ADR 1](adr/0001-show-photos-prepared-by-home-assistant.md)); the firmware gains the Photo screensaver switch, the Photo interval select and the Photo request sensor | Optional; without it the switch is hidden |
| `lights.main` | The large control: `key`, `name`, `entity`. Its key names the commands (`tv_lights_50`) | Brightness 25–100 % and three white tones (`entities.py`) |
| `lights.others` | On/off rows under "Other lights": `key`, `name`, `entity` | 0 to 2 |
| `lights.media` | `name` and `entity` of the media player with the play button | |
| `purifier` | `name` (Home tile), `caption` (Air & Comfort card), `entity` (a `fan.`) | Off, low, medium, high |
| `rooms` | Air & Comfort cards: `key`, `name`, `icon`, `temperature`, `humidity`, optional `quality` | 1 to 4; `quality.key` is `pm` (PM2.5) or `co2`; `quality.chart: false` shows the reading without its 24-hour chart under the card |
| `power` | `currency` and `plugs`. Today's energy and cost sensors are named in Home Assistant's `secrets.yaml` (below) | |
| `power.plugs` | Rows: `key`, `name`, `icon`, `power` (its power sensor), optional `locked` | 1 to 5; at most one locked |
| `alerts.presence` | `key`, `name`, `entity` (a `binary_sensor.`), optional `plan` | |
| `alerts.contacts` | Doors and windows: `key`, `name`, `entity`, optional `banner`, `plan` | |
| `alerts.leaks` | `key`, `name`, `entity`, optional `banner`, `offline`, `plan` | |
| `alerts.batteries` | `key`, `name`, `entity` (a `sensor.` in %), optional `low` (default 20) and `banner` | |
| `alerts.floorplan` | The floor plan; leave it out for a list alone | |
| `scene` | When Yoshi goes to bed and gets up on the Home scene: `bedtime` and `wake` (`'HH:MM'`, quoted; default `'22:00'` and `'07:00'`). Birthdays and anniversaries are in `secrets.yaml` ([Festivities](festivities.md#the-households-celebrations)) | Optional |
| `tube` | The Tube pane: `lines`, `stops`, `cards`, `map`, optional `when` | Only with a `tube` pane; 1 to 8 cards |
| `journeys` | The Journeys pane: `people`, optional `when`, `home_after`, `lines` | Only with a `journeys` pane; 1 to 3 people, as many as fit 520 px |

The Doors & Alerts list holds about nine items with all three headings; the generator stops if it would overflow.

Each plug is switched through the `switch.` entity on the same device as its power sensor; the automation finds it, so only the power sensor is mapped. The switch named after the sensor (`sensor.x_power` → `switch.x` or `switch.x_switch`) is taken, else the device's only switch; a device with several switches none of which is so named shows no switch (`entities.PLUG_STRICT`), rather than risk a child lock or an indicator.

### The Home banner

The banner shows one sentence, the most pressing first: a leak (`banner`, default "Water detected: <name>"), then an open door or window that has a `banner`, then a battery at or below `low` (default "<name> battery low"), then an offline leak sensor (`offline`, default "<name> leak detector offline"). A contact without `banner` never shows there. The same lists set Yoshi's pose: any leak, any contact with a banner open, anyone present.

### The floor plan

Coordinates are pixels of the plan it was traced from (`images/floorplan-source.jpg` for this flat), multiplied by `scale` onto the card. `columns` and `rows` name grid lines so that neighbouring rooms share edges; any coordinate can be a number or such a name, and the smallest column and row are the plan's top-left corner.

- `rooms`, back to front: `box` [west, north, east, south], optional `name`, `key`, `look` (`quiet`, `room`, `inset`, `outdoor`), `label` ([x, y] from the top left, or `bottom`) and `glyph` (`images/glyph_<glyph>.png`). A room that a presence item names in `plan.room` lights up while occupied.
- `fixtures`: boxes drawn in the room colour (a kitchen counter).
- `doors`: [x1, y1, x2, y2] of doors without a sensor, drawn closed.
- On items: presence `plan: {room, at: [x, y]}` (the badge); contact `plan: {walls: [[x1, y1, x2, y2], …], swing: {hinge, leaf, arc}}` (bars on the walls, and for a door the leaf drawn open with its arc's start and end angles); leak `plan: {at: [x, y]}`.

### Tube

The Tube pane shows TfL's live arrivals at the stops listed here, on a schematic drawn from `map`. Its logic is [`tube_logic.py`](../tools/logic/tube_logic.py), shared with the Tab M8, which reads the lines, stops, cards and map from here; [`packages/tube.h`](../packages/tube.h) applies it to the widgets `bind_panes` hands it at boot.

- `lines`: `key` is TfL's line id (`central`, `elizabeth`, `dlr`, `london-overground`...), `name`, `colour`, `axis` (`WE` or `NS`: the two directions a card's switch offers), optional `twin` (drawn as twin bars, as TfL's map draws the DLR and the Overground) and `directions`. A train's direction comes from its platform's name ("Westbound - Platform 3"); where the name carries none, `directions: {inbound: W, outbound: E}` says which way TfL's `inbound` and `outbound` run at your stops.
- `stops`: `key`, `name` (as on the map), optional `short` (on the card), `naptan` (TfL's stop ID for the mode), `lines` it serves, and `walk` (minutes from home, or 0 to hide the walking hint). At a terminus, `ends` sets the only departure direction, such as `{jubilee: W}`.
- `departure_board` selects TfL's rail departure board for a single-line stop. Its `destinations` maps destination NaPTAN IDs to a direction. Its `platforms` supplies a direction for other destinations when TfL names the platform. Stratford's Elizabeth line board uses both because the arrivals feed labels trains in both directions as outbound.
- `journeys` maps a terminating Underground line to its next stop's NaPTAN ID. The package asks TfL's Journey Planner for direct trips on that line, labels those departures `(plan)`, and uses the live incoming trains only for map markers. The planner's times use Europe/London. Stratford's Jubilee line uses West Ham as the next stop.
- `cards`: `line`, `stop` and `direction` of each card, in swipe order. On the panel a card's stop cycles through the stops that serve its line, and its direction turns round; neither is kept across a restart.
- `map`, in the pixels of the map card (776 × 520): `areas` (soft discs behind the interchanges: `at`, `r`, `shade` neutral or sage), `lines` (back to front: a `path` of [x, y] points and the `stations` on it, each `at` a point on the path, with an optional `tick` direction [dx, dy] and `label` [x, y, left|centre|right], y the text's top; `notes` are extra labels [text, x, y, align]) and `interchanges` (drawn over the lines: `box` [x, y, w, h] or `circle` [x, y, r], `label`, `main` for a bold name).

The map places trains from TfL's `currentLocation`. “Between X and Y” places a train halfway between two mapped stations, and “At Platform” places it at the destination stop. A train needs a usable position within the schematic to get a marker. The Elizabeth and DLR feeds used here supply times for the cards and leave their positions blank.

`generated/home-assistant/tab5-tube.yaml` polls every 30 seconds while **Tube Shown** is on and `when` allows it. Each update carries up to four rows per stop, line and direction. Times are computed from TfL's timestamps so a cached response cannot reset the countdown. The package sends the responding feeds during a partial outage and lets the panel's previous update age if all requests fail. Set Home Assistant's time zone to Europe/London when using `journeys`.

Run the Python feed script from the repository root to inspect a live payload, capture a response set or replay one. The unit tests run without a device, Home Assistant, or network access.

```sh
python3 -m tools.dashboard.tfl_feed --capture /tmp/tab5-tfl.json
python3 -m tools.dashboard.tfl_feed --replay tests/fixtures/tfl-stratford.json
python3 -m unittest discover -s tests -v
```

The generated automation can also be replayed through a disposable Home Assistant Core container. The script supplies a local HTTP fixture and records the ESPHome action for comparison with the Python output.

```sh
docker run --rm -v "$PWD:/repo:ro" -w /repo -e PYTHONPATH=/repo \
  --entrypoint python ghcr.io/home-assistant/home-assistant:2026.12.2 tests/verify_tfl_automation.py
```

### Journeys

The Journeys pane shows one card per person with their ways to work, or home, if they left now. Its logic is [`journeys_logic.py`](../tools/logic/journeys_logic.py), shared with the Tab M8, which reads the people and lines from here; [`packages/journeys.h`](../packages/journeys.h) applies it to the widgets `bind_panes` hands it at boot.

- `people`: `key`, `name` (the card's title; its first letter fills the round badge) and either `transit` or `drive`.
  - `transit`: rows for the quickest different ways, ways told apart by the lines they ride in order. `routes` (1 to 3, default 3): how many rows. Optional `via` (0 to 3, default 0): how many stops, listed in the person's secret (below), that bring in ways TfL's own few fastest trips leave out; those are often two of them the same way at different times. Home Assistant asks TfL's Journey Planner for the fastest trips by Tube, DLR, Elizabeth line, Overground and National Rail, and once more through each `via` stop; the panel shows the soonest arrival of each way, soonest first, with its walks, waits and rides. A row is named by its lines (`DLR + District`); under it is when and where it leaves (`08:21 from Stratford International`), or, when one of its lines is not running a good service, that line's status, in red.
  - `drive`: one row, a block per stretch of road. `stretches` (1 to 8): how many, listed in the person's secret (below). The first stretch starts at home (`zone.home`) and the last ends at work. Home Assistant asks Waze for each stretch twice, with live traffic and without, and the panel colours each block by the ratio: up to 1.15 as usual (green), up to 1.5 slow (amber), above that queueing (red). It also asks for the whole drive with live traffic: Waze's stretches add up to more than its whole drive, since each request starts and ends at a point where the drive does not stop (on one drive, 99 minutes against 64). Every stretch's times are scaled by the whole drive's over their sum, so the blocks add up to the whole drive and keep their traffic colours; without the whole drive's answer they are shown as Waze gave them.
- `home_after`: the time of day (`'HH:MM'`, quoted; default `'12:00'`) from which the cards show the way home. Tapping a card's switch overrides it until the next `home_after` or midnight.
- `lines`: lines a route can take that `tube.lines` doesn't list: `key` (TfL's line id), `name` and `colour`. A line in neither is drawn grey under TfL's own name.
- `when`: as for the Tube, poll only while this entity is on, home or above 0.

Each card's height depends on its rows: 90 px plus 76 a row, cards 20 px apart, in 520 px. The generator stops if they don't fit.

Where people work and how they get there stay out of this repository, which is public. Home Assistant's `secrets.yaml` holds one entry per person, read by the generated package; `tests/test_house.py` fails if `house.yaml` or a generated file holds a coordinate.

```yaml
tab5_journey_ana:                    # transit, via: 1
  place: Example Ltd                 # "to Example Ltd" and "home from Example Ltd"
  address: 1 Example Street          # passed to the panels, not shown: the cards name only the place
  at: "51.5080,-0.1281"              # latitude,longitude, where the trip ends
  via: [940GZZLUBNK]                 # NaPTAN IDs (TfL's /StopPoint/Search/{name}), as many as house.yaml's via
tab5_journey_rui:                    # drive, stretches: 3
  place: Example Ltd
  address: 1 Example Street
  at: "51.5080,-0.1281"
  drive:                             # as many as house.yaml's stretches, home first
    - {name: A12, at: "51.5200,-0.1000"}   # shown under its block; a road number at its start also names the row
    - {name: M11, at: "51.5300,-0.0900"}   # `at`: where the stretch ends, on the road; the last ends at work
    - {name: Town}
```

`generated/home-assistant/tab5-journeys.yaml` holds two automations, each sending the panel only its own people's rows, while **Journeys Shown** is on and `when` allows it. The panel reports **Journeys Shown** (like **Tube Shown**) from boot, so Home Assistant never holds it unknown, which would stop the polls until the pane next showed. Both ask only for the direction each card shows (the panel publishes them as **Journey Directions**, `W` or `H` in `people` order) and run again when it changes.

- **Tab5 Journeys** asks TfL for the transit trips every 2 minutes: one search per person and one per `via` stop.
- **Tab5 Journeys drive** asks Waze, once per stretch and once for the whole drive (each request's ends go through the package's two `input_text` helpers, since a template that renders `lat,lon` reaches Waze as a pair of numbers, which it refuses), at most every `DRIVE_EVERY` minutes (`journeys.py`: 18 for six stretches and the whole drive) for each way a card faces. Home Assistant's Waze integration assumes about 100 route requests per 2 hours from one address, shared with its own Waze sensors; the drives' times now take about 47 of them while the pane shows. The last complete answer for each person and direction is kept in **Tab5 journeys drive times** (`sensor.tab5_journeys_drive_times`) with when it was asked: opening the pane on either panel, or turning a card round, sends the kept times at once when they are younger than `DRIVE_EVERY - 1` minutes, and asks Waze otherwise. A poll asks only when they are older. The usual times (Waze without live traffic) are asked both ways at most every 3 hours and kept in **Tab5 journeys usual times** (`sensor.tab5_journeys_usual_times`), which survives restarts. A refresh that misses a stretch isn't kept, so it is tried again next poll.

Drives need the [Waze Travel Time](https://www.home-assistant.io/integrations/waze_travel_time) integration set up once, for its `waze_travel_time.get_travel_times` action. Setting it up makes a route sensor that polls on its own; turn off its polling (the entry's system options) unless it is a route you want, so the quota stays with the pane. `make import-ha` installs the generated file in Home Assistant's `packages` folder and includes it, once the secrets are in place; the first time a package brings a `template:` section to a Home Assistant without one, it asks for a restart.

A request that fails leaves its row out, and a card that gets no update keeps its previous rows. The header turns into **No update for N min** when a card has gone three polls and a minute without one: 7 minutes for transit, 55 for a drive at 18. A drive's kept times sent again count as new on the panel, so its header can read up to `DRIVE_EVERY - 1` minutes young. A transit row's arrival time counts from its update, since the trip is timetabled; a drive's from now.

TfL does not say how many minutes a delay adds, so a route on a line with trouble shows the line's worst status in its note (in the alert colour) rather than an amber delay block. **Good Service**, **No Issues** and **Information** are not trouble.

Run the Python conversion from the repository root to see what the panel would receive for a live TfL reply (transit only; Waze is reached through Home Assistant), or replay a capture:

```sh
python3 -m tools.dashboard.journey_feed --home 51.53,-0.12 --work mafalda=51.50,-0.13 --via mafalda=940GZZLUBNK --capture /tmp/journeys.json
python3 -m tools.dashboard.journey_feed --replay tests/fixtures/journeys.json
```

`tests/test_home_assistant.py` checks that each automation's template gives the same arrays as the Python conversion, and the Waze throttle and the kept usual times. `tests/fixtures/journeys.json` is hand-made in the shape of TfL's and Waze's replies.

## Not covered yet

- A pane left out keeps its section in `house.yaml`: Home still shows the main light, purifier and alerts from it. A home without a purifier or a media player still gets their controls on Home.
- Text is English, and dates are formatted the English way, whatever the time zone.
- Layouts are for the Tab5's 1280 × 720 screen.
- A new kind of air-quality reading needs its format in `house.py` (`QUALITY`) and its grades in `panes.h`.
