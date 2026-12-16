"""The colour calibration study's charts (generated/docs/calibration/*.svg), drawn from the committed matches and the fitted
tables, so they change only when the data does. Plain SVG on a white card, so they read the same on GitHub's light
and dark pages."""
import json
from html import escape

from .calibration import FIRST_PASS, MATCHES, MAX, NEUTRALS, PATCHES, correction, rgb, to565

W, H = 640, 360
LEFT, RIGHT, TOP, BOTTOM = 62, 64, 44, 50
INK, MUTED, GRID, REF = '#1F1E1D', '#6B6964', '#E6E3DC', '#A09D96'
CHANNEL = {'R': '#C2410C', 'G': '#15803D', 'B': '#1D4ED8'}
DASH = {'R': None, 'G': '7 4', 'B': '2 3'}
FONT = "font-family='-apple-system, Segoe UI, Helvetica, Arial, sans-serif'"


def _matches(path):
    return json.loads(path.read_text())['matches']


def _shares(steps):
    return [s / top for s, top in zip(steps, MAX)]


class Chart:
    def __init__(self, title, notice, x_domain, y_domain, x_label, y_label, x_ticks, y_ticks, y_fmt=str, bands=None):
        self.parts, self.labels = [], []
        self.x0, self.x1 = x_domain
        self.y0, self.y1 = y_domain
        self.bands = bands
        self.parts.append(f"<!-- {escape(notice)} -->")
        self.parts.append(f"<rect width='{W}' height='{H}' rx='10' fill='#FFFFFF' stroke='{GRID}'/>")
        self.parts.append(f"<text x='{LEFT}' y='24' fill='{INK}' font-size='15' font-weight='600'>{escape(title)}</text>")
        for t in y_ticks:
            y = self.y(t)
            self.parts.append(f"<line x1='{LEFT}' x2='{W - RIGHT}' y1='{y:.1f}' y2='{y:.1f}' stroke='{GRID}'/>")
            self.parts.append(f"<text x='{LEFT - 8}' y='{y + 4:.1f}' fill='{MUTED}' font-size='11' text-anchor='end'>{y_fmt(t)}</text>")
        base = H - BOTTOM
        self.parts.append(f"<line x1='{LEFT}' x2='{W - RIGHT}' y1='{base}' y2='{base}' stroke='{REF}'/>")
        for t in x_ticks:
            x = self.x(t) if bands is None else self.band(t) + self.band_width() / 2
            self.parts.append(f"<text x='{x:.1f}' y='{base + 17}' fill='{MUTED}' font-size='11' text-anchor='middle'>{escape(str(t))}</text>")
        self.parts.append(f"<text x='{(LEFT + W - RIGHT) / 2}' y='{H - 12}' fill='{MUTED}' font-size='12' text-anchor='middle'>{escape(x_label)}</text>")
        cy = (TOP + base) / 2
        self.parts.append(f"<text transform='translate(18,{cy}) rotate(-90)' fill='{MUTED}' font-size='12' text-anchor='middle'>{escape(y_label)}</text>")

    def x(self, v):
        return LEFT + (v - self.x0) / (self.x1 - self.x0) * (W - LEFT - RIGHT)

    def y(self, v):
        return H - BOTTOM - (v - self.y0) / (self.y1 - self.y0) * (H - TOP - BOTTOM)

    def band_width(self):
        return (W - LEFT - RIGHT) / len(self.bands)

    def band(self, key):
        return LEFT + self.bands.index(key) * self.band_width()

    def legend(self, items):
        """items: (label, colour, dash or 'box'), drawn in a row under the title."""
        x = LEFT
        for label, colour, dash in items:
            if dash == 'box':
                self.parts.append(f"<rect x='{x}' y='31' width='11' height='11' rx='2' fill='{colour}'/>")
            else:
                d = f" stroke-dasharray='{dash}'" if dash else ''
                self.parts.append(f"<line x1='{x}' x2='{x + 20}' y1='37' y2='37' stroke='{colour}' stroke-width='2.5'{d}/>")
            x += 26 if dash != 'box' else 16
            self.parts.append(f"<text x='{x}' y='41' fill='{MUTED}' font-size='11'>{escape(label)}</text>")
            x += 7 * len(label) + 18

    def line(self, points, colour, dash=None, markers=False, label=None, opacity=1):
        d = ' '.join(f"{'M' if i == 0 else 'L'}{self.x(a):.1f},{self.y(b):.1f}" for i, (a, b) in enumerate(points))
        da = f" stroke-dasharray='{dash}'" if dash else ''
        self.parts.append(f"<path d='{d}' fill='none' stroke='{colour}' stroke-width='2'{da} opacity='{opacity}'/>")
        if markers:
            for a, b in points:
                self.parts.append(f"<circle cx='{self.x(a):.1f}' cy='{self.y(b):.1f}' r='3.5' fill='{colour}' "
                                  f"stroke='#FFFFFF' stroke-width='1.5' opacity='{opacity}'/>")
        if label:
            a, b = points[-1]
            self.labels.append([self.x(a) + 8, self.y(b) + 4, colour, label])

    def bar(self, key, slot, slots, value, colour, text=None):
        width = self.band_width() * 0.7
        w = width / slots
        x = self.band(key) + self.band_width() * 0.15 + slot * w
        top, base = self.y(value), self.y(self.y0)
        self.parts.append(f"<rect x='{x + 1:.1f}' y='{top:.1f}' width='{w - 2:.1f}' height='{base - top:.1f}' rx='2' fill='{colour}'/>")
        if text is not None:
            self.parts.append(f"<text x='{x + w / 2:.1f}' y='{top - 4:.1f}' fill='{INK}' font-size='10' text-anchor='middle'>{escape(text)}</text>")

    def svg(self):
        # End labels: right of each line, pushed apart so none overlap, kept inside the plot's height.
        labels = sorted(self.labels, key=lambda l: l[1])
        for i, l in enumerate(labels):
            l[1] = max(l[1], labels[i - 1][1] + 14 if i else TOP + 8)
        for i in range(len(labels) - 1, -1, -1):
            limit = H - BOTTOM - 2 if i == len(labels) - 1 else labels[i + 1][1] - 14
            labels[i][1] = min(labels[i][1], limit)
        text = [f"<text x='{x:.1f}' y='{y:.1f}' fill='{c}' font-size='12' font-weight='600'>{escape(t)}</text>"
                for x, y, c, t in labels]
        return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}' {FONT}>\n"
                + '\n'.join(self.parts + text) + '\n</svg>\n')


