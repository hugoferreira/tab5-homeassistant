# Festivities

On festive days the [Home scene](home-scene.md) dresses up. Each festivity is a set of layers that `update_festivity` shows by date, checked every minute; Easter is worked out on the panel each year. Pieces in the sky (fireworks, lanterns, bats) sit behind the landscape, so they pass behind the house and the pines; decorations on the land sit in front. The geometry and pictures are in [`tools/dashboard/festive.py`](../tools/dashboard/festive.py), the Christmas lights in [`tools/dashboard/sky.py`](../tools/dashboard/sky.py).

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

The pictures were captured from the panel with the `debug_festivity` and `debug_xmas` actions (see [Debugging](debugging.md)); the fireworks are random, so a capture shows only the bursts in the air at that moment.

## How they move

- **Fireworks**: six burst slots. Each burst is one object whose twelve sparks are drawn by a draw callback for the burst's age: the ring grows, drops a little and fades over about 1.4 s. A new burst starts at a random spot in the sky, clear of the clock and the text.
- **Lanterns and bats** move a few pixels every 80 ms; lanterns that leave the top start again behind the hills, and bats cross from right to left at random heights.
- **Bonfire and bats** flap and flicker with two-frame animations.
- All of this moves only while Home or the screensaver is on screen, and holds still in sleep mode. The twinkle of the Christmas lights follows the same rule.
- Full screen, fireworks, lanterns and bats use the whole width of the sky ([Home scene](home-scene.md#two-stages)).

## Yoshi's hats

The party hat (New Year) and the witch's hat (Halloween) are small pictures placed on Yoshi's head for each pose, from the head positions in [`golden.py`](../tools/dashboard/golden.py); they tilt with the head and are darkened at night like Yoshi. The hat keeps its place through a pose's frames rather than following each small movement, and is left off when Yoshi lies belly up or circles.
