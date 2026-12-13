"""Render the Tab5 pane illustrations and icons to PNG for ESPHome's image component."""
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
            f'<rect width="{w}" height="{h}" fill="{CANVAS}"/>{shape}'
            f'<clipPath id="c">{clip}</clipPath><g clip-path="url(#c)">{body}</g></svg>')


def icon(w, h, body, vb=None):
    vb = vb or f'0 0 {w} {h}'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{vb}">{body}</svg>'


def save(name, svg):
    cairosvg.svg2png(bytestring=svg.encode(), write_to=str(OUT / f'{name}.png'))


save('home_hero', card(640, 520, '#22523D', '''
<circle cx="508" cy="118" r="54" fill="#F0C75E"/>
<g fill="#E3ECE0"><circle cx="452" cy="160" r="38"/><circle cx="500" cy="146" r="50"/><circle cx="556" cy="162" r="36"/>
<rect x="414" y="160" width="180" height="38" rx="19"/></g>
<path d="M0 380 C120 320 220 350 320 372 C430 396 520 330 640 344 L640 520 L0 520 Z" fill="#2E6648"/>
<path d="M0 430 C140 392 260 420 380 440 C470 455 560 420 640 414 L640 520 L0 520 Z" fill="#3A7A57"/>
<g fill="#163C2B"><path d="M486 418 l18 -62 l18 62 Z"/><rect x="501" y="418" width="6" height="14"/>
<path d="M530 424 l13 -44 l13 44 Z"/><rect x="540" y="424" width="6" height="10"/>
<path d="M90 446 l14 -48 l14 48 Z"/><rect x="101" y="446" width="6" height="10"/></g>
<path d="M210 520 L250 450 L330 450 L370 520 Z" fill="#163C2B" opacity="0.35"/>
<g transform="translate(250 404)"><path d="M0 46 L40 14 L80 46 V84 H0 Z" fill="#FFFEFA"/>
<path d="M-6 50 L40 10 L86 50" stroke="#163C2B" stroke-width="8" fill="none" stroke-linejoin="round"/>
<rect x="30" y="56" width="20" height="28" rx="3" fill="#22523D"/><rect x="58" y="54" width="14" height="14" rx="2" fill="#F0C75E"/></g>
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
save('icon_thermo', icon(30, 64, '''<g transform="translate(15 34)"><rect x="-7" y="-30" width="14" height="44" rx="7" fill="none" stroke="#1C2B25" stroke-width="4"/>
<circle cx="0" cy="18" r="11" fill="#D97A3A" stroke="#1C2B25" stroke-width="4"/><rect x="-2" y="-12" width="4" height="28" fill="#D97A3A"/></g>'''))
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