def _tone(notice, second):
    white = second['N0']['steps']
    scale = max(_shares(white))
    c = Chart('Tone response per channel (second session)', notice, (0, 255), (0, 1), 'sRGB grey level',
              'Drive, share of full', range(0, 256, 32), [i / 5 for i in range(6)], lambda t: f'{t:.1f}')
    c.legend([('Red', CHANNEL['R'], None), ('Green', CHANNEL['G'], DASH['G']), ('Blue', CHANNEL['B'], DASH['B']),
              ('No correction', REF, '5 4')])
    c.line([(0, 0), (255, 1)], REF, '5 4')
    for i, ch in enumerate('RGB'):
        pts = sorted([(0, 0)] + [(rgb(second[pid]['srgb'])[0], _shares(second[pid]['steps'])[i] / scale)
                                 for pid, _, _ in NEUTRALS if pid in second])
        c.line(pts, CHANNEL[ch], DASH[ch], markers=True, label=ch)
    return c.svg()


def _balance(notice, first, second):
    c = Chart('Green and blue drive over red, per grey', notice, (0, 255), (0.4, 1.1), 'sRGB grey level',
              'Drive ÷ red drive', range(0, 256, 32), [0.4, 0.6, 0.8, 1.0], lambda t: f'{t:.1f}')
    c.legend([('Green ÷ red', CHANNEL['G'], None), ('Blue ÷ red', CHANNEL['B'], DASH['B']),
              ('First session', MUTED, '5 4'), ('Neutral', REF, '5 4')])
    c.line([(0, 1), (255, 1)], REF, '5 4')
    for session, matches in (('first', first), ('second', second)):
        rows = sorted((rgb(m['srgb'])[0], _shares(m['steps'])) for pid, m in matches.items()
                      if pid.startswith('N') and m['steps'][0] > 0)
        for i, ch, name in ((1, 'G', 'G÷R'), (2, 'B', 'B÷R')):
            pts = [(level, s[i] / s[0]) for level, s in rows]
            if session == 'first':
                c.line(pts, CHANNEL[ch], '5 4', markers=True, opacity=0.5)
            else:
                c.line(pts, CHANNEL[ch], None if ch == 'G' else DASH['B'], markers=True, label=name)
    return c.svg()


