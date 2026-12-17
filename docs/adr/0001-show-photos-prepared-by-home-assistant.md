# 1. Show Home Assistant's photos as the screensaver, prepared by Home Assistant

- Status: Accepted; implemented
- Date: 2026-12-17

## Context

The Android panels show a folder of Home Assistant's media as their screensaver, as an alternative to Home's scene ([Tab M8 ADR 10](../../../tab%20m8/docs/adr/0010-show-nas-photos-through-home-assistant.md)). `house.yaml` `photos` names the folder (`nas/Album/Album`, its `media_dirs` key first) and how long each photo shows (`every_s`, 30). Each Android panel holds a Home Assistant token and a WebSocket connection. Through these it lists the folder (`media_source/browse_media`), resolves each photo to a signed URL (`media_source/resolve_media`), then downloads and decodes the photo itself. The Tab5 should offer the same choice. The Tab M8's method does not carry over:

- **The panel has no client connection to Home Assistant.** The ESPHome API runs the other way: Home Assistant connects to the panel, reads its entities and calls its actions. The firmware has no WebSocket client and no token. No automation action browses the media source or signs a path.
- **The photos are too large for the panel.** On 17 December 2026 the folder held 55 photos, 0.15 to 9.2 MB each (171 MB in all). Most were 12 to 24 megapixels (4032 × 3024 up to 6000 × 4000), and one was a progressive JPEG.
  - The ESP32-P4's JPEG decoder outputs the full resolution and reads baseline JPEGs only. A 12 MP photo needs 24 MB in RGB565, and the panel has 32 MB of PSRAM, of which about 14 to 19 MB is free once the scene's pictures are cached ([Performance](../performance.md)).
  - Software decoders scale only by ½, ¼ or ⅛. They need seconds of CPU per photo on the core that runs LVGL.
  - Downloading up to 9 MB every 30 s goes through the ESP32-C6 coprocessor's SDIO link.
- **Home Assistant already holds the photos.** It mounts the NAS's share under `/media`, and Pillow ships with Home Assistant Core.

## Decision

- **Home Assistant prepares each photo for the screen and sends it to the panel.** A generated script runs in Home Assistant Core through a `shell_command`, and prepares one photo per request:
  1. **Find the folder.** It takes `photos.folder` and finds the folder on disk through `configuration.yaml`'s `media_dirs`.
  2. **Choose the photo.** It goes through the folder's JPEG, PNG and WebP photos in shuffled order and keeps its place in a file under `/config`.
  3. **Fit the picture.** It turns the photo upright from its EXIF orientation and fits the whole photo into 1280 × 720. Behind it goes the photo itself, enlarged to cover the screen, blurred and darkened to 70 %, as on the Tab M8, so a photo of another shape leaves no bars.
  4. **Save and send it.** It saves the picture as a baseline JPEG, about 200 KB, and posts it to the panel with the date the photo was taken.
- **The panel asks for each photo.** It publishes its address and a new random one-time code on its **Photo request** text sensor (`sensor.<node>_photo_request`). It does so when the photo screensaver starts, 5 s before the photo on show has had its interval, and again after a minute without an answer. A sensor and not a Home Assistant event: an ESPHome device fires events only once Home Assistant allows it to perform actions, which this panel does not need otherwise. A generated Home Assistant package (`generated/home-assistant/tab5-photos.yaml`) holds the automation that answers a new request and the `shell_command`. `make import-ha` installs the package and the script. A home without `photos` generates neither.
- **The panel takes only the photo it asked for.** A socket task, written like the screenshot server's, accepts one upload of at most 1 MB on its own port. It keeps the upload only when its code matches the request outstanding, and the code is then spent. The hardware decoder turns the upload into RGB565 in PSRAM; two buffers, the photo shown and the next one, take 3.7 MB.
- **The screensaver shows the photo over the scene.** The photo fills the screen as one image widget, with the date taken in a corner. The scene underneath stops animating while a photo covers it. Until the first photo arrives, and whenever Home Assistant does not answer, the scene shows. A touch leaves the screensaver, as it does from the scene. Colour correction, sleep mode's red filter and the brightness levels apply as they do to everything the display sends.
- **The choice is a switch.** The Status dialog's **Photo screensaver** switch and its **Photo every** row are the Tab M8's (`status_photos`, `photo_every`). They are backed by a template switch, `photo_screensaver`, and a select, `photo_interval` (10 s, 30 s, 1 min, 5 min; `photos.every_s` before any choice), with the Tab M8's object ids. All exist only when `house.yaml` has `photos`.
- **Photos change without a cross-fade.** A cross-fade blends the whole screen on every frame of the fade. It is added only once a measurement shows that it fits the CPU budget ([Performance](../performance.md)).

## Alternatives considered

| Option | Outcome |
| --- | --- |
| A long-lived Home Assistant token in the panel's secrets, with the firmware downloading `/media/nas/...` through `http_request` | The token grants administrator rights and would sit in the panel's flash. The panel would still download and decode full-size photos, which do not fit in memory. Rejected |
| Home Assistant writes the prepared photo under `/config/www` for the panel to download | `/local/` is served without authentication, also through remote access, so the household's photos would be readable by anyone who can reach Home Assistant. Rejected |
| A `local_file` camera, read through `/api/camera_proxy` with its rotating access token | The integration is set up only through the UI, so the generator cannot write it. The proxy scales only by powers of two, so the panel would still decode and scale photos of about 2000 × 1500. Rejected |
| The prepared photo as base64 in an ESPHome action's field | About 270 KB in one API message and in an automation's template variables, on every photo. Rejected |
| A decoder on the panel scaling by ⅛ | Outputs only about 500 × 375 from a 12 MP photo, cannot read progressive JPEGs at full quality, and costs seconds of CPU per photo. Rejected |

## Consequences

- No NAS login or Home Assistant token on the panel. Photos leave Home Assistant only for the panel that asked, and only at screen size.
- Home Assistant does the photo work. Each request reads one original from the NAS and re-encodes it, a few seconds of one core of Home Assistant's host every `every_s` while the screensaver shows.
- `make import-ha` now installs a Python script in Home Assistant's `/config` beside the packages. The script, the package and the firmware's request and upload change together. They are deployed as the other actions are: Home Assistant first, then the firmware.
- The panel opens a second listening port, 8766. It accepts only a JPEG answering a code that the panel sent over its encrypted API connection.
- The scene stops animating while a photo covers it, so the screensaver costs less CPU than the scene does.
- The script needs Pillow in Home Assistant Core. If Pillow is missing, the script reports it in the `shell_command`'s output and in Home Assistant's log, and the panel keeps showing the scene.
- Measured on 17 December 2026 with the household's 55 photos: each prepared photo is 90–220 KB, arrives in 70–570 ms and decodes in 12–15 ms; with photos showing the display redraws almost nothing; free PSRAM read 13.5 MB with the buffers allocated ([Performance](../performance.md#photo-screensaver)). Pillow was present in Home Assistant Core.
