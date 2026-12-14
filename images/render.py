"""Render the Tab5 pane illustrations and icons to PNG for ESPHome's image component.

Cards have transparent corners so they sit on either theme's canvas; masks are white and recoloured on the panel."""
import sys
from pathlib import Path
import io

import cairosvg
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
from dashboard import festive, golden, sky  # noqa: E402

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
CANVAS = '#F1EFE6'


def card(w, h, fill, body, r=32, corners='all'):
    """A card baked over the canvas colour so its rounded corners blend in."""
    if corners == 'left':
        shape = f'<path d="M{r} 0 H{w} V{h} H{r} A{r} {r} 0 0 1 0 {h-r} V{r} A{r} {r} 0 0 1 {r} 0 Z" fill="{fill}"/>'
    else:
        shape = f'<rect width="{w}" height="{h}" rx="{r}" fill="{fill}"/>'
    clip = shape.replace(f'fill="{fill}"', '')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'{shape}'
            f'<clipPath id="c">{clip}</clipPath><g clip-path="url(#c)">{body}</g></svg>')


def icon(w, h, body, vb=None):
    vb = vb or f'0 0 {w} {h}'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{vb}">{body}</svg>'


def save(name, svg):
    cairosvg.svg2png(bytestring=svg.encode(), write_to=str(OUT / f'{name}.png'))


def pines(far, mid):
    out = ''
    for (x, base, w, h), fill in [(t, far) for t in sky.FAR_PINES] + [(t, mid) for t in sky.MID_PINES]:
        tw, th = max(4, round(w / 2.5)), round(h * 0.18)
        out += (f'<path d="M{x - w} {base} L{x} {base - h} L{x + w} {base} Z" fill="{fill}"/>'
                f'<rect x="{x - tw / 2}" y="{base}" width="{tw}" height="{th}" fill="{fill}"/>')
    return out


def house(wall, ink, door, road_opacity):
    """The house at 3x (Yoshi at 1.6x sits by its door), its ground line at y = 474."""
    return (f'<path d="M144 520 L180 474 L240 474 L276 520 Z" fill="{ink}" opacity="{road_opacity}"/>'
            f'<g transform="translate(90 222) scale(3)"><path d="M0 46 L40 14 L80 46 V84 H0 Z" fill="{wall}"/>'
            f'<path d="M-6 50 L40 10 L86 50" stroke="{ink}" stroke-width="7" fill="none" stroke-linejoin="round"/>'
            f'<rect x="58" y="22" width="9" height="16" fill="{wall}"/><rect x="56" y="18" width="13" height="5" rx="1" fill="{ink}"/>'
            f'<rect x="30" y="56" width="20" height="28" rx="3" fill="{door}"/><circle cx="45" cy="71" r="1.6" fill="#F0C75E"/>'
            f'<rect x="8" y="54" width="14" height="14" rx="2" fill="#F0C75E"/><rect x="58" y="54" width="14" height="14" rx="2" fill="#F0C75E"/>'
            f'<path d="M15 54 V68 M8 61 H22 M65 54 V68 M58 61 H72" stroke="{wall}" stroke-width="1.6"/></g>')


# Home's landscape: hills, pines and the house on a transparent sky, so the sky's colour, its stars and the
# weather can sit behind it (tools/dashboard/sky.py). Split into strips below, as the other heroes are.
def landscape(hills, pines_far, pines_mid, wall, ink, door, road_opacity, glow=''):
    body = (f'<path d="M0 380 C120 320 220 350 320 372 C430 396 520 330 640 344 L640 520 L0 520 Z" fill="{hills[0]}"/>'
            f'<path d="M0 430 C140 392 260 420 380 440 C470 455 560 420 640 414 L640 520 L0 520 Z" fill="{hills[1]}"/>'
            + pines(pines_far, pines_mid) + glow + house(wall, ink, door, road_opacity))
    svg = card(640, 520, 'none', body)
    full = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode()))).convert('RGBA')
    return full.crop((0, sky.LAND_Y, 640, 520))


