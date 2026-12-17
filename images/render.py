"""Render the Tab5 pane illustrations and icons to PNG for ESPHome's image component.

Cards have transparent corners so they sit on either theme's canvas; masks are white and recoloured on the panel."""
import sys
from pathlib import Path
import io

import cairosvg
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
from dashboard import festive, golden, sky, vector  # noqa: E402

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


def save(name, svg, scale=1):
    cairosvg.svg2png(bytestring=svg.encode(), write_to=str(OUT / f'{name}.png'), scale=scale)


def staged(st, origin, w, h, body):
    """A picture placed at `origin` (hero units) on a stage, drawn at the stage's scale over the pixels it covers
    (sky.Stage.box), so it lines up with the landscape however the scale rounds."""
    ox, oy = origin
    x0, y0, pw, ph = st.box(ox, oy, w, h)
    return icon(pw, ph, f'<g transform="translate({ox} {oy})">{body}</g>',
                f'{x0 / st.k:.6f} {y0 / st.k:.6f} {pw / st.k:.6f} {ph / st.k:.6f}')


def pines(far, mid, st=sky.CARD):
    out = ''
    for (x, base, w, h), fill in [(t, far) for t in st.far_pines] + [(t, mid) for t in st.mid_pines]:
        tw, th = max(4, round(w / 2.5)), round(h * 0.18)
        out += (f'<path d="M{x - w} {base} L{x} {base - h} L{x + w} {base} Z" fill="{fill}"/>'
                f'<rect x="{x - tw / 2}" y="{base}" width="{tw}" height="{th}" fill="{fill}"/>')
    return out


def house(wall, ink, door, road_opacity):
    """The house at 3x (Yoshi at 1.6x sits by its door), its wall sky.HOUSE: 80 × 84 units of its own."""
    left, _, foot = sky.HOUSE
    return (f'<path d="M144 520 L180 {foot} L240 {foot} L276 520 Z" fill="{ink}" opacity="{road_opacity}"/>'
            f'<g transform="translate({left} {foot - 84 * 3}) scale(3)"><path d="M0 46 L40 14 L80 46 V84 H0 Z" fill="{wall}"/>'
            f'<path d="M-6 50 L40 10 L86 50" stroke="{ink}" stroke-width="7" fill="none" stroke-linejoin="round"/>'
            f'<rect x="58" y="22" width="9" height="16" fill="{wall}"/><rect x="56" y="18" width="13" height="5" rx="1" fill="{ink}"/>'
            f'<rect x="30" y="56" width="20" height="28" rx="3" fill="{door}"/><circle cx="45" cy="71" r="1.6" fill="#F0C75E"/>'
            f'<rect x="8" y="54" width="14" height="14" rx="2" fill="#F0C75E"/><rect x="58" y="54" width="14" height="14" rx="2" fill="#F0C75E"/>'
            f'<path d="M15 54 V68 M8 61 H22 M65 54 V68 M58 61 H72" stroke="{wall}" stroke-width="1.6"/></g>')


def pond(water, shine, rim, reeds):
    """Full screen only: a pond in front of the near pines, with reeds and two stones."""
    cx, cy, rx, ry = sky.POND
    return (f'<ellipse cx="{cx}" cy="{cy + 1.5}" rx="{rx + 4}" ry="{ry + 3}" fill="{rim}"/>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{water}"/>'
            f'<path d="M{cx - rx * 0.55} {cy - 2} H{cx - rx * 0.1} M{cx + rx * 0.05} {cy + 3} H{cx + rx * 0.45}" '
            f'stroke="{shine}" stroke-width="1.6" stroke-linecap="round" opacity="0.7"/>'
            f'<path d="M{cx + rx - 6} {cy + 2} q-2 -12 -6 -18 M{cx + rx - 2} {cy + 1} q1 -10 -1 -16 '
            f'M{cx + rx + 2} {cy + 2} q4 -8 6 -12 M{cx - rx + 4} {cy + 1} q-1 -8 -4 -12" stroke="{reeds}" '
            f'stroke-width="1.8" stroke-linecap="round" fill="none"/>'
            f'<ellipse cx="{cx - rx - 6}" cy="{cy + 6}" rx="7" ry="4.5" fill="{reeds}" opacity="0.7"/>'
            f'<ellipse cx="{cx - rx + 4}" cy="{cy + 9}" rx="4.5" ry="3" fill="{reeds}" opacity="0.7"/>')


