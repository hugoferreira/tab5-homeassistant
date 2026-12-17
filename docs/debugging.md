# Debugging

[`packages/debug-screenshot.yaml`](../packages/debug-screenshot.yaml) adds a screenshot server and a set of API actions for checking the panel without waiting for the right time, weather or date. Remove the package from `tab5.yaml` to drop all of them from the firmware.

## Screenshots

Turn on the **Screenshot server** switch (diagnostic, off after every restart), then fetch the screen as a 16-bit BMP:

```sh
curl -o screen.bmp http://m5stack-tab5.local:8765/        # LVGL's frame, 1280 × 720 (red in sleep mode)
curl -o panel.bmp http://m5stack-tab5.local:8765/panel    # the framebuffer the panel shows, 720 × 1280 portrait
```

`/panel` is what the display path actually produced, after rotation and the sleep-mode filter. Rotated by 90°, it should match `/` apart from anything that animated between the two requests.

## Debug actions

Call them from Home Assistant (**Developer tools › Actions**, `esphome.m5stack_tab5_<action>`) or from a script with `aioesphomeapi`. `debug_daylight`, `debug_bedtime`, `debug_xmas` and `debug_festivity` hold until you set them back to -1 or empty; the others last until the next real change, as the table says.

| Action | Parameter | Effect |
| --- | --- | --- |
| `debug_show_page` | `page`: 0 Home, then the panes in house.yaml's order | Shows a pane without a swipe; counts as a touch, so the screensaver and idle rotation wait |
| `debug_golden_pose` | `pose`: a pose name in `golden.py` | Shows a pose until the next five-second refresh |
| `debug_golden_shuffle` | | In bed: Yoshi gets up, walks to a new spot, circles and settles there (on the next step on screen) |
| `debug_golden_outing` | `outing`: an activity in `yoshi.yaml` (`play`, `pine`, `pond`, `splash`, `reflection`, `dizzy`, `laps`, `watch`, `chase`, `zoomies`, `roll`, `scratch`, `stretch`, `tail`, `squirrel`, `bird`, `pounce`, `shake`; `play` and `pounce` pick a toy, `play_ball` names one; `laps` picks a direction, `laps_left` names one), or `spot` | Starts it on the next step on screen, from where he rests, whatever the weather or the time (`pond`, `splash`, `reflection` and `laps` only mean something full screen), or picks a new sleeping spot |
| `debug_sky` | `state`: a Home Assistant weather state, such as `rainy` or `fog`, or empty for the weather entity's | Draws that weather in the Home sky until the weather entity changes |
| `debug_daylight` | `mode`: 0 day, 1 night, -1 follow the sun | Switches Home's art without waiting for the sun (Yoshi's bed hours still follow the clock) |
| `debug_xmas` | `mode`: 1 on, 0 off, -1 follow the calendar | Shows or hides the Christmas lights |
| `debug_bedtime` | `mode`: 0 up, 1 in bed, -1 follow the bed hours | Yoshi up or in bed regardless of the clock (`scene.bedtime` and `scene.wake` in `house.yaml`) |
| `debug_festivity` | `name`: `nye`, `newyear`, `saojoao`, `easter`, `halloween`, `bonfire`, `valentine`, `birthday`, `anniversary`, a celebration's key (its name in lower case, see [Festivities](festivities.md#the-households-celebrations)), `none`, or empty for the calendar | Shows a festivity; fireworks run at three bursts regardless of the time |
| `debug_update_screen` | `message`: the progress text, or empty to hide it | Shows the update screen |
| `debug_status` | `show`: true or false | Opens or closes the Status dialog, as its button and **Close** would; `debug_show_page` closes it too |
| `debug_screensaver` | `show`: true or false | Starts or leaves the screensaver, as a double tap or a touch would; `debug_show_page` leaves it too |
| `debug_slide` | `forward`: true for the next pane, false for the previous | Slides panes as a swipe would, to measure the slide path |

## Colour calibration

The **Colour calibration** switch shows one colour patch full screen with three sliders (and − / + buttons) for what the display actually sends, in its RGB565 steps: red and blue 0–31, green 0–63. Each value also shows its offset from the uncorrected colour. A tap on the colour hides the controls; **Save and next** records the match and keeps it on the device across restarts. Each patch opens at its last match (saved on the device, else the one in `calibration/`), so a session can stop and resume; **Reset** goes back to the uncorrected colour. While the mode is on, the backlight holds the "while in use" level, sleep mode's red filter is off, and the screensaver and idle dimming wait.

