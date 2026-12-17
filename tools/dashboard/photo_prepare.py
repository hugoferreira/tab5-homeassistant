"""The Tab5's photo screensaver, on Home Assistant's side (docs/adr/0001): prepares the next photo of house.yaml's
folder for the panel's screen and posts it to the panel.

Home Assistant runs it through shell_command.tab5_photo when the panel asks (its Photo request sensor):

    python3 /config/tab5_photos.py <panel address>:<port> <code>

It goes through the folder's photos in shuffled order, keeping its place in STATE. Each is turned upright from its
EXIF orientation and fitted whole into the screen over a blurred, darkened copy of itself that fills it, as the
Android panels show them, then posted as a baseline JPEG with the code and the date it was taken. It runs in Home
Assistant Core, which ships Pillow and PyYAML. tools/dashboard/photos.py writes it into generated/home-assistant/ with
the constants below set for the home; tests/test_photos.py runs it.
"""
import importlib.util
import io
import json
import os
import random
import re
import sys
import urllib.request

FOLDER = 'local/Photos'      # house.yaml photos.folder: its media_dirs key first
WIDTH, HEIGHT = 1280, 720    # the panel's screen
MAX_BYTES = 1048576          # the largest upload the panel takes
CONFIG = '/config'
STATE = '/config/.tab5_photos.json'
EXTENSIONS = ('.jpg', '.jpeg', '.png', '.webp')
TRIES = 3                    # photos skipped when unreadable before giving up
BACKDROP_W = 96              # the blurred copy is made this wide, then enlarged: its pixels blur further
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December')


class Failure(Exception):
    pass


def media_dirs(config_dir=CONFIG):
    """configuration.yaml's homeassistant.media_dirs, or Home Assistant's default, `local` at /media. Tags such as
    !include and !secret read as nothing."""
    import yaml

    class Loader(yaml.SafeLoader):
        pass

    Loader.add_multi_constructor('!', lambda loader, suffix, node: None)
    try:
        with open(os.path.join(config_dir, 'configuration.yaml'), encoding='utf-8') as file:
            config = yaml.load(file, Loader=Loader) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise Failure(f'cannot read configuration.yaml: {exc}') from exc
    dirs = (config.get('homeassistant') or {}).get('media_dirs') if isinstance(config, dict) else None
    return dirs if isinstance(dirs, dict) and dirs else {'local': '/media'}


def folder_path(folder, dirs):
    """The folder on disk for `folder`, a media source path such as nas/Album/Album."""
    key, _, rest = folder.partition('/')
    if key not in dirs:
        raise Failure(f'media_dirs has no {key!r} for {folder}; it has {", ".join(sorted(dirs))}')
    base = os.path.realpath(str(dirs[key]))
    path = os.path.realpath(os.path.join(base, rest))
    if path != base and not path.startswith(base + os.sep):
        raise Failure(f'{folder} is outside {base}')
    if not os.path.isdir(path):
        raise Failure(f'{path} is not a folder')
    return path


def photos(path):
    return sorted(name for name in os.listdir(path)
                  if name.lower().endswith(EXTENSIONS) and not name.startswith('.')
                  and os.path.isfile(os.path.join(path, name)))


def place(names, state_path=None, rng=random):
    """(order, place): the shuffled order kept in `state_path` and the next photo's place in it, shuffled anew when the
    folder changes or every photo has been shown."""
    try:
        with open(state_path or STATE, encoding='utf-8') as file:
            state = json.load(file)
    except (OSError, ValueError):
        state = {}
    order, at = state.get('order', []), state.get('next', 0)
    if not isinstance(order, list) or sorted(order) != names or not isinstance(at, int) or not 0 <= at < len(order):
        order = list(names)
        rng.shuffle(order)
        at = 0
    return order, at


