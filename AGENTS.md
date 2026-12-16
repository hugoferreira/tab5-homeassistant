# Working on this repository

ESPHome firmware for an M5Stack Tab5 used as a Home Assistant panel: up to eight swipeable panes drawn with LVGL 9 on a 1280 × 720 landscape canvas. Read [README.md](README.md) for what the panel does, then the document for the area you are changing (listed at the end).

## Layout

| Path | What it holds |
| --- | --- |
| `tab5.yaml` | The device: board, panel profile, packages, OTA, charger polling |
| `house.yaml` | The home: panes, rooms, devices, floor plan and the Home Assistant entity behind each ([House configuration](docs/house-config.md)). `house.example.yaml` is a smaller one |
| `packages/` | Hand-written ESPHome packages and C++ only. `dashboard-sources.yaml` and `dashboard-state.yaml` hold state and scripts; `panes.h` the logic of the listed devices (power, plugs, presence, alerts) and of the main light, purifier and Status dialog controls; `forecast.h` the forecast's; `tube.h` the Tube pane's; `journeys.h` the Journeys pane's; `dashboard-format.h` shared helpers, including setters that skip unchanged values; `scene.h`/`scene.yaml` the Home scene; `home-assistant.yaml` boot and pane navigation |
| `generated/` | **Generated** by `tools/lay_out_panes.py`, committed, never edited by hand: `packages/` (the panes, `dashboard-ui.yaml`, `dashboard-{theme,scene,panes}.h`, `dashboard-entities.yaml`, `dashboard-house.yaml`, `calibration-patches.h`), `logic/` (the transpiled `festive_logic.h`, `yoshi_logic.h`, `sky_logic.h`), `home-assistant/` (`tab5-*.yaml`, the automation and the Tube, Journeys and sensor packages) and `docs/` (`yoshi-behaviour.md`, `calibration/*.svg`). `make check` fails on a file there that the generator did not write ([ADR 4](../tab%20m8/docs/adr/0004-separate-generated-from-hand-written-source.md)) |
| `tools/dashboard/` | The source of the generated files, except the logic: pane layouts (`panes.py`, `ui.py`), the home's loader and checks (`house.py`), entity mappings and the automation template (`entities.py`, `automation.yaml`), the listed devices' firmware (`firmware.py`), the floor plan (`floorplan.py`), the Tube pane and its Home Assistant package (`tube.py`), the Journeys pane, its package and its tested feed (`journeys.py`, `journey_feed.py`, `journey_feed.jinja`), theme, the other panes' heroes as shapes (`vector.py`), the Home scene's numbers (`sky.py`, `festive.py`, `golden.py`, `scene.py`), Yoshi's behaviour as a state machine (`yoshi.yaml`, checked and turned into tables by `behaviour.py`), the image list (`build.py`) |
| `images/` | Pictures, drawn by `images/render.py` from the same Python numbers. PNGs are committed |
| `components/mipi_dsi` | Local display component: partial redraw, PPA rotation, sleep-mode filter |
| `components/lz4_image` | Local `image:` platform: every picture stored LZ4-compressed for LVGL |
| `tools/logic/` | Behaviour both this panel and the Tab M8's Android panel run, written once in a Python subset (`subset.py`, `*_logic.py`) and transpiled by `transpile.py` to C++ (`generated/logic/`) and Java ([Developer notes](docs/developer-notes.md#how-the-pieces-fit)) |
| `tools/device/` | Scripts that drive a running panel over the API: captures, profiling, boot log |
| `tests/` | The generator's tests: the house checks, every `id()` declared, counts the C++ shares with the widgets, the Home Assistant templates |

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
- **How a festivity behaves** (its days, which layers show, fireworks, lanterns, bats and petals): `tools/logic/festive_logic.py`, in the subset, then `make generate`. Both panels run it. `tests/test_transpile.py` checks that the C++ and Java do what the Python does; extend `tests/scenario_logic.py` for new behaviour.
- **What Yoshi does** (states, activities, where he goes, how often, visitors): `tools/dashboard/yoshi.yaml`, then `make generate`; `tests/test_behaviour.py` checks it. A new kind of step, sense or visitor needs `behaviour.py` and `yoshi_logic.py` (the machine, in the subset; `scene.h` only draws it), a scenario in `tests/scenario_logic.py`, and a new visitor its drawing in `scene.h` and on the Tab M8.
- **How the Home scene behaves** (what shows when, animation): `packages/scene.h`. It holds the scene's state in one struct and ignores calls until `bind_scene` has handed it its widgets (`s.bound`).
- **A count or option both the widgets and the C++ use** (forecast hours and days, Tube rows, light and fan presets, screensaver and theme choices): the Python constant, which `make generate` writes into `dashboard-panes.h` (and the selects into `dashboard-ui.yaml`). Hand-written C++ reads them from there; `tests/test_layout.py` checks they match.
- **A new widget the scene drives**: add it to `WIDGETS` (or a picture to `PICTURES`) in `tools/dashboard/scene.py`.
- **A new picture**: draw it in `images/render.py`, list it in `IMAGES` in `tools/dashboard/build.py`. It is compressed automatically.
- **Rooms, devices, the floor plan and entity mappings**: `house.yaml`, then `make generate`; it feeds the panes, the firmware and the Home Assistant automation. What the panel does with a listed device is in `packages/panes.h`; with the sun, weather, main light, purifier and media player, in `packages/dashboard-sources.yaml` (whose widget lists `bind_panes` hands to `panes.h`); with the forecast, in `packages/forecast.h`. A change to a panel action goes in `tools/dashboard/automation.yaml` too.
- **Another home**: a generator change must still build `house.example.yaml` (`TAB5_HOUSE=house.example.yaml make generate config`, then `make generate` to put this home's files back); CI checks it.

## Verifying a change

Nothing is done until it has run on the panel:

1. `make ci`, then `make flash`. `boot-log` must end in `boot successful`; it fails by itself when the panel reports a build time other than the last compile's. An older build time, `OTA rollback detected` or a crash report means the new firmware reset before safe mode accepted it and the bootloader went back to the old one; see [Developer notes](docs/developer-notes.md#a-crash-on-first-boot).
2. Look at what you changed: `make doc-shots`, `make pose-sheet`, or a screenshot (`docs/debugging.md`). Compare against the committed captures; clock and forecast text always differ.
3. For anything that animates or redraws often, profile it (`docs/debugging.md#cpu-profile`) and compare with `docs/performance.md`.
4. Update the docs that describe what you changed, and the captures if the picture changed.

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
- [Tube pane](docs/tube-pane.md): implementation brief for the seventh pane (live map and departure cards), not built yet.
