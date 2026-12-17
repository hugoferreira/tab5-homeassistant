# Home scene

The hero card on Home is an illustrated scene: a house in a green valley, pines on the hills, and Yoshi, our golden retriever, by the door. It follows the sun, the weather, what the house's sensors report and the calendar. Everything here is drawn on the panel from a few pictures and plain LVGL shapes; the geometry lives in [`tools/dashboard/sky.py`](../tools/dashboard/sky.py), Yoshi in [`tools/dashboard/golden.py`](../tools/dashboard/golden.py) and the festivities in [`tools/dashboard/festive.py`](../tools/dashboard/festive.py) (see [Festivities](festivities.md)). [`images/render.py`](../images/render.py) draws the pictures from the same numbers that place them.

## Screensaver viewports

`panes.screensaver()` defaults to the original 1280 × 720 Tab5 profile. The Android exporter passes `ui.TAB_M8` for 1280 × 800. Layouts are drawn for the Tab5's screen, and each widget is anchored to edges of its parent (`ui.anchor`): `left`, `right`, `center`, `stretch` or `scale` across, `top`, `bottom`, `middle`, `stretch` or `scale` down. `ui.fit` resolves the anchors for the actual size when the tree is generated, so the firmware and the Tab M8 both receive plain pixels, and removes them; a child is fitted to its parent's old and new size. The hero (`panes.hero`) anchors to the bottom by default: the ground, Yoshi, visitors and decorations keep their distance from the bottom. The clock, the weather text, the sun, the moon and the clouds are anchored to the top, the sky stretches, and the stars spread over it (`scale`). On the Tab5 every anchor resolves to the position as drawn, so its generated files do not change. Keep fixed-size sprites at their native scale. Run the layout tests and generator check after editing either target.

## Code layout

