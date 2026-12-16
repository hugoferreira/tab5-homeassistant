"""Resolves the generator's LVGL widget trees into a display tree of drawing primitives, for a panel that does not run
LVGL (the Tab M8). The firmware draws the trees with LVGL; this module gives the same trees LVGL's meaning, once, so the
other panel only paints what it is given.

What is resolved here: styles and theme roles (into paints: a theme role or a fixed colour, with its opacity), the text
style children inherit (colour, font, opacity), padding, alignment and anchors where the size is known, the bounds a
parent clips its children to, which widgets take touches, and the pressed, checked and disabled states (each a set of
paints that replaces the normal ones).

What stays for the painter, because it depends on text known only while running: the size of a label without one (then
`align` is kept, and resolved against the measured size), the flex rows (`row`: their items are measured), and
`follow` (OUT_RIGHT_BOTTOM of another widget). Ids are kept, so the panel's logic can set text, visibility and the
values its widgets show.

Every property of a widget is either read here or listed in FIRMWARE_ONLY; any other stops the build, so a property the
generator starts using cannot be dropped by the other panel without notice: resolve it here, and paint it there.

The display tree (one dict per node; absent keys mean none):
    kind      box, text, image, arc, bar, slider, switch, line or scene
    id        the widget's id
    x, y      within the parent's content box; w, h its size (None: the label's measured text, plus `pad`)
    align     only with an unknown size: the LVGL alignment to apply once measured
    follow    {id, dx, dy}: at OUT_RIGHT_BOTTOM of widget `id`, offset by (dx, dy)
    hidden    starts hidden;  hit: takes touches, its area grown by this many pixels on each side
    state     {checked, disabled}: the state it starts in, until the panel's logic sets it
    pad       [left, top, right, bottom]: the content box's inset (children are placed inside it)
    fill, radius, border {paint, width}, shadow {paint, width, spread}
    clip      children are clipped to the node's bounds, with this corner radius
    text      {s, font, paint, align (LEFT, CENTER or RIGHT), dot (ellipsis when too long)}
    image     {src (a key, or a list of frames), ms (an animation's period), tint (paint)}
    arc       {start, end, width, rounded, paint, indicator, min, max, value}
    bar, slider {min, max, value, indicator, radius; slider: knob {paint, border, pad}}
    switch    {indicator (checked), knob {paint, pad}}
    line      {points, width, paint, rounded}
    states    {pressed, checked, disabled}: each overrides fill, border, text and tint paints, and `recolor` mixes the
              widget and its children towards a colour (the default theme's disabled grey); a descendant's text takes
              its nearest ancestor's checked or disabled text paint as `text.checked` / `text.disabled`
    row       {gap, main, cross}: the children are laid out in a row while painting; `grow` on a child takes the rest
    children
A paint is {role, a} (a theme colour by name, theme.LIGHT and theme.DARK), {rgb, a}, or {a} alone (an opacity
for a colour the panel's logic gives); `a` is 0-255.
"""
from . import theme, ui

# Properties the firmware uses that do not change what is drawn: event handlers (on_*), scrolling, input, and the
# generator's own bookkeeping.
FIRMWARE_ONLY = {'scrollable', 'adjustable', 'long_press_time', 'group'}
# Properties this module reads, per widget and per state.
READ = {'x', 'y', 'width', 'height', 'align', 'align_to', 'id', 'hidden', 'clickable', 'ext_click_area', 'styles',
        'bg_color', 'bg_opa', 'border_color', 'border_width', 'border_opa', 'radius', 'clip_corner',
        'shadow_color', 'shadow_width', 'shadow_opa', 'shadow_spread', 'pad_all', 'pad_left', 'pad_right', 'pad_top', 'pad_bottom',
        'text', 'text_font', 'text_color', 'text_opa', 'text_align', 'long_mode', 'src', 'duration', 'auto_start',
        'image_recolor', 'image_recolor_opa', 'arc_color', 'arc_opa', 'arc_width', 'arc_rounded', 'start_angle',
        'end_angle', 'min_value', 'max_value', 'value', 'line_color', 'line_width', 'line_rounded', 'points',
        'layout', 'flex_grow', 'widgets', 'pressed', 'checked', 'disabled', 'indicator', 'knob', 'line_opa', 'state'}
