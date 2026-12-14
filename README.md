# Tab5 ESPHome

ESPHome firmware for the M5Stack Tab5 with a Home Assistant touchscreen panel. It shows live weather, room conditions, power readings, and alerts, and controls lights, the purifier, and TV playback. It also exposes the display backlight, battery voltage and current, charging status, and Wi-Fi signal through the encrypted ESPHome API. See [the Tab5 hardware inventory](docs/tab5.md) for the rest of the board.

See [the design language](docs/design-language.md) for the landscape layout, colour roles, typography, and touch controls.

## Panes

The panel has six panes in a loop. Swipe left for the next pane and right for the previous one; the dots at the bottom show the position. Every pane has a light and a dark theme. **Theme** in the Status dialog sets Light, Dark or Auto, which follows sunset and sunrise. The screenshots below were captured from the Tab5 itself with live data (see [Screenshots](#screenshots)).

### 1. Home

<table>
<tr><th>Light</th><th>Dark</th></tr>
<tr>
<td><img src="docs/screens/1-home-light.png" alt="home pane, light theme" width="420"></td>
<td><img src="docs/screens/1-home-dark.png" alt="home pane, dark theme" width="420"></td>
</tr>
</table>

The hero card shows the time, the outside temperature, the current condition and today's high, low and rain outlook. Its drawing changes with the sun, not with the theme: by day the house sits in a green valley; after sunset the sky fills with stars, the windows glow and the current moon phase appears. The sky to the right of the text shows the current weather at the scene's scale: the sun, clouds, rain, snow or a thunderstorm, and fog lying in the valley. The hero is composed in layers: the sky's colour and its stars at the back, the weather in the sky, then the landscape (hills, pines and the house, one picture by day and one by night), so rain and snow fall behind the house and the pines. Rain and storms also dim the sky and the landscape and snow lightens them, by recolouring them rather than with more pictures. From 1 to 30 December, strings of twinkling Christmas lights hang under the roofline and across the two front pines, each with a star on top. Other festivities have their own touches ([`tools/dashboard/festive.py`](tools/dashboard/festive.py)): on New Year's Eve Yoshi wears a party hat and fireworks go up after dark, sparse from 21:00 and a volley from 23:55; on New Year's Day confetti lies on the grass and a sign above the door shows the year; at São João (23–24 June) bunting runs from the chimney to the pines and paper lanterns rise behind the hills at night; at Easter (Sunday and Monday, worked out on the panel each year) coloured eggs hide in the grass; at Halloween a pumpkin sits by the door, the windows glow orange, bats cross the night sky and Yoshi wears a witch's hat; on Bonfire Night a bonfire burns on the hill under fireworks until 23:00; on Valentine's Day hearts fill the windows. Snow settles on the roof and the pines, puddles gather by the pines in the rain, and a cloudy night has no stars; the moon hides behind the clouds ([`tools/dashboard/sky.py`](tools/dashboard/sky.py)). Yoshi, the golden retriever by the door, is described [below](#yoshi). The cards on the right show the living-room temperature and humidity, the TV lights and the purifier; tap a card to switch it. The strip at the bottom shows the most urgent alert. **Status** opens the tablet readings (Wi-Fi, battery, charging), the three screen brightness levels (in use, idle by day, at night) and the theme choice. **Online** shows the Home Assistant connection.

#### Yoshi

Yoshi, our golden retriever, is animated and shows what the house is doing. The first matching state wins, from top to bottom: a water leak, the entrance door open, an arrival in the last 30 seconds, sunrise, night, someone home, otherwise waiting by the door. At night Yoshi sleeps in a spot picked at random (curled up five times out of ten, sprawled three, belly up two). Every 15–45 minutes he wakes, circles two or three times with his nose to the floor, and settles in a new spot. Each pose loops two or three frames at about half a second a frame; after sunset the sprite is tinted to match the night sky.

<table>
<tr><td align="center"><img src="docs/golden/awake.gif" alt="Yoshi awake" width="160"><br><sub>Waiting by the door (default)</sub></td><td align="center"><img src="docs/golden/lying.gif" alt="Yoshi lying" width="160"><br><sub>Someone is home</sub></td><td align="center"><img src="docs/golden/happy.gif" alt="Yoshi happy" width="160"><br><sub>30 s after someone arrives</sub></td><td align="center"><img src="docs/golden/alert.gif" alt="Yoshi alert" width="160"><br><sub>Entrance door open</sub></td><td align="center"><img src="docs/golden/sniffing.gif" alt="Yoshi sniffing" width="160"><br><sub>Water leak detected</sub></td></tr>
<tr><td align="center"><img src="docs/golden/stretch.gif" alt="Yoshi stretch" width="160"><br><sub>Sunrise</sub></td><td align="center"><img src="docs/golden/asleep.gif" alt="Yoshi asleep" width="160"><br><sub>Night: curled up</sub></td><td align="center"><img src="docs/golden/sprawl.gif" alt="Yoshi sprawl" width="160"><br><sub>Night: sprawled</sub></td><td align="center"><img src="docs/golden/bellyup.gif" alt="Yoshi bellyup" width="160"><br><sub>Night: belly up</sub></td><td align="center"><img src="docs/golden/circling.gif" alt="Yoshi circling" width="160"><br><sub>Night: looking for a new spot</sub></td></tr>
</table>

The poses are drawn in [`tools/dashboard/golden.py`](tools/dashboard/golden.py). `images/render.py` turns them into the firmware's frames and `tools/golden_gifs.py` into the GIFs above.

### 2. Forecast

<table>
<tr><th>Light</th><th>Dark</th></tr>
<tr>
<td><img src="docs/screens/2-forecast-light.png" alt="forecast pane, light theme" width="420"></td>
<td><img src="docs/screens/2-forecast-dark.png" alt="forecast pane, dark theme" width="420"></td>
</tr>
</table>

The left card shows the current temperature and condition, today's high and low, and tiles for rain, wind, humidity and daylight. The top right card shows the next 12 hours with an icon, temperature and rain amount per hour. The bottom card shows the coming days with rain totals and a temperature range bar; today's bar marks the current temperature. **Updated** shows when Home Assistant last sent the forecast.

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

One card per room shows the temperature and humidity, with PM2.5 for the living room and CO₂ for the office. The chips grade the air quality: PM2.5 uses the EPA 2024 bands (Clean up to 9 µg/m³, Moderate up to 35.4, then Poor) and CO₂ uses Good below 800 ppm, Fair below 1000, Stuffy below 1500, then Poor. The purifier card sets the fan to Off, Low, Medium or High.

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

### Sleep mode

From 02:00 until dawn the panel sleeps: every pane keeps the dark layout but shows each colour as a shade of red on black, like a phone's night stand mode, and the speaker is muted (do not disturb). At dawn the panel returns to the dark theme and unmutes, and Auto then switches to light at sunrise. Dawn comes from `sun.sun`'s `next_dawn`; without it the panel wakes at sunrise. The **Sleep mode** switch in Home Assistant turns sleep on or off in between; the schedule acts again at the next 02:00 or dawn.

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
</table>

The display applies the red mapping while it rotates LVGL's frame into the panel buffers (red = 1.2 × brightness − 0.1), so widgets, images and colours set in code all turn red without a separate palette. While asleep this uses CPU rotation instead of the PPA, which is slower but only affects the few redraws at night.

While an over-the-air update writes flash, the panel shows Yoshi asleep on black with the progress underneath, so it doesn't look hung.

## Build

Use ESPHome 2026.11.2 or later. This configuration targets the connected Tab5’s ESP32-P4 revision 1.0 and 16 MB flash. On a fresh checkout, copy `secrets.example.yaml` to `secrets.yaml`, generate the API key and setup access point password, then set `wifi_ssid` and `wifi_password` for your 2.4 GHz network. The API key also authenticates and encrypts over-the-air updates.

This unit uses `panel: ili9881c`. Its GT911 initially responded at I²C address `0x14`, then switched to `0x5D` after ESPHome reset it. For another unit, set `panel` near the top of `tab5.yaml` to match its screen. ESPHome documents that some units labelled ST7123 have an ST7121. If touch events appear in the logs but the LCD stays blank, try the other ST profile. [ESPHome panel selection](https://esphome.io/components/display/mipi_dsi/)

| Screen hardware | `panel` value |
| --- | --- |
| ILI9881C with GT911 touch | `ili9881c` |
| ST7123 LCD and touch | `st7123` |
| ST7121 LCD and touch | `st7121` |

```sh
esphome config tab5.yaml
esphome compile tab5.yaml
```

Use `esphome -s panel st7123 compile tab5.yaml` to build another profile without editing the file. Each profile writes `firmware.factory.bin` for USB installation and `firmware.ota.bin` for updates under `.esphome/build/m5stack-tab5-<panel>/build/`.

## First installation

1. Connect the Tab5 by USB-C. Check the serial path and run `esphome run tab5.yaml --device /dev/cu.usbmodem2101` to install and open serial logs. If it fails to enter download mode automatically, hold the Tab5’s power button until the green LED flashes and retry. The first install replaces the firmware on the ESP32-P4.
2. Look for the Home Assistant panel. Touch the panel and check for `Touch at (x, y)` in the serial log.
3. The Tab5 joins the Wi-Fi network configured in `secrets.yaml`. To provision the existing firmware or recover from a failed Wi-Fi connection, join **Tab5 Setup** with `setup_ap_password` from `secrets.yaml`. Open `http://192.168.4.1/` if the setup page does not open automatically, then select your network and enter its password.
4. Add the discovered **M5Stack Tab5** in Home Assistant. Use `m5stack-tab5.local` if adding it manually and provide `api_encryption_key` when prompted. Subsequent updates can use `esphome run tab5.yaml --device m5stack-tab5.local`.

## Home Assistant control

The landscape display opens on **Home**. Swipe forward for **Forecast**, **Lights & TV**, **Air & Comfort**, **Power**, and **Doors & Alerts**, then back to **Home**. Swipe the other way to reverse the order. Tap **Status** on **Home** for the tablet readings, screen brightness and theme. Ten minutes after the last touch the panel shows **Home**, then alternates **Home** and **Forecast** every five minutes until it is touched again.

Without a battery the charger blinks its status output; the panel then switches charging off, reports the battery voltage, current and charging state as unknown, and shows **No battery** in the Status dialog. Fitting a battery (bus above 6 V) turns charging back on. Changing a brightness level, in Home Assistant or the Status dialog, shows that level for four seconds even when another level is in use, then returns to the level for the moment.

On **Power**, tap a device icon to switch its plug on or off. The **Server** plug is locked: a double tap opens a confirmation dialog.

The slide keeps the outgoing pane in its framebuffer and renders the incoming pane once. It then copies two spans of scanlines per frame and switches the LCD to each completed frame between refreshes. Both snapshots stay fixed throughout the animation. If widgets change during the slide, LVGL redraws the active pane once the slide finishes. This uses the project’s local MIPI DSI component, based on ESPHome 2026.11.2 and tested with ESP-IDF 5.5.6. [Upstream MIPI DSI component](https://github.com/esphome/esphome/tree/2026.11.2/esphome/components/mipi_dsi)

On the connected ILI9881C Tab5, the synchronized LVGL animation presented three frames per swipe before pane caching. The cached compositor presented 12–14 frames per swipe across 14 on-device slides, with a median of about 46 fps during the animation. The configured 60 MHz pixel clock and 940 × 1324 total timing give a panel refresh rate of about 48.2 Hz. [ILI9881C panel timings](components/mipi_dsi/models/m5stack.py)

Adjust the [entity mappings](packages/dashboard-entities.yaml) for your instance. After pairing the Tab5, add the [Tab5 Dashboard automation](home-assistant/tab5-dashboard.yaml) using Home Assistant’s automation YAML editor. If you change the node name or entity mappings, check the automation’s event entity ID, actions, and targets as well. The automation routes a fixed list of panel commands and sends back the hourly and daily forecast, contact timestamps, presence times and plug states. It finds each plug's switch from the device of its power sensor, so only the power sensors need mapping. Update it whenever the firmware's `panel_forecast`, `panel_contacts` or `panel_plugs` actions change. The [panel package](packages/home-assistant.yaml) rotates the display and touch coordinates together.

[ESPHome command-line guide](https://esphome.io/guides/cli/) · [Wi-Fi setup portal](https://esphome.io/components/captive_portal/) · [M5Stack factory firmware restore](https://docs.m5stack.com/en/guide/tab5/restore_factory)

## Screenshots

The firmware includes a debug screenshot server in [`packages/debug-screenshot.yaml`](packages/debug-screenshot.yaml). Turn on the **Screenshot server** switch (diagnostic, off after every restart), then fetch the current screen as a 1280 × 720 BMP:

```sh
curl -o screen.bmp http://m5stack-tab5.local:8765/
```

The `debug_show_page` API action (0 = Home … 5 = Doors & Alerts) shows a pane without a swipe, so a script can step through the panes and themes. The `debug_golden_pose` action (`pose`: one of the names in `golden.py`) shows a pose until the next five-second refresh, and `debug_golden_shuffle` makes Yoshi wake, circle and settle in a new night spot. `debug_sky` (`state`: a Home Assistant weather state such as `rainy` or `fog`) draws that weather in the Home sky until the weather entity changes. `debug_daylight` (`mode`: 0 day, 1 night, -1 follow the sun) switches Home's art without waiting for the sun. `debug_update_screen` (`message`: the progress text, or empty to hide it) shows the update screen. `debug_xmas` (`mode`: 1 on, 0 off, -1 follow the calendar) shows or hides the Christmas lights. `debug_festivity` (`name`: `nye`, `newyear`, `saojoao`, `easter`, `halloween`, `bonfire`, `valentine`, `none`, or empty to follow the calendar) shows a festivity. Remove the package from `tab5.yaml` to drop all of these from the firmware.
