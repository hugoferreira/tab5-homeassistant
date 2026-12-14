# Home scene

The hero card on Home is an illustrated scene: a house in a green valley, pines on the hills, and Yoshi, our golden retriever, by the door. It follows the sun, the weather, what the house's sensors report and the calendar. Everything here is drawn on the panel from a few pictures and plain LVGL shapes; the geometry lives in [`tools/dashboard/sky.py`](../tools/dashboard/sky.py), Yoshi in [`tools/dashboard/golden.py`](../tools/dashboard/golden.py) and the festivities in [`tools/dashboard/festive.py`](../tools/dashboard/festive.py) (see [Festivities](festivities.md)). [`images/render.py`](../images/render.py) draws the pictures from the same numbers that place them.

## Code layout

- **Numbers** (positions, colours, opacities, poses, festivity dates and sizes) live only in the Python modules above. `tools/lay_out_panes.py` writes them into `packages/dashboard-scene.h` as C++ constants, and writes a `bind_scene` script that hands the scene the ESPHome widget and picture ids listed in [`tools/dashboard/scene.py`](../tools/dashboard/scene.py).
- **Behaviour** lives in [`packages/scene.h`](../packages/scene.h) (namespace `tab5_scene`): which layers show for the sun, the weather and the date, Yoshi's poses and hat, the animations and the update screen. It holds the scene's state in one struct instead of ESPHome globals.
- **Wiring** lives in [`packages/scene.yaml`](../packages/scene.yaml): the scripts and intervals that call into `scene.h`. Sensors call `update_scene` or `tab5_scene::set_weather`.

To change how something looks, edit the Python and regenerate; to change when or how it moves, edit `scene.h`. A new widget the scene drives gets an entry in `scene.py`'s `WIDGETS`.

## Layers

The scene is composed back to front, so each layer can change without redrawing the others into new pictures:

1. **Sky**: a rounded box in the sky's colour, and at night 70 stars as small discs.
2. **In the sky**: the moon (tonight's phase, beside the clock), the sun and its halo, clouds, rain, snow, a lightning bolt, and the festive sky (fireworks, lanterns, bats).
3. **Landscape**: hills, pines and the house in one picture, one for day and one for night (the night windows glow). It is transparent above the hills, so everything in the sky passes behind the house and the pines.
4. **On the land**: fog in the valley, snow on the roof and pines, puddles, Christmas lights and the festive decorations.
5. **Yoshi**, with a hat on festive days, and the text.

The time, temperature and condition stay in the left column; the weather fills the sky on the right. The condition and forecast lines start just right of the temperature, however wide it is, and on Home the rain outlook is shortened to "Dry" or "Rain at 15:00".

## Weather

The sky shows Home Assistant's current weather state at the scene's scale. The states fall into seven skies: clear (sunny, clear night, windy), partly cloudy, cloudy (also windy with clouds and exceptional), rain (also pouring and hail), snow (also sleet), fog, and thunderstorm.

| By day | | | |
| --- | --- | --- | --- |
| <img src="weather/day-sunny.png" alt="clear day" width="200"><br><sub>Clear</sub> | <img src="weather/day-partlycloudy.png" alt="partly cloudy day" width="200"><br><sub>Partly cloudy</sub> | <img src="weather/day-cloudy.png" alt="cloudy day" width="200"><br><sub>Cloudy</sub> | <img src="weather/day-rainy.png" alt="rainy day" width="200"><br><sub>Rain</sub> |
| <img src="weather/day-snowy.png" alt="snowy day" width="200"><br><sub>Snow</sub> | <img src="weather/day-fog.png" alt="foggy day" width="200"><br><sub>Fog</sub> | <img src="weather/day-lightning-rainy.png" alt="thunderstorm by day" width="200"><br><sub>Thunderstorm</sub> | |

| By night | | | |
| --- | --- | --- | --- |
| <img src="weather/night-clear-night.png" alt="clear night" width="200"><br><sub>Clear</sub> | <img src="weather/night-cloudy.png" alt="cloudy night" width="200"><br><sub>Cloudy</sub> | <img src="weather/night-rainy.png" alt="rainy night" width="200"><br><sub>Rain</sub> | <img src="weather/night-snowy.png" alt="snowy night" width="200"><br><sub>Snow</sub> |
| <img src="weather/night-fog.png" alt="foggy night" width="200"><br><sub>Fog</sub> | | | |

The pictures were captured from the panel with the `debug_sky` action, so the text still names the actual weather of the day (see [Debugging](debugging.md)).

- **Clouds, rain, snow and the bolt** are single-colour masks, coloured in code for day or night: pale clouds when cloudy, darker ones for rain and darker still for a storm.
- **Rain, snow and storms** also tint the sky and the landscape: rain and storms darker, snow lighter. The weather, the snow on the land, the puddles and Yoshi stay crisp.
- **Snow** settles on the roof, the chimney and each pine. **Rain** leaves puddles by the pines. **Fog** lies in bands across the valley.
- **At night** the moon shows tonight's phase, worked out on the panel. A cloudy, rainy, snowy, foggy or stormy night hides the stars, and the moon goes behind the clouds.

## Yoshi

Yoshi shows what the house is doing. The first matching state wins, from top to bottom: a water leak, the entrance door open, an arrival in the last 30 seconds, sunrise, night, someone home, otherwise waiting by the door. At night Yoshi sleeps in a spot picked at random (curled up five times out of ten, sprawled three, belly up two). Every 15–45 minutes he wakes, circles two or three times with his nose to the floor, and settles in a new spot. Each pose loops two or three frames at about half a second a frame; after sunset he is darkened to match the night.

<table>
<tr><td align="center"><img src="golden/awake.gif" alt="Yoshi awake" width="160"><br><sub>Waiting by the door (default)</sub></td><td align="center"><img src="golden/lying.gif" alt="Yoshi lying" width="160"><br><sub>Someone is home</sub></td><td align="center"><img src="golden/happy.gif" alt="Yoshi happy" width="160"><br><sub>30 s after someone arrives</sub></td><td align="center"><img src="golden/alert.gif" alt="Yoshi alert" width="160"><br><sub>Entrance door open</sub></td><td align="center"><img src="golden/sniffing.gif" alt="Yoshi sniffing" width="160"><br><sub>Water leak detected</sub></td></tr>
<tr><td align="center"><img src="golden/stretch.gif" alt="Yoshi stretch" width="160"><br><sub>Sunrise</sub></td><td align="center"><img src="golden/asleep.gif" alt="Yoshi asleep" width="160"><br><sub>Night: curled up</sub></td><td align="center"><img src="golden/sprawl.gif" alt="Yoshi sprawl" width="160"><br><sub>Night: sprawled</sub></td><td align="center"><img src="golden/bellyup.gif" alt="Yoshi bellyup" width="160"><br><sub>Night: belly up</sub></td><td align="center"><img src="golden/circling.gif" alt="Yoshi circling" width="160"><br><sub>Night: looking for a new spot</sub></td></tr>
</table>

The poses are drawn in [`golden.py`](../tools/dashboard/golden.py), which also says where a hat sits on his head in each pose. `images/render.py` turns them into the firmware's frames (LZ4-compressed, in `images/yoshi-frames.h`; see [Performance](performance.md#flash)) and [`tools/golden_gifs.py`](../tools/golden_gifs.py) into the GIFs above.

## Update screen

While an over-the-air update writes flash, the main loop that normally draws the screen is busy, so the panel would look hung. Instead it switches to a black screen with Yoshi asleep at three times his size, **Updating** underneath, and the progress in steps of 5 %, then **Restarting**. Each step is drawn at once rather than waiting for the loop.