1. `make calibration-swatches` draws the same patches as a PNG tagged sRGB (`OUT=` sets the path). Open it in a colour-managed viewer (Preview, Safari) on a profiled screen.
2. `make calibrate` switches the mode on and records each saved match to `calibration/matches.json` until Ctrl-C or **Exit** on the panel. A patch saved again replaces its earlier match.
3. Match White (N0) first, the neutral ramp next, then the primaries; the palette patches (T1–T8) are kept out of any fit and check it.

The patches are listed in `tools/dashboard/calibration.py`; `make generate` writes them, and the correction tables fitted from `calibration/matches.json`, to `generated/packages/calibration-patches.h` ([Colour calibration](colour-calibration.md)). `make panel-check` turns the correction off while it compares, since the LVGL capture is uncorrected.

## CPU profile

[`packages/profile.yaml`](../packages/profile.yaml) is off by default: uncomment its line under `packages:` in `tab5.yaml` while measuring. Every 30 seconds it logs:

- **`runtime_stats`**: the time each ESPHome component spent in its loop.
- **`profile`**: each FreeRTOS task's share of a core over those 30 seconds. With two cores the shares add up to 200 %; `IDLE0` and `IDLE1` are the idle time of each core.
- **`Free memory`** (`profile`): free internal RAM and PSRAM, their lowest since boot, and PSRAM's largest free block. The image cache grows in PSRAM as pictures are first drawn.
- **`Partial redraw`** (from the display, every 64 updates): the update rate, the share of the screen rotated and in how many rectangles, the rotation time, and the time spent waiting for the panel.

It also sets the logger to debug level, which costs some CPU itself, so turn it off again afterwards. [Performance](performance.md) has the latest measurements.

## Device scripts

[`tools/device/`](../tools/device/) drives these actions over the ESPHome API (`make venv` installs what it needs; it reads the API key from `secrets.yaml` and takes the address from `TAB5_HOST`, default `m5stack-tab5.local`). Each script runs in a session (`common.session`) that puts the theme, sleep mode, photo screensaver switch, screenshot server, debug overrides and page back as they were when it ends, also when it fails:

| Script | Use |
|---|---|
| `doc_shots.py <outdir> kind:tod:value …` | The weather and festivity crops in `docs/` (`sky:day:rainy`, `fest:night:nye`) |
| `screens.py <outdir>` | The README's captures (`make screens` writes them to `docs/screens`): every pane in house.yaml's order as `<n>-<kind>-{light,dark,sleep}.png`, the Status dialog as `status-{light,dark}.png` and the screensaver as `screensaver-{day,night}.png` (with the photo screensaver off). With `PHOTO=<file>` (`make screens PHOTO=…`) and a home with `photos`, also the photo screensaver showing that file as `screensaver-photo.jpg`, prepared as Home Assistant prepares it and posted against the panel's own request; Home Assistant's answer to that request is refused, which leaves one warning in its log. The panes show live data, so capture when the house and TfL have something to show; the Tube pane waits 40 s for Home Assistant's first answer and Journeys 130 s (a drive's card may still be waiting: Waze is asked at most every 18 minutes) |
| `pane_shots.py <outdir> Theme:page …` | Single panes in given themes, as BMPs |
| `fest_shots.py tod:fest …` | Full screenshots of festivities in the temporary folder |
| `panel_check.py` | Compares what LVGL drew with what the panel shows |
| `burst_frames.py` | Consecutive frames of a firework burst |
| `profile.py name:sleep:page:fest:night` | Runs `profile.yaml` in a given state and prints the CPU shares |
| `boot_log.py [seconds] [--until-safe]` | Follows the log from the moment the panel is back after a flash, including the crash report from the previous boot; with `--until-safe` it fails on a crash, a rollback, or a build time other than the last compile's |
| `pose_shots.py <out.png>` | Yoshi in every pose, by day and by night, on one sheet |

Run them from the repository root, with the screenshot package in the firmware. The Makefile wraps the common ones: `make boot-log`, `make screens`, `make doc-shots`, `make pose-sheet`, `make panel-check`. A crash on the first boot after a flash, and how to resolve its addresses, is covered in [Developer notes](developer-notes.md#a-crash-on-first-boot).
