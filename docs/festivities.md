# Festivities

On festive days the [Home scene](home-scene.md) dresses up. Each festivity is a set of layers that `update_festivity` shows by date, checked every minute; Easter is worked out on the panel each year. When a festivity falls, which layers it shows and how the fireworks, lanterns, bats and petals move are [`tools/logic/festive_logic.py`](../tools/logic/festive_logic.py), transpiled into `generated/logic/festive_logic.h` and shared with the Tab M8 panel ([Developer notes](developer-notes.md#logic-shared-with-the-tab-m8)). Pieces in the sky (fireworks, lanterns, bats) sit behind the landscape, so they pass behind the house and the pines; decorations on the land sit in front. The geometry and pictures are in [`tools/dashboard/festive.py`](../tools/dashboard/festive.py), the Christmas lights in [`tools/dashboard/sky.py`](../tools/dashboard/sky.py).

| | |
| --- | --- |
| **Christmas** (1–30 December): strings of coloured bulbs hang under the roofline and swag across the two front pines, each with a gold star on top. The bulbs glow and twinkle in two alternating sets every 0.8 s. | <img src="festivities/day-christmas.png" alt="Christmas by day" width="200"> <img src="festivities/night-christmas.png" alt="Christmas at night" width="200"> |
| **New Year's Eve** (31 December): Yoshi wears a party hat. After dark, fireworks go up behind the house: two at a time from 21:00, then a volley of six from 23:55 until 00:10. | <img src="festivities/night-nye.png" alt="New Year's Eve" width="200"> |
| **New Year's Day** (1 January): the party hat stays on, confetti lies on the grass, and a sign above the door shows the year from the clock. Fireworks taper off until 00:30. | <img src="festivities/day-newyear.png" alt="New Year's Day" width="200"> |
| **São João** (23–24 June): bunting runs from the chimney to the two front pines. At night paper lanterns rise slowly from behind the hills and sway. | <img src="festivities/day-saojoao.png" alt="São João by day" width="200"> <img src="festivities/night-saojoao.png" alt="São João at night" width="200"> |
| **Easter** (Sunday and Monday): pastel eggs lie hidden in the grass by the pines. | <img src="festivities/day-easter.png" alt="Easter" width="200"> |
| **Halloween** (31 October): a pumpkin sits by the door, lit and glowing at night. The windows glow orange, bats cross the night sky, and Yoshi wears a witch's hat. | <img src="festivities/day-halloween.png" alt="Halloween by day" width="200"> <img src="festivities/night-halloween.png" alt="Halloween at night" width="200"> |
| **Bonfire Night** (5 November): after dark a bonfire flickers on the hill with a soft glow, under fireworks until 23:00. | <img src="festivities/night-bonfire.png" alt="Bonfire Night" width="200"> |
| **Valentine's Day** (14 February): hearts in both windows. | <img src="festivities/day-valentine.png" alt="Valentine's Day" width="200"> |
| **A birthday** (from `secrets.yaml`): Yoshi wears the party hat, three balloons are tied by the house, confetti lies on the grass, and a sign above the door shows the name and the age. | <img src="festivities/day-birthday.png" alt="A birthday" width="200"> |
| **The wedding anniversary** (from `secrets.yaml`): Yoshi runs to and fro across the grass with a bouquet of roses in his mouth, petals drift down over the scene, and hearts show in both windows. At bedtime he still goes to bed. | <img src="festivities/day-anniversary.png" alt="The wedding anniversary" width="200"> |

## The household's celebrations

Birthdays and anniversaries are personal dates, so they are kept out of the repository, in `secrets.yaml` (ignored by git), as one line that the panel reads at boot:

```yaml
celebrations: "birthday 2020-03-14 Rex; anniversary 2015-09-05 Wedding"
```

Each entry is `birthday` or `anniversary`, the date, and a name; entries are separated by `;`, and an empty string means none. Each comes back every year on its day and month; the year gives the age on the birthday sign ("Rex 6"). A celebration wins over a festivity on the same day, and of two on one day the first listed wins. Both panels read the list with `festive_logic.parse_celebrations`; an entry it can't read is skipped with a warning in the Tab5's log, and stops the Tab M8's build. `debug_festivity` takes a celebration's key, its name in lower case with `_` for anything else (`rex`), or `birthday` and `anniversary` alone, which name nobody: the sign then reads "Birthday".

The pictures were captured from the panel with the `debug_festivity`, `debug_xmas` and `debug_bedtime` actions (see [Debugging](debugging.md)); the fireworks are random, so a capture shows only the bursts in the air at that moment.

## How they move

- **Fireworks**: six burst slots. Each burst is one object whose twelve sparks are drawn by a draw callback for the burst's age: the ring grows, drops a little and fades over about 1.4 s. A new burst starts at a random spot in the sky, clear of the clock and the text.
- **Petals and the run** (the anniversary) step together every 160 ms: eight petals drift down and to the left, fluttering, and one that reaches the grass starts again above the sky. Yoshi moves 20 hero units a step, about a quarter of a stride, so his feet keep pace with the ground, between x = 110 and 500, clear of the pond full screen, showing the next frame of a four-frame gallop that faces the way he runs; the frames are stepped with the run rather than by their own timer, so a step is one redraw. The run is the same kind of trip as his play outings ([Home scene](home-scene.md#activities)). A door opening or an arrival puts him back by the door; at bedtime he walks to his spot.
- **Lanterns and bats** move a few pixels every 80 ms; lanterns that leave the top start again behind the hills, and bats cross from right to left at random heights.
- **Bonfire and bats** flap and flicker with two-frame animations.
- All of this moves only while Home or the screensaver is on screen, and holds still in sleep mode. The twinkle of the Christmas lights follows the same rule.
- Full screen, fireworks, lanterns and bats use the whole width of the sky ([Home scene](home-scene.md#two-stages)).

## Yoshi's hats

The party hat (New Year and birthdays) and the witch's hat (Halloween) are small pictures placed on Yoshi's head for each pose, from the head positions in [`golden.py`](../tools/dashboard/golden.py); they tilt with the head and are darkened at night like Yoshi. The hat keeps its place through a pose's frames rather than following each small movement, and is left off when Yoshi lies belly up, circles or runs.
