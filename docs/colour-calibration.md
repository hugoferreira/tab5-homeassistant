# Colour calibration

The panel's colours are corrected per channel by tables measured on this panel by eye. The display applies them to every pixel it sends, after rotation, in the same pass as sleep mode's red filter. The **Colour correction** switch turns them off to compare.

This page is also a worked example of calibrating an RGB565 panel without instruments: matching patches by eye against a colour-managed screen, fitting per-channel curves, and testing them on colours left out of the fit. The charts are drawn by `make generate` from the matches in `calibration/` (`tools/dashboard/calibration_charts.py`), so they follow the data.

## Why

Uncorrected, white and every grey are green-blue, and mid-tones are light: to look neutral, green needs about 0.80 and blue about 0.78 of red's drive, at every level from white to dark grey. The ILI9881C's gamma tables are the same as M5Stack's factory firmware and ESPHome's, so this is the panel's own response, not the driver.

### What the uncorrected panel looks like

The correction run backwards estimates it. The corrected panel driven at a step shows what the calibrated screen shows for the input the tables map to that step; uncorrected, every input is sent as its own step, so it shows the input whose correction is that step. Each channel's curve is inverted in linear light, and where green and blue are driven above the white match there is no match to invert, so their curves continue at the panel's mid-tone gamma (1.9). The result is scaled so the brightest channel at full drive is white: the eye takes the panel's white as full brightness but still sees its tint against the Mac.

| sRGB | Uncorrected, estimated |
| --- | --- |
| White `#FFFFFF` | `#D0F9FF` |
| Grey 128 `#808080` | `#6E7D7F` |
| Grey 64 `#404040` | `#3F4B4F` |

![Home in the light theme: as designed, and as the uncorrected panel shows it](uncorrected/home-light.png)

![Home in the dark theme: as designed, and as the uncorrected panel shows it](uncorrected/home-dark.png)

The light canvas turns pale cyan, warm colours lose red (the thermometer's orange goes brown), and the dark theme's whites go cyan. This is an estimate from the same matches the tables come from, not a photograph: the gamma above white sets how strong the tint is (1.6 gives a white of `#D7FAFF`, 2.2 `#CAF8FF`), and it holds only as well as the matches do. `make calibration-uncorrected` redraws the pictures from `docs/screens` (`uncorrected()` in `tools/dashboard/calibration.py`).

## How it was measured

[Debugging](debugging.md#colour-calibration) describes the tools. Patches were matched against an sRGB swatch sheet on a MacBook Pro (Liquid Retina XDR, "Internet & Web (sRGB)" preset, True Tone and Night Shift off), in display steps (red and blue 0–31, green 0–63). Two sessions on 2026-12-15:

| | Backlight | White | Used for |
| --- | --- | --- | --- |
| `first-pass.json` | about 20 % | left at full red and green, not matched in brightness | all 25 patches; its theme colours (T1–T8) test the fit |
| `matches.json` | 5 % | matched in brightness and tint to the Mac's white | the neutral ramp (N0–N7) the tables come from |

Drive per channel as a share of its range, second session:

| Patch | R | G | B | G/R | B/R |
| --- | --- | --- | --- | --- | --- |
| N0 White | 0.90 | 0.73 | 0.71 | 0.81 | 0.79 |
| N2 Grey 192 | 0.68 | 0.54 | 0.52 | 0.80 | 0.76 |
| N4 Grey 128 | 0.42 | 0.33 | 0.32 | 0.79 | 0.77 |
| N6 Grey 64 | 0.19 | 0.16 | 0.16 | 0.82 | 0.83 |

![Green and blue drive over red for each grey, both sessions](../generated/docs/calibration/balance.svg)

The balance holds from white to Grey 64; Grey 32 is a step or two per channel, too coarse to read a ratio from. The first session's light greys drift towards 1.0 because its white was left at full red and green rather than matched.

Against each channel's white, the ramp runs below the sRGB code values: the panel's native gamma is about 1.9 in the mid-tones (noisy near white), flatter than sRGB, so uncorrected mid-tones look light. At Grey 128 the correction drives each channel about 9 % less than its share of white.

![Drive each channel needs for each sRGB grey, scaled so white's brightest channel is 1](../generated/docs/calibration/tone.svg)

## The model

One curve per channel through black and the eight neutral matches, in linear light, never falling as the input rises. The white match is scaled so its brightest channel runs at full: the backlight sets brightness, the tables only balance and curve. The tables in `generated/packages/calibration-patches.h` give the output step for each RGB565 input step; `make generate` rebuilds them from `calibration/matches.json`, and without a complete neutral ramp there is no correction.

![The correction tables: output step against input step per channel](../generated/docs/calibration/correction.svg)

Test: the first session's theme colours, matched under different conditions and not used in the fit. Summed over them, the distance from the match (in steps, green halved to weigh as red and blue) is 77 uncorrected and 35 corrected; curves fitted to the first session's own greys gave 35 too. The first session's full primaries were matched at 90 %, 71 % and 71 % of full drive, the second session's white balance (90 %, 73 %, 71 %): two separate sets of matches agree, as a per-channel model predicts, and the first session's white, left at full, is the outlier. A 3x3 mix between channels fitted to the first session (P1–P9) made the test worse (45) and is not used.

![Error per held-out theme colour, uncorrected and corrected](../generated/docs/calibration/validation.svg)

![Each full primary's matched drive beside the same channel in the brightness-matched white](../generated/docs/calibration/primaries.svg)

## Limits

- Gamut coverage is not measurable this way. It needs each primary's chromaticity, which takes a colorimeter; an eye match only says two colours look alike, and a primary the panel cannot reach still gets the closest match saved. Full red, green and blue were each matched with their own channel only, which suggests primaries close to sRGB's in hue, not a measured triangle.

- One observer, by eye. The light canvas (T1) was matched much darker than either ramp predicts; near-white fields judged against a screen of different brightness are the least reliable matches.
- The output stays RGB565, and balancing white takes range from green and blue: 32 red steps map to 27 outputs, 64 green to 48, 32 blue to 22. Smooth gradients can band more.
- Calibration mode turns the correction off: its sliders set the raw output.
- It runs on the CPU over every rotated pixel, one lookup in a 128 KiB table each: about 0.6 ms per percent of the screen redrawn, half a point of one core by day ([Performance](performance.md#colour-correction)).
