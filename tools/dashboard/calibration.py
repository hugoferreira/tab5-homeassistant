"""Colour calibration: the patches the panel's calibration mode steps through, and the swatch sheet to match them
against on a colour-managed screen.

Each patch is an sRGB colour. The panel shows it full screen; three sliders change what it actually sends (in the
display's own RGB565 steps) until it looks like the swatch with the same ID. The neutral ramp gives each channel's
tone curve, the primaries and secondaries the mix between channels, and the palette patches are left out of the fit
to check its predictions.

The sheet is `make calibration-swatches`; the panel's list is generated/packages/calibration-patches.h.

The correction (CORRECTION) comes from the neutral ramp alone, one curve per channel in linear light: on the
2026-12-15 matches it halved the error on the held-out palette patches, while a 3x3 channel mix fitted to the
primaries made it worse (docs/colour-calibration.md). calibration/first-pass.json keeps the first session."""
import json
from pathlib import Path

from .theme import DARK, FIXED, LIGHT

MATCHES = Path(__file__).resolve().parents[2] / 'calibration' / 'matches.json'
FIRST_PASS = MATCHES.with_name('first-pass.json')
MAX = (31, 63, 31)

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


def linear(v):
    """sRGB code value 0-255 to linear light 0-1."""
    v /= 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def interp(x, xs, ys):
    """Piecewise linear through (xs, ys), xs increasing; clamped at the ends."""
    if x <= xs[0]:
        return ys[0]
    for (x0, y0), (x1, y1) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else y1
    return ys[-1]


def correction(path=MATCHES):
    """Per channel, for each of its RGB565 input steps, the step the panel needs to show that value as the
    calibrated screen does; None without a complete neutral ramp. The curve runs through black and every
    neutral match, in linear light, and never falls as the input rises."""
    try:
        matches = json.loads(Path(path).read_text())['matches']
    except FileNotFoundError:
        return None
    neutrals = [m for m in (matches.get(pid) for pid, _, _ in NEUTRALS) if m]
    if len(neutrals) < len(NEUTRALS):
        return None
    # The backlight sets the brightness; the tables set only balance and curve, so the brightest channel of the
    # white match runs at full.
    white = next(m for m in neutrals if m['srgb'].upper() == '#FFFFFF')
    scale = max(step / top for step, top in zip(white['steps'], MAX))
    tables = []
    for c, top in enumerate(MAX):
        points = sorted((linear(rgb(m['srgb'])[c]), min(1.0, m['steps'][c] / top / scale)) for m in neutrals)
        xs, ys = [0.0] + [x for x, _ in points], [0.0] + [y for _, y in points]
        for i in range(1, len(ys)):  # a match that dips below a darker one is noise in the eye, not the panel
            ys[i] = max(ys[i], ys[i - 1])
        expand = (lambda i: i * 255 / 31) if top == 31 else (lambda i: i * 255 / 63)
        tables.append([round(interp(linear(expand(i)), xs, ys) * top) for i in range(top + 1)])
    return tables


def encode(v):
    """Linear light 0-1 to sRGB code value 0-255."""
    v = min(1.0, max(0.0, v))
    return round(255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055))


def uncorrected(path=MATCHES, gamma=1.9):
    """The correction run backwards: per channel, for each sRGB code value 0-255, the sRGB value that shows what
    the panel shows uncorrected; None without a complete neutral ramp. Sent as is, a value becomes its RGB565 step,
    and the panel shows that drive as the calibrated screen shows the input the correction maps to it. Above the
    white match's drive (green and blue) there is no match, so the curve continues as a power law at the panel's
    mid-tone gamma. The result is scaled so the brightest channel at full drive is white: the eye takes the panel's
    own white as full brightness, and keeps its tint."""
    try:
        matches = json.loads(Path(path).read_text())['matches']
    except FileNotFoundError:
        return None
    neutrals = [m for m in (matches.get(pid) for pid, _, _ in NEUTRALS) if m]
    if len(neutrals) < len(NEUTRALS):
        return None
    white = next(m for m in neutrals if m['srgb'].upper() == '#FFFFFF')
    scale = max(step / top for step, top in zip(white['steps'], MAX))
    curves = []
    for c, top in enumerate(MAX):
        drives, lights = [0.0], [0.0]  # the correction's curve, drive against linear light, rising strictly
        for light, drive in sorted((linear(rgb(m['srgb'])[c]), min(1.0, m['steps'][c] / top / scale))
                                   for m in neutrals):
            if drive > drives[-1]:
                drives.append(drive)
                lights.append(light)
        top_drive = drives[-1]
        curve = []
        for v in range(256):
            drive = round(v * top / 255) / top
            curve.append((drive / top_drive) ** gamma if drive > top_drive else interp(drive, drives, lights))
        curves.append(curve)
    brightest = max(curve[-1] for curve in curves)
    return [[encode(v / brightest) for v in curve] for curve in curves]