GLOW = '<circle cx="135" cy="405" r="68" fill="#F0C75E" opacity="0.10"/><circle cx="285" cy="405" r="68" fill="#F0C75E" opacity="0.10"/>'
LANDS = {'home_land': landscape(('#2E6648', '#3A7A57'), '#1B4631', '#163C2B', '#FFFEFA', '#163C2B', '#22523D', 0.35),
         'home_land_night': landscape(('#1B3324', '#224030'), '#0F2016', '#0B1811', '#CFC9B4', '#0E1E15', '#1B3324', 0.5, GLOW)}


# The floor plan is traced from the real plan by floorplan.py.

save('icon_play', icon(28, 28, '<path d="M8 4 L24 14 L8 24 Z" fill="#1F2A3A"/>'))
save('icon_thermo', icon(30, 64, '''<g transform="translate(15 34)"><rect x="-7" y="-30" width="14" height="44" rx="7" fill="none" stroke="#8A9A92" stroke-width="4"/>
<circle cx="0" cy="18" r="11" fill="#D97A3A" stroke="#8A9A92" stroke-width="4"/><rect x="-2" y="-12" width="4" height="28" fill="#D97A3A"/></g>'''))
print('\n'.join(sorted(p.name for p in OUT.iterdir())))


# ---------------------------------------------------------------- Night, moon, forecast (added with dark mode)
import math

def moon_svg(phase, size=98):  # the height of the clock digits, top right
    """phase 0..1 (0 new, 0.5 full); lit side on the right while waxing (northern hemisphere)."""
    r = size / 2 - 4
    c = size / 2
    lit, dark = '#EEEAD3', '#22344D'
    k = math.cos(2 * math.pi * phase)          # terminator ellipse x-radius factor
    waxing = phase < 0.5
    rx = abs(k) * r
    # Outer limb arc on the lit side, then the terminator back.
    limb_sweep = 1 if waxing else 0
    term_sweep = (0 if waxing else 1) if k > 0 else (1 if waxing else 0)
    path = (f'M{c} {c - r} A{r} {r} 0 0 {limb_sweep} {c} {c + r} '
            f'A{rx:.2f} {r} 0 0 {term_sweep} {c} {c - r} Z')
    return icon(size, size, f'<circle cx="{c}" cy="{c}" r="{r}" fill="{dark}"/><path d="{path}" fill="{lit}"/>'
                            f'<circle cx="{c - r * 0.3:.1f}" cy="{c - r * 0.25:.1f}" r="{r * 0.12:.1f}" fill="#000" opacity="0.06"/>'
                            f'<circle cx="{c + r * 0.25:.1f}" cy="{c + r * 0.3:.1f}" r="{r * 0.16:.1f}" fill="#000" opacity="0.06"/>')


for i in range(8):
    save(f'moon_{i}', moon_svg(i / 8))

