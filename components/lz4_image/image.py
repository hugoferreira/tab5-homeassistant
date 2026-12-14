"""`platform: lz4_image`: a still image from a local file, stored LZ4-compressed for LVGL.

It takes the same options as ESPHome's `file` platform and encodes the pixels with ESPHome's own encoders, so the
bytes are the layouts LVGL expects (RGB565, RGB565 with an alpha plane, A8). Those bytes are then put in LVGL's
compressed-image layout: a 12-byte header (method, compressed size, decompressed size) followed by an LZ4 block.
LZ4Image marks its LVGL descriptor as compressed. LVGL decompresses an image the first time it is drawn and keeps it
in its image cache. This platform turns on what that needs in lv_conf.h: the LZ4 decoder, RAM loading in LVGL's
binary decoder, and an image cache sized to hold every compressed image decompressed, with a quarter more for
LVGL's bookkeeping. ESPHome writes lv_conf.h only after every image a widget uses has been generated.

An image that LZ4 cannot make at least 10 % smaller is stored uncompressed and drawn in place. Only LVGL can draw
these images: ESPHome's own display drawing reads the pixels directly. If ESPHome's `file` platform gains
compression for LVGL, switch the images back to it (tools/dashboard/build.py) and remove this component.
"""

from pathlib import Path

from PIL import Image

import esphome.codegen as cg
from esphome.components.file.image import image_schema, validate_image_final
from esphome.components.image import (
    CONF_ALPHA_CHANNEL,
    CONF_INVERT_ALPHA,
    CONF_TRANSPARENCY,
    IMAGE_TYPE,
    add_metadata,
    get_image_type_enum,
    get_transparency_enum,
    image_ns,
    validate_settings,
)
import esphome.config_validation as cv
from esphome.const import CONF_DITHER, CONF_FILE, CONF_ID, CONF_RAW_DATA_ID, CONF_RESIZE, CONF_TYPE
from esphome.components.lvgl import defines as lvgl_defines
from esphome.core import CORE, EsphomeError, HexInt

lz4_image_ns = cg.esphome_ns.namespace("lz4_image")
LZ4Image = lz4_image_ns.class_("LZ4Image", image_ns.class_("Image"))

LZ4_METHOD = 2  # LV_IMAGE_COMPRESS_LZ4
MIN_SAVING = 0.10
CACHE_HEADROOM = 1.25
KEY_DECOMPRESSED = "lz4_image_decompressed"


def _no_resize(config):
    if config.get(CONF_RESIZE):
        raise cv.Invalid("lz4_image does not resize: give it a file of the size to draw")
    if str(config[CONF_FILE]).lower().endswith(".svg"):
        raise cv.Invalid("lz4_image takes raster files, not SVG")
    return config


CONFIG_SCHEMA = cv.All(image_schema(LZ4Image), validate_settings, _no_resize)
FINAL_VALIDATE_SCHEMA = validate_image_final


def encode(config) -> tuple[bytes, int, int, str]:
    """The pixels exactly as the `file` platform would store them."""
    path = Path(config[CONF_FILE])
    image = Image.open(path)
    width, height = image.size
    dither = Image.Dither.NONE if config[CONF_DITHER] == "NONE" else Image.Dither.FLOYDSTEINBERG
    encoder = IMAGE_TYPE[config[CONF_TYPE]](width, height, config[CONF_TRANSPARENCY], dither,
                                            config[CONF_INVERT_ALPHA])
    pixels = encoder.convert(image, path).get_flattened_data()
    for row in range(height):
        for col in range(width):
            encoder.encode(pixels[row * width + col])
        encoder.end_row()
    encoder.end_image()
    data = bytearray(encoder.data)
    if config[CONF_TYPE] == "RGB565" and encoder.transparency == CONF_ALPHA_CHANNEL:
        # RGB565 with an alpha plane: make fully transparent pixels black, which is never seen and packs better
        colours, alphas = width * height * 2, data[width * height * 2:]
        for i, alpha in enumerate(alphas):
            if alpha == 0:
                data[2 * i] = data[2 * i + 1] = 0
        assert len(data) == colours + width * height
    return bytes(data), width, height, encoder.transparency


def compress(raw: bytes) -> bytes | None:
    """LVGL's compressed layout, or None when LZ4 saves too little to be worth decompressing."""
    try:
        import lz4.block
    except ImportError as exc:
        raise EsphomeError("platform lz4_image needs Python's lz4 package: pip install lz4") from exc
    packed = lz4.block.compress(raw, mode="high_compression", compression=12, store_size=False)
    if 12 + len(packed) > len(raw) * (1 - MIN_SAVING):
        return None
    header = LZ4_METHOD.to_bytes(4, "little") + len(packed).to_bytes(4, "little") + len(raw).to_bytes(4, "little")
    return header + packed


def need_lvgl_support(decompressed: int) -> None:
    """Turn on LVGL's LZ4 decoding and grow its image cache by one more decompressed image."""
    for macro in ("LV_USE_LZ4", "LV_USE_LZ4_INTERNAL", "LV_BIN_DECODER_RAM_LOAD"):
        lvgl_defines.add_define(macro, "1")
    total = CORE.data.get(KEY_DECOMPRESSED, 0) + decompressed
    CORE.data[KEY_DECOMPRESSED] = total
    lvgl_defines.get_defines()["LV_CACHE_DEF_SIZE"] = str(int(total * CACHE_HEADROOM))  # replaced as images add up


async def to_code(config):
    raw, width, height, transparency = encode(config)
    packed = compress(raw)
    if packed:
        need_lvgl_support(len(raw))
    data = cg.progmem_array(config[CONF_RAW_DATA_ID], [HexInt(x) for x in (packed or raw)])
    cg.new_Pvariable(config[CONF_ID], data, width, height, get_image_type_enum(config[CONF_TYPE]),
                     get_transparency_enum(transparency), len(packed) if packed else 0)
    add_metadata(config[CONF_ID], width, height, config[CONF_TYPE], config[CONF_TRANSPARENCY])
