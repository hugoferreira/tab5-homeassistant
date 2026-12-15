# Colour calibration

The panel's colours are corrected per channel by tables measured on this panel by eye. The display applies them to every pixel it sends, after rotation, in the same pass as sleep mode's red filter. The **Colour correction** switch turns them off to compare.

## Why

Uncorrected, greys show green and blue, white is slightly blue, and mid-tones are too light. The ILI9881C's gamma tables are the same as M5Stack's factory firmware and ESPHome's, so the difference is the panel's own response, not the driver.

## How it was measured

[Debugging](debugging.md#colour-calibration) describes the tools. On 2026-12-15 the patches were matched against an sRGB swatch sheet on a MacBook Pro (Liquid Retina XDR, "Internet & Web (sRGB)" preset, True Tone and Night Shift off), with the panel's backlight at about 20 % (the file's `backlight_percent`, 90, is the "while in use" setting, not the level shown). The backlight is PWM-dimmed and scales all channels alike, so the level does not change the tint; the brightness gap to the reference screen can bias the lightness of the matches. The matches are in `calibration/matches.json`, in display steps (red and blue 0–31, green 0–63).

What the neutral ramp shows, as the drive each channel needs over the uncorrected value:

| Patch | Uncorrected R G B | Matched R G B |
| --- | --- | --- |
| N0 White | 31 63 31 | 31 63 28 |
| N2 Grey 192 | 23 47 23 | 21 40 19 |
| N4 Grey 128 | 16 32 16 | 13 21 10 |
| N6 Grey 64 | 8 16 8 | 7 12 6 |

Green and blue need the most reduction in the mid-tones; red the least.

## The model

One curve per channel, through black and the eight neutral matches, in linear light; a match darker than the one below it is raised to it. The tables in `packages/calibration-patches.h` give the output step for each RGB565 input step. `make generate` rebuilds them from `calibration/matches.json`; with no complete neutral ramp there is no correction.

The eight theme colours (T1–T8) were matched too but left out of the fit, to test it. Summed over them, the distance between the uncorrected output and the match (in steps, green halved to weigh as red and blue) was 77; with the curves, 35. A 3x3 mix between channels fitted to the primaries (P1–P9) made it worse (45): full primaries were matched darker than the same channel inside white (red 28, green 45, blue 22), which no linear model of the panel reproduces, so they are not used.

## Limits

- One observer, one session, one backlight level. The light canvas (T1) was matched much darker than the white ramp predicts (24 40 18 against 28 56 24); near-white fields judged against a differently bright reference screen are the least reliable matches.
- The output stays RGB565. Compressing the mid-tones merges some input steps: 32 red steps into 28, 64 green into 53, 32 blue into 26, which can show as banding in smooth gradients.
- Calibration mode turns the correction off: its sliders set the raw output.