W = {
    'sun': '<circle cx="24" cy="24" r="9" fill="#F0C75E"/><g stroke="#F0C75E" stroke-width="3.5" stroke-linecap="round"><path d="M24 4v6M24 38v6M4 24h6M38 24h6M9.9 9.9l4.2 4.2M33.9 33.9l4.2 4.2M9.9 38.1l4.2-4.2M33.9 14.1l4.2-4.2"/></g>',
    'cloud': '<path d="M14 36 a9 9 0 0 1 1-18 a12 12 0 0 1 22 4 a7 7 0 0 1-1 14 Z" fill="#B7C3BC"/>',
    'part': '<circle cx="18" cy="17" r="8" fill="#F0C75E"/><g stroke="#F0C75E" stroke-width="3" stroke-linecap="round"><path d="M18 3v4M5 17h4M8.1 7.1l2.8 2.8M27.9 7.1l-2.8 2.8"/></g><path d="M17 40 a8 8 0 0 1 1-16 a11 11 0 0 1 20 4 a6 6 0 0 1-1 12 Z" fill="#B7C3BC"/>',
    'rain': '<path d="M14 30 a9 9 0 0 1 1-18 a12 12 0 0 1 22 4 a7 7 0 0 1-1 14 Z" fill="#9AA8A0"/><g stroke="#3E7CB1" stroke-width="3.5" stroke-linecap="round"><path d="M17 35l-2 6M25 35l-2 6M33 35l-2 6"/></g>',
    'moon': '<path d="M30 8 a16 16 0 1 0 10 26 a13 13 0 0 1-10-26 Z" fill="#C9CCB6"/>',
    'mooncloud': '<path d="M24 6 a12 12 0 1 0 8 19 a10 10 0 0 1-8-19 Z" fill="#C9CCB6"/><path d="M16 40 a8 8 0 0 1 1-16 a11 11 0 0 1 20 4 a6 6 0 0 1-1 12 Z" fill="#B7C3BC"/>',
    'snow': '<path d="M14 30 a9 9 0 0 1 1-18 a12 12 0 0 1 22 4 a7 7 0 0 1-1 14 Z" fill="#B7C3BC"/><g fill="#9FC3E6"><circle cx="16" cy="38" r="2.6"/><circle cx="25" cy="42" r="2.6"/><circle cx="34" cy="38" r="2.6"/></g>',
    'fog': '<path d="M14 26 a9 9 0 0 1 1-18 a12 12 0 0 1 22 4 a7 7 0 0 1-1 14 Z" fill="#B7C3BC"/><g stroke="#9AA8A0" stroke-width="3.5" stroke-linecap="round"><path d="M8 32h32M12 39h26"/></g>',
    'storm': '<path d="M14 28 a9 9 0 0 1 1-18 a12 12 0 0 1 22 4 a7 7 0 0 1-1 14 Z" fill="#8E9A94"/><path d="M26 26 L18 38 H24 L21 46 L31 33 H25 L29 26 Z" fill="#F0C75E"/>',
}
for name, body in W.items():
    save(f'wx_{name}', icon(40, 40, body, '0 0 48 48'))


