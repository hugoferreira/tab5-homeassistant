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
| Only the scene's view on show is kept up to date (hero or screensaver); the other's Yoshi is stopped | No redraws behind the screensaver |

Tried and left out: rendering with two LVGL draw units on both cores (with LVGL's FreeRTOS layer). The draw threads took about 10 % of a core while the main loop fell only from ~14 % to ~12.5 %, and frames were no faster, because most of the loop's time is LVGL's own bookkeeping rather than drawing.

## Flash

Stored uncompressed (two bytes a pixel, three with transparency), pictures dominated the firmware. The heroes of Forecast, Lights & TV and Power, the purifier and the TV art are therefore drawn on the panel from a short list of shapes ([`tools/dashboard/vector.py`](../tools/dashboard/vector.py)): rounded rectangles and circles, polygons (split into triangles) and lines. The same list produces the C++ tables the panel draws (`packages/dashboard-art.h`) and an SVG for previews. This took the firmware from 79.1 % to 55.6 % of the 7.75 MiB app partition. Corners that a shape crosses are rounded off by drawing the page's colour around the card's outline.

Every picture is LZ4-compressed through a local image platform, [`components/lz4_image`](../components/lz4_image/image.py). It encodes a file exactly as ESPHome's `file` platform does (RGB565, RGB565 with an alpha plane, A8), then stores it in LVGL's own compressed-image layout and marks the descriptor as compressed; fully transparent pixels are made black first, which is never seen and packs better. Widgets refer to these images by id as before. LVGL decompresses a picture the first time it is drawn and keeps it in its image cache in PSRAM, so each is decompressed once per boot. The platform sizes the cache itself: the pictures' decompressed sizes added up, plus a quarter for LVGL's bookkeeping (3.3 MiB today).

| | Pictures | Firmware |
| --- | --- | --- |
| Uncompressed | 2,664,537 bytes | 55.6 % |
| Yoshi's frames compressed | | 42.4 % |
| All pictures compressed | 143,277 bytes | 24.6 % |

With the Christmas lights twinkling the main loop measured 10–13 % of a core, as before compression. LZ4 was chosen over the alternatives after measuring them on these pictures: raw DEFLATE would save another 10 KB but needs a decoder of our own (ESPHome's is internal to OTA) and decodes more slowly; PNG and QOI came out larger than LZ4, since they compress 24-bit colour rather than RGB565, and ESPHome's `runtime_image` decodes them only into a full buffer driven from the main loop. LZ4 is one of the two formats LVGL's own image decoder reads, with its cache, so no decoding code of ours runs on the panel. Should ESPHome's `file` platform gain compression, `IMAGE_PLATFORM` in [`tools/dashboard/build.py`](../tools/dashboard/build.py) switches every picture back to it, and the component can go. The platform also turns on LVGL's LZ4 decoder and RAM loading in its binary decoder, so nothing else needs configuring.

Home's landscape used to be cut into three strips per picture (transparent top and bottom, an opaque RGB565 middle) to save the alpha plane in flash. Compressed, the opaque middle's alpha plane costs almost nothing, so each landscape is now one picture.

The fonts (about 220 KiB) are left as ESPHome generates them.

The screensaver's pictures are a second, larger set. Estimated in Python with the platform's own encoding, they add about 220 KiB compressed and 6.6 MiB decompressed (the hero's set: about 130 KiB and 2.7 MiB), so the image cache grows to about 11.5 MiB of the 32 MiB of PSRAM; a picture is only decompressed when first drawn, so the cache fills only once the screensaver has shown that picture. Its four fonts (176 and 88 px digits, 36 and 30 px text) add an estimated 250 KiB. Neither the firmware size nor the CPU with the screensaver showing has been measured on the panel yet.