def _correction(notice, tables):
    c = Chart('The correction the panel applies', notice, (0, 1), (0, 1), 'Input, share of full',
              'Output, share of full', [0, 0.2, 0.4, 0.6, 0.8, 1.0], [i / 5 for i in range(6)], lambda t: f'{t:.1f}')
    c.legend([('Red', CHANNEL['R'], None), ('Green', CHANNEL['G'], DASH['G']), ('Blue', CHANNEL['B'], DASH['B']),
              ('Unchanged', REF, '5 4')])
    c.line([(0, 0), (1, 1)], REF, '5 4')
    for ch, top, table in zip('RGB', MAX, tables):
        c.line([(i / top, o / top) for i, o in enumerate(table)], CHANNEL[ch], DASH[ch], label=ch)
    return c.svg()


def validation(first, tables):
    """Per held-out theme colour: (id, name, uncorrected error, corrected error), in steps with green halved."""
    rows = []
    for pid, name, hex_colour in PATCHES:
        if not pid.startswith('T') or pid not in first:
            continue
        q = to565(*rgb(hex_colour))
        corrected = [tables[i][q[i]] for i in range(3)]
        err = lambda x: sum(abs(a - b) * w for a, b, w in zip(x, first[pid]['steps'], (1, 0.5, 1)))
        rows.append((pid, name, err(q), err(corrected)))
    return rows


def _validation(notice, rows):
    total_u, total_c = sum(r[2] for r in rows), sum(r[3] for r in rows)
    top = max(r[2] for r in rows) * 1.15
    step = 5 if top <= 30 else 10
    c = Chart(f'Held-out theme colours: {total_u:g} → {total_c:g} steps in all', notice, (0, 1), (0, top),
              'Theme colour (not used in the fit)', 'Error, steps (green halved)', [r[0] for r in rows],
              list(range(0, int(top) + 1, step)), bands=[r[0] for r in rows])
    c.legend([('Uncorrected', REF, 'box'), ('Corrected', CHANNEL['B'], 'box')])
    for pid, _, u, k in rows:
        c.bar(pid, 0, 2, u, REF, f'{u:g}')
        c.bar(pid, 1, 2, k, CHANNEL['B'], f'{k:g}')
    return c.svg()


def _primaries(notice, first, second):
    white = _shares(second['N0']['steps'])
    alone = [_shares(first[pid]['steps'])[i] for i, pid in enumerate(('P1', 'P2', 'P3'))]
    c = Chart('Full primaries alone and the white balance', notice, (0, 1), (0, 1.1), 'Channel',
              'Drive, share of full', ['R', 'G', 'B'], [0, 0.25, 0.5, 0.75, 1.0], lambda t: f'{t:.0%}',
              bands=['R', 'G', 'B'])
    c.legend([('In white (second session)', REF, 'box'), ('Primary alone, first session (channel colour)', MUTED, 'box')])
    for i, ch in enumerate('RGB'):
        c.bar(ch, 0, 2, white[i], REF, f'{white[i]:.0%}')
        c.bar(ch, 1, 2, alone[i], CHANNEL[ch], f'{alone[i]:.0%}')
    return c.svg()


def files(notice):
    """Repository-relative path -> SVG; none without both sessions and a correction."""
    tables = correction()
    if not tables or not FIRST_PASS.exists():
        return {}
    first, second = _matches(FIRST_PASS), _matches(MATCHES)
    return {'generated/docs/calibration/tone.svg': _tone(notice, second),
            'generated/docs/calibration/balance.svg': _balance(notice, first, second),
            'generated/docs/calibration/correction.svg': _correction(notice, tables),
            'generated/docs/calibration/validation.svg': _validation(notice, validation(first, tables)),
            'generated/docs/calibration/primaries.svg': _primaries(notice, first, second)}