def uncorrected_image(source, path, label=True):
    """A screenshot (LVGL's frame: the intended colours) beside the same frame as the uncorrected panel shows it."""
    from PIL import Image, ImageDraw, ImageFont
    tables = uncorrected()
    frame = Image.open(source).convert('RGB')
    width, height = frame.size
    gap, top = 24, 56 if label else 0
    sheet = Image.new('RGB', (2 * width + gap, height + top), (255, 255, 255))
    sheet.paste(frame, (0, top))
    sheet.paste(frame.point(tables[0] + tables[1] + tables[2]), (width + gap, top))
    if label:
        draw = ImageDraw.Draw(sheet)
        try:
            font = ImageFont.truetype('DejaVuSans.ttf', 28)
        except OSError:
            font = ImageFont.load_default(28)
        draw.text((8, 12), 'Corrected (as designed)', fill=(0, 0, 0), font=font)
        draw.text((width + gap + 8, 12), 'Uncorrected (estimated)', fill=(0, 0, 0), font=font)
    sheet.save(path)


def last_matches(paths=(FIRST_PASS, MATCHES)):
    """Each patch's latest match, as display steps: the calibration screen starts from them."""
    latest = {}
    for path in paths:
        try:
            for pid, m in json.loads(Path(path).read_text())['matches'].items():
                latest[pid] = m['steps']
        except FileNotFoundError:
            pass
    return latest


def header(notice):
    tables = correction()
    matched = last_matches()
    packed = lambda pid: (f'0x{matched[pid][0] | matched[pid][1] << 8 | matched[pid][2] << 16:06X}'
                          if pid in matched else '-1')
    if tables:
        shifted = [[v << 11 for v in tables[0]], [v << 5 for v in tables[1]], tables[2]]
        table = lambda name, values: (f'inline constexpr uint16_t {name}[{len(values)}] = {{'
                                      + ', '.join(f'0x{v:04X}' for v in values) + '};')
        tables_text = ('// The colour correction from calibration/matches.json, each channel already in place in RGB565.\n'
                       'inline constexpr bool HAS_CORRECTION = true;\n'
                       + '\n'.join(table(n, t) for n, t in zip(('CORRECTION_R', 'CORRECTION_G', 'CORRECTION_B'), shifted)))
    else:
        tables_text = ('// No complete neutral ramp in calibration/matches.json: no correction.\n'
                       'inline constexpr bool HAS_CORRECTION = false;\n'
                       'inline constexpr uint16_t CORRECTION_R[1] = {0}, CORRECTION_G[1] = {0}, CORRECTION_B[1] = {0};')
    rows = ',\n'.join(f'    {{"{pid}", "{name}", 0x{hex_colour[1:].upper()}, {packed(pid)}}}'
                     for pid, name, hex_colour in PATCHES)
    return f'''// {notice}
#pragma once

#include <cstdint>

namespace tab5_calibration {{

struct Patch {{
  const char *id, *name;
  uint32_t srgb;     // 0xRRGGBB
  int32_t matched;   // the last match in calibration/*.json, r | g << 8 | b << 16; -1: none
}};

inline constexpr Patch PATCHES[] = {{
{rows}
}};
inline constexpr int PATCH_COUNT = {len(PATCHES)};

{tables_text}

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
