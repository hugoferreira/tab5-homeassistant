# Tube pane: implementation brief

A seventh pane: a live schematic map of the selected lines with each train drawn where it is, and beside it a stack of departure cards, one per station, line and direction, swiped up and down. The design is settled on the canvas; this brief says what to build, from which data, and what is still open.

Design: [Tab5 panes redesign](https://claude.ai/artifact/4ntPpBYFxNAwirh9d3jVMz), artboards [7 · Tube · live map](https://claude.ai/artifact/4ntPpBYFxNAwirh9d3jVMz#artboard-Tube-map) (light, interactive), `Tube-map-dark`, `Tube-map-sleep` and `Tube-map-jubilee` (the fourth card active). The earlier `Tube-A`, `Tube-B` and `Tube-settings` artboards are superseded explorations, except where this brief points to the settings sheet.

## Layout (1280 × 720)

| Part | Box | Notes |
| --- | --- | --- |
| Header | 48, 28 · 1184 × 52 | "Tube" (36 px, 600), right: "Updated HH:MM" (20 px, muted) and the Online pill, as on the other panes |
| Map card | 48, 100 · 776 × 520 | Surface card, 32 px radius, 1 px line border, clips its content |
| Line chips | inside the map card at 20, 18 | One chip per line in the configuration, 40 px high; tap toggles the line on the map. Off: dashed border, muted text, line and its trains hidden |
| Card stack | 848, 100 · 384 × 520 | Clipped column, 16 px gap; the active card (344 px high) and the top of the next one |
| Pager | 1238, centred on y = 360 | One 36 × 44 touch target per card; the active dot is a 10 × 36 pill in accent, the others 10 × 10 in the marker colour |
| Pane markers | bottom, 34 px up | Seven markers now: every pane's markers change from six to seven |

Swiping left and right still changes pane; swiping up and down inside the card stack changes card (wrapping round). Tapping the peeking card or a pager dot jumps to that card.

## The map

A schematic, not geography: lines run horizontally, vertically or at 45°, stations are ticks, interchanges are outlined capsules, and the home station has a sage halo. Define it once as data (a `tools/dashboard/tube.py` beside `sky.py`), generate C++ tables from it as `dashboard-scene.h` is generated, and draw it in one LVGL draw callback like the vector heroes (`tools/dashboard/vector.py`, `tab5_art::draw`), so the static map costs one object.

Coordinates are in the map card's box (776 × 520, origin top left), from the mockup:

| Line | Colour (check against TfL's colour standard) | Path | Stations (tick side) |
| --- | --- | --- | --- |
| Central | `#DC241F` | (−20, 230) → (520, 230) → (740, 10) | Bank 60, Bethnal Green 265, Mile End 370 (ticks up, labels above at y 208); Leyton (590, 160), Leytonstone (660, 90) (ticks up-left, labels end-anchored left) |
| Elizabeth | `#6950A1` | (−20, 270) → (800, 270) | Whitechapel 300, Maryland 580, Forest Gate 690 (ticks down, labels below at y 302) |
| DLR | `#00A4A7`, twin bars (10 px line, 3 px surface-coloured centre) | (490, 130) → (490, 440) → (530, 480) → (800, 480) | Stratford High Street 320, Abbey Road 350, Star Lane 410 (ticks right, labels at x 524); "to Woolwich Arsenal" at the right end |
| Jubilee | `#A0A5A9` | (450, 284) → (450, 440) → (410, 480) → (−20, 480) | North Greenwich 360, Canary Wharf 220, Canada Water 90 (ticks up, labels above at y 458) |

Interchanges (surface fill, 4 px ink outline): Liverpool Street 138, 216 · 24 × 68; Stratford 438, 216 · 64 × 68, radius 22 (label "Stratford" 18 px semibold at 512, 256); West Ham 438, 370 · 64 × 20; Canning Town 438, 430 · 64 × 20. Home: Stratford International, a 12 px ring at (490, 130) with a 44 px sage halo and its name (19 px semibold) end-anchored at 470, 136. Lines 10 px wide; station names 16 px, muted.

Lines other than the active card's are drawn at 30 % opacity, with their station names.

## Trains on the map

TfL's arrival predictions give each train (`vehicleId`) a `lineId`, the station it will reach next (`naptanId`, `stationName`), `timeToStation` in seconds, `direction` and a free-text `currentLocation` such as "At Leyton", "Between Leytonstone and Leyton", "Approaching Stratford" or "Left Mile End". Ask for a whole line with `GET /Line/{lineIds}/Arrivals`; Elizabeth line and Overground also have `/StopPoint/{id}/ArrivalDepartures` with departure times.

To place a train: group predictions by `vehicleId` and line; its next station is the prediction with the smallest `timeToStation`. Parse `currentLocation`: "At X" puts it on X; "Between X and Y" puts it on that segment, at a fraction from the time to the next station over the segment's typical run (a constant per segment is enough); "Approaching X" puts it just before X; anything unparsed falls back to the segment before the next station, by time. A train whose next station is off the map is drawn at the map's edge on its way in, or not at all on its way out. Heading follows the direction of travel along the drawn path. The firmware only needs the result: per train, line, map position (or segment and fraction) and heading; do the parsing in Home Assistant or in a small helper there, not on the panel.

Drawing: a train in the active card's list is a badge on the line, 28 px high, fixed width per text (58 "Due", 44 one digit, 52 two digits), ink fill, surface text, a 3 px border in the line colour, a 10 px chevron rotated to the heading, then the minutes. The train you can catch (below) is filled with the accent and has a 3 px surface halo. Every other train is a 22 px circle in the line colour with a 3 px surface border and a white chevron, faded with its line when the line is not the active card's.

## Cards

One card per configured station, line and direction. Header, one row: a 6 × 28 vertical bar in the line colour (twin 4 px bars for the DLR and Overground), the line name (20 px, 600; "Elizabeth", not "Elizabeth line"), the station dropdown (44 px, flexible width, short names such as "Stratford Intl", full name in its accessible label), and a split switch, 2 × 40 px: W/E, or N/S for the DLR. At a terminus (Jubilee at Stratford, DLR at Stratford International) the direction that does not run is struck through and disabled.

Below, the next four trains: destination (21 px) with a note under it (16 px), minutes right (32 px number, 17 px "min", "Due" at 0). Catching, for stations with a walk time from home:

- due in less than the walk: muted, note "Too soon to catch";
- the first one due at or after the walk: highlighted row (sage), note "Leave in N min" (accent, 600), and the green badge on the map;
- the rest: note = the train's current location.

Stations without a walk time (Bank) show none of this. The station dropdown and the split switch change that card's station and direction; the list of stations comes from Home Assistant (below).

## Data flow

The panel does not call TfL. Home Assistant does, and sends the panel what it draws, the way it sends the forecast today (`panel_forecast` in `generated/home-assistant/tab5-dashboard.yaml`).

- **Configuration, in Home Assistant**: favourite stations with their TfL ids (look them up with `GET /StopPoint/Search/{name}`; do not guess them) and the walk from home to each: Stratford International (DLR), Stratford (Central, Jubilee, Elizabeth line, DLR), Bank (Central). The panel's cards are station + line + direction, chosen from these.
- **Polling**: `GET /Line/central,jubilee,elizabeth,dlr/Arrivals` every 30 s while the Tube pane is showing and the panel is not in sleep mode; otherwise stop. The panel does not report its current pane yet: add a text sensor for it (the pane's name, published on each change of page). Without a TfL app key the API allows light use; add a key if requests are throttled.
- **Line status**: Home Assistant's London Underground integration (per line: status and description). Show a non-"Good service" status on the card, as the earlier `Tube-A-disrupted` artboard does.
- **To the panel**: one ESPHome action, say `panel_tube`, with the trains to draw (line, position or segment and fraction, heading, card index and minutes when listed) and each card's four rows (destination, minutes, note). Keep it compact: the panel only formats. The panel decides "too soon" and "Leave in" itself from the minutes and the walk time, so it stays right between updates; between updates it counts minutes down from the time each list arrived.
- **Stale data**: no update for two polls: the header's "Updated" turns into an alert pill ("No update for N min"), as in `Tube-A-stale`.

## Firmware

- A pane in `tools/dashboard/panes.py` (seventh position), its widgets generated as the others are; the map and the trains drawn by callbacks on two objects (static map; trains over it) so a new list redraws only the train layer.
- Behaviour in a header like `packages/scene.h` (say `packages/tube.h`, namespace `tab5_tube`), wired from a `packages/tube.yaml`; it must ignore calls until its widgets are bound, as the scene does.
- Line colours, geometry and the station list's display names generated from `tools/dashboard/tube.py` into a header, like `dashboard-scene.h`.
- Dark theme from the existing palette; sleep mode through the existing red filter, nothing pane-specific.
- No new pictures: everything is shapes and text.

## Open

- Walk times: the mockup assumes 3 min to Stratford International and 7 min to Stratford.
- Line colours are approximations of TfL's; check them before building.
- Which cards exist by default, and their order (mockup: DLR Stratford Intl S; Central, Elizabeth, Jubilee at Stratford W; Central at Bank E).
- National Rail (Southeastern high speed from Stratford International) is not in TfL's feed; out of scope unless another source is added.
- CPU: the train layer redraws on each update (every 30 s) and when the minutes tick; measure with `packages/profile.yaml` against [Performance](performance.md).

## Done when

The pane runs on the panel with live data: trains appear on the right lines and move along them between updates, the active card's trains carry their minutes, the catchable train is marked on both the map and its card, swipes and the pager change card, the split switch and dropdown work, and dark, sleep and stale states look as on the canvas. CPU and flash are measured and recorded in `docs/performance.md`.