# Home's landscape: hills, pines and the house on a transparent sky, so the sky's colour, its stars and the
# weather can sit behind it (tools/dashboard/sky.py). Full screen goes on to the right: a far ridge behind the hills,
# the hills continued, more pines and a pond.
HILLS = ('M0 380 C120 320 220 350 320 372 C430 396 520 330 640 344', 'M0 430 C140 392 260 420 380 440 C470 455 560 420 640 414')
HILLS_ON = (' C720 353 800 326 860 322 C890 320 910 324 924.5 328', ' C700 409.5 780 432 850 428 C880 426 905 420 924.5 418')
# Low enough that rain and snow, which fall behind the landscape, still show down to about the far pines.
RIDGE = 'M0 326 C90 306 170 318 250 310 C340 300 400 282 480 288 C560 294 610 280 690 272 C760 264 840 284 924.5 278'


def landscape(st, hills, pines_far, pines_mid, wall, ink, door, road_opacity, glow='', ridge='', water=()):
    full = st is not sky.CARD
    edge = 924.5 if full else 640
    body = (f'<path d="{RIDGE} L{edge} 520 L0 520 Z" fill="{ridge}"/>' if full else '')
    body += ''.join(f'<path d="{path}{HILLS_ON[i] if full else ""} L{edge} 520 L0 520 Z" fill="{hills[i]}"/>'
                    for i, path in enumerate(HILLS))
    body += pines(pines_far, pines_mid, st) + (pond(*water) if full else '') + glow + house(wall, ink, door, road_opacity)
    if full:
        svg = icon(1280, 720, body, f'0 0 {sky.FULL_W:.6f} 520')
    else:
        svg = card(640, 520, 'none', body)
    image = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode()))).convert('RGBA')
    return image.crop((0, st.px(st.land_y), image.width, image.height))


GLOW = '<circle cx="135" cy="405" r="68" fill="#F0C75E" opacity="0.10"/><circle cx="285" cy="405" r="68" fill="#F0C75E" opacity="0.10"/>'
DAY = (('#2E6648', '#3A7A57'), '#1B4631', '#163C2B', '#FFFEFA', '#163C2B', '#22523D', 0.35)
NIGHT = (('#1B3324', '#224030'), '#0F2016', '#0B1811', '#CFC9B4', '#0E1E15', '#1B3324', 0.5, GLOW)
LANDS = {'home_land': landscape(sky.CARD, *DAY), 'home_land_night': landscape(sky.CARD, *NIGHT),
         'home_land_fs': landscape(sky.FULL, *DAY, ridge='#2A6046', water=('#3C7B7E', '#BFE0EA', '#2A5E42', '#1B4631')),
         'home_land_night_fs': landscape(sky.FULL, *NIGHT, ridge='#182D2B',
                                         water=('#1C3846', '#4E6E96', '#18301F', '#0F2016'))}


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
    save(f'moon_{i}_fs', moon_svg(i / 8), sky.FULL_K)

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
    # The fan turned by 45°, half a blade: alternating with mask_fan, it spins while the purifier runs (controls_logic).
    'mask_fan_1': (64, f'<g transform="rotate(45 32 32)"><g {M} stroke-width="4"><circle cx="32" cy="32" r="6"/><path d="M32 26 C30 14 36 6 44 8 C50 10 46 20 38 28"/><path d="M38 32 C50 30 58 36 56 44 C54 50 44 46 36 38"/><path d="M32 38 C34 50 28 58 20 56 C14 54 18 44 26 36"/><path d="M26 32 C14 34 6 28 8 20 C10 14 20 18 28 26"/></g></g>', None),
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
for name, make in {**sky.MASKS, **festive.MASKS, **golden.MASKS, **festive.SPRITES}.items():  # festive: masks and colour sprites
    w, h, body = make()
    save(name, icon(w, h, body))
    if name not in sky.MASKS or name == 'xmas_star':  # pictures placed by their corner: the same, scaled up
        save(f'{name}_fs', icon(w, h, body), sky.FULL_K)
