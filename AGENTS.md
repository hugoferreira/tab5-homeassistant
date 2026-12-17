# Working on this repository

ESPHome firmware for an M5Stack Tab5 used as a Home Assistant panel: up to eight swipeable panes drawn with LVGL 9 on a 1280 × 720 landscape canvas. Read [README.md](README.md) for what the panel does, then the document for the area you are changing (listed at the end).

## Layout

| Path | What it holds |
| --- | --- |
| `tab5.yaml` | The device: board, panel profile, packages, OTA, charger polling |
| `house.yaml` | The home: panes, rooms, devices, floor plan and the Home Assistant entity behind each ([House configuration](docs/house-config.md)). `house.example.yaml` is a smaller one |
| `packages/` | Hand-written ESPHome packages and C++ only. `dashboard-sources.yaml` and `dashboard-state.yaml` hold state and scripts; `panes.h` applies the listed devices' logic (power, plugs, presence, alerts; `power_logic`, `alerts_logic`) and holds the main light, purifier and Status dialog controls, and grades air quality with `comfort_logic`; `forecast.h`, `tube.h` and `journeys.h` hand Home Assistant's data to `forecast_logic`, `tube_logic` and `journeys_logic` and apply what they work out; `dashboard-format.h` shared helpers, including setters that skip unchanged values and `fill()`, `background()`, `ink()`, `border()`, `recolor()` and `paint()` for the logic's colours (theme_logic codes); `scene.h`/`scene.yaml` the Home scene; `photos.h` the photo screensaver's receiver and decoder ([ADR 1](docs/adr/0001-show-photos-prepared-by-home-assistant.md)); `home-assistant.yaml` boot and pane navigation |
| `generated/` | **Generated** by `tools/lay_out_panes.py`, committed, never edited by hand: `packages/` (the panes, `dashboard-ui.yaml`, `dashboard-{theme,scene,panes}.h`, `dashboard-entities.yaml`, `dashboard-house.yaml`, `calibration-patches.h`), `logic/` (the transpiled `*_logic.h`, one per `tools/logic` module, and `logic_runtime.h`, the helpers they share), `home-assistant/` (`tab5-*.yaml`, the automation and the Tube, Journeys, photos and sensor packages, and `tab5_photos.py`, the photo screensaver's script) and `docs/` (`yoshi-behaviour.md`, `calibration/*.svg`). `make check` fails on a file there that the generator did not write ([ADR 4](../tab%20m8/docs/adr/0004-separate-generated-from-hand-written-source.md)) |
| `tools/dashboard/` | The source of the generated files, except the logic: pane layouts (`panes.py`, `ui.py`), the home's loader and checks (`house.py`), entity mappings and the automation template (`entities.py`, `automation.yaml`), the listed devices' firmware (`firmware.py`), the floor plan (`floorplan.py`), the Tube pane and its Home Assistant package (`tube.py`), the Journeys pane, its package and its tested feed (`journeys.py`, `journey_feed.py`, `journey_feed.jinja`), theme, the other panes' heroes as shapes (`vector.py`), the Home scene's numbers (`sky.py`, `festive.py`, `golden.py`, `scene.py`), Yoshi's behaviour as a state machine (`yoshi.yaml`, checked and turned into tables by `behaviour.py`), the image list (`build.py`) |
| `images/` | Pictures, drawn by `images/render.py` from the same Python numbers. PNGs are committed |
| `components/mipi_dsi` | Local display component: partial redraw, PPA rotation, sleep-mode filter |
| `components/lz4_image` | Local `image:` platform: every picture stored LZ4-compressed for LVGL |
| `tools/logic/` | Behaviour both this panel and the Tab M8's Android panel run, written once in a Python subset (`subset.py`, `*_logic.py`) and transpiled by `transpile.py` to C++ (`generated/logic/`) and Java ([Developer notes](docs/developer-notes.md#logic-shared-with-the-tab-m8)) |
| `tools/device/` | Scripts that drive a running panel over the API: captures, profiling, boot log |
| `tests/` | The generator's tests: the house checks, every `id()` declared, counts the C++ shares with the widgets, the Home Assistant templates, the logic's decisions (`test_logic.py`) and its C++ and Java against its Python (`test_transpile.py`) |

## Commands

`make` lists the targets. The usual loop:

```sh
make venv            # once: the pinned Python tools (requirements-dev.txt) in .venv, which the Makefile then uses
make generate        # after any change under tools/dashboard
make check           # pyflakes, and fail if a generated file is stale or a file under generated/ is not the generator's
make test            # the generator's tests
make ci              # what CI runs: check, test, esphome config for every panel and for house.example.yaml
make flash           # check, compile, upload to DEVICE (default m5stack-tab5.local), and watch the boot
```

Pictures change only through `make images` (needs `cairosvg` and the cairo library), never by editing PNGs. The device scripts need `secrets.yaml` (for the API key) and the screenshot package in the firmware; `TAB5_HOST` or `DEVICE` sets the address.

If the repository lives on a slow or network mount, compile from a local copy (`rsync` it, excluding `.esphome/build` and `.git`) and upload from there; ESPHome's build tree is large.

## Where a change goes

- **How something looks** (positions, colours, sizes, poses, festivity dates): the Python under `tools/dashboard`, then `make generate`. The Home scene is drawn twice, in the hero and full screen as the screensaver (`sky.STAGES`); check both, and run `make images` when a picture changes.
- **How the sky behaves** (which sky a weather state is, which layers show, their colours, the shade, the moon): `tools/logic/sky_logic.py`, in the subset; the geometry and palette stay in `sky.py`.
- **The weather in words and the Forecast pane** (a state's words and forecast icon, wind, the hours and week, rain thresholds and bars, today's summary, the next rain, Home's forecast line): `tools/logic/forecast_logic.py`, in the subset. Home Assistant sends the forecasts as they are, with a `*_known` flag for each reading it may leave out; the action's fields are `entities.FORECAST_FIELDS`, from which `make generate` writes both the automation's call and the firmware's `panel_forecast` action (`dashboard-house.yaml`), so both must be deployed together. Air quality's readings and grades: `tools/logic/comfort_logic.py`.
- **When the panel sleeps, its theme, the screensaver delay, the idle rotation**: `tools/logic/panel_logic.py`, in the subset, then `make generate`. Both panels run it; the choices themselves are `panes.SCREENSAVER` and `panes.THEMES`.
- **What a pane shows and does: Tube, Journeys, Doors & Alerts, Power** (which rows, the one to catch or the fastest, words such as "Due" or "No update for 3 min", colours, staleness, the Home banner, a plug's tap): `tools/logic/{tube,journeys,alerts,power}_logic.py`, in the subset, then `make generate`; what they write alike (times, dates, Home's date line, rounding, percentages and humidity, a state in words, ASCII lower case, the stale header) is `text_logic.py`. Both panels run them; `tube.h`, `journeys.h` and `panes.h` only parse Home Assistant's data and apply the results, and colours are `theme_logic` indices. Extend the pane's scenario in `tests/scenario_logic.py`, and `tests/test_logic.py` for the values it should give. Their data (lines, stops, people, sensors, plugs) stays in `house.yaml`, the layout in `tube.py`, `journeys.py` and `panes.py`.
- **How a festivity behaves** (its days, which layers show and their names, fireworks, lanterns, bats and petals, the motion's tick and the Christmas lights' twinkle, and the household's celebrations: reading the `celebrations` secret, the day's celebration, the birthday sign, the debug override): `tools/logic/festive_logic.py`, in the subset, then `make generate`. Both panels run it. `tests/test_transpile.py` checks that the C++ and Java do what the Python does; extend `tests/scenario_logic.py` for new behaviour.
- **What Yoshi does** (states, activities, where he goes, how often, visitors, which coat he wears in which weather and whether he goes out in it): `tools/dashboard/yoshi.yaml`, then `make generate`; `tests/test_behaviour.py` checks it. A place, spot or activity past the hero's edge is tagged `view: screensaver`; the rest run in both views ([Home scene](docs/home-scene.md#common-and-screensaver-only-scenes)). A new kind of step, sense or visitor needs `behaviour.py` and `yoshi_logic.py` (the machine, in the subset, with where his hat, toys and visitors are drawn and the debug outing; `scene.h` only draws it), a scenario in `tests/scenario_logic.py`, and a new visitor its drawing in `scene.h` and on the Tab M8.
- **How the Home scene behaves** (what shows when, animation): the logic modules, in the subset: `festive_logic.py` (festive layers and their motion), `yoshi_logic.py` (Yoshi) and `sky_logic.py` (the sky's layers and colours). `packages/scene.h` applies their results to the widgets; it holds the scene's state in one struct and ignores calls until `bind_scene` has handed it its widgets (`s.bound`).
- **A widget's id the Tab M8 addresses** (a Tube row, a Journeys card, an alert's chip or plan marker, a plug's row, the forecast's hours and days, an air-quality grade): the id function beside its layout (`tube.ids()`, `journeys.ids()`, `panes.alert_ids()`, `plug_ids()`, `forecast_ids()`, `quality_ids()`, `status_ids()`, `floorplan.plan_ids()`), which the layout, `firmware.py`'s binding and the Tab M8's `export.py` all call. The Tab M8's `tests/shared.py` checks that every id it uses is in the tree.
- **A widget property** (a style, a state, an alignment): the Tab M8 does not run LVGL, so `tools/dashboard/resolve.py` gives the trees LVGL's meaning for it, and its `Painter.java` paints the result. A property `resolve.py` neither reads nor lists in `FIRMWARE_ONLY` fails `tests/test_resolve.py`; resolve it there (and paint any new kind of primitive on the Tab M8). What the firmware gets from LVGL's default theme, such as the disabled grey, is a measured constant there.
- **Which controls act only while their device can take them**: `firmware.control_groups` (the entity and `text_logic` rule per group), which `controls_lines()` binds and the Tab M8 reads.
- **A count or option both the widgets and the C++ use** (forecast hours and days, Tube rows, light and fan presets): the Python constant, which `make generate` writes into `dashboard-panes.h`. Hand-written C++ reads them from there; `tests/test_layout.py` checks they match. The screensaver and theme choices are `panel_logic`'s (`SCREENSAVER_NAMES`, `THEME_NAMES`), which the selects in `dashboard-ui.yaml` and the Status dialog list; so are the settings' switches (`SWITCH_*`: id, name, icon, default), which `dashboard-ui.yaml` declares and the Tab M8's `PanelDevice` reads, a change's own work staying hand-written (`sleep_mode_changed`). A duration the hand-written YAML waits for (an interval, a delay, a timeout) is a logic constant, written into `dashboard-ui.yaml`'s substitutions by `build.timings()` and read there as `${name}`.
- **A new widget the scene drives**: add it to `WIDGETS` (or a picture to `PICTURES`) in `tools/dashboard/scene.py`.
- **A new picture**: draw it in `images/render.py`, list it in `IMAGES` in `tools/dashboard/build.py`. It is compressed automatically.
- **Rooms, devices, the floor plan and entity mappings**: `house.yaml`, then `make generate`; it feeds the panes, the firmware and the Home Assistant automation. What the panel shows for a listed device is `alerts_logic` and `power_logic`, applied by `packages/panes.h`; with the sun, weather, main light, purifier and media player, in `packages/dashboard-sources.yaml` (whose widget lists `bind_panes` hands to `panes.h`); with the forecast, `forecast_logic`, applied by `packages/forecast.h`. A panel action's fields are the generator's (`entities.FORECAST_FIELDS`, `PLUG_FIELDS`, `tfl_feed.ACTION_FIELDS`, `journey_feed.ACTION_FIELDS`), written into both the firmware's action and Home Assistant's call. What the light, purifier and media player buttons do is `entities.COMMANDS`, which the automation and the Tab M8 both run.
- **Another home**: a generator change must still build `house.example.yaml` (`TAB5_HOUSE=house.example.yaml make generate config`, then `make generate` to put this home's files back); CI checks it.

## Verifying a change

Nothing is done until it has run on the panel:

1. `make ci`, then `make flash`. `boot-log` must end in `boot successful`; it fails by itself when the panel reports a build time other than the last compile's. An older build time, `OTA rollback detected` or a crash report means the new firmware reset before safe mode accepted it and the bootloader went back to the old one; see [Developer notes](docs/developer-notes.md#a-crash-on-first-boot).
2. Look at what you changed: `make doc-shots`, `make pose-sheet`, or a screenshot (`docs/debugging.md`). Compare against the committed captures; clock and forecast text always differ.
3. For anything that animates or redraws often, profile it (`docs/debugging.md#cpu-profile`) and compare with `docs/performance.md`.
4. Update the docs that describe what you changed, and the captures if the picture changed.

## Deploying a change that spans firmware and Home Assistant

The firmware's API actions (`panel_forecast`, `panel_contacts`, `panel_plugs`, `panel_tube`, `panel_journeys`) and the `tab5_journeys_report` event and the Home Assistant packages in `generated/home-assistant/` are written from the same generator and change together. Home Assistant calling an action with fields the running firmware does not declare fails, and the firmware then waits for data that does not come. The Tab M8 reads the same packages' sensors. Deploy in this order:

1. `make import-ha`: the Dashboard, Tube and Journeys packages into Home Assistant.
2. `make flash`: the firmware whose actions match them. Until it boots, the actions whose fields changed fail; Home Assistant sends them again when the panel reconnects (`refresh_info`).
3. From the Tab M8 checkout, `../tab5/.venv/bin/python -B panel/tools/install_feeds.py tube journeys`: the M8's feed package and the shared transport automations ([Tab M8 panel](../tab%20m8/panel/README.md#home-assistant)).
4. The Tab M8's APK: `sh panel/build.sh install` from the Tab M8 checkout.

Pending changes that need all four together:

- The Tab5's photo screensaver (house.yaml `photos`, [ADR 1](docs/adr/0001-show-photos-prepared-by-home-assistant.md)): `make import-ha` installs `tab5-photos.yaml` and `/config/tab5_photos.py`; its `shell_command` loads only when Home Assistant restarts. Then `make flash`. The script needs Pillow in Home Assistant Core; its failures are in Home Assistant's log under `tab5_photos`.

- `panel_air` (new) takes each charted room's hourly air-quality means over the last 24 hours (`first_hour`, `room<i>_values`, `room<i>_known`, `entities.AIR_FIELDS`), which the Dashboard automation reads from `recorder.get_statistics` with the forecast. Until `make import-ha`, the histograms under Air & Comfort's cards say "No history yet" on the Tab5; the Tab M8 asks Home Assistant itself.

- `panel_forecast` takes Home Assistant's forecasts as they are (`hour_minutes`, `hour_conditions`, `hour_percent`, `day_offsets`, `day_weekdays`, `day_conditions`, `day_percent`, `sunrise`, `sunset`, with the temperatures and rain) in place of the words and icons the automation worked out; `forecast_logic` words them on the panel. A reading the provider leaves out comes as 0 with its flag false in `hour_temps_known`, `hour_rain_known`, `day_known` (low and high) and `day_rain_known`, where it was 0 before (`entities.FORECAST_FIELDS`).
- The Tab5 Dashboard automation runs the light, purifier and media player commands from one table (`entities.COMMANDS`): a toggle now runs only while its entity is `on` or `off`, as on the Tab M8. Home Assistant only (`make import-ha`); the Tab M8's APK reads the same table.
- A plug's relay is found strictly on both panels (`entities.PLUG_STRICT`): without a switch named after the power sensor, only a device's single switch, never the shortest-named of several. The Tab5 automation took the shortest before. Home Assistant only (`make import-ha`, and the M8's feed package, which already looked strictly).
- `panel_contacts` takes each contact's and presence sensor's last change as an int timestamp (seconds since 1970, 0 unknown); `alerts_logic` words it.
- The drives' times are kept per person and direction in `sensor.tab5_journeys_drive_times` (`journeys.DRIVE_SENSOR`): opening the Journeys pane on either panel, or turning a card round, sends them at once while younger than `DRIVE_EVERY - 1` minutes, and a poll asks Waze only for older ones. Home Assistant only (`make import-ha`).
- Today's energy and cost sensors are named in Home Assistant's `secrets.yaml` (`tab5_grid_energy`, `tab5_grid_cost`), no longer in `house.yaml`; `generated/home-assistant/tab5-sensors.yaml` reads them, keeping `sensor.tab5_grid_energy` and `sensor.tab5_grid_cost`. The Tab M8 binds those copies in place of the sources. Home Assistant (the secrets, then `make import-ha`) and the Tab M8's APK; the firmware is unchanged.
- The `tab5_journeys_report` event carries `places`, the place each report names; the M8's journeys feed publishes it as each report sensor's `place` attribute, without the address.

The Tube and Journeys packages name each Android panel's Pane and Journey Directions sensors from `house.yaml` `android_panels`. A change there (a panel added, or a device renamed or moved to another area in Home Assistant, so its `entity_prefix` changes) needs steps 1, 3 and 4, step 4 for each panel (`panel/build.sh <key> install`).

## Conventions

- Documentation is plain and direct: what the thing does and why, no marketing, no narration of the work. Keep the README an overview; detail goes in `docs/`.
- Comments explain why, at the level of the surrounding code. Generated files carry a "do not edit" notice; keep it.
- Keep firmware flash and CPU in view: pictures are compressed, animation runs only while Home shows. Measure before and after anything that could change either.
- Don't hold secrets in the repository: `secrets.yaml` is ignored; `secrets.example.yaml` documents it.

## Documents

- [House configuration](docs/house-config.md): every key of `house.yaml`, and what it generates.
- [Developer notes](docs/developer-notes.md): how the pieces fit, pitfalls met so far, and decisions with the measurements behind them. Read before a non-trivial change.
- [Home scene](docs/home-scene.md) and [Festivities](docs/festivities.md): the illustrated hero on Home.
- [Design language](docs/design-language.md): colours, type, layout, touch.
- [Performance](docs/performance.md): the display path, CPU and flash measurements.
- [Debugging](docs/debugging.md): screenshots, debug actions, profiling, device scripts.
- [Colour calibration](docs/colour-calibration.md): the per-channel correction, how it was measured, its limits.
- [M5Stack Tab5](docs/tab5.md): the hardware.
- [Decisions](docs/adr/): this repository's architecture decision records, from [ADR 1](docs/adr/0001-show-photos-prepared-by-home-assistant.md) (the photo screensaver, prepared by Home Assistant). Earlier decisions that span both panels are in the Tab M8 repository's `docs/adr/`.
- [Tube pane](docs/tube-pane.md): the brief the Tube pane (live map and departure cards) was built from: its layout, map, cards and data flow.