# Single-colour masks: black with alpha, stored as A8 and recoloured on the panel by the active theme.
M = 'fill="none" stroke="#000000" stroke-linecap="round" stroke-linejoin="round"'
masks = {
    'mask_lamp': (64, f'<g {M} stroke-width="4"><path d="M20 8 H44 L50 30 H14 Z"/><path d="M32 30 V52"/><path d="M20 56 H44"/></g>', None),
    'mask_fan': (64, f'<g {M} stroke-width="4"><circle cx="32" cy="32" r="6"/><path d="M32 26 C30 14 36 6 44 8 C50 10 46 20 38 28"/><path d="M38 32 C50 30 58 36 56 44 C54 50 44 46 36 38"/><path d="M32 38 C34 50 28 58 20 56 C14 54 18 44 26 36"/><path d="M26 32 C14 34 6 28 8 20 C10 14 20 18 28 26"/></g>', None),
    'mask_bulb': (30, f'<g {M} stroke-width="2.5"><path d="M10 20 C6 17 5 13 6 10 C7 5 11 3 15 3 C19 3 23 5 24 10 C25 13 24 17 20 20 V24 H10 Z"/><path d="M11 27 H19"/></g>', None),
    'mask_drop': (24, '<path d="M12 2 C12 2 4 11 4 15 a8 8 0 0 0 16 0 C20 11 12 2 12 2 Z" fill="#000000"/>', None),
    'mask_sliders': (24, f'<g {M} stroke-width="2.2"><path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2.4"/><circle cx="10" cy="17" r="2.4"/></g>', '0 0 24 24'),
    'mask_auto': (24, '<circle cx="12" cy="12" r="8" fill="none" stroke="#000000" stroke-width="2.2"/><path d="M12 4a8 8 0 0 1 0 16z" fill="#000000"/>', '0 0 24 24'),
    'mask_sun': (24, f'<g {M} stroke-width="2.2"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M5 19l1.4-1.4M17.6 6.4L19 5"/></g>', '0 0 24 24'),
    'mask_moon': (24, f'<g {M} stroke-width="2.2"><path d="M20 14.5A8 8 0 1 1 9.5 4 6.5 6.5 0 0 0 20 14.5z"/></g>', '0 0 24 24'),
    'mask_person': (26, f'<g {M} stroke-width="2.4"><circle cx="12" cy="7" r="4"/><path d="M4 21 c0-4.4 3.6-7 8-7 s8 2.6 8 7"/></g>', '0 0 24 24'),
    'mask_sofa_room': ((120, 80), f'<g {M} stroke-width="4"><path d="M18 40 V28 Q18 18 28 18 H92 Q102 18 102 28 V40"/><path d="M8 44 Q8 36 16 36 Q24 36 24 44 V52 H96 V44 Q96 36 104 36 Q112 36 112 44 V62 H8 Z"/><path d="M16 62 V70 M104 62 V70"/></g>', None),
    'mask_desk_room': ((120, 80), f'<g {M} stroke-width="4"><rect x="34" y="8" width="52" height="34" rx="4"/><path d="M60 42 V50 M48 50 H72"/><path d="M8 56 H112 M18 56 V74 M102 56 V74"/></g>', None),
    'mask_bed_room': ((120, 80), f'<g {M} stroke-width="4"><path d="M10 22 V72 M110 46 V72 M10 58 H110"/><path d="M10 46 H110 V58 H10 Z"/><rect x="18" y="32" width="28" height="14" rx="6"/></g>', None),
    'mask_dev_bolt': (28, f'<g {M} stroke-width="2.5"><path d="M18 2 L6 16 H14 L10 26 L22 12 H14 Z"/></g>', None),
    'mask_dev_tv': (28, f'<g {M} stroke-width="2.5"><rect x="3" y="5" width="22" height="14" rx="2"/><path d="M10 24 H18"/></g>', None),
    'mask_dev_server': (28, f'<g {M} stroke-width="2.5"><rect x="5" y="3" width="18" height="9" rx="2"/><rect x="5" y="16" width="18" height="9" rx="2"/><path d="M9 7.5 H11 M9 20.5 H11"/></g>', None),
    'mask_dev_printer': (28, f'<g {M} stroke-width="2.5"><path d="M4 24 H24 M6 24 V6 H22 V24 M10 18 H18 M14 6 V12"/></g>', None),
    'mask_lock': (16, f'<path d="M5.5 7.5 V5.5 a2.5 2.5 0 0 1 5 0 V7.5" {M} stroke-width="1.8"/><rect x="3" y="7" width="10" height="7.5" rx="1.5" fill="#000000"/>', None),
}
G = 'fill="none" stroke="#000000" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"'
glyphs = {
    'sofa': '<path d="M10 24v-6a4 4 0 0 1 4-4h20a4 4 0 0 1 4 4v6"/><path d="M6 26a3 3 0 0 1 6 0v4h24v-4a3 3 0 0 1 6 0v10H6z"/><path d="M10 36v4M38 36v4"/>',
    'desk': '<rect x="14" y="8" width="20" height="14" rx="2"/><path d="M24 22v4M18 26h12M6 32h36M10 32v10M38 32v10"/>',
    'bath': '<path d="M6 24h36v6a8 8 0 0 1-8 8H14a8 8 0 0 1-8-8z"/><path d="M12 24V12a4 4 0 0 1 8 0"/><path d="M14 38l-2 4M34 38l2 4"/>',
    'plant': '<path d="M24 40V22"/><path d="M24 26c-8 0-12-6-12-12 8 0 12 6 12 12zM24 22c0-8 5-12 12-12 0 7-4 12-12 12z"/><path d="M16 40h16"/>',
}
for name, body in glyphs.items():
    masks[f'glyph_{name}'] = (44, f'<g {G}>{body}</g>', '0 0 48 48')
for name, (size, body, vb) in masks.items():
    w, h = size if isinstance(size, tuple) else (size, size)
    save(name, icon(w, h, body, vb))


