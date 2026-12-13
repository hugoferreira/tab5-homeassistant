"""Trace the flat's floor plan into the Doors & Alerts card art (walls only; markers are LVGL)."""
import sys
import cv2, numpy as np
from PIL import Image, ImageDraw
SRC, OUT = sys.argv[1], sys.argv[2]
X0, Y0, S, OX, OY = 128, 275, 0.5786, 24, 80   # source crop origin, scale, card offset
W, H, R = 600, 520, 32
def P(x, y): return (OX + (x - X0) * S, OY + (y - Y0) * S)

im = cv2.imread(SRC, 0)[Y0:835, X0:1082]
bw = (im < 128).astype(np.uint8)
n, lab, st, _ = cv2.connectedComponentsWithStats(bw, 8)
walls = np.zeros_like(bw)
for i in range(1, n):
    if max(st[i][2], st[i][3]) >= 40:      # drops text, arcs and thin window lines
        walls[lab == i] = 255
k = 4                                        # supersample
cw, ch = int(round(im.shape[1] * S * k)), int(round(im.shape[0] * S * k))
wall = Image.fromarray(walls).resize((cw, ch), Image.LANCZOS)

big = Image.new('RGB', (W * k, H * k), '#F1EFE6')
d = ImageDraw.Draw(big)
d.rounded_rectangle([0, 0, W * k - 1, H * k - 1], R * k, fill='#E3ECE0')
outline = [(138, 478), (545, 478), (545, 300), (1055, 300), (1055, 555), (1072, 555), (1072, 825), (138, 825)]
d.polygon([tuple(v * k for v in P(x, y)) for x, y in outline], fill='#FFFEFA')
ink = Image.new('RGB', wall.size, '#1C2B25')
big.paste(ink, (OX * k, OY * k), wall)
# purifier in the living room
px, py = (v * k for v in P(840, 720))
d.rounded_rectangle([px, py, px + 20 * k, py + 30 * k], 6 * k, outline='#2E6E73', width=2 * k)
big.resize((W, H), Image.LANCZOS).save(OUT)
