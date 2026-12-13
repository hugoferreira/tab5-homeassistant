"""Render the Tab5 pane illustrations and icons to PNG for ESPHome's image component.

Cards have transparent corners so they sit on either theme's canvas; masks are white and recoloured on the panel."""
import sys
from pathlib import Path
import cairosvg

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


def house(wall, ink, door, road_opacity):
    return (f'<path d="M240 520 L276 474 L306 474 L342 520 Z" fill="{ink}" opacity="{road_opacity}"/>'
            f'<g transform="translate(230 348) scale(1.5)"><path d="M0 46 L40 14 L80 46 V84 H0 Z" fill="{wall}"/>'
            f'<path d="M-6 50 L40 10 L86 50" stroke="{ink}" stroke-width="7" fill="none" stroke-linejoin="round"/>'
            f'<rect x="58" y="22" width="9" height="16" fill="{wall}"/><rect x="56" y="18" width="13" height="5" rx="1" fill="{ink}"/>'
            f'<rect x="30" y="56" width="20" height="28" rx="3" fill="{door}"/><circle cx="45" cy="71" r="1.6" fill="#F0C75E"/>'
            f'<rect x="8" y="54" width="14" height="14" rx="2" fill="#F0C75E"/><rect x="58" y="54" width="14" height="14" rx="2" fill="#F0C75E"/>'
            f'<path d="M15 54 V68 M8 61 H22 M65 54 V68 M58 61 H72" stroke="{wall}" stroke-width="1.6"/></g>')


def sitting_dog(fur='#E9CC93', shade='#D3AE6C', ink='#2B2219'):
    return f'''<g transform="translate(309 450) scale(0.8)">
<path d="M46 46 C56 44 62 34 60 24" fill="none" stroke="{fur}" stroke-width="7" stroke-linecap="round"/>
<ellipse cx="36" cy="42" rx="17" ry="14" fill="{fur}"/><ellipse cx="40" cy="47" rx="9" ry="7" fill="{shade}"/>
<ellipse cx="22" cy="31" rx="10" ry="15" fill="{fur}"/><rect x="15" y="36" width="8" height="20" rx="4" fill="{fur}"/>
<rect x="24" y="37" width="8" height="19" rx="4" fill="{shade}"/><circle cx="19" cy="14" r="10" fill="{fur}"/>
<ellipse cx="9" cy="18" rx="7" ry="5" fill="{fur}"/><ellipse cx="24" cy="16" rx="4.5" ry="8" fill="{shade}"/>
<circle cx="3.5" cy="16.5" r="2.2" fill="{ink}"/><circle cx="15" cy="11" r="1.5" fill="{ink}"/>
<path d="M6 22 Q9 24 12 22" fill="none" stroke="{ink}" stroke-width="1.2" stroke-linecap="round"/></g>'''


def sleeping_dog(fur='#C9AE7C', shade='#A98E5E', ink='#1A140E'):
    return f'''<g transform="translate(304 470) scale(0.8)">
<ellipse cx="34" cy="20" rx="27" ry="12" fill="{fur}"/><ellipse cx="48" cy="17" rx="13" ry="10" fill="{shade}"/>
<path d="M58 24 C64 31 52 36 38 33" fill="none" stroke="{fur}" stroke-width="6" stroke-linecap="round"/>
<rect x="-2" y="26" width="22" height="7" rx="3.5" fill="{fur}"/><ellipse cx="11" cy="20" rx="11" ry="8.5" fill="{fur}"/>
<ellipse cx="2" cy="24" rx="6.5" ry="4.2" fill="{fur}"/>
<ellipse cx="15" cy="21" rx="4.2" ry="7" fill="{shade}" transform="rotate(-25 15 21)"/>
<circle cx="-3.6" cy="23.4" r="2" fill="{ink}"/>
<path d="M5 18 Q7.5 20.2 10 18" fill="none" stroke="{ink}" stroke-width="1.4" stroke-linecap="round"/>
<g fill="none" stroke="#3A4A40" stroke-linecap="round" stroke-linejoin="round" opacity="0.9">
<path d="M16 2 h6 l-6 7 h6" stroke-width="1.6"/><path d="M26 -10 h8 l-8 9 h8" stroke-width="1.9"/></g></g>'''


