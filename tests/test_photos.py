"""The photo screensaver's Home Assistant side (docs/adr/0001): the script prepares photos the panel can decode and
posts them with the code it was given; the generated package and script match the firmware's numbers."""
import ast
import http.server
import io
import random
import re
import threading

import pytest
import yaml
from PIL import Image

from conftest import ROOT
from dashboard import photo_prepare as script, photos


def photo(path, size, orientation=1, taken='2018:08:13 10:00:00', colour=(200, 40, 40)):
    image = Image.new('RGB', size, colour)
    image.paste((40, 40, 200), (0, 0, size[0] // 4, size[1] // 4))  # a blue corner: where the top left ends up
    exif = Image.Exif()
    exif[0x0112] = orientation
    if taken:
        exif.get_ifd(0x8769)[36867] = taken
    image.save(path, 'JPEG', exif=exif, quality=90)
    return path


def frame(data):
    return Image.open(io.BytesIO(data))


def test_a_photo_fills_the_screen_upright_as_a_baseline_jpeg(tmp_path):
    data, when = script.prepare(photo(tmp_path / 'a.jpg', (4032, 3024)))
    image = frame(data)
    assert (image.width, image.height, image.format) == (script.WIDTH, script.HEIGHT, 'JPEG')
    assert not image.info.get('progressive') and not image.info.get('progression')
    assert image.layer[0][1:3] == (2, 2)  # 4:2:0 chroma, as the P4's decoder reads
    assert len(data) <= script.MAX_BYTES
    assert when == '13 August 2018'
    left = (script.WIDTH - script.HEIGHT * 4 // 3) // 2  # 4:3 fits by height, centred
    assert image.getpixel((left + 40, 10))[2] > 150  # the blue corner, top left
    assert image.getpixel((script.WIDTH // 2, 10))[0] > 150
    assert image.getpixel((40, script.HEIGHT // 2))[0] < 200  # the darkened backdrop beside it


def test_a_sideways_photo_turns_upright(tmp_path):
    # Stored landscape, EXIF 6: shown turned a quarter clockwise, so the stored top left ends up top right.
    image = frame(script.prepare(photo(tmp_path / 'p.jpg', (1600, 1200), orientation=6))[0])
    photo_w = round(script.HEIGHT * 1200 / 1600)
    left = (script.WIDTH - photo_w) // 2
    assert image.getpixel((left + photo_w - 20, 20))[2] > 150
    assert image.getpixel((left + 20, 20))[0] > 150


def test_a_photo_without_a_date_has_none(tmp_path):
    assert script.prepare(photo(tmp_path / 'n.jpg', (800, 600), taken=None))[1] == ''


def test_the_place_goes_round_the_folder_and_reshuffles_when_it_changes(tmp_path):
    state = str(tmp_path / 'state.json')
    names = ['a.jpg', 'b.jpg', 'c.jpg']
    seen = []
    for _ in range(3):
        order, at = script.place(names, state, random.Random(1))
        seen.append(order[at])
        script.save_place(order, at + 1, state)
    assert sorted(seen) == names
    order, at = script.place(names, state, random.Random(2))
    assert at == 0  # all shown: a new round
    order, at = script.place(names + ['d.jpg'], state, random.Random(2))
    assert at == 0 and sorted(order) == names + ['d.jpg']


def test_the_folder_comes_from_media_dirs(tmp_path):
    (tmp_path / 'configuration.yaml').write_text(
        'homeassistant:\n  media_dirs:\n    local: /config/media\n    nas: ' + str(tmp_path / 'media') + '\n'
        'automation: !include automations.yaml\n')
    (tmp_path / 'media' / 'Album').mkdir(parents=True)
    dirs = script.media_dirs(str(tmp_path))
    assert script.folder_path('nas/Album', dirs) == str((tmp_path / 'media' / 'Album').resolve())
    with pytest.raises(script.Failure, match='outside'):
        script.folder_path('nas/../..', dirs)
    with pytest.raises(script.Failure, match='no .elsewhere.'):
        script.folder_path('elsewhere/Album', dirs)
    (tmp_path / 'configuration.yaml').write_text('default_config:\n')
    assert script.media_dirs(str(tmp_path)) == {'local': '/media'}


def test_it_posts_the_photo_with_the_code(tmp_path, monkeypatch):
    received = {}

    class Panel(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            received.update(path=self.path, code=self.headers['X-Code'], taken=self.headers['X-Taken'],
                            body=self.rfile.read(int(self.headers['Content-Length'])))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(('127.0.0.1', 0), Panel)
    threading.Thread(target=server.handle_request, daemon=True).start()
    (tmp_path / 'Album').mkdir()
    (tmp_path / 'Album' / 'broken.jpg').write_bytes(b'not a photo')
    photo(tmp_path / 'Album' / 'good.jpg', (1024, 768))
    monkeypatch.setattr(script, 'FOLDER', 'nas/Album')
    monkeypatch.setattr(script, 'STATE', str(tmp_path / 'state.json'))
    monkeypatch.setattr(script, 'media_dirs', lambda: {'nas': str(tmp_path)})
    code = 'ab' * 16
    script.main(['tab5_photos.py', f'127.0.0.1:{server.server_port}', code])  # past the broken one, if first
    server.server_close()
    assert received['path'] == '/photo' and received['code'] == code and received['taken'] == '13 August 2018'
    assert frame(received['body']).size == (script.WIDTH, script.HEIGHT)


@pytest.mark.parametrize('args', [['x'], ['1.2.3.4:8766', 'short'], ['host:1', 'ab' * 16]])
def test_it_refuses_odd_arguments(args):
    with pytest.raises(script.Failure, match='usage'):
        script.main(['tab5_photos.py', *args])


@pytest.mark.skipif(not photos.PHOTOS, reason='this home has no photos')
def test_the_generated_files_carry_the_home_and_the_panel_numbers():
    package = yaml.safe_load((ROOT / 'generated/home-assistant/tab5-photos.yaml').read_text())
    assert package['shell_command']['tab5_photo'].startswith(f'python3 /config/{photos.SCRIPT} ')
    [automation] = package['automation']
    assert automation['triggers'][0]['entity_id'] == photos.REQUEST_ENTITY
    pattern = re.search(r"match\('(.*)'\)", automation['conditions'][0]['value_template'])[1]
    assert re.match(pattern, f'192.168.1.20:{photos.PORT} ' + 'f' * 32)
    text = (ROOT / 'generated/home-assistant' / photos.SCRIPT).read_text()
    assert f'FOLDER = "{photos.PHOTOS["folder"]}"' in text
    assert f'WIDTH, HEIGHT = {photos.WIDTH}, {photos.HEIGHT}' in text and f'MAX_BYTES = {photos.MAX_BYTES}' in text
    header = (ROOT / 'generated/packages/dashboard-panes.h').read_text()
    assert f'PHOTO_PORT = {photos.PORT};' in header and f'PHOTO_MAX_BYTES = {photos.MAX_BYTES};' in header
    ast.parse(text)
