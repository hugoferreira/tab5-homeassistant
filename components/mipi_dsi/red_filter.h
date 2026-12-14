// SPDX-License-Identifier: GPL-3.0-or-later
// Sleep mode's red: the brightness of an RGB565 pixel (sRGB Rec. 709 weights) as a shade of red, darkest tones
// pushed to black: red = clamp(1.2 * luma - 0.1), the same mapping as the design canvas. The display applies it to
// every rotated area; the debug screenshot server applies it to LVGL's frame so captures match the panel.
#pragma once

#include <cstdint>

namespace esphome::mipi_dsi {

struct RedTables {
  uint8_t luma_r[32], luma_g[64], luma_b[32];
  uint16_t red_of[256];
  RedTables() {
    for (int i = 0; i < 32; i++) {
      luma_r[i] = (i * 255 / 31 * 2126 + 5000) / 10000;
      luma_b[i] = (i * 255 / 31 * 722 + 5000) / 10000;
    }
    for (int i = 0; i < 64; i++) luma_g[i] = (i * 255 / 63 * 7152 + 5000) / 10000;
    for (int l = 0; l < 256; l++) {
      int red = (l * 12 - 255) / 10;
      red = red < 0 ? 0 : red > 255 ? 255 : red;
      red_of[l] = static_cast<uint16_t>((red >> 3) << 11);
    }
  }
};

inline const RedTables RED_TABLES{};

inline uint16_t red565(uint32_t v) {
  const auto &t = RED_TABLES;
  return t.red_of[t.luma_r[(v >> 11) & 0x1F] + t.luma_g[(v >> 5) & 0x3F] + t.luma_b[v & 0x1F]];
}

}  // namespace esphome::mipi_dsi