- **Numbers** (positions, colours, opacities, poses, festivity dates and sizes) live only in the Python modules above. `tools/lay_out_panes.py` writes them into `generated/packages/dashboard-scene.h` as C++ constants, and writes a `bind_scene` script that hands the scene the ESPHome widget and picture ids listed in [`tools/dashboard/scene.py`](../tools/dashboard/scene.py).
- **Behaviour** lives in the logic modules, written in the subset and transpiled into `generated/logic/` (the Android panel runs the same; [Developer notes](developer-notes.md#logic-shared-with-the-tab-m8)): which sky a weather state is, which layers show and their colours are [`sky_logic.py`](../tools/logic/sky_logic.py); what Yoshi does, and where his hat, toy and visitors are drawn, [`yoshi_logic.py`](../tools/logic/yoshi_logic.py); the festivities' calendar, layers and motion, [`festive_logic.py`](../tools/logic/festive_logic.py). [`packages/scene.h`](../packages/scene.h) (namespace `tab5_scene`) applies their results to the widgets and plays Yoshi's pose animation, the animations and the update screen. It holds the scene's state in one struct instead of ESPHome globals.
- **Wiring** lives in [`packages/scene.yaml`](../packages/scene.yaml): the scripts and intervals that call into `scene.h`. Sensors call `update_scene` or `tab5_scene::set_weather`.

To change how something looks, edit the Python and regenerate; to change when something shows or how it moves, edit `festive_logic.py`, `yoshi_logic.py` or `sky_logic.py`, and `scene.h` only to apply a new result. A new widget the scene drives gets an entry in `scene.py`'s `WIDGETS`.

## Layers

The scene is composed back to front, so each layer can change without redrawing the others into new pictures:

1. **Sky**: a rounded box in the sky's colour, and at night 70 stars as small discs.
2. **In the sky**: the moon (tonight's phase, beside the clock), the sun and its halo, clouds, rain, snow, a lightning bolt, and the festive sky (fireworks, lanterns, bats).
3. **Landscape**: hills, pines and the house in one picture, one for day and one for night (the night windows glow). It is transparent above the hills, so everything in the sky passes behind the house and the pines.
4. **On the land**: fog in the valley, snow on the roof and pines, puddles, the near rain or snow, Christmas lights and the festive decorations.
5. **Yoshi**, with a hat on festive days, and the text.

The time, temperature and condition stay in the left column; the weather fills the sky on the right. The condition and forecast lines start just right of the temperature, however wide it is, and on Home the rain outlook is shortened to "Dry" or "Rain at 15:00".

## Weather

The sky shows Home Assistant's current weather state at the scene's scale. Which sky a state is, which layers show and their colours are [`tools/logic/sky_logic.py`](../tools/logic/sky_logic.py), transpiled into `generated/logic/sky_logic.h` and shared with the Tab M8 panel. The states fall into seven skies: clear (sunny, clear night, windy), partly cloudy, cloudy (also windy with clouds and exceptional), rain (also pouring and hail), snow (also sleet), fog, and thunderstorm.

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
- **Rain and snow** fall in two layers. The far layer hangs in the sky right of the text, behind the landscape: short, thin, faint streaks or small dots. The near layer falls in front of the landscape, right of the house, from below the text to the ground: longer, wider, opaque streaks that end in small splashes, or larger flakes with a few six-armed crystals among them. Each layer places one drop in each cell of a grid, at a random spot inside it and only in some of the cells, so the drops spread evenly without lining up, and thins out towards its edges ([`sky.py`](../tools/dashboard/sky.py), `Fall`). The cells are seeded by their position, so the hero and the screensaver share the drops they both cover.
- **Snow** settles on the roof, the chimney and each pine. **Rain** leaves puddles by the pines. **Fog** lies in bands across the valley.
- **At night** the moon shows tonight's phase, worked out on the panel. A cloudy, rainy, snowy, foggy or stormy night hides the stars, and the moon goes behind the clouds.

## Yoshi

Yoshi shows what the house is doing. The first matching state wins, from top to bottom: a water leak, the entrance door open, an arrival in the last 30 seconds, getting up, bed, the wedding anniversary (running with a bouquet, see [Festivities](festivities.md)), someone home, otherwise waiting by the door. A leak, the door and an arrival bring him straight to the door from wherever he is.

His bed hours follow the clock, not the sun: he goes to bed at `scene.bedtime` and gets up at `scene.wake` in `house.yaml` (22:00 and 07:00). Between sunset and bedtime he is awake in the dark, and on a summer morning he sleeps on in daylight until he gets up; getting up is the stretch, where he slept, before he walks back to the door. Before the clock is set he follows the sun. At bedtime he picks a spot (`spots` in `yoshi.yaml`: by the door, on the lawn either side of the house, on the slope under the pines; the screensaver also by the pond and past it), a way to face and a sleeping pose (curled up five times out of ten, sprawled three, belly up two), walks there, circles and lies down. Every 15–45 minutes he gets up, walks to another spot and settles again. Each pose loops two or three frames at about half a second a frame; after sunset he is darkened to match the night, awake or asleep.

His behaviour is a state machine declared in [`tools/dashboard/yoshi.yaml`](../tools/dashboard/yoshi.yaml): the states above, most pressing first, and the activities he goes on from a resting state. `make generate` checks it and works it into [`yoshi_logic.py`](../tools/logic/yoshi_logic.py), the machine, transpiled into `generated/logic/yoshi_logic.h` (and for the Android panel), which [`scene.h`](../packages/scene.h) draws; and writes its diagram and step lists into [Yoshi's behaviour](../generated/docs/yoshi-behaviour.md). Change what he does, how often and where in the YAML, not in the C++.

### Activities

While he rests by the door (sitting or lying) and the scene is on screen, every 10–30 minutes he does something, picked at random by weight among what the time and the weather allow:

- **Play**: runs to and fro on the grass with a tennis ball, a black Kong bone or nothing, his tongue out.
- **Zoomies**: tears about at one and a half times his running speed, to random points on the lawn, then pants by the door.
- **The pine**: sniffs the near pine's foot, turns his back to it and lifts a leg.
- **The pond** (screensaver only): sniffs the water at the pond's edge, then shakes himself off.
- **A dive** (screensaver only, by day): goes round the back of the pond, play-bows at it from the far side, leaps in, shakes himself off standing in the water, tears about the lawn and rolls dry.
- **His reflection** (screensaver only, by day): sniffs the water, leaps back from the dog in it and barks at the pond; creeps back, is spooked again, barks again, then sits and scratches an ear as if nothing happened.
- **Laps of the house** (screensaver only): three laps one way or the other, picked at random. One way he runs away from us up the house's right side, behind it, across the gap on its left and off the scene's edge, and gallops back in along the front; the other way he leaves along the front, comes back in behind the house and runs towards us down its right side. Left of the house there are only 90 units, too few for him to turn in sight, so he goes round past the edge there. Then back to the door, panting. Running away and towards us are poses of their own (`running_away`, `running_front`), stepped with his movement like the side-on gallop.
- **Dizzy** (screensaver only): chases his tail under the pines for about six seconds, staggers in a zigzag, flops belly up, then shakes it off and walks home.
- **Butterflies** (by day, dry): watched sitting, his head and eyes following the first, or chased.
- **Rolling in the grass** (dry): on his back on the lawn, rocking and kicking, then a shake.
- **Scratching an ear**, **a stretch** (the play bow, then a hind leg pushed out behind), **chasing his tail** on the path.
- **A squirrel** (by day): it runs in to the pine; he spots it, runs over, and it goes up the trunk while he rears up barking.
- **A bird** (by day): a blackbird lands on the lawn and pecks about; he stalks it, crouches, rushes, and it flies off.
- **Pouncing on a toy** (dry): a ball or the Kong lies on the grass; he play-bows, leaps onto it, and runs off with it.

While it rains or storms he wears a hooded green raincoat, and in snow the same coat with snow on his back and hood, and he goes on no activities: one under way when the coat goes on ends, and he walks back. Awake, lying down and asleep each have both twins (`_rain`, `_snow`), the same frames with the coat drawn over them, and `set_sky` changes the pose playing at once; his other poses stay as they are. Which coat goes on in which weather, and whether he still goes out in it, is `coats` in `yoshi.yaml` (the first whose weather holds); a coat is one of `golden.COATS`, and [Yoshi's behaviour](../generated/docs/yoshi-behaviour.md#coats) lists each with its poses. When rain, snow or a storm stops he shakes the water off. An activity due while the scene is off screen waits until it shows. A trip under way when the scene leaves the screen (or the panel sleeps) jumps to its end, its visitors gone, so he is never left half way. The squirrel, the bird and the toy are small colour pictures (`golden.SPRITES`), moved by the logic and drawn by `scene.h`; the butterflies are masks.

`refresh_yoshi` in [`scene.h`](../packages/scene.h) tells the logic the time and the senses every five seconds and on each sensor change, and the logic works out the state; the timers count down from the elapsed time, so `millis()` wrapping does not matter. A script (getting to a place, an activity, the anniversary's run, the walk to a sleeping spot) becomes a trip when it starts, its places resolved to points, and is stepped with the scene's motion every 160 ms, a frame of the walk or the gallop a step, so his feet keep pace with the ground. Poses face left; one he plays facing right is a mirrored twin, drawn as its own frames (`_back`).

<table>
<tr><td align="center"><img src="golden/awake.gif" alt="Yoshi awake" width="160"><br><sub>Waiting by the door (default)</sub></td><td align="center"><img src="golden/lying.gif" alt="Yoshi lying" width="160"><br><sub>Someone is home</sub></td><td align="center"><img src="golden/happy.gif" alt="Yoshi happy" width="160"><br><sub>30 s after someone arrives</sub></td><td align="center"><img src="golden/alert.gif" alt="Yoshi alert" width="160"><br><sub>Entrance door open</sub></td><td align="center"><img src="golden/sniffing.gif" alt="Yoshi sniffing" width="160"><br><sub>Water leak detected</sub></td></tr>
<tr><td align="center"><img src="golden/stretch.gif" alt="Yoshi stretch" width="160"><br><sub>Getting up</sub></td><td align="center"><img src="golden/asleep.gif" alt="Yoshi asleep" width="160"><br><sub>In bed: curled up</sub></td><td align="center"><img src="golden/sprawl.gif" alt="Yoshi sprawl" width="160"><br><sub>In bed: sprawled</sub></td><td align="center"><img src="golden/bellyup.gif" alt="Yoshi bellyup" width="160"><br><sub>In bed: belly up</sub></td><td align="center"><img src="golden/circling.gif" alt="Yoshi circling" width="160"><br><sub>In bed: looking for a new spot</sub></td></tr>
<tr><td align="center"><img src="golden/walking.gif" alt="Yoshi walking" width="160"><br><sub>Walking to a spot, the pine or the pond</sub></td><td align="center"><img src="golden/sniff_pine.gif" alt="Yoshi sniff pine" width="160"><br><sub>Sniffing the pine</sub></td><td align="center"><img src="golden/peeing.gif" alt="Yoshi peeing" width="160"><br><sub>At the pine</sub></td><td align="center"><img src="golden/sniff_pond.gif" alt="Yoshi sniff pond" width="160"><br><sub>Sniffing the pond (screensaver only)</sub></td><td align="center"><img src="golden/watching.gif" alt="Yoshi watching" width="160"><br><sub>Watching butterflies</sub></td></tr>
<tr><td align="center"><img src="golden/running_ball.gif" alt="Yoshi running ball" width="160"><br><sub>Playing: a tennis ball</sub></td><td align="center"><img src="golden/running_kong.gif" alt="Yoshi running kong" width="160"><br><sub>Playing: a Kong bone</sub></td><td align="center"><img src="golden/running_tongue.gif" alt="Yoshi running tongue" width="160"><br><sub>Playing, or chasing butterflies</sub></td><td align="center"><img src="golden/running.gif" alt="Yoshi running" width="160"><br><sub>The anniversary: running with a bouquet</sub></td></tr>
<tr><td align="center"><img src="golden/running_away.gif" alt="Yoshi running away" width="160"><br><sub>Up the side of the house (screensaver only)</sub></td><td align="center"><img src="golden/running_front.gif" alt="Yoshi running towards us" width="160"><br><sub>Down the other side (screensaver only)</sub></td></tr>
<tr><td align="center"><img src="golden/rolling.gif" alt="Yoshi rolling" width="160"><br><sub>Rolling in the grass</sub></td><td align="center"><img src="golden/scratching.gif" alt="Yoshi scratching" width="160"><br><sub>Scratching an ear</sub></td><td align="center"><img src="golden/shaking.gif" alt="Yoshi shaking" width="160"><br><sub>Shaking off water</sub></td><td align="center"><img src="golden/stretch_leg.gif" alt="Yoshi stretch back" width="160"><br><sub>The stretch's second half</sub></td><td align="center"><img src="golden/chasing_tail.gif" alt="Yoshi chasing tail" width="160"><br><sub>Chasing his tail</sub></td></tr>
<tr><td align="center"><img src="golden/barking.gif" alt="Yoshi barking" width="160"><br><sub>Barking up the pine at a squirrel</sub></td><td align="center"><img src="golden/pounce.gif" alt="Yoshi pounce" width="160"><br><sub>Pouncing on a toy</sub></td><td align="center"><img src="golden/pinning.gif" alt="Yoshi pinning" width="160"><br><sub>Landed on it</sub></td></tr>
<tr><td align="center"><img src="golden/awake_rain.gif" alt="Yoshi awake in a raincoat" width="160"><br><sub>Awake: rain</sub></td><td align="center"><img src="golden/awake_snow.gif" alt="Yoshi awake in a snowy raincoat" width="160"><br><sub>Awake: snow</sub></td><td align="center"><img src="golden/lying_rain.gif" alt="Yoshi lying in a raincoat" width="160"><br><sub>Lying down: rain</sub></td><td align="center"><img src="golden/lying_snow.gif" alt="Yoshi lying in a snowy raincoat" width="160"><br><sub>Lying down: snow</sub></td><td align="center"><img src="golden/asleep_rain.gif" alt="Yoshi asleep in a raincoat" width="160"><br><sub>Asleep: rain</sub></td><td align="center"><img src="golden/asleep_snow.gif" alt="Yoshi asleep in a snowy raincoat" width="160"><br><sub>Asleep: snow</sub></td></tr>
</table>

The poses are drawn in [`golden.py`](../tools/dashboard/golden.py), which also says where a hat sits on his head in each pose (`yoshi_logic` places it from there on both panels). `images/render.py` turns them into the firmware's frames and [`tools/golden_gifs.py`](../tools/golden_gifs.py) into the GIFs above.

## Screensaver

The screensaver is the same scene full screen, drawn by a second set of widgets and pictures on LVGL's top layer (`screensaver` in [`panes.py`](../tools/dashboard/panes.py)), above the panes and dialogs and below the update screen. Its behaviour is in [`packages/screensaver.yaml`](../packages/screensaver.yaml):

- **Starting.** A double tap on Home's hero (`hero_touch`, a see-through object over it), or, every 5 s, a check of LVGL's time since the last touch against the **Screensaver** select (Off, 5, 10 or 30 minutes; kept across restarts, also in the Status dialog). Starting closes the dialogs and puts Home under the screensaver, so leaving shows Home.
- **Leaving.** A press anywhere on it; the rest of that touch is ignored, so it presses nothing underneath.
- **Idle rotation.** The Home and Forecast rotation leaves the panes alone while the screensaver shows.
- **Photos.** For a home with `photos` in `house.yaml`, the **Photo screensaver** switch (Status and Home Assistant) shows Home Assistant's photos over the scene instead, one every **Photo interval** (10 s, 30 s, 1 min or 5 min; `photos.every_s` before any choice). Home Assistant prepares each photo for the screen and posts it to the panel, which decodes it with the P4's JPEG decoder ([ADR 1](adr/0001-show-photos-prepared-by-home-assistant.md), [`packages/photos.h`](../packages/photos.h)). The photo fills the screen, whole and centred over a blurred copy of itself, with the date it was taken bottom right. The scene is hidden behind it, so it stops animating. Until the first photo arrives, or while Home Assistant does not answer, the scene shows; a touch leaves the screensaver as from the scene.

### Two stages

Every position in `sky.py` and `festive.py` is in hero units (the 640 × 520 hero). A `Stage` says how the scene is drawn: `CARD` at one pixel a unit with the card's rounded corners, `FULL` at 720 / 520 ≈ 1.385 pixels a unit, square, and 1280 / 1.385 ≈ 924 units wide. The hero's 640 units therefore keep their places full screen, and what lies past x = 640 is drawn only there:

- the hills go on to the right, with a low far ridge behind them (low enough that the far rain and snow, behind the landscape, still show);
- five more far pines and four more near ones, each with its own snow in snowy weather;
- a pond with reeds in front of the near pines;
- a second cloud in the back and front cloud masks, and the far clouds raised above the ridge;
- rain, snow, fog, puddles, Easter eggs, confetti, fireworks, lanterns and bats spread over the wider sky and land.

The house, Yoshi, the Christmas lights, the bunting and the other decorations are the hero's, scaled. Every picture on the full stage is drawn again at its scale rather than enlarged: `images/render.py` writes `<name>_fs.png` from the same SVG (Yoshi at 177 × 133, the moon at 136 px, the landscape at 1280 × 393), and draws the sky's masks over the exact pixels they cover there (`Stage.box`), so the snow lines up with the roof and the pines. The text uses fonts at the same scale: 176 px for the clock, 88 for the temperature, 36 and 30 for the two lines.

### Common and screensaver-only scenes

Yoshi's places, night spots and activities run in both views unless `yoshi.yaml` tags them `view: screensaver`. Today the screensaver keeps the pond's places (its edge, the leap back from it, the way round it, its far side and in the water), the pond, dive, reflection and dizzy activities, and the two night spots past x = 512; everything else is common. Dizzy's places lie inside the hero; the tag alone keeps it to the screensaver.

### Further off and behind the house

A place in `yoshi.yaml` can have a `scale` below 1: he is that size there, and shrinks or grows in step with the distance on the way (`yoshi_logic`, `y.scale`). He scales about the middle of his paws (`PIVOT_X`, `FEET_Y`), so they stay on the same ground line. Today only the two places behind the house have one, 0.85.

`sky.HOUSE` is the house's wall (left, right and its foot, hero units); `images/render.py` draws the house from it. When his paws are above its foot, any part of his frame across the wall is behind it: `visible_from` and `visible_to` give the part to draw, which is to one side of the wall, or none in its middle. `scene.h` narrows his widget to that part and shifts the picture back within it (`lv_image_set_offset_x`), aligned to the widget's top left: LVGL centres an image's picture in its widget by default, which would move it by half of what the narrowing takes away. LVGL crops a picture to its widget, and with a scale below 1 the scaled picture stays inside it. The Tab M8 clips its canvas to the same span. He may pass behind the house but not stop there: `behaviour.check` refuses a held pose, a resting place or a night spot behind it, which also means no hat is ever behind it. [Yoshi's behaviour](../generated/docs/yoshi-behaviour.md#views) lists each with its view.

- A common place or spot keeps his whole frame (128 units wide) inside the hero: its x is at most 640 − 128 = 512. One further right must be tagged.
- A common activity or state goes only to common places. An activity that goes to a screensaver place must be tagged itself.
- In the hero a screensaver activity is not picked, and a screensaver night spot is the door's. Switching views ends a trip where it would end (`yoshi_logic.set_view`).

`behaviour.check` refuses a spec that breaks either rule (`make generate`, `tests/test_behaviour.py`). The tag becomes the flags `yoshi_logic` already reads (`PLACE_FULL`, `SPOT_FULL`, the activity's `NEED_FULL`), so both panels follow it.

### Views in scene.h

`scene.h` keeps one `View` per stage: its widgets, its pictures and a `Layout` (`k`, pixels a unit, and the width in units) that turns the hero-unit constants of `dashboard-scene.h` into its pixels. Only the view on show (`shown`) is kept up to date and moves. `show_view` stops the view left behind (Yoshi's animation, the fireworks) and resets the lanterns and bats; `update_scene` then draws the new view's sky, calendar and Yoshi. The clock and weather labels of both views are written together, so either is current when it appears.

## Update screen

While an over-the-air update writes flash, the main loop that normally draws the screen is busy, so the panel would look hung. Instead it switches to a black screen with Yoshi asleep at three times his size (the screensaver's frame, enlarged the rest of the way), **Updating** underneath, and the progress in steps of 5 %, then **Restarting**. Each step is drawn at once rather than waiting for the loop.