STATE_READ = {'styles', 'bg_color', 'bg_opa', 'border_color', 'border_width', 'border_opa', 'text_color', 'text_opa',
              'image_recolor', 'image_recolor_opa', 'recolor_opa', 'radius', 'arc_color', 'arc_opa', 'arc_width',
              'arc_rounded', 'pad_all', 'checked'}
KINDS = {'obj': 'box', 'button': 'box', 'label': 'text', 'image': 'image', 'animimg': 'image', 'arc': 'arc',
         'bar': 'bar', 'slider': 'slider', 'switch': 'switch', 'line': 'line'}
ALIGNS = ('TOP_LEFT', 'TOP_MID', 'TOP_RIGHT', 'LEFT_MID', 'CENTER', 'RIGHT_MID', 'BOTTOM_LEFT', 'BOTTOM_MID',
          'BOTTOM_RIGHT')
DEFAULT_FONT = 'f22'
# What the firmware's widgets get from LVGL's default theme (LVGL 9.6, src/themes/default/lv_theme_default.c) where
# the generator sets nothing itself. Check these when the firmware's LVGL version or theme changes.
# - A disabled button or switch is recoloured, children included, half way to the light grey (styles.disabled:
#   LV_PALETTE_GREY lightened twice, LV_OPA_50); a disabled style's own recolor_opa replaces it. On the Tab5, the
#   TV's play button (navy_line) shows (148, 157, 172) disabled.
# - A pressed button is recoloured towards black by 35 (styles.pressed), over its own pressed colours.
# - A bar's or slider's track is drawn at LV_OPA_20 (styles.bg_color_primary_muted) unless it sets bg_opa: a rain bar
#   with no rain shows nothing on the Tab5.
THEMED_DISABLED = {'button', 'switch'}
DISABLED_RECOLOR = {'rgb': 0xE0E0E0, 'a': 128}
PRESSED_RECOLOR = {'rgb': 0x000000, 'a': 35}
MUTED_TRACK = {'bar', 'slider'}
MUTED_OPA = 51  # LV_OPA_20


class Unresolved(ValueError):
    """A widget the other panel could not draw as the firmware does."""


def opacity(value, default=255):
    """An LVGL opacity (COVER, TRANSP, '40%' or 0-255) as 0-255."""
    if value is None:
        return default
    if value == 'COVER':
        return 255
    if value == 'TRANSP':
        return 0
    if isinstance(value, str) and value.endswith('%'):
        return round(int(value[:-1]) * 255 / 100)
    return int(value)


def styled(node):
    """A widget's (or a state's) own properties over its shared styles: ui.STYLES' fixed values, then theme roles
    (as {'role': name} values). Later styles win, and the widget's own properties win over all."""
    styles = node.get('styles') or []
    out = {}
    for name in [styles] if isinstance(styles, str) else styles:
        if name in ui.STYLES:
            out.update(ui.STYLES[name])
        elif name in theme.ROLES:
            out.update({prop: {'role': colour} for prop, colour in theme.ROLES[name].items()})
        else:
            raise Unresolved(f'unknown style {name}')
    out.update({k: v for k, v in node.items() if k != 'styles'})
    return out


def colour(value):
    """A colour property's value: a theme role, a fixed colour's name, or a 0xRRGGBB literal (int or string)."""
    if isinstance(value, dict):
        return dict(value)
    if isinstance(value, int):
        return {'rgb': value}
    if isinstance(value, str) and value in theme.FIXED:
        return {'rgb': int(theme.FIXED[value][1:], 16)}
    if isinstance(value, str) and value.lower().startswith('0x'):
        return {'rgb': int(value, 16)}
    if isinstance(value, str) and value.startswith('#'):
        return {'rgb': int(value[1:], 16)}
    raise Unresolved(f'colour {value!r}')


def paint(props, colour_key, opa_key=None, default_opa=255):
    """The paint of `colour_key` in `props`, with the opacity in `opa_key`: an opacity alone without a colour but
    with an opacity, else None."""
    if colour_key not in props:
        return {'a': opacity(props[opa_key])} if opa_key in props else None
    alpha = opacity(props.get(opa_key), default_opa) if opa_key else default_opa
    return {**colour(props[colour_key]), 'a': alpha}


