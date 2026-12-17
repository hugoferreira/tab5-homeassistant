# Tab5 ESPHome

ESPHome firmware for the M5Stack Tab5 with a Home Assistant touchscreen panel. It shows live weather, room conditions, power readings, and alerts, and controls lights, the purifier, and TV playback. It also exposes the display backlight, battery voltage and current, charging status, and Wi-Fi signal through the encrypted ESPHome API.

| Document | What it covers |
| --- | --- |
| [Home scene](docs/home-scene.md) | The illustrated hero on Home: its layers, the weather in the sky, night, Yoshi's animations, and the screensaver |
| [Festivities](docs/festivities.md) | Christmas lights and the six other festivities the scene celebrates |
| [Design language](docs/design-language.md) | Layout, colour roles, typography and touch controls |
| [Performance](docs/performance.md) | How the display path is built for speed, and what the CPU spends its time on |
| [Debugging](docs/debugging.md) | Screenshots, debug actions, CPU profiling and the device scripts |
| [Developer notes](docs/developer-notes.md) | How the pieces fit, pitfalls met so far, and decisions with their measurements |
| [Tab5 hardware](docs/tab5.md) | The rest of the board |

## Panes

The panel has up to eight panes in a loop, as `house.yaml` lists them: Home always, then any of Forecast, Lights & TV, Air & Comfort, Power, Doors & Alerts, **Tube** (for a home that lists its stations) and **Journeys** (for a home that lists its commutes). Swipe left for the next pane and right for the previous one; the dots at the bottom show the position. Every pane has a light and a dark theme. **Theme** in the Status dialog sets Light, Dark or Auto, which follows sunset and sunrise. Ten minutes after the last touch the panel shows **Home**, then alternates **Home** and **Forecast** (when there is one) every five minutes until it is touched again, or until the screensaver starts; the **Idle rotation** switch in Home Assistant turns this off. The screenshots below were captured from the Tab5 itself with live data, by `make screens` ([Debugging](docs/debugging.md#device-scripts)).

### 1. Home

<table>
<tr><th>Light</th><th>Dark</th></tr>
<tr>
<td><img src="docs/screens/1-home-light.png" alt="home pane, light theme" width="420"></td>
<td><img src="docs/screens/1-home-dark.png" alt="home pane, dark theme" width="420"></td>
</tr>
</table>

The hero card shows the time, the outside temperature, the current condition and today's high, low and rain outlook over an illustrated scene: a house in a valley with Yoshi, our golden retriever, by the door; now and then he plays, rolls in the grass, chases butterflies, his tail or a squirrel, or pounces on a toy ([what he does, and when](generated/docs/yoshi-behaviour.md)). The scene follows the sun, the weather, the house's sensors and the calendar; see [Home scene](docs/home-scene.md) and [Festivities](docs/festivities.md). The cards on the right show the living-room temperature and humidity, the TV lights and the purifier; tap a card to switch it. The strip at the bottom shows the most urgent alert. **Status** opens the tablet readings (Wi-Fi, battery, charging), the three screen brightness levels (in use, idle by day, at night) and the theme choice. **Online** shows the Home Assistant connection.

### 2. Forecast

<table>
<tr><th>Light</th><th>Dark</th></tr>
<tr>
<td><img src="docs/screens/2-forecast-light.png" alt="forecast pane, light theme" width="420"></td>
<td><img src="docs/screens/2-forecast-dark.png" alt="forecast pane, dark theme" width="420"></td>
</tr>
</table>

The left card shows the current temperature and condition and today's high and low. Below them, a compass points from where the wind blows, with its speed in the middle and the gusts (or its direction) underneath, and the sun's height through the day is drawn as a curve, bright above the horizon, with a dot at the time now, the next sunrise or sunset above it and the other one below. Two one-line tiles give today's rain and the humidity. The top right card shows the next 12 hours with an icon, temperature and rain amount per hour. The bottom card shows the coming days with rain totals and a temperature range bar; today's bar marks the current temperature. **Updated** shows when Home Assistant last sent the forecast.

### 3. Lights & TV

<table>
<tr><th>Light</th><th>Dark</th></tr>
<tr>
<td><img src="docs/screens/3-lights-light.png" alt="lights pane, light theme" width="420"></td>
<td><img src="docs/screens/3-lights-dark.png" alt="lights pane, dark theme" width="420"></td>
</tr>
</table>

The TV lights card switches the group and sets the brightness (25–100 %) and white tone (warm, neutral, cool). Buttons are disabled while a light is unavailable. **Other lights** switches the TV and office shelves. The Family Room TV card shows the TV state and plays or pauses it.

### 4. Air & Comfort

<table>
<tr><th>Light</th><th>Dark</th></tr>
<tr>
<td><img src="docs/screens/4-air-light.png" alt="air pane, light theme" width="420"></td>
<td><img src="docs/screens/4-air-dark.png" alt="air pane, dark theme" width="420"></td>
</tr>
</table>

One card per room shows the temperature and humidity, with PM2.5 for the living room and CO₂ for the office. The chips grade the air quality: PM2.5 uses the EPA 2024 bands (Clean up to 9 µg/m³, Moderate up to 35.4, then Poor) and CO₂ uses Good below 800 ppm, Fair below 1000, Stuffy below 1500, then Poor. Under each room with a sensor, its air over the last 24 hours: a bar for each hour's mean, scaled to the day's peak but never below the clean or fair limit, so a clean day stays low, and the peak graded as the card's reading. Home Assistant's long-term statistics give the hourly means; the Tab5 Dashboard automation sends them with the forecast (`panel_air`), and the Tab M8 asks for them itself. The purifier card, in the last column, sets the fan to Off, Low, Medium or High.

### 5. Power

<table>
<tr><th>Light</th><th>Dark</th></tr>
<tr>
<td><img src="docs/screens/5-power-light.png" alt="power pane, light theme" width="420"></td>
<td><img src="docs/screens/5-power-dark.png" alt="power pane, dark theme" width="420"></td>
</tr>
</table>

The left card shows today's grid energy and its cost. The right card lists each smart plug with its live power and a bar relative to the largest load. Tap a device icon to switch its plug on or off; a plug that is off shows **Off**. The **Server** plug is locked, shown by the lock badge: a single tap shows a hint, and a double tap opens a confirmation dialog in which **Cancel** is the default.

### 6. Doors & Alerts

<table>
<tr><th>Light</th><th>Dark</th></tr>
<tr>
<td><img src="docs/screens/6-alerts-light.png" alt="alerts pane, light theme" width="420"></td>
<td><img src="docs/screens/6-alerts-dark.png" alt="alerts pane, dark theme" width="420"></td>
</tr>
</table>

A floor plan of the flat shows door and window sensors as bars on the walls (green closed, orange open, with a swing arc for an open door), leak sensors as drops, and presence sensors as a pulse in the occupied room. The list on the right gives each sensor's state and the time of its last change; the chip next to the title counts what needs attention. A leak and an offline leak sensor are shown differently.

### 7. Tube

<table>
<tr><th>Light</th><th>Dark</th></tr>
<tr>
<td><img src="docs/screens/7-tube-light.png" alt="tube pane, light theme" width="420"></td>
<td><img src="docs/screens/7-tube-dark.png" alt="tube pane, dark theme" width="420"></td>
</tr>
</table>

The left two thirds are a schematic of the lines near home with their trains, placed from TfL's live predictions ("At Leyton", "Between Leytonstone and Leyton") and pointing the way they travel. The right third holds one card per stop, line and direction: the next four trains, with the minutes to each. The first train due after the walk to the stop is highlighted with **Leave in N min**; earlier ones are dimmed as too soon to catch. Swipe the cards up and down (left and right still change pane), or tap the dots beside them or the card peeking below. The active card's line is drawn at full strength on the map and its trains carry their minutes; the train to catch is green. Tap a card's station to cycle through the stops that line serves, and its direction switch to turn it round; at a stop where the line starts, the other way is struck through. The chips over the map show and hide lines. **Updated** says when Home Assistant last sent trains, and turns into **No update for N min** when it stops.

Home Assistant asks TfL every 30 seconds while the pane shows and someone is home. The [Tab5 Tube package](generated/home-assistant/tab5-tube.yaml) uses arrival predictions, the Elizabeth line departure board and the TfL Journey Planner. Jubilee departures from Stratford are marked **(plan)**. Elizabeth and DLR times appear on the cards. Map markers require a train position from TfL. [House configuration](docs/house-config.md#tube)

### 8. Journeys

<table>
<tr><th>Light</th><th>Dark</th></tr>
<tr>
<td><img src="docs/screens/8-journeys-light.png" alt="journeys pane, light theme" width="420"></td>
<td><img src="docs/screens/8-journeys-dark.png" alt="journeys pane, dark theme" width="420"></td>
</tr>
</table>

One card per person, with the ways to work, or home, if they left now. Each row is one way to go, its bar the journey laid out in time: dotted for walking, grey for waiting or changing, the line's colour for a ride, and for a drive one block per stretch of road, green as usual, amber slow and red queueing. Rows are sorted by total time; the quickest has a sage band and a **Fastest** tag. On the right are the total and the arrival time. A transit card shows the quickest different ways TfL finds, each named by its lines; under it, when and where it leaves, or a line's status when it is not good service; under a drive's, what the traffic adds now and where. A card shows **To work** before noon and **Home** after it; tap its switch to turn it round until the next noon or midnight.

While the pane shows and someone is home, Home Assistant asks TfL's Journey Planner (its fastest trips, and those through each `via` stop) every two minutes, and Waze (each stretch) less often, within its request quota; only for the direction each card shows. Where each person works is kept in Home Assistant's `secrets.yaml`, not in this repository. [House configuration](docs/house-config.md#journeys)

### Status

<table>
<tr><th>Light</th><th>Dark</th></tr>
<tr>
<td><img src="docs/screens/status-light.png" alt="status dialog, light theme" width="420"></td>
<td><img src="docs/screens/status-dark.png" alt="status dialog, dark theme" width="420"></td>
</tr>
</table>

**Status** on Home opens a dialog with the tablet's Wi-Fi signal, battery, power source and Home Assistant connection; the five screen brightness levels (in use and idle, by day and at night, and sleep mode's); the theme (Auto, Light, Dark); the screensaver delay; and the **Idle rotation** and **Sleep mode** switches. For a home with `photos` in `house.yaml`, also the **Photo screensaver** switch and, under the brightness levels, how long each photo shows (**Photo every**). The Tab M8 shows the same dialog, generated from the same Python, with its own tiles and switches added. Beside the title, the firmware's git commit (`+` when built from uncommitted changes) and build time, and the free PSRAM now and at its lowest since boot. **Close** closes it.

### Screensaver

<table>
<tr><th>Day</th><th>Night</th></tr>
<tr>
<td><img src="docs/screens/screensaver-day.png" alt="screensaver by day" width="420"></td>
<td><img src="docs/screens/screensaver-night.png" alt="screensaver by night" width="420"></td>
</tr>
</table>

The screensaver shows Home's scene full screen: the clock, the weather and Yoshi at 1280 × 720, with the landscape going on to the right (a far ridge, more pines and a pond) and the weather spread over the wider sky. A double tap on Home's picture starts it, and so does a spell without touches: **Screensaver** in the Status dialog (or the Screensaver select in Home Assistant) sets Off, 5, 10 or 30 minutes; Off leaves only the double tap. A touch anywhere goes back to Home. See [Home scene](docs/home-scene.md#screensaver).

#### Photos

<img src="docs/screens/screensaver-photo.jpg" alt="photo screensaver" width="640">

With **Photo screensaver** on, the screensaver shows photos from a folder of Home Assistant's media instead of the scene (`photos` in `house.yaml`; the Android panels show the same folder). Each photo fills the screen whole, over a blurred copy of itself, with the date it was taken; the next comes after 10 s, 30 s, 1 min or 5 min (**Photo every** in Status, or the Photo interval select in Home Assistant). Home Assistant prepares each photo for the screen and sends it to the panel, so the NAS's login and Home Assistant's tokens stay off the panel ([ADR 1](docs/adr/0001-show-photos-prepared-by-home-assistant.md)). Until the first photo arrives, or while Home Assistant does not answer, the scene shows.

### Sleep mode

From 02:00 until dawn the panel sleeps: every pane keeps the dark layout but shows each colour as a shade of red on black, like a phone's night stand mode, and the speaker is muted (do not disturb). At dawn the panel returns to the dark theme and unmutes, and Auto then switches to light at sunrise. Dawn comes from `sun.sun`'s `next_dawn`; without it the panel wakes at sunrise. The **Sleep mode** switch in Home Assistant turns sleep on or off in between; the schedule acts again at the next 02:00 or dawn. The red comes from the display itself, so every widget, picture and colour set in code turns red without a separate palette (see [Performance](docs/performance.md#sleep-mode)).

<table>
<tr>
<td><img src="docs/screens/1-home-sleep.png" alt="home pane, sleep" width="420"></td>
<td><img src="docs/screens/2-forecast-sleep.png" alt="forecast pane, sleep" width="420"></td>
</tr>
<tr>
<td><img src="docs/screens/3-lights-sleep.png" alt="lights pane, sleep" width="420"></td>
<td><img src="docs/screens/4-air-sleep.png" alt="air pane, sleep" width="420"></td>
</tr>
<tr>
<td><img src="docs/screens/5-power-sleep.png" alt="power pane, sleep" width="420"></td>
<td><img src="docs/screens/6-alerts-sleep.png" alt="alerts pane, sleep" width="420"></td>
</tr>
<tr>
<td><img src="docs/screens/7-tube-sleep.png" alt="tube pane, sleep" width="420"></td>
<td><img src="docs/screens/8-journeys-sleep.png" alt="journeys pane, sleep" width="420"></td>
</tr>
</table>

### Battery and brightness

Without a battery the charger blinks its status output; the panel then switches charging off, reports the battery voltage, current and charging state as unknown, and shows **No battery** in the Status dialog. Fitting a battery (bus above 6 V) turns charging back on. Changing a brightness level, in Home Assistant or the Status dialog, shows that level for four seconds even when another level is in use, then returns to the level for the moment.

## Build

Use ESPHome 2026.11.2 or later. This configuration targets the connected Tab5’s ESP32-P4 revision 1.0 and 16 MB flash. On a fresh checkout, copy `secrets.example.yaml` to `secrets.yaml`, generate the API key and setup access point password, then set `wifi_ssid` and `wifi_password` for your 2.4 GHz network. The API key also authenticates and encrypts over-the-air updates.

This unit uses `panel: ili9881c`. Its GT911 initially responded at I²C address `0x14`, then switched to `0x5D` after ESPHome reset it. For another unit, set `panel` near the top of `tab5.yaml` to match its screen. ESPHome documents that some units labelled ST7123 have an ST7121. If touch events appear in the logs but the LCD stays blank, try the other ST profile. [ESPHome panel selection](https://esphome.io/components/display/mipi_dsi/)

| Screen hardware | `panel` value |
| --- | --- |
| ILI9881C with GT911 touch | `ili9881c` |
| ST7123 LCD and touch | `st7123` |
| ST7121 LCD and touch | `st7121` |

```sh
make config            # or: esphome config tab5.yaml
make compile           # or: esphome compile tab5.yaml
make flash DEVICE=m5stack-tab5.local
```

`make` lists every target; [AGENTS.md](AGENTS.md) describes the development loop.

Use `esphome -s panel st7123 compile tab5.yaml` to build another profile without editing the file. Each profile writes `firmware.factory.bin` for USB installation and `firmware.ota.bin` for updates under `.esphome/build/m5stack-tab5-<panel>/build/`.

Everything generated lives under `generated/`, committed and never edited by hand; `make check` fails on a file there the generator did not write. `make generate` (`python3 tools/lay_out_panes.py`) writes `generated/packages/panes/*.yaml`, `generated/packages/dashboard-ui.yaml`, `generated/packages/dashboard-theme.h`, `generated/packages/dashboard-scene.h` (Home scene constants), `generated/logic/*_logic.h` (one header per `tools/logic/*_logic.py`, transpiled from it and shared with the Tab M8 panel), `generated/packages/dashboard-panes.h` (counts and options the C++ shares with the widgets), `generated/packages/dashboard-entities.yaml` (entity mappings), `generated/packages/dashboard-house.yaml` (the listed devices) `generated/home-assistant/tab5-dashboard.yaml` (the automation), `generated/home-assistant/tab5-sensors.yaml` (rounded copies of the sensors the panel reads) and, for a home with a Tube pane, Journeys or `photos`, `generated/home-assistant/tab5-tube.yaml`, `tab5-journeys.yaml` and `tab5-photos.yaml` with `tab5_photos.py`, from `house.yaml` and `tools/dashboard/`, and `--check` reports whether they are up to date (and any it no longer writes). `make venv` installs the pinned Python tools (`requirements-dev.txt`: ESPHome, `lz4` for the compressed pictures, PyYAML, pyflakes, pytest, the device scripts' libraries and `cairosvg`) into `.venv`, which the Makefile then uses; `make ci` runs what CI runs. `make images` redraws every picture (it needs the cairo library).

On every push and pull request, [`.github/workflows/check.yml`](.github/workflows/check.yml) runs the generator's `--check`, pyflakes, the tests (with the logic's C++ and Java compared against its Python: `TAB5_REQUIRE_BACKENDS` makes a missing compiler or JDK a failure), `esphome config` for each of the three panel profiles, and the same for `house.example.yaml`. It compiles the firmware on pull requests only.

## First installation

1. Connect the Tab5 by USB-C. Check the serial path and run `esphome run tab5.yaml --device /dev/cu.usbmodem2101` to install and open serial logs. If it fails to enter download mode automatically, hold the Tab5’s power button until the green LED flashes and retry. The first install replaces the firmware on the ESP32-P4.
2. Look for the Home Assistant panel. Touch the panel and check for `Touch at (x, y)` in the serial log.
3. The Tab5 joins the Wi-Fi network configured in `secrets.yaml`. To provision the existing firmware or recover from a failed Wi-Fi connection, join **Tab5 Setup** with `setup_ap_password` from `secrets.yaml`. Open `http://192.168.4.1/` if the setup page does not open automatically, then select your network and enter its password.
4. Add the discovered **M5Stack Tab5** in Home Assistant. Use `m5stack-tab5.local` if adding it manually and provide `api_encryption_key` when prompted. Subsequent updates can use `esphome run tab5.yaml --device m5stack-tab5.local`. While an update writes flash, the panel shows Yoshi asleep with the progress underneath.

## Home Assistant

Describe your home in [`house.yaml`](house.yaml) (rooms, lights, plugs, sensors, floor plan, and the entity behind each; see [House configuration](docs/house-config.md) and the smaller [`house.example.yaml`](house.example.yaml)) and run `make generate`: it builds the panes, the firmware for those devices and the [Tab5 Dashboard automation](generated/home-assistant/tab5-dashboard.yaml) from it, so they cannot disagree. After pairing the Tab5, add the automation using Home Assistant’s automation YAML editor. If you change the node name, check the automation’s event entity ID and actions as well (its template is [`tools/dashboard/automation.yaml`](tools/dashboard/automation.yaml)). The automation routes a fixed list of panel commands and sends back the hourly and daily forecast, contact timestamps, presence times and plug states. It finds each plug's switch from the device of its power sensor (a switch named after the sensor, or the device's only switch), so only the power sensors need mapping. Update it whenever the firmware's `panel_forecast`, `panel_contacts` or `panel_plugs` actions change. The [panel package](packages/home-assistant.yaml) rotates the display and touch coordinates together.

For an existing Dashboard automation and [Tube package include](docs/house-config.md#tube), set `ha_ssh_host` and `ha_ssh_user` in the ignored `secrets.yaml`. Set `ha_ssh_port` or `ha_ssh_identity_file` if your SSH setup needs them. The importer uses SSH key authentication to the Advanced SSH & Web Terminal app, with Python 3 and passwordless `sudo` on the app. It gets the Supervisor token on Home Assistant.

Run `make import-ha` after regenerating the YAML. The target uses PyYAML from the configured Python or an environment managed by `uv`. This keeps the Dashboard automation ID, installs the Tube, Journeys and photos packages (with the photo screensaver's script, `/config/tab5_photos.py`) and adds their `!include` lines to `configuration.yaml` when missing, backs up changed configuration files, validates the update, and reloads the automations and REST commands; a new shell command (the photos package's) loads only when Home Assistant restarts, which the importer says. It stops before changing anything if a secret the packages read is missing from Home Assistant's `secrets.yaml`.

[ESPHome command-line guide](https://esphome.io/guides/cli/) · [Wi-Fi setup portal](https://esphome.io/components/captive_portal/) · [M5Stack factory firmware restore](https://docs.m5stack.com/en/guide/tab5/restore_factory)
