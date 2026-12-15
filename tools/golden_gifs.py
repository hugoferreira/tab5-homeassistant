"""Render each Yoshi pose as an animated GIF for the README: python3 tools/golden_gifs.py [outdir]."""
import io
import pathlib
import sys

import cairosvg
from PIL import Image

from dashboard import golden

BACKGROUND = (245, 237, 230)  # light-theme page colour
SCALE = 2


def frame(pose, i):
    png = cairosvg.svg2png(bytestring=golden.svg(pose, i).encode(), scale=SCALE)
    sprite = Image.open(io.BytesIO(png)).convert('RGBA')
    page = Image.new('RGBA', sprite.size, BACKGROUND + (255,))
    page.alpha_composite(sprite)
    return page.convert('RGB').convert('P', palette=Image.ADAPTIVE, colors=32)


def main(out=pathlib.Path(__file__).resolve().parent.parent / 'docs' / 'golden'):
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    poses = {name: pose for name, pose in golden.POSES.items() if not name.endswith(golden.BACK)}  # not the twins
    for pose, (_, count, order, ms) in poses.items():
        frames = [frame(pose, i) for i in range(count)]
        seq = [frames[k] for k in order]
        seq[0].save(out / f'{pose}.gif', save_all=True, append_images=seq[1:], duration=ms, loop=0, disposal=1)
    print(f'{len(poses)} GIFs in {out}')


if __name__ == '__main__':
    main(*sys.argv[1:])