def _pads(p):
    every = p.get('pad_all', 0)
    return [p.get('pad_left', every), p.get('pad_top', every), p.get('pad_right', every), p.get('pad_bottom', every)]


def _check(node, allowed, where):
    unknown = {k for k in node if not k.startswith('on_')} - allowed - FIRMWARE_ONLY
    if unknown:
        raise Unresolved(f'{where}: not resolved for the other panel: {sorted(unknown)}')


def _state(p, where):
    """A state's overrides: fill, border and text paints."""
    if p is None:
        return None
    _check(p, STATE_READ, where)
    s = styled(p)
    out = {}
    if 'bg_color' in s or 'bg_opa' in s:
        out['fill'] = paint(s, 'bg_color', 'bg_opa') or {'a': opacity(s.get('bg_opa'))}
    if 'border_color' in s:
        out['border'] = {'paint': paint(s, 'border_color', 'border_opa'), 'width': s.get('border_width')}
    if 'text_color' in s:
        out['text'] = paint(s, 'text_color', 'text_opa')
    if 'image_recolor' in s or 'image_recolor_opa' in s:
        out['tint'] = paint(s, 'image_recolor', 'image_recolor_opa')
    if 'recolor_opa' in s:  # the whole widget's recolour, children included (see DISABLED_RECOLOR)
        out['recolor'] = {**DISABLED_RECOLOR, 'a': opacity(s['recolor_opa'])}
    return out


def resolve(widgets, size, image_size, inherited=None, annotate=None):
    """`widgets` (the generator's [{kind: props}, ...]) in a content box of `size` (w, h; None while a flex row or
    a measured parent places them). `image_size(key)` gives an image's (w, h). `inherited`: the text style from the
    ancestors (paint, font, checked and disabled paints). `annotate(kind, props)`, when given, returns fields to add
    to each node (a panel's own bindings, such as the Home Assistant action a tap sends)."""
    inherited = inherited or {'paint': {'role': 'ink', 'a': 255}, 'font': DEFAULT_FONT}
    return [_node(kind, props, size, image_size, inherited, annotate) for item in widgets for kind, props in item.items()]