save('home_hero', card(640, 520, '#22523D', '''
<circle cx="508" cy="118" r="54" fill="#F0C75E"/>
<g fill="#E3ECE0"><circle cx="452" cy="160" r="38"/><circle cx="500" cy="146" r="50"/><circle cx="556" cy="162" r="36"/>
<rect x="414" y="160" width="180" height="38" rx="19"/></g>
<path d="M0 380 C120 320 220 350 320 372 C430 396 520 330 640 344 L640 520 L0 520 Z" fill="#2E6648"/>
<path d="M0 430 C140 392 260 420 380 440 C470 455 560 420 640 414 L640 520 L0 520 Z" fill="#3A7A57"/>
<g fill="#163C2B"><path d="M486 418 l18 -62 l18 62 Z"/><rect x="501" y="418" width="6" height="14"/>
<path d="M530 424 l13 -44 l13 44 Z"/><rect x="540" y="424" width="6" height="10"/>
<path d="M90 446 l14 -48 l14 48 Z"/><rect x="101" y="446" width="6" height="10"/></g>
''' + house('#FFFEFA', '#163C2B', '#22523D', 0.35) + sitting_dog() + '''
'''))

save('lights_hero', card(640, 520, '#2B2219', '''
<path d="M470 96 L300 520 L640 520 L640 150 L540 96 Z" fill="#F0C75E" opacity="0.07"/>
<path d="M490 96 L390 520 L640 520 L640 470 L520 96 Z" fill="#F0C75E" opacity="0.08"/>
<rect x="502" y="0" width="6" height="58" fill="#6B5A44"/>
<path d="M460 96 C460 70 480 56 505 56 C530 56 550 70 550 96 Z" fill="#E9A23B"/>
<ellipse cx="505" cy="98" rx="20" ry="8" fill="#FFF1C9"/>
'''))

save('tv_art', icon(200, 140, '''
<rect width="200" height="140" fill="#1F2A3A"/>
<rect x="4" y="4" width="192" height="112" rx="12" fill="#2D3B52" stroke="#4A5B78" stroke-width="4"/>
<path d="M6 90 C50 60 90 100 130 74 C160 56 180 70 194 64 V104 Q194 114 184 114 H16 Q6 114 6 104 Z" fill="#3E5A7E"/>
<circle cx="150" cy="38" r="14" fill="#F0C75E"/><rect x="80" y="122" width="40" height="8" rx="4" fill="#4A5B78"/>
'''))

save('purifier_art', card(300, 196, '#1F4F53', '''
<circle cx="110" cy="98" r="150" fill="none" stroke="#2E6E73" stroke-width="2"/>
<circle cx="110" cy="98" r="110" fill="none" stroke="#2E6E73" stroke-width="2"/>
<circle cx="110" cy="98" r="70" fill="#2A6266"/>
<rect x="78" y="48" width="64" height="100" rx="20" fill="#F2FAF9"/>
<rect x="90" y="62" width="40" height="6" rx="3" fill="#9CC5C3"/><rect x="90" y="74" width="40" height="6" rx="3" fill="#9CC5C3"/>
<rect x="90" y="86" width="40" height="6" rx="3" fill="#9CC5C3"/><circle cx="110" cy="124" r="8" fill="#1F4F53"/>
''', corners='left'))

save('power_hero', card(460, 520, '#1C2B25', '''
<circle cx="380" cy="80" r="150" fill="#24382F"/>
<path d="M392 26 L330 132 H378 L352 220 L436 100 H386 L420 26 Z" fill="#F0C75E"/>
<g stroke="#3A5246" stroke-width="3" fill="none" transform="translate(0 44)">
<path d="M40 470 L90 360 L140 470 M58 430 H122 M70 400 H110 M90 360 V340"/>
<path d="M90 352 C190 330 260 380 360 360"/>
<path d="M300 470 L340 384 L380 470 M314 440 H366 M324 414 H356 M340 384 V368"/></g>
'''))

# The floor plan is traced from the real plan by floorplan.py.

