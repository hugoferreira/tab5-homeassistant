"""The screen grid and the widget builders (each returns one widget's ESPHome LVGL YAML as a dict)."""
from collections import namedtuple
from dataclasses import dataclass

from .theme import FIXED, fixed
from .vector import ARTS

W, H = 1280, 720
MARGIN, GAP, RADIUS = 48, 24, 32   # content edge and header title x, gap between cards, card corner
PILL_Y, PILL_H, SUBTITLE_Y = 32, 44, 44
Rect = namedtuple('Rect', 'x y w h')
CONTENT = Rect(MARGIN, 100, W - 2 * MARGIN, 520)


@dataclass(frozen=True)
class Viewport:
    """Physical landscape pixels. The existing firmware uses TAB5 by default."""
    width: int
    height: int


TAB5 = Viewport(W, H)
TAB_M8 = Viewport(1280, 800)


def columns(area, *widths, gap=GAP):
    """Split `area` left to right; widths and gaps must fill it."""
    assert sum(widths) + gap * (len(widths) - 1) == area.w, (widths, area)
    xs = [area.x + sum(widths[:i]) + gap * i for i in range(len(widths))]
    return [Rect(x, area.y, w, area.h) for x, w in zip(xs, widths)]


def stack(area, *heights, gap=GAP):
    """Split `area` top to bottom; heights and gaps must fill it."""
    return [Rect(r.y, r.x, r.h, r.w) for r in columns(Rect(area.y, area.x, area.h, area.w), *heights, gap=gap)]


def row(area, count, gap=12):
    """`count` equal buttons across `area`, `gap` apart; spare pixels go to the first ones so both edges hold."""
    w, spare = divmod(area.w - gap * (count - 1), count)
    return columns(area, *[w + (i < spare) for i in range(count)], gap=gap)


# ------------------------------------------------------------------ anchors
# A layout is drawn for TAB5's screen. On a larger one, each widget keeps its distance from the edges it is anchored
# to; fit() resolves that when the tree is generated, so the firmware and the Tab M8 both get plain pixels.
# Horizontal: left, right, center, stretch (grows with the parent), scale (moves in proportion). Vertical: top,
# bottom, middle, stretch, scale.
H_ANCHORS = ('left', 'right', 'center', 'stretch', 'scale')
V_ANCHORS = ('top', 'bottom', 'middle', 'stretch', 'scale')


def anchor(widget, h=None, v=None, inner=('left', 'top')):
    """Marks how `widget` follows a larger screen; unset axes take fit()'s default, and its children take `inner`
    (h, v). Returns the widget."""
    assert h in (None, *H_ANCHORS) and v in (None, *V_ANCHORS), (h, v)
    assert inner[0] in H_ANCHORS and inner[1] in V_ANCHORS, inner
    next(iter(widget.values()))['anchor'] = (h, v, inner)
    return widget


def _shift(mode, pos, size, old, new):
    """`pos` and `size` along one axis, in a parent `old` long that is now `new` long."""
    grow = new - old
    if mode in ('left', 'top'):
        return pos, size
    if mode in ('right', 'bottom'):
        return pos + grow, size
    if mode in ('center', 'middle'):
        return pos + grow // 2, size
    if mode == 'stretch':
        return pos, size + grow
    return round(pos * new / old), size  # scale


def fit(widgets, old, new, default=('left', 'top')):
    """Resolves the anchors of `widgets` (and their children) in a parent of size `old` (w, h) drawn at `new`, and
    removes them. Unanchored widgets take `default` (h, v); children of a widget that kept its size keep theirs."""
    for widget in widgets:
        node = next(iter(widget.values()))
        if not isinstance(node, dict):
            continue
        h, v, inner = node.pop('anchor', (None, None, ('left', 'top')))
        h, v = h or default[0], v or default[1]
        size = (node.get('width', 0), node.get('height', 0))
        for axis, mode, pos_key, size_key in ((0, h, 'x', 'width'), (1, v, 'y', 'height')):
            pos, length = _shift(mode, node.get(pos_key, 0), size[axis], old[axis], new[axis])
            if pos_key in node or pos != 0:
                node[pos_key] = pos
            if size_key in node:
                node[size_key] = length
        for key in ('widgets', 'children'):
            if isinstance(node.get(key), list):
                fit(node[key], size, (node.get('width', size[0]), node.get('height', size[1])), inner)
    return widgets