def _node(kind, raw, size, image_size, inherited, annotate):
    where = f"{kind} {raw.get('id', '')}".strip()
    if kind == 'scene':  # where a panel draws its own scene (the Tab M8's Home hero)
        _check(raw, {'x', 'y', 'width', 'height'}, where)
        return {'kind': 'scene', 'x': raw['x'], 'y': raw['y'], 'w': raw['width'], 'h': raw['height']}
    if kind not in KINDS:
        raise Unresolved(f'{where}: no primitive for this widget')
    _check(raw, READ, where)
    p = styled(raw)
    out = {'kind': KINDS[kind]}
    if 'id' in p:
        out['id'] = p['id']
    for key in ('x', 'y', 'width', 'height', 'radius', 'border_width', 'shadow_width', 'arc_width', 'line_width'):
        if key in p and not isinstance(p[key], int):
            raise Unresolved(f'{where}: {key} {p[key]!r} is not a number')
    pads = _pads(p)
    w, h = p.get('width'), p.get('height')
    states = {name: _state(p.get(name), f'{where} {name}') for name in ('pressed', 'checked', 'disabled')}
    if kind in THEMED_DISABLED:
        states['disabled'] = {'recolor': DISABLED_RECOLOR, **(states['disabled'] or {})}
    if kind == 'button':
        states['pressed'] = {'recolor': PRESSED_RECOLOR, **(states['pressed'] or {})}
    states = {k: v for k, v in states.items() if v}
    for state in states.values():
        if state.get('recolor', {}).get('a') == 0:
            del state['recolor']

    # The text style children inherit (LVGL inherits text colour, opacity and font), with the states' text paints.
    text_paint = paint(p, 'text_color', 'text_opa') if 'text_color' in p else (
        {**inherited['paint'], 'a': opacity(p['text_opa'])} if 'text_opa' in p else inherited['paint'])
    style = {'paint': text_paint, 'font': p.get('text_font', inherited['font'])}
    for name in ('checked', 'disabled'):
        if states.get(name, {}).get('text'):
            style[name] = states[name]['text']
        elif name in inherited:
            style[name] = inherited[name]

    if kind == 'label':
        out['text'] = {'s': str(p.get('text', '')), 'font': style['font'], 'paint': style['paint'],
                       'align': p.get('text_align', 'LEFT'), 'dot': p.get('long_mode', 'DOT') == 'DOT'}
        for name in ('checked', 'disabled'):
            if name in style:
                out['text'][name] = style[name]
        if p.get('long_mode', 'DOT') not in ('DOT', 'CLIP'):
            raise Unresolved(f"{where}: long_mode {p['long_mode']}")
    elif kind in ('image', 'animimg'):
        src = p['src']
        frames = src if isinstance(src, list) else [src]
        w, h = image_size(frames[0])
        out['image'] = {'src': src}
        if kind == 'animimg':
            out['image']['ms'] = int(str(p.get('duration', '1000ms')).removesuffix('ms'))
        if 'image_recolor' in p:
            out['image']['tint'] = paint(p, 'image_recolor', 'image_recolor_opa', 0)
    elif kind == 'arc':
        ind = styled(p.get('indicator') or {})
        _check(p.get('indicator') or {}, STATE_READ, where + ' indicator')
        _check(p.get('knob') or {}, STATE_READ, where + ' knob')
        if opacity(styled(p.get('knob') or {}).get('bg_opa'), 0):
            raise Unresolved(f'{where}: an arc knob')
        out['arc'] = {'start': p.get('start_angle', 135), 'end': p.get('end_angle', 45),
                      'width': p.get('arc_width', 8), 'rounded': bool(p.get('arc_rounded')),
                      'paint': paint(p, 'arc_color', 'arc_opa'), 'indicator': paint(ind, 'arc_color', 'arc_opa'),
                      'min': p.get('min_value', 0), 'max': p.get('max_value', 100), 'value': p.get('value', 0)}
    elif kind in ('bar', 'slider'):
        ind = styled(p.get('indicator') or {})
        _check(p.get('indicator') or {}, STATE_READ, where + ' indicator')
        out[kind] = {'min': p.get('min_value', 0), 'max': p.get('max_value', 100), 'value': p.get('value', 0),
                     'indicator': paint(ind, 'bg_color', 'bg_opa'), 'radius': ind.get('radius', p.get('radius', 0))}
        if kind == 'slider':
            k = p.get('knob') or {}
            _check(k, STATE_READ, where + ' knob')
            k = styled(k)
            out['slider']['knob'] = {'paint': paint(k, 'bg_color', 'bg_opa'), 'pad': k.get('pad_all', 0),
                                     'border': {'paint': paint(k, 'border_color', 'border_opa'),
                                                'width': k.get('border_width', 0)}}
    elif kind == 'switch':
        ind = p.get('indicator') or {}
        _check(ind, STATE_READ, where + ' indicator')
        checked = _state(ind.get('checked'), where + ' indicator checked') or {}
        k = p.get('knob') or {}
        _check(k, STATE_READ, where + ' knob')
        k = styled(k)
        out['switch'] = {'indicator': checked.get('fill') or {'role': 'accent', 'a': 255},
                         'knob': {'paint': paint(k, 'bg_color', 'bg_opa') or {'rgb': 0xFFFFFF, 'a': 255},
                                  'pad': k.get('pad_all', 0)}}
    elif kind == 'line':
        if w is None and h is None:  # LVGL sizes a line to its points, grown by the line's width
            w = max(x for x, _ in p['points']) + p.get('line_width', 1)
            h = max(y for _, y in p['points']) + p.get('line_width', 1)
        out['line'] = {'points': p['points'], 'width': p.get('line_width', 1), 'rounded': bool(p.get('line_rounded')),
                       'paint': paint(p, 'line_color', 'line_opa') or style['paint']}

    # The background (a bar's, slider's or switch's track), border and shadow. A label's background shows only with
    # bg_opa (LVGL's default for labels is TRANSP).
    # Kept when transparent, or with an opacity alone: a colour the panel's logic gives it shows at that opacity.
    fill = paint(p, 'bg_color', 'bg_opa', 0 if kind == 'label' else MUTED_OPA if kind in MUTED_TRACK else 255)
    if fill:
        out['fill'] = fill
    elif 'bg_opa' in p:
        out['fill'] = {'a': opacity(p['bg_opa'])}
    if p.get('radius'):
        out['radius'] = p['radius']
    if 'border_color' in p:  # kept at width 0: the panel's logic may give it a width (an occupied room's outline)
        out['border'] = {'paint': paint(p, 'border_color', 'border_opa'), 'width': p.get('border_width', 0)}
    if p.get('shadow_width'):
        out['shadow'] = {'paint': paint(p, 'shadow_color', 'shadow_opa') or {'rgb': 0, 'a': 255},
                         'width': p['shadow_width'], 'spread': p.get('shadow_spread', 0)}
    if states:
        out['states'] = states

    # Which widgets take touches, as LVGL's defaults: buttons, switches, sliders; others only with clickable.
    clickable = p.get('clickable', kind in ('button', 'switch', 'slider'))
    if clickable:
        out['hit'] = p.get('ext_click_area', 0)
    if p.get('hidden'):
        out['hidden'] = True
    if p.get('state'):  # the state it starts in (a control disabled until its device can take it)
        unknown = set(p['state']) - {'checked', 'disabled'}
        if unknown:
            raise Unresolved(f'{where}: state {sorted(unknown)}')
        out['state'] = {k: bool(v) for k, v in p['state'].items()}

    # Size and place. Images take their picture's size; a label without a width is measured while painting.
    out['w'], out['h'] = w, h
    if any(pads):
        out['pad'] = pads
    align = p.get('align', 'TOP_LEFT')
    if align not in ALIGNS:
        raise Unresolved(f'{where}: align {align}')
    x, y = p.get('x', 0), p.get('y', 0)
    if w is not None and h is not None and size is not None:
        x, y = _aligned(align, x, y, w, h, size)
    elif align != 'TOP_LEFT':
        out['align'] = align  # the size, or the parent's, is known only while painting
    out['x'], out['y'] = x, y
    if 'align_to' in p:
        a = p['align_to']
        if a.get('align') != 'OUT_RIGHT_BOTTOM':
            raise Unresolved(f"{where}: align_to {a.get('align')}")
        out['follow'] = {'id': a['id'], 'dx': a.get('x', 0), 'dy': a.get('y', 0)}

    # Children: placed in the content box, clipped to the node (rounded corners only with clip_corner).
    children = p.get('widgets') or []
    if children:
        inner = None if w is None or h is None else (w - pads[0] - pads[2], h - pads[1] - pads[3])
        layout = p.get('layout')
        if layout:
            if layout.get('type') != 'FLEX' or layout.get('flex_flow') != 'ROW':
                raise Unresolved(f'{where}: layout {layout}')
            out['row'] = {'gap': layout.get('pad_column', 0), 'main': layout.get('flex_align_main', 'START'),
                          'cross': layout.get('flex_align_cross', 'START')}
        out['children'] = resolve(children, None if layout else inner, image_size, style, annotate)
        out['clip'] = p.get('radius', 0) if p.get('clip_corner') else 0
    if p.get('flex_grow'):
        out['grow'] = p['flex_grow']
    if annotate:
        out.update(annotate(kind, raw))
    return out


def _aligned(align, x, y, w, h, size):
    """LVGL's lv_obj_align within a content box of `size`: the offset (x, y) from the aligned position."""
    pw, ph = size
    if align in ('TOP_MID', 'CENTER', 'BOTTOM_MID'):
        x += (pw - w) // 2
    elif align in ('TOP_RIGHT', 'RIGHT_MID', 'BOTTOM_RIGHT'):
        x += pw - w
    if align in ('LEFT_MID', 'CENTER', 'RIGHT_MID'):
        y += (ph - h) // 2
    elif align.startswith('BOTTOM'):
        y += ph - h
    return x, y