LINE = 'fill="none" stroke-linecap="round" stroke-linejoin="round"'
save('icon_lamp', icon(64, 64, f'<g {LINE} stroke="#52645B" stroke-width="4"><path d="M20 8 H44 L50 30 H14 Z"/><path d="M32 30 V52"/><path d="M20 56 H44"/></g>'))
save('icon_fan', icon(64, 64, f'''<g {LINE} stroke="#2E6E73" stroke-width="4"><circle cx="32" cy="32" r="6"/>
<path d="M32 26 C30 14 36 6 44 8 C50 10 46 20 38 28"/><path d="M38 32 C50 30 58 36 56 44 C54 50 44 46 36 38"/>
<path d="M32 38 C34 50 28 58 20 56 C14 54 18 44 26 36"/><path d="M26 32 C14 34 6 28 8 20 C10 14 20 18 28 26"/></g>'''))
BULB = '<path d="M10 20 C6 17 5 13 6 10 C7 5 11 3 15 3 C19 3 23 5 24 10 C25 13 24 17 20 20 V24 H10 Z"/><path d="M11 27 H19"/>'
save('icon_bulb', icon(30, 30, f'<g {LINE} stroke="#8A5A12" stroke-width="2.5">{BULB}</g>'))
save('icon_bulb_off', icon(30, 30, f'<g {LINE} stroke="#52645B" stroke-width="2.5">{BULB}</g>'))
save('icon_drop', icon(24, 24, '<path d="M12 2 C12 2 4 11 4 15 a8 8 0 0 0 16 0 C20 11 12 2 12 2 Z" fill="#683511"/>'))
save('icon_play', icon(28, 28, '<path d="M8 4 L24 14 L8 24 Z" fill="#1F2A3A"/>'))
save('icon_thermo', icon(30, 64, '''<g transform="translate(15 34)"><rect x="-7" y="-30" width="14" height="44" rx="7" fill="none" stroke="#8A9A92" stroke-width="4"/>
<circle cx="0" cy="18" r="11" fill="#D97A3A" stroke="#8A9A92" stroke-width="4"/><rect x="-2" y="-12" width="4" height="28" fill="#D97A3A"/></g>'''))
ROOM = f'{LINE} stroke="#2E6E73" stroke-width="4"'
save('room_sofa', icon(120, 80, f'''<g {ROOM}><path d="M18 40 V28 Q18 18 28 18 H92 Q102 18 102 28 V40"/>
<path d="M8 44 Q8 36 16 36 Q24 36 24 44 V52 H96 V44 Q96 36 104 36 Q112 36 112 44 V62 H8 Z" fill="#DCEBEC"/><path d="M16 62 V70 M104 62 V70"/></g>'''))
save('room_desk', icon(120, 80, f'''<g {ROOM}><rect x="34" y="8" width="52" height="34" rx="4" fill="#DCEBEC"/>
<path d="M60 42 V50 M48 50 H72"/><path d="M8 56 H112 M18 56 V74 M102 56 V74"/></g>'''))
save('room_bed', icon(120, 80, f'''<g {ROOM}><path d="M10 22 V72 M110 46 V72 M10 58 H110"/><path d="M10 46 H110 V58 H10 Z" fill="#DCEBEC"/>
<rect x="18" y="32" width="28" height="14" rx="6"/></g><circle cx="94" cy="16" r="9" fill="#F0C75E"/>'''))
DEV = f'{LINE} stroke-width="2.5"'
BOLT = '<path d="M18 2 L6 16 H14 L10 26 L22 12 H14 Z"/>'
save('dev_bolt', icon(28, 28, f'<g {DEV} stroke="#6A4A0C">{BOLT}</g>'))
save('dev_tv', icon(28, 28, f'<g {DEV} stroke="#6A4A0C"><rect x="3" y="5" width="22" height="14" rx="2"/><path d="M10 24 H18"/></g>'))
save('dev_server', icon(28, 28, f'<g {DEV} stroke="#6A4A0C"><rect x="5" y="3" width="18" height="9" rx="2"/><rect x="5" y="16" width="18" height="9" rx="2"/><path d="M9 7.5 H11 M9 20.5 H11"/></g>'))
save('dev_printer', icon(28, 28, f'<g {DEV} stroke="#6A4A0C"><path d="M4 24 H24 M6 24 V6 H22 V24 M10 18 H18 M14 6 V12"/></g>'))
save('icon_battery', icon(40, 20, '<rect x="1" y="1" width="34" height="18" rx="4" fill="none" stroke="#683511" stroke-width="2"/><rect x="36" y="6" width="3" height="8" rx="1" fill="#683511"/><rect x="4" y="4" width="8" height="12" rx="2" fill="#683511"/>'))
print('\n'.join(sorted(p.name for p in OUT.iterdir())))


