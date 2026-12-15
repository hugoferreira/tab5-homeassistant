"""Colour calibration: the patches the panel's calibration mode steps through, and the swatch sheet to match them
against on a colour-managed screen.

Each patch is an sRGB colour. The panel shows it full screen; three sliders change what it actually sends (in the
display's own RGB565 steps) until it looks like the swatch with the same ID. The neutral ramp gives each channel's
tone curve, the primaries and secondaries the mix between channels, and the palette patches are left out of the fit
to check its predictions.

The sheet is `make calibration-swatches`; the panel's list is packages/calibration-patches.h."""
from .theme import DARK, FIXED, LIGHT

# id, name, sRGB colour. White first: it sets the white point the rest are matched under.
NEUTRALS = [('N0', 'White', '#FFFFFF')] + [(f'N{i}', f'Grey {v}', f'#{v:02X}{v:02X}{v:02X}')
                                         for i, v in enumerate((224, 192, 160, 128, 96, 64, 32), 1)]
PRIMARIES = [('P1', 'Red', '#FF0000'), ('P2', 'Green', '#00FF00'), ('P3', 'Blue', '#0000FF'),
             ('P4', 'Cyan', '#00FFFF'), ('P5', 'Magenta', '#FF00FF'), ('P6', 'Yellow', '#FFFF00'),
             ('P7', 'Half red', '#800000'), ('P8', 'Half green', '#008000'), ('P9', 'Half blue', '#000080')]
PALETTE = [('T1', 'Canvas', LIGHT['canvas']), ('T2', 'Accent', LIGHT['accent']), ('T3', 'Ink', LIGHT['ink']),
           ('T4', 'Rain', LIGHT['rain']), ('T5', 'Open', LIGHT['open']), ('T6', 'Gold', FIXED['gold']),
           ('T7', 'Sky', FIXED['sky_soft']), ('T8', 'Dark canvas', DARK['canvas'])]
PATCHES = NEUTRALS + PRIMARIES + PALETTE


def rgb(hex_colour):
    return tuple(int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))


def to565(r, g, b):
    """The display's nearest steps: red and blue 0-31, green 0-63."""
    return round(r * 31 / 255), round(g * 63 / 255), round(b * 31 / 255)


def header(notice):
    rows = ',\n'.join(f'    {{"{pid}", "{name}", 0x{hex_colour[1:].upper()}}}' for pid, name, hex_colour in PATCHES)
    return f'''// {notice}
#pragma once

#include <cstdint>

namespace tab5_calibration {{

struct Patch {{
  const char *id, *name;
  uint32_t srgb;  // 0xRRGGBB
}};

inline constexpr Patch PATCHES[] = {{
{rows}
}};
inline constexpr int PATCH_COUNT = {len(PATCHES)};

}}  // namespace tab5_calibration
'''


def swatch_sheet(path, columns=5, size=360, gap=40):
    """A PNG of every patch with its ID, tagged as sRGB so a colour-managed viewer shows the intended colours.
    The surround is a mid grey (#707070, no patch's colour), as the panel's controls are, so neither sheet nor panel is judged against white."""
    from PIL import Image, ImageCms, ImageDraw, ImageFont
    rows = -(-len(PATCHES) // columns)
    label = 64
    sheet = Image.new('RGB', (gap + columns * (size + gap), gap + rows * (size + label + gap)), (112, 112, 112))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype('DejaVuSans.ttf', 28)
    except OSError:
        font = ImageFont.load_default(28)
    for n, (pid, name, hex_colour) in enumerate(PATCHES):
        x, y = gap + (n % columns) * (size + gap), gap + (n // columns) * (size + label + gap)
        draw.rectangle((x, y, x + size - 1, y + size - 1), fill=rgb(hex_colour))
        draw.text((x, y + size + 12), f'{pid}  {name}  {hex_colour.upper()}', fill=(255, 255, 255), font=font)
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    sheet.save(path, icc_profile=srgb)