def centered(w, h, y=None):
    return Rect((W - w) // 2, (H - h) // 2 if y is None else y, w, h)


# ------------------------------------------------------------------ shared styles
# Properties most widgets would otherwise set one by one: each local property is its own allocation and its own
# call in the generated setup(). dashboard-ui.yaml defines these (fixed values, unlike theme.py's roles); widgets
# name them in `styles`, and their own properties still win over them.
STYLES = {
    's_box': dict(bg_opa='COVER', radius=0, border_width=0, pad_all=0),    # box(): a filled rectangle
    's_plain': dict(bg_opa='TRANSP', radius=0, border_width=0, pad_all=0),  # an invisible container
    's_mask': dict(image_recolor_opa='COVER'),                              # a single-colour mask, recoloured by role
}


def _styles(*names):
    """A `styles` value: one name, or a list when there are several (None and lists inside are flattened)."""
    out = [n for name in names for n in (name if isinstance(name, list) else [name]) if n]
    return out[0] if len(out) == 1 else out


# ------------------------------------------------------------------ primitives
def label(text, x=0, y=0, font='f22', role='t_ink', **kw):
    """`role`: a themed style (or list of styles), a fixed colour name or a hex literal."""
    colour = None if isinstance(role, list) else fixed(role) if role in FIXED else role if role[:2] == '0x' else None
    return {'label': dict(x=x, y=y, text=text, text_font=font,
                          **({'text_color': colour} if colour else {'styles': role} if role else {}), **kw)}


def muted(text, x=0, y=0, font='f22', **kw):
    return label(text, x, y, font, 't_muted', **kw)


def chip(text, x, y, font, styles, pad, radius, **kw):
    """A label drawn as a pill; `pad` is (horizontal, vertical)."""
    return label(text, x, y, font, styles, **kw, bg_opa='COVER', radius=radius, pad_left=pad[0], pad_right=pad[0],
                 pad_top=pad[1], pad_bottom=pad[1])


def box(x, y, w, h, styles=None, radius=0, children=(), **kw):
    """A plain rectangle that ignores touches unless kw makes it clickable."""
    return {'obj': {**dict(x=x, y=y, width=w, height=h, styles=_styles('s_box', styles),
                           **({'radius': radius} if radius else {}), clickable=False, scrollable=False), **kw,
                    **({'widgets': list(children)} if children else {})}}


def fixed_box(x, y, w, h, colour, radius=0, children=(), **kw):
    return box(x, y, w, h, None, radius, children, bg_color=fixed(colour), **kw)


def card(r, children=(), styles='b_card', **kw):
    return box(*r, styles, RADIUS, children, **{'border_width': 1, **kw})


def fixed_card(r, colour, children=(), **kw):
    return fixed_box(*r, colour, RADIUS, children, **kw)


def image(src, x=0, y=0, recolor=None, **kw):
    """`recolor`: an i_ role, for single-colour masks."""
    return {'image': dict(x=x, y=y, src=src, **({'styles': _styles(recolor, 's_mask')} if recolor else {}), **kw)}


def art(name, r):
    """A hero drawn from shapes (vector.py) and rendered to a picture of the box's size by images/render.py."""
    art = ARTS[name]
    assert (art.w, art.h) == (r.w, r.h), f'{name} is drawn {art.w} x {art.h}, its box is {r.w} x {r.h}'
    return image(f'img_{name}', r.x, r.y, id=f'art_{name}')


def rule(x, y, w):
    return box(x, y, w, 1, 'b_line')


# ------------------------------------------------------------------ actions (C++ for optimistic updates)
def command(cmd, optimistic=None):
    return [*([{'lambda': optimistic}] if optimistic else []),
            {'script.execute': {'id': 'send_panel_command', 'command': cmd}}]


def set_text(target, text):
    return f'lv_label_set_text(id({target}), "{text}");'


def check_only(prefix, values, chosen, extra=''):
    """Check one button of a group, uncheck the others."""
    return '\n'.join([f'tab5_dashboard::check(id({prefix}{v}), {str(v == chosen).lower()});' for v in values]
                     + ([extra] if extra else []))


def turning(state, widget):
    """Show "Turning on…/off…" from the state `widget` was just switched to."""
    return (f'lv_label_set_text(id({state}), lv_obj_has_state(id({widget}), LV_STATE_CHECKED) '
            f'? "Turning on…" : "Turning off…");')


def toggled(button, state, also=()):
    """Flip `button` (and `also`) and say "Turning on…/off…"."""
    return '\n'.join([f'const bool on = !lv_obj_has_state(id({button}), LV_STATE_CHECKED);',
                      *[f'tab5_dashboard::check(id({w}), on);' for w in (button, *also)],
                      f'lv_label_set_text(id({state}), on ? "Turning on…" : "Turning off…");'])


# ------------------------------------------------------------------ buttons and switches
def _hero_look(radius, border, bg, text, pressed, checked, disabled):
    """A fixed-colour button look for the illustrated cards."""
    return dict(radius=radius, border_width=1, border_color=fixed(border), bg_color=fixed(bg), bg_opa='COVER',
                shadow_width=0, text_color=fixed(text), pressed={'bg_color': fixed(pressed)},
                checked={'bg_color': fixed(checked), 'border_color': fixed(checked), 'text_color': fixed(bg)},
                disabled={k: fixed(v) for k, v in disabled.items()})


_LOOKS = {
    'tile': dict(styles='b_tile', radius=RADIUS, border_width=1, shadow_width=0, pressed={'styles': 'b_tile_pressed'},
                 disabled={'styles': 'b_tile_disabled', 'recolor_opa': 'TRANSP'}),
    'choice_light': dict(styles=['b_tile', 't_ink'], radius=18, border_width=1, shadow_width=0,
                         pressed={'styles': 'b_tile_pressed'}),
    'choice_dark': _hero_look(18, 'brown_line', 'brown', 'amber_text', 'brown_raised', 'gold',
                              dict(text_color='brown_disabled', border_color='brown_raised')),
    'choice_teal': _hero_look(22, 'teal_line', 'teal_dark', 'teal_text', 'teal_btn', 'teal_text',
                              dict(text_color='teal_disabled')),
    'round_light': dict(radius=36, border_width=0, bg_color=fixed('tv_text'), bg_opa='COVER', shadow_width=0,
                        pressed={'bg_color': fixed('tv_soft')}, disabled={'bg_color': fixed('navy_line')}),
}


STATES = ('pressed', 'checked', 'disabled')


def _shared(name, look):
    """A look as shared styles: its own properties become style `look_<name>` (and `look_<name>_<state>` for each
    state's), added after the themed styles it names, so they win over them as they did as local properties."""
    main = {k: v for k, v in look.items() if k != 'styles' and k not in STATES}
    out = {'styles': _styles(look.get('styles'), f'look_{name}' if main else None)}
    STYLES.update({f'look_{name}': main} if main else {})
    for state in STATES:
        if state in look:
            props = {k: v for k, v in look[state].items() if k != 'styles'}
            STYLES.update({f'look_{name}_{state}': props} if props else {})
            out[state] = {'styles': _styles(look[state].get('styles'), f'look_{name}_{state}' if props else None)}
    return out


LOOKS = {name: _shared(name, look) for name, look in _LOOKS.items()}


def button(id, x, y, w, h, cmd, children=(), style='choice_light', optimistic=None, **kw):
    """Sends `cmd`; disabled until Home Assistant reports the entity."""
    return {'button': {**dict(id=id, x=x, y=y, width=w, height=h, pad_all=0, **LOOKS[style], state={'disabled': True},
                              on_click=command(cmd, optimistic)), **kw,
                       **({'widgets': list(children)} if children else {})}}


def caption(text, font='f22', **kw):
    return {'label': dict(align='CENTER', text=text, text_font=font, **kw)}


def text_button(id, x, y, w, h, cmd, text, font='f22', style='choice_light', dot=None, optimistic=None):
    """A captioned button with an optional colour dot (white-tone choices). A flex row centres the dot and caption
    together, whatever the caption's width."""
    if not dot:
        return button(id, x, y, w, h, cmd, [caption(text, font)], style=style, optimistic=optimistic)
    swatch = fixed_box(0, 0, 18, 18, dot, 9, border_width=2, border_color=fixed('brown_line'))
    return button(id, x, y, w, h, cmd, [swatch, {'label': dict(text=text, text_font=font)}], style=style,
                  optimistic=optimistic, layout=dict(type='FLEX', flex_flow='ROW', flex_align_main='CENTER',
                                                     flex_align_cross='CENTER', flex_align_track='CENTER',
                                                     pad_column=12))


def switch(id, x, y, w, h, cmd=None, dark=False, optimistic=None, **kw):
    """`dark`: amber on brown, for the Lights hero."""
    s = dict(bg_color=fixed('brown_line'), bg_opa='COVER',
             indicator={'bg_color': fixed('brown_line'), 'checked': {'bg_color': fixed('amber')}},
             knob={'bg_color': fixed('amber_text'), 'pad_all': -5}) if dark else \
        dict(styles='b_switch_off', indicator={'styles': 'b_switch_off', 'checked': {'styles': 'b_accent'}},
             knob={'bg_color': fixed('white'), 'pad_all': -5})
    s.update(id=id, x=x, y=y, width=w, height=h, disabled={'bg_opa': '50%'})
    if cmd:
        s.update(state={'disabled': True}, on_click=command(cmd, optimistic))
    return {'switch': {**s, **kw}}


# ------------------------------------------------------------------ pane chrome
def header(title, link, *extra):
    """Title, `extra` widgets, and the connection pill on the right."""
    pill = {'label': dict(id=link, align='TOP_RIGHT', x=-MARGIN, y=PILL_Y, height=PILL_H, text='Connecting',
                          text_font='f20m', styles=['b_sage', 't_accent'], bg_opa='COVER', radius=PILL_H // 2,
                          pad_left=38, pad_right=18, pad_top=9, pad_bottom=9,
                          widgets=[box(-22, 0, 12, 12, 'b_accent', 6, align='LEFT_MID')])}
    return [label(title, MARGIN, 30, 'f36'), *extra, pill]


def markers(active, count, dot=10, long=40, gap=12):
    """A long pill for the active pane (1-based), dots for the others."""
    widths = [long if i == active else dot for i in range(1, count + 1)]
    dots = [box(sum(widths[:i]) + gap * i, 0, w, dot, 'b_accent' if w == long else 'b_dot', dot // 2)
            for i, w in enumerate(widths)]
    return {'obj': dict(align='BOTTOM_MID', y=-34, width=sum(widths) + gap * (count - 1), height=dot, styles='s_plain',
                        clickable=False, scrollable=False, widgets=dots)}


def dialog(id, r, children):
    """A scrim over the whole screen with a card; tapping the scrim closes it."""
    return {'obj': dict(id=id, x=0, y=0, width=W, height=H, bg_color=fixed('scrim'), bg_opa='45%', border_width=0,
                        radius=0, pad_all=0, hidden=True, clickable=True, scrollable=False,
                        on_click=[{'lvgl.widget.hide': id}],
                        widgets=[card(r, children, clickable=True, shadow_width=48, shadow_opa='25%',
                                      shadow_color=fixed('scrim'))])}