# ---------------------------------------------------------------- Night, moon, forecast (added with dark mode)
import math
import random

rng = random.Random(7)
stars = ''.join(
    f'<circle cx="{rng.uniform(10, 630):.0f}" cy="{rng.uniform(8, 300):.0f}" r="{rng.choice([1.2, 1.6, 2.2, 1.2, 1.2]):.1f}" '
    f'fill="#F3F1DE" opacity="{rng.uniform(0.45, 1):.2f}"/>'
    for _ in range(70) if True)
save('home_night', card(640, 520, '#13233A', f'''
{stars}
<path d="M0 380 C120 320 220 350 320 372 C430 396 520 330 640 344 L640 520 L0 520 Z" fill="#1B3324"/>
<path d="M0 430 C140 392 260 420 380 440 C470 455 560 420 640 414 L640 520 L0 520 Z" fill="#224030"/>
<g fill="#0E1E15"><path d="M486 418 l18 -62 l18 62 Z"/><rect x="501" y="418" width="6" height="14"/>
<path d="M530 424 l13 -44 l13 44 Z"/><rect x="540" y="424" width="6" height="10"/>
<path d="M90 446 l14 -48 l14 48 Z"/><rect x="101" y="446" width="6" height="10"/></g>
<circle cx="245" cy="444" r="34" fill="#F0C75E" opacity="0.10"/><circle cx="335" cy="444" r="34" fill="#F0C75E" opacity="0.10"/>
{house('#CFC9B4', '#0E1E15', '#1B3324', 0.5)}{sleeping_dog()}
'''))


def moon_svg(phase, size=112):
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

save('forecast_hero', card(460, 520, '#24435C', '''
<circle cx="350" cy="96" r="44" fill="#F0C75E"/>
<g fill="#C9D6E2"><circle cx="300" cy="134" r="34"/><circle cx="348" cy="122" r="44"/><circle cx="398" cy="138" r="30"/><rect x="266" y="134" width="162" height="34" rx="17"/></g>
<g transform="translate(200 -16) scale(0.85)"><g fill="#8FA6BB"><circle cx="196" cy="196" r="24"/><circle cx="232" cy="186" r="32"/><circle cx="268" cy="198" r="22"/><rect x="172" y="196" width="118" height="26" rx="13"/></g>
<g stroke="#7DB2E0" stroke-width="4" stroke-linecap="round" opacity="0.8"><path d="M200 236l-6 16M226 236l-6 16M252 236l-6 16M212 262l-6 16M238 262l-6 16"/></g></g>
'''))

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
}
G = f'fill="none" stroke="#000000" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"'
glyphs = {
    'shower': '<path d="M14 40V14a6 6 0 0 1 12 0"/><path d="M22 18h8"/><path d="M24 24v2M28 24v2M32 24v2M26 30v2M30 30v2"/>',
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


# Hero cards: only the rounded corners are transparent, so keep alpha in the top and bottom strips
# and store the middle as opaque RGB565 (two bytes a pixel instead of three).
from PIL import Image
STRIP = 32
for hero in ['home_hero', 'home_night', 'lights_hero', 'power_hero', 'forecast_hero', 'purifier_art']:
    full = Image.open(OUT / f'{hero}.png').convert('RGBA')
    w, h = full.size
    full.crop((0, 0, w, STRIP)).save(OUT / f'{hero}_top.png')
    middle = full.crop((0, STRIP, w, h - STRIP))
    assert middle.split()[-1].getextrema()[0] == 255, hero
    middle.convert('RGB').save(OUT / f'{hero}_mid.png')
    full.crop((0, h - STRIP, w, h)).save(OUT / f'{hero}_bot.png')