def save_place(order, at, state_path=None):
    state_path = state_path or STATE
    temporary = state_path + '.new'
    with open(temporary, 'w', encoding='utf-8') as file:
        json.dump({'order': order, 'next': at}, file)
    os.replace(temporary, state_path)


def taken(image):
    """The date the photo was taken from its EXIF, as "13 August 2018"; "" without one."""
    exif = image.getexif()
    text = exif.get_ifd(0x8769).get(36867) or exif.get(306) or ''  # DateTimeOriginal, else DateTime
    match = re.match(r'(\d{4})[:-](\d{2})[:-](\d{2})', str(text))
    if not match or not 1 <= int(match[2]) <= 12 or not 1 <= int(match[3]) <= 31:
        return ''
    return f'{int(match[3])} {MONTHS[int(match[2]) - 1]} {match[1]}'


def prepare(path, width=WIDTH, height=HEIGHT, max_bytes=MAX_BYTES):
    """(JPEG bytes, date taken) for the photo at `path`: upright, whole and centred over itself enlarged, blurred and
    at 70 % brightness, exactly width x height, baseline with 4:2:0 chroma (what the P4's decoder reads)."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    with Image.open(path) as image:
        when = taken(image)
        image.draft('RGB', (width, height))  # a JPEG decodes at a reduced scale, still at least the screen's size
        image = ImageOps.exif_transpose(image).convert('RGB')
    photo = ImageOps.contain(image, (width, height), Image.Resampling.LANCZOS)
    small = ImageOps.fit(image, (BACKDROP_W, max(1, round(BACKDROP_W * height / width))), Image.Resampling.BILINEAR)
    small = ImageEnhance.Brightness(small.filter(ImageFilter.GaussianBlur(3))).enhance(0.7)
    screen = small.resize((width, height), Image.Resampling.BICUBIC)
    screen.paste(photo, ((width - photo.width) // 2, (height - photo.height) // 2))
    for quality in (85, 75, 60, 45):
        out = io.BytesIO()
        screen.save(out, 'JPEG', quality=quality, subsampling=2, progressive=False, optimize=False)
        if out.tell() <= max_bytes:
            return out.getvalue(), when
    raise Failure(f'{path} does not fit in {max_bytes} bytes')


def post(panel, code, jpeg, when):
    request = urllib.request.Request(f'http://{panel}/photo', data=jpeg, method='POST', headers={
        'Content-Type': 'image/jpeg', 'X-Code': code, 'X-Taken': when})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            if response.status != 204:
                raise Failure(f'the panel answered {response.status}')
    except OSError as exc:
        raise Failure(f'could not post to {panel}: {exc}') from exc


def main(argv):
    if len(argv) != 3 or not re.fullmatch(r'\d{1,3}(\.\d{1,3}){3}:\d{1,5}', argv[1]) or \
            not re.fullmatch(r'[0-9a-f]{32}', argv[2]):
        raise Failure('usage: tab5_photos.py <panel address>:<port> <32 hex digit code>')
    if importlib.util.find_spec('PIL') is None:
        raise Failure('Pillow is not installed in Home Assistant Core')
    path = folder_path(FOLDER, media_dirs())
    names = photos(path)
    if not names:
        raise Failure(f'no photos in {path}')
    order, at = place(names)
    problems = []
    for tried in range(min(TRIES, len(order))):
        name = order[(at + tried) % len(order)]
        try:
            jpeg, when = prepare(os.path.join(path, name))
        except (OSError, ValueError, Failure) as exc:  # unreadable or too large: the next one
            problems.append(f'{name}: {exc}')
            continue
        save_place(order, at + tried + 1)
        post(argv[1], argv[2], jpeg, when)
        print(f'{name}: {len(jpeg)} bytes' + (f', taken {when}' if when else ''))
        return
    save_place(order, at + len(problems))
    raise Failure('; '.join(problems))


if __name__ == '__main__':
    try:
        main(sys.argv)
    except Failure as failure:
        print(failure, file=sys.stderr)
        sys.exit(1)