# The weather in the Home hero's sky: A8 masks, recoloured on the panel.
for name, make in {**sky.MASKS, **festive.MASKS, **festive.SPRITES}.items():  # festive: masks and colour sprites
    w, h, body = make()
    save(name, icon(w, h, body))


# Yoshi's animation frames (Yoshi is a widget over the Home hero, not part of the picture).
for pose, (_, frames, _, _) in golden.POSES.items():
    for frame in range(frames):
        save(f'golden_{pose}_{frame}', golden.svg(pose, frame))


def lz4_image(png):
    """An RGB565A8 image as LVGL's compressed C-array layout: a 12-byte header, then an LZ4 block."""
    import lz4.block  # pip install lz4
    im = Image.open(png).convert('RGBA')
    rgb, alpha = bytearray(), bytearray()
    for r, g, b, a in im.getdata():
        c = ((r >> 3) << 11 | (g >> 2) << 5 | b >> 3) if a else 0  # transparent pixels black: they compress better
        rgb += c.to_bytes(2, 'little')
        alpha.append(a)
    raw = bytes(rgb + alpha)
    packed = lz4.block.compress(raw, mode='high_compression', compression=12, store_size=False)
    header = (2).to_bytes(4, 'little') + len(packed).to_bytes(4, 'little') + len(raw).to_bytes(4, 'little')  # LZ4
    return im.size, header + packed


# The firmware takes Yoshi's frames from yoshi-frames.h rather than ESPHome's image component, which cannot
# compress: LZ4 makes them about a tenth of the size, and LVGL decompresses each frame once into its image cache.
lines = ['// Generated by images/render.py from tools/dashboard/golden.py: do not edit.',
         "// Yoshi's frames as LZ4-compressed RGB565A8 images, in golden.POSES order.",
         '#pragma once', '#include "lvgl.h"', '', 'namespace tab5_yoshi {', '']
table, size = [], 0
for pose, (_, frames, _, _) in golden.POSES.items():
    row = []
    for frame in range(frames):
        (w, h), data = lz4_image(OUT / f'golden_{pose}_{frame}.png')
        size += len(data)
        name = f'{pose}_{frame}'
        body = ','.join(str(b) for b in data)
        lines.append(f'alignas(4) inline const uint8_t {name}_data[] = {{{body}}};')
        row.append(f'{{{{LV_IMAGE_HEADER_MAGIC, LV_COLOR_FORMAT_RGB565A8, LV_IMAGE_FLAGS_COMPRESSED, {w}, {h}, {w * 2}, 0}}, '
                   f'sizeof({name}_data), {name}_data, nullptr, nullptr}}')
    table.append(row)
most = max(len(r) for r in table)
lines += ['', f'inline constexpr int POSES = {len(table)}, MAX_FRAMES = {most};',
          '// [pose][frame]; a pose with fewer frames leaves the rest empty',
          'inline const lv_image_dsc_t FRAMES[POSES][MAX_FRAMES] = {']
empty = '{}'
lines += ['  {' + ', '.join(row + [empty] * (most - len(row))) + '},' for row in table]
lines += ['};', '', '}  // namespace tab5_yoshi', '']
(OUT / 'yoshi-frames.h').write_text('\n'.join(lines))
print(f'yoshi-frames.h: {size} bytes of frames')


# Home's landscape: alpha above the hills and in the bottom corners, opaque RGB565 between (two bytes a pixel
# instead of three). The other panes' heroes are drawn from shapes on the panel (tools/dashboard/vector.py).
STRIP = 32
for name, land in LANDS.items():  # alpha above the hills and in the bottom corners, opaque between
    split = sky.LAND_SPLIT - sky.LAND_Y
    land.crop((0, 0, 640, split)).save(OUT / f'{name}_top.png')
    middle = land.crop((0, split, 640, land.height - STRIP))
    assert middle.split()[-1].getextrema()[0] == 255, name
    middle.convert('RGB').save(OUT / f'{name}_mid.png')
    land.crop((0, land.height - STRIP, 640, land.height)).save(OUT / f'{name}_bot.png')
