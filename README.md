# Tab5 ESPHome

ESPHome firmware for the M5Stack Tab5 with a Home Assistant touchscreen panel. It shows live weather, room conditions, power readings, and alerts, and controls lights, the purifier, and TV playback. It also exposes the display backlight, battery voltage and current, charging status, and Wi-Fi signal through the encrypted ESPHome API. See [the Tab5 hardware inventory](docs/tab5.md) for the rest of the board.

See [the design language](docs/design-language.md) for the landscape layout, colour roles, typography, and touch controls.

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

On **Power**, tap a device icon to switch its plug on or off. The **Server** plug is locked: a double tap opens a confirmation dialog.

The slide keeps the outgoing pane in its framebuffer and renders the incoming pane once. It then copies two spans of scanlines per frame and switches the LCD to each completed frame between refreshes. Both snapshots stay fixed throughout the animation. If widgets change during the slide, LVGL redraws the active pane once the slide finishes. This uses the project’s local MIPI DSI component, based on ESPHome 2026.11.2 and tested with ESP-IDF 5.5.6. [Upstream MIPI DSI component](https://github.com/esphome/esphome/tree/2026.11.2/esphome/components/mipi_dsi)

On the connected ILI9881C Tab5, the synchronized LVGL animation presented three frames per swipe before pane caching. The cached compositor presented 12–14 frames per swipe across 14 on-device slides, with a median of about 46 fps during the animation. The configured 60 MHz pixel clock and 940 × 1324 total timing give a panel refresh rate of about 48.2 Hz. [ILI9881C panel timings](components/mipi_dsi/models/m5stack.py)

Adjust the [entity mappings](packages/dashboard-entities.yaml) for your instance. After pairing the Tab5, add the [Tab5 Dashboard automation](home-assistant/tab5-dashboard.yaml) using Home Assistant’s automation YAML editor. If you change the node name or entity mappings, check the automation’s event entity ID, actions, and targets as well. The automation routes a fixed list of panel commands and sends back the hourly and daily forecast, contact timestamps, presence times and plug states. It finds each plug's switch from the device of its power sensor, so only the power sensors need mapping. Update it whenever the firmware's `panel_forecast`, `panel_contacts` or `panel_plugs` actions change. The [panel package](packages/home-assistant.yaml) rotates the display and touch coordinates together.

[ESPHome command-line guide](https://esphome.io/guides/cli/) · [Wi-Fi setup portal](https://esphome.io/components/captive_portal/) · [M5Stack factory firmware restore](https://docs.m5stack.com/en/guide/tab5/restore_factory)
