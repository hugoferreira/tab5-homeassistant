# Developer notes

How the pieces fit together, the pitfalls met so far, and the decisions taken, with the measurements behind them. [AGENTS.md](../AGENTS.md) has the day-to-day workflow.

- [How the pieces fit](#how-the-pieces-fit): the build pipeline, where each kind of fact is kept, the hand-written C++, boot and display.
- [Logic shared with the Tab M8](#logic-shared-with-the-tab-m8): the modules both panels run, the Python subset they are written in, how they are tested and profiled.
- [Widget trees on the Tab M8](#widget-trees-on-the-tab-m8): how the Android panel draws the same layouts without LVGL.
- [LVGL options ESPHome doesn't expose](#lvgl-options-esphome-doesnt-expose)
- [Pitfalls](#pitfalls): a crash on first boot, ESPHome, LVGL 9.6, the board.
- [Decisions](#decisions): drawing, flash and pictures, code organisation.
- [Measuring](#measuring): flash, CPU, pictures.

## How the pieces fit

```
tools/dashboard/*.py ──lay_out_panes.py──▶ generated/packages/: panes/*.yaml, dashboard-ui.yaml, dashboard-{theme,scene,panes}.h,
tools/logic/*.py ─transpile.py─┘            dashboard-entities.yaml; generated/logic/*.h; generated/home-assistant/tab5-*.yaml
        │
        └── same numbers ──images/render.py──▶ images/*.png ──components/lz4_image──▶ LZ4 arrays in flash
                                                                                         │
ESPHome + LVGL 9.6 ── widgets, scripts, packages/scene.h ────────────────────────────────┘
        │
        └── components/mipi_dsi ── changed areas rotated by the PPA ──▶ DPI framebuffers ──▶ panel
```

### One source for each fact

- **The home.** `house.yaml` names each pane, room and device, holds the floor plan and maps each Home Assistant entity once; `house.py` checks it before anything is generated ([House configuration](house-config.md)). The pane layouts read names and counts from it, `firmware.py` writes the listed devices' sensors and `bind_panes` into `dashboard-house.yaml`, the firmware reads entities as `${dashboard_entity.<key>}` substitutions (`entities.py`), and the automation is `automation.yaml` with its `${...}` placeholders filled from the same file.
- **Geometry.** Positions, colours, poses and festivity data live in Python. `lay_out_panes.py` turns them into YAML and C++ constants; `render.py` draws the pictures from the same values, so a picture and the widget that places it cannot disagree.
- **Behaviour.** What the panes and the scene decide is written once in the `*_logic` modules and transpiled for both panels ([Logic shared with the Tab M8](#logic-shared-with-the-tab-m8)).
- **Shared numbers.** Counts that both the generated widgets and the C++ use (forecast hours and days, Tube rows, light and fan presets, the Forecast pane's page) are generated into `dashboard-panes.h`; `tests/test_layout.py` checks them against the widgets. The screensaver and theme choices and the settings' switches are `panel_logic`'s constants, which both panels read. The logic's durations that the hand-written YAML waits for (the touch boost, a locked plug's hint, the scene's intervals, the Tube's and Journeys' ticks) are substitutions in `dashboard-ui.yaml`, written from the constants (`build.timings()`); the Tab M8 reads the same constants. The forecast's refresh (`forecast_logic.REFRESH_MIN`) sets the automation's time pattern and the M8's request interval.
- **Panel actions.** The `panel_forecast` action that reads Home Assistant's lists into `forecast_logic`'s struct is generated with its fields (`entities.FORECAST_FIELDS`), as are `panel_plugs` (`PLUG_FIELDS`) and the automation's calls to both, so the two sides cannot name a field differently. A reading the forecast leaves out comes with its `*_known` flag false, and `forecast_logic` shows it unknown on both panels.

### The hand-written C++

The hand-written C++ binds widgets, parses Home Assistant's data into the logic modules' structs and applies their results. It decides nothing the logic decides.

| File | Namespace | What it hosts |
| --- | --- | --- |
| `packages/scene.h` | `tab5_scene` | The Home scene, called from short lambdas in `packages/scene.yaml` |
| `packages/panes.h` | `tab5_panes` | The listed devices. It loops over lists that `bind_panes` fills at boot, so it names no device |
| `packages/tube.h` | `tab5_tube` | The Tube pane, bound the same way. It draws its train markers itself, a fixed pool made at boot |
| `packages/journeys.h` | `tab5_journeys` | The Journeys pane, with a pool of bar segments per row |
| `packages/forecast.h` | `tab5_forecast` | `forecast_logic`'s result |

The main light, purifier, media player and Status dialog are short lambdas in `dashboard-sources.yaml` and `dashboard-state.yaml` that call `panes.h` with lists `bind_panes` fills, so no hand-written YAML names a widget on a pane other than Home. A widget on a pane the home leaves out is bound as `nullptr`, and the setters skip it.

**Setting only what changed.** LVGL invalidates a widget on every style, text or picture set, even with the same value. `dashboard-format.h`'s `style_<property>`, `label_text` and `image_src` compare with the widget's own value first; the scene, the Tube and the device lists use them, so repainting everything on each update redraws only what changed.

**Pictures for what does not change.** A widget's static parts are drawn once, as a picture, and only what changes is set at run time. The Forecast's gauges are three pictures from `vector.py`: the compass's ticks and letters, its needle drawn for a north wind and turned to the bearing (`lv_image_set_rotation`), and the sun's curve two days wide, slid so a peak falls at noon, its night dimmed by a box of the gauge's own colour below the horizon. `forecast_logic` gives only the turn and the slide. A picture is drawn anti-aliased at build time, where LVGL's lines are polylines on whole pixels (the build has no float coordinates); it costs no widget per tick or letter, and a turned or moved picture is filtered on both panels. Words in a picture are the font's outlines (`vector.Text`, from the Outfit files ESPHome fetches), so they match the labels and render alike on any machine. A picture is drawn at one size. `ui.art` places it in a box: `fill`, the default, requires the box to be the picture's size; an alignment (`top_left` … `bottom_right`, `center`) keeps the picture's size at that point of a box of any size, cropped by the card that holds it where it is larger (both panels clip a card's children). The purifier's art sits at the top right of a card whose width follows the number of charted rooms. Where its box grows on a screen (an anchor that stretches it), `ui.fit` asks `vector.sized` for the art at that size, drawn again from its shapes (`vector.SIZED` says which art can be; the Lights & TV hero's light reaches whatever bottom it is given), and the screen's build renders that variant: the Tab M8's export does, so nothing per screen is committed. Art that cannot be drawn at another size stops the build.

**Two views of the scene.** The Home hero and the screensaver are two sets of widgets built from the same Python on two stages (`sky.CARD`, `sky.FULL`); positions are in hero units and each stage scales them. `scene.h` drives whichever view is on show ([Home scene](home-scene.md#screensaver)).

### Boot order

LVGL creates every widget during setup. Sensors can publish during setup too, before `on_boot` runs. At priority −100, `home-assistant.yaml` attaches the display, runs `bind_panes` (generated: the device lists for `panes.h`, `s.bound` last), then `bind_scene` (generated: it hands the scene its widgets and pictures and sets `s.bound` last), then `update_scene`. Anything in the scene called earlier returns at once.

### Display path

LVGL renders in direct mode into one 1280 × 720 buffer. The panel is a 720 × 1280 video-mode DSI screen with no hardware rotation, so `mipi_dsi` rotates each changed rectangle with the PPA into the framebuffer the panel showed before the current one (of three; the third holds the outgoing pane during a slide), tracking what each still lacks. See [Performance](performance.md#display-path).

## Logic shared with the Tab M8

Behaviour both panels run is written once in a typed Python subset (`tools/logic/subset.py`). `transpile.py` turns it into C++ for the firmware and Java for the [Tab M8 panel](../../tab%20m8/panel/README.md); `lay_out_panes.py` writes each module as `generated/logic/<module>.h`. The Python is the single source: change behaviour there, never in the generated C++ or Java.

### The modules

- `festive_logic.py`: the festivity calendar, which festive layers show (bit i is `LAYER_NAMES[i]`), the motion of fireworks, lanterns, bats and petals, the motion's tick and the Christmas lights' twinkle, and the household's celebrations: it reads the `celebrations` secret at boot on both panels (an entry it cannot read is skipped and logged on the Tab5, and stops the Tab M8's build), finds the day's celebration, words the birthday sign and takes the debug override (a festivity's name or a celebration's key). The secret holds personal dates, so it is parsed on the device rather than generated into the committed `generated/`.
- `yoshi_logic.py`: Yoshi's machine, with tables worked out from `yoshi.yaml`: states, trips, visitors and night spots; where the hosts draw his hat, toy, butterflies, squirrel and bird; the names debug and the logs use, and the debug outing.
- `sky_logic.py`: the sky's rules, covering which sky a weather state is, which layers show by day and night, their colours, the shade over sky and land, and the moon phase (in whole minutes, so every language rounds alike).
- `panel_logic.py`: the panel's settings, covering when sleep mode starts and ends (and how a choice made by hand holds until the schedule's next moment), day and night (by the last real `sun.sun`, kept through Home Assistant's restarts and a disconnect: `sun_of`), the theme, the screensaver delay and the idle rotation. Its choices are `panes.py`'s, as the Status dialog and the Home Assistant selects show them.
- `text_logic.py`: what the panels write alike: a time of day, a date and Home's date line ("Wednesday, 3 December"), two digits, a reading rounded to a whole number, tenths or hundredths (halves up, as neither printf nor Java's `String.format` agree on), a temperature (never "-0°"), a percentage, a humidity, a light's brightness, a brightness setting ("45 %"), the purifier ("On · 45%"), a Home Assistant state in words ("Not home", "Unavailable", "Offline"), lower case for ASCII letters only (so the three languages agree past ASCII), and the "No update for N min" header.
- `forecast_logic.py`: the weather in words ("Heavy rain", "Weather unavailable"), each state's forecast icon (by night the moon), and the Forecast pane from Home Assistant's lists as they are: the hours not yet over and the days from today on, the rain's text and bars, the week's range bars on one scale, today's summary, the next rain, Home's forecast line, the wind's compass (the needle's turn and the words around it) and the sun's arc (where the curve's picture slides to, the horizon and the sun now). Night without the sun's times follows the clock, as `panel_logic` does.
- `comfort_logic.py`: an air-quality reading in its unit and its grade (PM2.5 by the US EPA 2024 breakpoints, CO2 by indoor guidance) as a word on a coloured chip.
- The panes' decisions, one module each, with their words and colours:
  - `tube_logic.py`: which trains a card lists, the one to catch, the header's staleness, a card's stop and direction, and where each train sits on the map from TfL's words (worked out once as each snapshot comes, then placed each update).
  - `journeys_logic.py`: each card's direction, the rows in order with the fastest marked, the bars to one scale, a drive's traffic, arrival times, staleness.
  - `alerts_logic.py`: the Doors & Alerts chips and plan markers, the Home banner, the count, when each sensor last changed as "08:15" or "3 Dec" and for how long, and what Yoshi senses. Home Assistant sends the firmware each contact's and presence sensor's last change as a timestamp (`panel_contacts`); `alerts_logic` words it, as on the M8.
  - `power_logic.py`: each plug's watts, bar and colours, the total, and what a tap does, a plug on a locked plug's relay included.

  Their lines, stops, people, sensors and plugs are `house.yaml`'s, read from `tube.py`, `journeys.py` and `house.py`.
- `theme_logic.py`: the colours, as indices into the palette in the order of `dashboard-theme.h`'s `Shade`. Each host turns one into a colour with `shade()` (`shade(code, own)` for `OWN`, the item's own colour: a line's); the firmware sets it with `fill()`, `background()`, `ink()`, `border()`, `recolor()` and `paint()` (`dashboard-format.h`), and the Tab M8's `Dashboard.shade` does the same from a palette per theme.

### How the hosts call them

- The lambdas in `dashboard-state.yaml`, `screensaver.yaml` and `backlight.yaml` call `panel_logic`.
- `scene.h` tells the scene's modules the time (elapsed milliseconds, so `millis()` wrapping does not matter), the senses and the view, applies the results to its widgets, and supplies the random numbers (the modules' `rnd`).
- `tube.h`, `journeys.h` and `panes.h` parse Home Assistant's data into the pane modules' input structs, say how old it is, and apply the output structs to their widgets. The M8 does the same from Home Assistant's WebSocket.

### The subset

The subset is plain structs, numbers, strings (with slices by code point, `for c in text` over their code points, and `ascii_lower()`), fixed arrays, loops and functions. `transpile.py` refuses with its line anything else, a name C++ or Java reserves or the generated code uses, and what the languages would do differently: an int past 32 bits, two calls with effects whose order C++ leaves open or a read of what such a call changes beside it, a float compared equal to an int, a local declared twice, a constant assigned, a struct returned. `subset.py` lists the rules.

The helpers the generated code calls (floor division, code-point `len()`, `find()`, slices, the step over a code point and ASCII lower case) are written once per language, in `generated/logic/logic_runtime.h` and the M8's `LogicRuntime.java`.

The generated C++ turns fused multiply-add off, so its floats round as Java's do ([Decisions](#code-organisation)).

### Testing

- The Python runs as-is in the tests, which also check what the transpiler cannot: an index outside an `Array` raises, and an int result, an int field of a struct handed to a logic function, or an `int()` of a float past 32 bits fails.
- `tests/test_transpile.py` plays `tests/scenario_logic.py` in Python, in the generated C++ (compiled on the host with its own compiler and, where one is installed, with GCC told to fuse multiply-adds) and in the generated Java, and requires the same trace from all three: ints and strings exactly, each in an entry of its own, and floats within 0.004 + 0.002 % of Python's (64-bit Python drifts from 32-bit sums) and within 16 float steps between C++ and Java. Without a C++ compiler or a JDK it skips that language, unless `CI` or `TAB5_REQUIRE_BACKENDS` is set (CI sets it), where it fails instead. Each compiler compiles the logic once: the binary plays the trace, and the assembly kept beside it (`-save-temps`) is the multiply-add check's. The Python trace and the transpiled sources are made once per process. `tests/test_scenario_houses.py` plays the same scenarios in two other homes (`house.example.yaml`, `tests/scenario_house.yaml`), for the logic's branches that hang on a house, each in a process of its own started as the tests are collected, with GCC and Java: this home's run has compared the compilers. The whole suite takes about 30 s, nearly all of it those compiles and traces.
- `tests/test_logic.py` checks the Python's decisions against the values the panels should show.

New behaviour gets a scenario in `tests/scenario_logic.py` and its expected values in `tests/test_logic.py`.

### Profiling

`transpile.py --profile` builds the Java with each public function timed through `LogicRuntime` (calls, total and longest), for the M8's profiling build. The C++ side of that mode is not written yet ([ADR 6](../../tab%20m8/docs/adr/0006-profile-transpiled-logic-on-devices.md)).

## Widget trees on the Tab M8

The Tab M8's Android panel does not run LVGL. Its build resolves the generator's widget trees with `tools/dashboard/resolve.py` into primitives (boxes, text, images, arcs, bars, sliders, switches, lines) in pixels and colours, and paints those. The resolver gives each property LVGL's meaning: styles and theme roles, opacity, inherited text style, padding, alignment, the pressed, checked and disabled states, which widgets take touches, and what the widgets get from LVGL's default theme (`lv_theme_default.c` in LVGL 9.6):

- a disabled button or switch mixed half way to #E0E0E0, children included, unless its disabled style sets `recolor_opa`;
- a pressed button darkened by 35/255;
- a bar's or slider's track at 20% unless it sets `bg_opa`.

Check those constants in `resolve.py` when LVGL or its theme changes. A property it does not know fails `tests/test_resolve.py` here. See the Tab M8's [ADR 5](../../tab%20m8/docs/adr/0005-resolve-widgets-in-python-paint-primitives.md).

## LVGL options ESPHome doesn't expose

ESPHome writes `lv_conf.h` itself, near the end of LVGL's code generation (after waiting for every image a widget uses). Options it has no YAML for are added from Python before that point:

- `components/mipi_dsi/display.py` wraps `lvgl.defines.add_define` to add `LV_DRAW_SW_SHADOW_CACHE_SIZE` alongside a define LVGL always sets.
- `components/lz4_image/image.py` adds `LV_USE_LZ4`, `LV_USE_LZ4_INTERNAL`, `LV_BIN_DECODER_RAM_LOAD`, and sets `LV_CACHE_DEF_SIZE` to the pictures' decompressed total plus a quarter, as each image is generated.

Check the result in `.esphome/build/<name>/src/lv_conf.h`. A `-D` build flag for the same macro is refused by ESPHome as a clash.

## Pitfalls

### A crash on first boot

ESPHome's safe mode marks a new firmware good after 60 s. If it resets before then, the bootloader rolls back to the previous firmware, which keeps running as if nothing happened: the upload reports success and the panel looks fine. Signs: the API's build time is older than the build you flashed, the log shows `OTA rollback detected`, and the next boot logs `CRASH DETECTED ON PREVIOUS BOOT` with the fault, `PC`, `MTVAL` and a backtrace.

`make flash` ends with `make boot-log`, which fails on either message. To find the cause:

1. Keep the ELF of the build that crashed (`.esphome/build/<name>/build/m5stack-tab5.elf`); the next compile overwrites it, and addresses from another build are meaningless.
2. `riscv32-esp-elf-addr2line -pfiaC -e crashed.elf <PC> <BT…>` (the tool is under `~/.cache/esphome/idf/tools/riscv32-esp-elf/`). `objdump -d --start-address=<PC>` shows the faulting instruction.
3. A store or load fault with a small `MTVAL` is a null pointer plus a field offset.

The case that taught this: after the scene moved into `scene.h`, a presence sensor published during setup, reached `set_pose`, and called `lv_animimg_set_src` on a widget not yet bound (store to `0xC8`, the animation image's source field). It reproduced on some builds and not others, depending on timing. The scene now ignores calls until `s.bound`.

When the crash happens too early to reach the log, a diagnostic build that delays the suspect code (say, until 40 s after boot) lets you watch it happen with `boot_log.py` connected.

### ESPHome

- Lists in packages concatenate (`esphome: includes:` from every package ends up in one list); maps merge, with `tab5.yaml` winning. Paths in `includes:` are relative to the package file.
- Image ids are `image::Image *`. LVGL widgets take `get_lv_image_dsc()`, which is virtual: `lz4_image` overrides it to mark the descriptor compressed.
- `text` cannot name an action variable; the debug actions use `message`.
- A script with `mode: single` that is already running logs a warning and skips the new call. `refresh_golden` does this at boot; it is harmless.
- A swipe is sent to the first ancestor without `gesture_bubble`, which LVGL sets on every child: the page, unless something stops it. The Tube's card column clears it to take up and down swipes, so it passes left and right on to `slide_pane` itself.
- `lvgl` image validation knows only ESPHome image ids, so a widget defined in YAML always needs one; C++ can change its source afterwards.
- YAML reads a bare `Off` (and `On`, `Yes`, `No`) as a boolean: quote it in a select's `options`.

### LVGL 9.6

- `lv_obj_has_flag(obj, LV_OBJ_FLAG_HIDDEN)` is deprecated: use `lv_obj_is_hidden`.
- Mixing an enumerator and an integer in `?:` warns: cast the enumerator, as in `static_cast<lv_opa_t>(LV_OPA_COVER)`.
- `lv_anim_start` applies the first value at once, so `lv_animimg_start` draws a source immediately: give it valid sources first.
- A label with `long_mode: DOT` shortens its text with dots only at a fixed size: one whose height follows its text wraps instead. `ui.label` gives such a label one line of its font (`ui.line_height`, from `ui.LINE`, checked against the fonts by `tests/test_layout.py`).
- An image widget centres its picture by default (`LV_IMAGE_ALIGN_CENTER`): a widget narrower than its picture, as Yoshi's behind the house, needs `lv_image_set_inner_align(obj, LV_IMAGE_ALIGN_TOP_LEFT)` for an offset to place it.
- An arc's indicator can be drawn with a picture (`arc_image_src`), centred on the arc; ESPHome's YAML has no key for it, so `bind_panes` sets the room card's.
- Compressed images are decoded on the draw path into the image cache. If the cache were smaller than the pictures in use, every redraw would decompress again; `lz4_image` sizes it to hold them all.

### The board

- Without a battery the charger's status output blinks at about 2 Hz. Sampling it once a second aliases and can read steady; `tab5.yaml` reads it every 250 ms.
- The backlight follows its PWM duty cycle linearly, as M5Stack's own driver (M5GFX) drives it: 44.1 kHz, no gamma. With ESPHome's defaults (gamma 2.8) every level below 50 % fell under 14 % duty and the lower half of the brightness sliders made no visible change; `tab5.yaml` sets `gamma_correct: 1.0` and 44.1 kHz.
- The debug pose (`debug_golden_pose`) lasts only until the next five-second refresh, which may put Yoshi back to bed in his bed hours, and plays where he is. A trip (an outing, the walk to a sleeping spot) moves only while the scene is on screen and the panel awake; the five-second refresh jumps one to its end otherwise, so captures taken off screen show him at rest.

## Decisions

### Drawing

| Decision | Alternatives tried or weighed | Evidence |
| --- | --- | --- |
| One LVGL draw unit | Two draw units, one on each core | About 10 % more of a core in draw threads, frames no faster: most of the loop is LVGL's bookkeeping, not drawing |
| Rotate each changed rectangle | One bounding box per update | Twinkling lights: 13–15 % → 3–7 % of the screen rotated |
| Don't wait for the panel's switch after queuing a frame; repair into the previously shown buffer | Wait on every present; cycle three buffers | The main loop stops blocking for up to 20.7 ms per update; repairs cover two frames, not three ([Performance](performance.md#what-the-cpu-spends)) |
| One object per firework burst, drawn by a callback | Twelve spark objects per burst | Main loop ~32 % → 22–26 % of a core during fireworks |
| Screensaver as a second set of widgets and pictures, drawn at its own scale | Enlarging the hero with LVGL's `transform_scale`; moving the hero's widgets | A transformed object is drawn into a layer and scaled in software on every redraw, blurs the pictures, and cannot add the wider landscape. Moving widgets would need every position twice in C++. The second set costs flash (estimated below) and RAM for the widgets, and only the view on show does any work |

### Flash and pictures

| Decision | Alternatives tried or weighed | Evidence |
| --- | --- | --- |
| Pictures LZ4-compressed by a local `image:` platform | Raw DEFLATE, PNG, QOI, `runtime_image`, 8-bit palettes | On these pictures: LZ4 69,755 bytes, DEFLATE 59,534, PNG 92,473, QOI 109,360 (from 1,521,381). DEFLATE needs a decoder of our own and `runtime_image` decodes PNG and QOI only through the main loop into a full buffer; palettes lose colour. LZ4 is read by LVGL's own decoder and cache. Firmware 55.6 % → 24.6 % |
| Heroes on other panes described as shapes (`vector.py`) and stored as compressed pictures | Drawing the shapes on the panel | Drawing them saved flash before pictures were compressed (79.1 % → 55.6 % of the app partition), but LVGL anti-aliases each triangle of a polygon on its own, which left hairlines along the edges the triangles share. As LZ4 pictures the five cost 31,870 bytes of flash and 2.7 MB of image cache, and cairo draws the outlines |
| One picture per landscape | Transparent strips around an opaque middle | The split saved the alpha plane in flash; compressed, that plane costs almost nothing |
| Image cache sized from the pictures | A fixed size | Holds every picture decompressed (3.3 MiB of 32 MiB PSRAM), so each is decompressed once per boot |
| Fonts left as ESPHome generates them, with glyph sets cut to what a font shows | Compressing glyphs | About 220 KiB; not worth a second custom path. `f64` shows temperatures and the cost only: digits and a few signs saved 51,250 bytes |
| Shared styles for the properties most widgets set (`ui.STYLES`, the button looks) | A local property per widget | 8,415 → 6,442 local style sets in `setup()`, 18,844 bytes of flash |

Should ESPHome's `file` image platform gain compression, set `IMAGE_PLATFORM` in `tools/dashboard/build.py` back to `file` and remove `components/lz4_image`.

### Code organisation

| Decision | Alternatives tried or weighed | Evidence |
| --- | --- | --- |
| Everything generated under `generated/`, hand-written firmware in `packages/` ([ADR 4](../../tab%20m8/docs/adr/0004-separate-generated-from-hand-written-source.md)) | Generated files beside hand-written ones, marked by a notice; not committing them; a `.generated` file suffix | A path says whether a file may be edited, and `make check` fails on anything under `generated/` the generator did not write. ESPHome resolves `includes:` from the configuration folder and copies headers flat, so the C++ includes keep their bare names |
| Behaviour shared with Android written once in a Python subset, transpiled to C++ and Java | The same logic hand-written in C++ and Java; tables read by an interpreter on each side; one C++ core compiled for Android with the NDK | Two hand-written copies drift. Interpreters are still written twice, and so is whatever does not fit a table. The NDK adds native builds and JNI to the Android panel. The transpiler is the only copy, its output is readable, and the tests compare all three runs number by number. Android can switch to the generated C++ later |
| The generated C++ turns fused multiply-add off (`logic_runtime.h`'s `LOGIC_FP_CONTRACT_OFF` around each logic header: `#pragma GCC optimize("fp-contract=off")` on GCC, `#pragma STDC FP_CONTRACT OFF` on clang) | The firmware's default; the same flag for the whole firmware | GCC 14 for the ESP32-P4 builds `-std=gnu++20`, where contraction is on by default: the firmware's ELF had `fmadd.s` in `tube_logic::place_train`, `journeys_logic::bar`, `yoshi_logic` and `festive_logic`. Java rounds each step, so a fused sum could round a marker's or a bar's pixel differently on the two panels. With the pragma the logic has none; the rest of the firmware keeps its flags. The host test compiles without a contraction flag, and with GCC at `-ffp-contract=fast`, and checks the logic's assembly has no fused instruction. Cost: GCC's pragma gives each logic function an `optimize` attribute, and GCC does not inline a function into a caller with other options ("optimization level attribute mismatch"), so the hand-written C++ calls each logic function it uses (a call per use; the logic's own calls inline among themselves) |
| Debug actions stay in the default build | A build without them | The device scripts need them, and they sit behind the encrypted API; remove `debug_screenshot` from `tab5.yaml` for a build without |

## Measuring

- **Flash.** `make compile` prints the share of the app partition. For a breakdown, `riscv32-esp-elf-nm -S --size-sort -C` over the ELF lists symbols by size; picture and glyph arrays appear as `setup()::uint8_t_id_N`, which `src/main.cpp` maps to image and font ids. `python -m esp_idf_size --archives <map>` (in ESP-IDF's Python environment) splits by library.
- **CPU.** Include `packages/profile.yaml` and run `tools/device/profile.py` in the state to measure ([Debugging](debugging.md#cpu-profile)).
- **Pictures.** `make doc-shots` recaptures the documented scenes; compare with the committed ones (only the clock and forecast text should differ). `make pose-sheet` shows every pose by day and night; `make panel-check` compares LVGL's frame with what the panel shows.