# Full screen: the sky's masks drawn over the pixels they cover there, so they line up with its landscape.
for name, (origin, make) in sky.masks(sky.FULL).items():
    save(f'{name}_fs', staged(sky.FULL, origin, *make()))


# Yoshi's animation frames (Yoshi is a widget over the Home hero, not part of the picture).
for pose, (_, frames, _, _) in golden.POSES.items():
    for frame in range(frames):
        save(f'golden_{pose}_{frame}', golden.svg(pose, frame))
        save(f'golden_{pose}_{frame}_fs', golden.svg(pose, frame, sky.FULL_K))


# Home's landscape, one picture for day and one for night: transparent above the hills and in the card's rounded
# bottom corners.
for name, land in LANDS.items():
    land.save(OUT / f'{name}.png')


# The other panes' heroes, from their shapes (tools/dashboard/vector.py); transparent in the rounded corners.
for name, art in vector.ARTS.items():
    save(name, vector.svg(art))


# The room card's temperature arc (panes.TEMP_ARC_*): a ring LVGL draws the arc's indicator with, so it runs from
# blue to orange to red along the arc. Blue up to comfort_logic's cold point, then to orange at ok and red at hot,
# mixed in OKLab so the blend between them stays clear rather than greying. Transparent off the ring.
from dashboard import panes, theme  # noqa: E402
from logic import comfort_logic  # noqa: E402


def _linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _srgb(c):
    c = min(1.0, max(0.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _oklab(hex_colour):
    r, g, b = (_linear(int(hex_colour[i:i + 2], 16) / 255) for i in (1, 3, 5))
    l, m, s = ((0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3),
               (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3),
               (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3))
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _from_oklab(lab):
    L, a, b = lab
    l, m, s = ((L + 0.3963377774 * a + 0.2158037573 * b) ** 3, (L - 0.1055613458 * a - 0.0638541728 * b) ** 3,
               (L - 0.0894841775 * a - 1.2914855480 * b) ** 3)
    rgb = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
           -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
    return tuple(round(255 * _srgb(c)) for c in rgb)


def temp_ring():
    size, width = panes.TEMP_ARC_SIZE, panes.TEMP_ARC_WIDTH
    start, sweep = panes.TEMP_ARC_START, (panes.TEMP_ARC_END - panes.TEMP_ARC_START) % 360
    cold, ok, hot = (_oklab(theme.FIXED[f'temp_{n}']) for n in ('cold', 'ok', 'hot'))
    at_cold, at_ok = comfort_logic.TEMP_COLD_AT / comfort_logic.TEMP_ARC, comfort_logic.TEMP_OK_AT / comfort_logic.TEMP_ARC

    def colour(f):
        if f <= at_cold:
            return _from_oklab(cold)
        a, b, t = (cold, ok, (f - at_cold) / (at_ok - at_cold)) if f <= at_ok else (ok, hot, (f - at_ok) / (1 - at_ok))
        return _from_oklab(tuple(x + (y - x) * min(1.0, t) for x, y in zip(a, b)))

    ring = Image.new('RGBA', (size, size))
    px, c = ring.load(), (size - 1) / 2
    for y in range(size):
        for x in range(size):
            r = math.hypot(x - c, y - c)
            if not size / 2 - width - 2 <= r <= size / 2 + 1:
                continue
            f = ((math.degrees(math.atan2(y - c, x - c)) - start) % 360) / sweep
            if f > 1:  # in the gap at the bottom: the nearer end's colour, for the rounded caps
                f = 0.0 if f > (1 + 360 / sweep) / 2 else 1.0
            px[x, y] = (*colour(f), 255)
    ring.save(OUT / 'temp_ring.png')


temp_ring()
