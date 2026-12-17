# Performance

The Tab5's panel is a 720 × 1280 portrait MIPI DSI screen used in landscape, and LVGL renders in software on the ESP32-P4. The project's local MIPI DSI component ([`components/mipi_dsi`](../components/mipi_dsi), based on ESPHome 2026.11.2 and tested with ESP-IDF 5.5.6) connects the two so that only what changed is redrawn, rotated and shown. [Upstream MIPI DSI component](https://github.com/esphome/esphome/tree/2026.11.2/esphome/components/mipi_dsi)

## Display path

- **Direct mode**: LVGL keeps one complete landscape frame in its buffer and redraws only the areas it invalidates.
- **Three panel framebuffers**: the panel shows one while another is prepared; switching happens between refreshes, so nothing tears. Outside a slide the driver writes into the buffer the panel showed before the current one, so each repair covers two frames of changes; the third buffer holds the outgoing pane during a slide. Queuing a frame doesn't wait for the panel to switch: whoever writes a framebuffer next waits, and by then the switch has usually happened.
- **Changed areas only**: each framebuffer keeps a short list (up to 16) of the areas that no longer match LVGL's frame. After each refresh those areas are rotated into the framebuffer being prepared by the P4's pixel-processing accelerator (PPA), one rectangle at a time. Rectangles are merged only when that costs no extra pixels, or at the smallest cost when the list is full, so scattered changes (a twinkling bulb on the roof, one on a pine, Yoshi's tail) don't grow into one large box.
- **Pane slides**: a swipe keeps the outgoing pane in its framebuffer and renders the incoming pane once. It then copies two spans of scanlines per frame and switches the panel to each completed frame between refreshes; both snapshots stay fixed throughout. Areas invalidated during the slide wait in LVGL's list and are drawn once it finishes; only a flush LVGL had to drop during the slide (a forced refresh) makes it redraw the whole pane. Before this, a synchronized LVGL animation presented three frames per swipe; the compositor presents 12–14 frames per swipe, a median of about 46 fps across 14 slides on the device. The 60 MHz pixel clock and 940 × 1324 total timing give a refresh rate of about 48.2 Hz ([ILI9881C panel timings](../components/mipi_dsi/models/m5stack.py)).

## Sleep mode

Sleep mode's red comes from the display, not from a palette: after an area is rotated into the framebuffer, a pass over the same area maps each pixel to a shade of red by its lightness (CIE L* of its luminance). Widgets, pictures and colours set in code therefore all turn red. The pass runs on the CPU, but only over the areas that changed, which at night are few.

The tone curve ([`red_filter.h`](../components/mipi_dsi/red_filter.h)) is made for reading in a dark room. The dark theme's canvas and card surfaces stay black. Greys just above them, such as faded map labels and lines, borders and off switches, rise steeply; in red alone behind a dimmed backlight they would otherwise drop below what the eye picks out. Bright greys are compressed towards full red. Coloured fills (the forecast card, the scene's sky and hills, accent buttons) keep a straight line from the same black point: lifted like the greys, the forecast card glared. Chroma, the spread between the largest and smallest sRGB channel, picks between the two: below 14 of 255 a pixel is grey, above 30 coloured, and in between it is a blend. How bright the panel is at night is the backlight's job (**Brightness at night**), not the curve's.

| Dark theme tone | Lightness | Red step (0–31), before → after |
| --- | --- | --- |
| Canvas `#111714` | 7 | 0 → 0 |
| Card surface `#1A221E` | 12 | 1 → 1 |
| Line `#2D3933` | 23 | 4 → 8 |
| Faded map label (muted at 30 % on the map card) | 28 | 6 → 12 |
| Accent `#3F8C64` | 53 | 14 → 16 |
| Muted text `#9DAEA4` | 70 | 22 → 24 |
| Ink `#E8EEE9` | 93 | 31 → 31 |
| Forecast card `#20405A` | 26 | 5 → 7 |

## Colour correction

[Colour correction](colour-calibration.md) runs in the same pass: when sleep mode is off, each rotated pixel goes through the correction instead. Whichever map is active is built into one 65,536-entry table in internal RAM (128 KiB) when it changes, so each pixel is one lookup; computing it per pixel from three per-channel tables cost about twice as much. Measured on 15 December 2026 with `profile.yaml`, light theme by day, no festivity, the **Colour correction** switch flipped over the API (64-update windows), rotation time per update:

| On screen | Screen rotated | Off | On, per-channel tables | On, one table |
| --- | --- | --- | --- | --- |
| Home | 1 % | 1.8–2.0 ms | 4.0 ms | 3.0 ms |
| Screensaver | 2 % | 2.4–2.5 ms | 5.3 ms | 3.9 ms |
| Screensaver | 3 % | 2.7 ms | | 4.5 ms |

With the table the correction adds about 0.6 ms per percent of the screen rotated, half a point of one core by day. Sleep mode's red filter uses the same table: 3.8 ms at 2 % on the screensaver at night. The share of screen is logged in whole percent, so these are approximate. Waiting for the panel was unchanged. Free internal RAM fell from 433 to 305 KiB; if the table cannot be allocated, the map is computed per pixel as before.

## What the CPU spends

ESPHome's main loop, LVGL included, runs on core 1; core 0 is almost idle. Measured on the device over 30-second windows (see [Debugging](debugging.md#cpu-profile)), in share of one core:

| On screen | Main loop | Screen rotated per update |
| --- | --- | --- |
| Home in sleep mode | ~7 % | 1–2 % |
| Home with the Christmas lights twinkling | ~13 % | 3–7 % |
| Home with New Year's Eve fireworks | 22–26 % | 2–7 % |

The screensaver, measured the same way on 14 December 2026, with Home's hero alongside on the same firmware (profiling build, logger at debug level):

| On screen | Main loop | Screen rotated per update | Rotation per update |
| --- | --- | --- | --- |
| Home by day, nothing animating but Yoshi | 6–8 % | 1–7 % | 2–5 ms |
| Home at night with the Christmas lights | 11–13 % | 4–6 % | ~5 ms |
| Home with New Year's Eve fireworks | 13–15 % | 2–3 % | 2–3 ms |
| Screensaver by day | ~7 % | 2 % | 2.5 ms |
| Screensaver at night | 7–8 % | 7–11 % | 4–6 ms |
| Screensaver at night with the Christmas lights | 18–19 % | 7–12 % in 15–16 rectangles | 6–8 ms |
| Screensaver with New Year's Eve fireworks | ~24 % | 3–4 % | ~3 ms |
| Screensaver in sleep mode, at night | ~10 % | 2–11 % | 5.5–18 ms |

The wedding anniversary (Yoshi galloping, eight petals, hearts), measured on 15 December 2026 by day with `debug_bedtime 0`:

| On screen | Main loop | Screen rotated per update | Rotation per update |
| --- | --- | --- | --- |
| Home with the anniversary | 26–27 % | 4–12 % at 7–7.6 fps | 4–7 ms |
| Screensaver with the anniversary | 36–37 % | 7–14 % at 7 fps | 5.5–8.5 ms |

A first version moved sixteen rotating petals, Yoshi and his gallop's frames each on their own timer: most of the screen redrew 12–14 times a second, at 60 % of the main loop on Home and 73 % full screen. Stepping them together every 160 ms (one redraw a step) and dropping the petals' rotation, which draws each through a transformed layer, brought it to the figures above; the run's speed and the drawing of the legs made no measurable difference.

Full screen, the lights and fireworks cost about one and a half times what they cost in the hero: the lights run along a roof and pines 1.4 times larger, and the bursts are larger. Sleep mode's red filter runs over every rotated pixel, so its rotation time follows the share of the screen that changed. Showing the screensaver redraws the whole screen in one LVGL pass of 260–380 ms (the first time also decompressing its pictures), which LVGL's watchdog reports as "took a long time"; leaving it redraws Home in about 100 ms.

Nearly all of it is LVGL: deciding what to redraw and drawing it. Wi-Fi, the Home Assistant connection, sensors and the festive animation code each take about 1 % or less.

The display path changes of 14 December 2026 (no wait after queuing a frame, two-frame repairs, no full redraw after a slide), measured with `profile.yaml` over two or three 30-second windows each, before → after:

| On screen | Main loop | Updates per second | Screen rotated per update | Rotation per update |
| --- | --- | --- | --- | --- |
| Home by day | 6–7 % → 7 % | 1.8–2.2 → 2.5–3.6 | 3–5 % → 1–4 % | 2.7–4.1 → 1.8–4.1 ms |
| Home at night with the Christmas lights | 11–13 % → 14 % | 2.7–3.0 → 3.3–3.9 | 4–5 % in 12–15 rectangles → 3–4 % in 8–12 | 4.6–5.4 → 3.5–4.2 ms |
| Screensaver at night with the Christmas lights | 12–19 % → 17–20 % | 3.0–3.2 → 2.9–3.9 | 7–12 % in 13–15 rectangles → 5–8 % in 5–11 | 6.1–7.8 → 4.6–6.1 ms |
| 24 slides between Home and Forecast | 13 % → 4–9 % | | 55 % → 21 % (the updates after each slide) | 24.5 → 10.9 ms |

The main loop no longer blocks for up to one panel refresh (20.7 ms) on every update, so animated scenes run at a higher update rate for about the same CPU; each update rotates less. After a slide, no pane is redrawn in full any more (24 of 24 slides did before, 0 after), and `panel-check`-style captures after every slide match LVGL's frame pixel for pixel on static panes.

Skipping unchanged style, text and picture sets (14 December 2026, same method), after the display path changes → after:

| On screen | Main loop |
| --- | --- |
| Tube pane, with trains | 14.0 / 3.8 % → 1.7 / 2.0 % |
| Home at night with the Christmas lights | 14.5 / 13.8 % → 9.7 / 12.5 % |
| Screensaver at night with the Christmas lights | 17.0 / 19.9 % → 15.5 / 18.1 % |

The Tube pane repainted every row, marker and map line every 10 s, and laid out the screen twice; now a tick changes the minutes and the markers that moved. The Home scene and the device lists repaint as before, but only what differs is drawn.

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

### Photo screensaver

With the **Photo screensaver** on ([ADR 1](adr/0001-show-photos-prepared-by-home-assistant.md)), Home Assistant sends each photo already fitted to 1280 × 720 as a baseline JPEG: 90–220 KB for the household's 12–24 MP photos. On 17 December 2026 an upload took 70–570 ms to arrive and the P4's JPEG decoder 12–15 ms to decode, in the receiving task, off the main loop. The scene is hidden behind the photo, so it stops animating: in 30 s of photos the display redrew fewer than 64 frames, against about 9 a second for the scene. The receiver's buffers (two 1.8 MB frames and a 1 MB upload) are allocated the first time a photo is wanted and kept; free PSRAM then read 13.5 MB, lowest 11.7 MB.

## Flash

Stored uncompressed (two bytes a pixel, three with transparency), pictures dominated the firmware. The heroes of Forecast, Lights & TV and Power, the purifier and the TV art were therefore drawn on the panel from a short list of shapes ([`tools/dashboard/vector.py`](../tools/dashboard/vector.py)), which took the firmware from 79.1 % to 55.6 % of the 7.75 MiB app partition. LVGL draws a polygon as separate anti-aliased triangles, so the edges the triangles shared showed as hairlines. With every picture compressed (below) the reason was gone: the same shapes are now rendered to pictures by `images/render.py`, transparent in the rounded corners, and cost 31,870 bytes of flash and 2.7 MB of image cache for the five.

Every picture is LZ4-compressed through a local image platform, [`components/lz4_image`](../components/lz4_image/image.py). It encodes a file exactly as ESPHome's `file` platform does (RGB565, RGB565 with an alpha plane, A8), then stores it in LVGL's own compressed-image layout and marks the descriptor as compressed; fully transparent pixels are made black first, which is never seen and packs better. Widgets refer to these images by id as before. LVGL decompresses a picture the first time it is drawn and keeps it in its image cache in PSRAM, so each is decompressed once per boot. The platform sizes the cache itself: the pictures' decompressed sizes added up, plus a quarter for LVGL's bookkeeping (3.3 MiB today).

| | Pictures | Firmware |
| --- | --- | --- |
| Uncompressed | 2,664,537 bytes | 55.6 % |
| Yoshi's frames compressed | | 42.4 % |
| All pictures compressed | 143,277 bytes | 24.6 % |

With the Christmas lights twinkling the main loop measured 10–13 % of a core, as before compression. LZ4 was chosen over the alternatives after measuring them on these pictures: raw DEFLATE would save another 10 KB but needs a decoder of our own (ESPHome's is internal to OTA) and decodes more slowly; PNG and QOI came out larger than LZ4, since they compress 24-bit colour rather than RGB565, and ESPHome's `runtime_image` decodes them only into a full buffer driven from the main loop. LZ4 is one of the two formats LVGL's own image decoder reads, with its cache, so no decoding code of ours runs on the panel. Should ESPHome's `file` platform gain compression, `IMAGE_PLATFORM` in [`tools/dashboard/build.py`](../tools/dashboard/build.py) switches every picture back to it, and the component can go. The platform also turns on LVGL's LZ4 decoder and RAM loading in its binary decoder, so nothing else needs configuring.

Home's landscape used to be cut into three strips per picture (transparent top and bottom, an opaque RGB565 middle) to save the alpha plane in flash. Compressed, the opaque middle's alpha plane costs almost nothing, so each landscape is now one picture.

The fonts (about 220 KiB) are left as ESPHome generates them, but a font that shows only numbers gets only their glyphs: `f96`, `f128`, `f88`, `f176`, and `f64` (temperatures and the energy cost; 51,250 bytes saved). Properties most widgets share are shared styles (`ui.STYLES` and the button looks in `tools/dashboard/ui.py`) rather than one local property per widget: 8,415 → 6,442 local style sets in the generated `setup()`, 18,844 bytes less flash. Together the firmware went from 30.7 % to 29.9 % of the app partition.

The screensaver's pictures are a second, larger set, and its four fonts (176 and 88 px digits, 36 and 30 px text) come with it. Measured on the compiled firmware:

| | Firmware | App partition | Image cache (`LV_CACHE_DEF_SIZE`) |
| --- | --- | --- | --- |
| Without the screensaver | 1,987,767 bytes | 24.5 % | 3,496,606 bytes |
| With it | 2,401,271 bytes | 29.5 % | 12,107,465 bytes |

A picture is only decompressed when first drawn, so the cache fills only once the screensaver has shown it. Free PSRAM after boot, with Home drawn, was 20,354 KiB; after the screensaver by day 18,483 KiB, and after it by night as well 16,768 KiB. Free internal RAM stayed at 441–443 KiB throughout. Since then the near rain and snow (four masks, about 0.8 MB decompressed) and the far ridge's lower line have taken the firmware to 2,440,535 bytes (30.0 %) and the image cache to 12,613,396 bytes.

Yoshi's poses grew from 39 frames to 116 in two steps, each drawn for both views: the leg detail, toys, pine, pond and butterflies, then the activities of [his state machine](../generated/docs/yoshi-behaviour.md) with a squirrel, a blackbird and two toys as colour sprites. A frame compresses to about 2–4 KB but takes 20–40 KB decompressed, so the cost is mostly cache. The firmware is now 3,187,237 bytes (39.2 % of the app partition). Free PSRAM, read from the Status dialog: 19.4 MB a minute after boot (lowest 17.5 MB); after a night of the screensaver and outings on the build before the activities, about 14 MB (lowest 12.6 MB).
