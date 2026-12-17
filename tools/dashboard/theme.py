"""Colours. Themed colours reach widgets only through shared styles (roles) that apply_theme rewrites;
fixed colours belong to the illustrated cards and stay the same in both themes."""
LIGHT = dict(canvas='#F1EFE6', surface='#FFFEFA', ink='#1C2B25', muted='#4D6157', line='#D2D9CC', sage='#E3ECE0',
             sage_border='#C9D7C7', accent='#22523D', accent_ink='#22523D', neutral='#ECEFE6', dot='#9AA89F',
             switch_off='#C3CCC0', alert='#F2E0CC', alert_ink='#683511', open='#B4552D', open_chip='#F6DCCF',
             open_ink='#7A2E12', warm_chip='#F6EBCB', warm_ink='#6A4A0C', room='#FFFEFA', room_quiet='#F4F2EA',
             plan='#E3E7DC', occupied='#D6E8D6', teal='#2E6E73', teal_chip='#DCEBEC', disabled_ink='#52645B',
             tile_off='#ECEFE6', bar='#ECEFE6', rain='#3E7CB1', neutral_pressed='#D9E1D4',
             walk='#7D8C84', change='#C9D2C6')
DARK = dict(canvas='#111714', surface='#1A221E', ink='#E8EEE9', muted='#9DAEA4', line='#2D3933', sage='#1F3529',
            sage_border='#2F4A3B', accent='#3F8C64', accent_ink='#9ED8B4', neutral='#232C27', dot='#4A5852',
            switch_off='#3A4640', alert='#3B2919', alert_ink='#F0C597', open='#E07A4F', open_chip='#45231A',
            open_ink='#F5B29A', warm_chip='#352C17', warm_ink='#E8C46C', room='#1F2823', room_quiet='#19201C',
            plan='#141B17', occupied='#1D3B2B', teal='#7FC3C6', teal_chip='#1C3537', disabled_ink='#7D8C84',
            tile_off='#1E2622', bar='#2A342F', rain='#7DB2E0', neutral_pressed='#2E3A33',
            walk='#86978D', change='#3A4640')

# "role colour [colour]": the prefix picks the properties (b_ background then border, border_ border,
# t_ text, i_ image recolour, a_ arc, l_ line).
PROPS = dict(b=('bg_color', 'border_color'), border=('border_color',), t=('text_color',), i=('image_recolor',),
             a=('arc_color',), l=('line_color',))
ROLES = {role: dict(zip(PROPS[role.split('_')[0]], colours)) for role, *colours in map(str.split, '''
    b_canvas canvas; b_card surface line; b_surface surface; b_line line; b_neutral neutral; b_bar bar; b_dot dot;
    b_accent accent; b_ink ink surface; b_sage sage; b_alert alert; b_alert_ink alert_ink; b_open open;
    b_warm_chip warm_chip; b_plan plan; b_room room; b_room_quiet room_quiet; b_occupied occupied accent;
    b_tile surface sage_border; b_tile_pressed neutral_pressed; b_tile_disabled tile_off line;
    b_fan_on teal_chip teal; b_switch_off switch_off; b_rain rain; border_plan plan; border_dot dot;
    border_accent accent; t_ink ink; t_muted muted; t_accent accent_ink; t_alert alert_ink;
    t_disabled disabled_ink; t_rain rain; i_ink ink; i_teal teal; i_muted muted; i_warm warm_ink; i_dot dot;
    i_alert alert_ink; i_accent accent_ink; a_track sage; b_station surface ink; l_surface surface; l_muted muted'''.split(';'))}

FIXED = dict(gold='#F0C75E', amber='#E9A23B', amber_soft='#E9C99A', amber_text='#FFF6E6', brown='#2B2219',  # lights
             brown_line='#5A4A36', brown_raised='#3A2E20', brown_disabled='#8C7B66', tone_warm='#F5B963',
             tone_neutral='#F6E7C8', tone_cool='#DCE9F2',
             navy='#1F2A3A', navy_line='#4A5B78', tv_soft='#AFC0D8', tv_text='#F2F5FA',  # TV
             teal_dark='#1F4F53', teal_line='#4D8A8C', teal_soft='#A9CFCD', teal_text='#F2FAF9',  # purifier
             teal_btn='#2E6E73', teal_disabled='#7FA7A8',
             ink_soft='#C9BE9E', cream='#FBF6E9', on_green='#B9CDBE', white='#FFFEFA', warm='#D97A3A',  # heroes
             mustard='#D9A42E', sky_soft='#AFC4D8', sky_text='#F2F6FA', sky_chip='#2F5470', scrim='#1C2B25',
             temp_cold='#7AA6DA', temp_ok='#EA8A3E', temp_hot='#D8433A')  # temp_*: the room card's arc (render.py temp_ring)


def fixed(name):
    return '0x' + FIXED[name][1:]


def hex_literal(colour):
    return '0x' + colour[1:].upper()
