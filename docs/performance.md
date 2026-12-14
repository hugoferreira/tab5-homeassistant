# Performance

The Tab5's panel is a 720 × 1280 portrait MIPI DSI screen used in landscape, and LVGL renders in software on the ESP32-P4. The project's local MIPI DSI component ([`components/mipi_dsi`](../components/mipi_dsi), based on ESPHome 2026.11.2 and tested with ESP-IDF 5.5.6) connects the two so that only what changed is redrawn, rotated and shown. [Upstream MIPI DSI component](https://github.com/esphome/esphome/tree/2026.11.2/esphome/components/mipi_dsi)

## Display path

- **Direct mode**: LVGL keeps one complete landscape frame in its buffer and redraws only the areas it invalidates.
- **Two panel framebuffers**: the panel shows one while the other is prepared; switching happens between refreshes, so nothing tears.
- **Changed areas only**: each framebuffer keeps a short list (up to 16) of the areas that no longer match LVGL's frame. After each refresh those areas are rotated into the framebuffer being prepared by the P4's pixel-processing accelerator (PPA), one rectangle at a time. Rectangles are merged only when that costs no extra pixels, or at the smallest cost when the list is full, so scattered changes (a twinkling bulb on the roof, one on a pine, Yoshi's tail) don't grow into one large box.
- **Pane slides**: a swipe keeps the outgoing pane in its framebuffer and renders the incoming pane once. It then copies two spans of scanlines per frame and switches the panel to each completed frame between refreshes; both snapshots stay fixed throughout. If widgets change during the slide, LVGL redraws the active pane once the slide finishes. Before this, a synchronized LVGL animation presented three frames per swipe; the compositor presents 12–14 frames per swipe, a median of about 46 fps across 14 slides on the device. The 60 MHz pixel clock and 940 × 1324 total timing give a refresh rate of about 48.2 Hz ([ILI9881C panel timings](../components/mipi_dsi/models/m5stack.py)).

## Sleep mode

Sleep mode's red comes from the display, not from a palette: after an area is rotated into the framebuffer, a pass over the same area maps each pixel to a shade of red by its brightness (red = 1.2 × brightness − 0.1). Widgets, pictures and colours set in code therefore all turn red. The pass runs on the CPU, but only over the areas that changed, which at night are few.

## What the CPU spends

ESPHome's main loop, LVGL included, runs on core 1; core 0 is almost idle. Measured on the device over 30-second windows (see [Debugging](debugging.md#cpu-profile)), in share of one core:

| On screen | Main loop | Screen rotated per update |
| --- | --- | --- |
| Home in sleep mode | ~7 % | 1–2 % |
| Home with the Christmas lights twinkling | ~13 % | 3–7 % |
| Home with New Year's Eve fireworks | 22–26 % | 2–7 % |

Nearly all of it is LVGL: deciding what to redraw and drawing it. Wi-Fi, the Home Assistant connection, sensors and the festive animation code each take about 1 % or less.

Changes that got here, measured before and after:

| Change | Effect |
| --- | --- |
| Rotate each changed area separately instead of one bounding box | Twinkling lights: 13–15 % → 3–7 % of the screen rotated, about a third less rotation time |
| Draw each firework burst as one object with a draw callback, instead of 12 spark objects | Fireworks: main loop ~32 % → 22–26 %, rotation 5–16 ms → ~3 ms per update |
| Read the charger's status pin every 250 ms instead of over I²C on every loop pass | ~1.2 % of the loop; 250 ms still catches the ~2 Hz blinking that means no battery |
| LVGL's shadow cache, and one opacity change per bulb for the twinkle | The bulbs' identical glows are copied rather than blurred again |
| Festive motion and the twinkle only while Home shows, still in sleep mode | No work for a scene nobody sees |

Tried and left out: rendering with two LVGL draw units on both cores (with LVGL's FreeRTOS layer). The draw threads took about 10 % of a core while the main loop fell only from ~14 % to ~12.5 %, and frames were no faster, because most of the loop's time is LVGL's own bookkeeping rather than drawing.

## Flash

Pictures are stored uncompressed (two bytes a pixel, three with transparency), so they dominate the firmware. The heroes of Forecast, Lights & TV and Power, the purifier and the TV art are therefore drawn on the panel from a short list of shapes ([`tools/dashboard/vector.py`](../tools/dashboard/vector.py)): rounded rectangles and circles, polygons (split into triangles) and lines. The same list produces the C++ tables the panel draws (`packages/dashboard-art.h`) and an SVG for previews. This took the firmware from 79.1 % to 55.6 % of the 7.75 MiB app partition. Corners that a shape crosses are rounded off by drawing the page's colour around the card's outline.

Yoshi's 31 frames are LZ4-compressed: [`images/render.py`](../images/render.py) writes them to `images/yoshi-frames.h` as LVGL image descriptors (RGB565 with an alpha plane, transparent pixels set to black so they compress better), since ESPHome's image component cannot compress. That took them from 1,143,156 bytes to 73,522 and the firmware from 55.6 % to 42.4 %. LVGL decompresses a frame the first time it is drawn and keeps it in its image cache (1.25 MiB of PSRAM, enough for every frame), so the cost is one decompression of 36 KiB a frame per boot; with the Christmas lights twinkling the main loop measured 12–15 % of a core, as before. The cache and the LZ4 decoder are enabled in `components/mipi_dsi/display.py`, alongside the shadow cache.

What remains is mostly Home's landscape (about 0.9 MiB), the fonts (about 220 KiB) and the moon's eight phases (about 225 KiB).
