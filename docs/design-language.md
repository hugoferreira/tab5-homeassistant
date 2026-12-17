# Tab5 design language

The panel keeps a warm canvas and an evergreen accent, and gives each of the six panes one illustrated hero card in its own colour: a green weather scene on Home (a starry sky with tonight's moon phase after sunset), a blue sky on Forecast, a hanging lamp on Lights & TV, a teal purifier card on Air & Comfort, a bolt and pylons on Power, and a tiled floor plan with presence on Doors & Alerts. Large numerals and word labels keep it readable at arm's length.

![Home pane with the clock and weather scene, living-room gauge, quick tiles and an alert](screens/1-home-light.png)

The captures are taken from the panel (`tools/device/pane_shots.py`, [Debugging](debugging.md#device-scripts)).

## Themes

The **Theme** select (Auto, Light, Dark) switches every themed colour at once; Auto follows `sun.sun`. Themed colours live in shared LVGL styles generated with both palettes, so `apply_theme` rewrites the styles instead of touching widgets. Colours set from C++ (state chips, floor-plan markers, power rows) read the active palette from `generated/packages/dashboard-theme.h` and are repainted on a switch. Hero cards keep their own colours in both themes.

## Colour

The palette lives in [`tools/dashboard/theme.py`](../tools/dashboard/theme.py): its roles become the themed styles of [the dashboard package](../generated/packages/dashboard-ui.yaml) (both palettes), and `dashboard-theme.h` gives C++ the same colours.

| Role | Colour | Use |
| --- | --- | --- |
| Canvas | `#F1EFE6` | Pane background |
| Surface | `#FFFEFA` | Light cards |
| Ink / muted | `#1C2B25` / `#4D6157` | Values and titles / captions |
| Evergreen | `#22523D` | Home hero, active pane marker, online status, closed contacts, switches that are on |
| Brown and gold | `#2B2219` / `#F0C75E` | TV Lights hero and its selected brightness and tone |
| Navy | `#1F2A3A` | Family Room TV card |
| Teal | `#1F4F53` / `#2E6E73` | Purifier band and room drawings |
| Charcoal and mustard | `#1C2B25` / `#D9A42E` | Grid card and device power bars |
| Alert | `#F2E0CC` on `#683511` | Alert bar, wet or offline leak sensors, low battery |
| Open | `#B4552D` | Open doors and windows on the floor plan |
| Cold, ok and hot | `#7AA6DA` / `#EA8A3E` / `#D8433A` | The room card's temperature arc, blue to orange to red along it (`home.temperature` in house.yaml sets where) |

Every state is also a word or a number. Text meets 4.5:1 on its own fill.

## Type and layout

- Outfit (Google Fonts, fetched at build time) at 18–26 px for text, 36 px for pane titles, 48–128 px for readings and the clock. CO₂ uses Noto Sans for the subscript.
- 1280 × 720 landscape canvas, 48 px side margins, 24 px gaps, 32 px card corners. A pane is three stripes (`ui.py`): an 84 px header (title, connection pill), a swipe strip at the bottom 9 mm tall on every screen (104 px here, 67 px on the Tab M8), which holds the pager's dots and nothing that takes a touch, so a swipe can start there without hitting a widget (`tests/test_resolve.py` checks it), and the middle between them. The content is laid out 520 px tall and centred in the middle (y = 90 to 610 here). On a screen where a pane grows (`ui.GROWS`: Home, Forecast, Lights & TV, Power and Air & Comfort on the Tab M8), its widgets' anchors say how it fills the middle: `grow` keeps a widget's share of the height, `scale` moves a widget in proportion at its size, and Home's hero stretches its sky as the screensaver does. A widget can also be made for the room a pane gains (`ui.where_grown`: Power's last 24 hours), and a screen where the pane does not grow leaves it out. `ui.fit_page` places every pane on every screen, the firmware's included.
- Touch targets are at least 52 px; tiles and mode buttons keep fixed positions as state changes.
- A row of choice buttons spans its column edge to edge with 12 px gaps (`ui.row`), so rows with different counts share both edges. A button with a colour dot lays the dot and caption out as one centred flex row.
- Text beside text of another size shares its baseline; a chip beside text has its capitals' middle level with the text's. Both come from Outfit's metrics (`ui.ASCENT`, `ui.LINE`, `ui.CAP`): a flex row asks for `flex_align_cross: BASELINE`, which LVGL lacks and `ui.fit` turns into `CENTER` with top padding on the smaller labels (the Journeys card's name and destination); a placed chip takes its y from `ui.level_with` (the rooms' air quality, Doors & Alerts). Neither panel applies a flex item's `y`.

## Illustrations

Card art is in [`images/`](../images): `render.py` draws the heroes and icons from SVG, and `floorplan.py` traces the walls from `floorplan-source.jpg`. Both need `cairosvg` / OpenCV and Pillow. Heroes and icons are RGB565 with an alpha channel: hero art has transparent corners so it sits on either canvas, and the other panes' heroes are drawn from the shapes in `tools/dashboard/vector.py`, as are the Forecast's compass and sun curve (words in them from the font's outlines); single-colour icons are white masks recoloured by the theme. The floor plan is built from LVGL objects (rooms, markers, presence badges) in the layout generator, using the room geometry from the design canvas.

## Navigation

Six position markers show the current pane (a long pill) in the swipe sequence. Tap **Status** on Home for the tablet readings, brightness, theme and screensaver delay; tap outside the dialog or Close to dismiss it. A double tap on Home's picture shows it full screen; any touch there goes back to Home. Dialogs live on LVGL's top layer, above every pane. Pane layouts, dialogs, the theme styles and the C++ palette are generated by `tools/lay_out_panes.py` (run it from the repository root).

## Touch and redraw

Buttons act on click (press and release) and show the expected result immediately; Home Assistant's state update then confirms or corrects it. LVGL runs in direct mode: it redraws only invalidated areas into one full landscape buffer, and the display driver rotates just those areas into whichever DPI framebuffer is being prepared, tracking what each of the three buffers still lacks.
