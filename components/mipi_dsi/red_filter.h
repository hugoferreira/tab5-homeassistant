// SPDX-License-Identifier: GPL-3.0-or-later
// Sleep mode's red: each RGB565 pixel shown as a shade of red by its lightness (CIE L* of its Rec. 709 luminance),
// through a tone curve made for reading at night. The dark theme's canvas and card surfaces stay black, so the
// panel stays dark; tones just above them (faded labels and lines, borders, off switches) rise steeply, because in
// red alone, behind a dimmed backlight, they would otherwise fall below what the eye picks out in a dark room;
// bright tones are compressed towards full red. The backlight, not this curve, sets how bright the panel is at night.
// The display builds its 64K pixel table from this; the debug screenshot server applies it to LVGL's frame so
// captures match the panel.
#pragma once

#include <cmath>
#include <cstdint>

namespace esphome::mipi_dsi {

struct RedTables {
  // Lightness in, red drive out (both 0-1). The first points are the dark theme's canvas (L* 7) and card
  // surface (L* 12); faded map labels sit at about L* 28, muted text at 70, ink at 93.
  static constexpr int CURVE_POINTS = 6;
  static constexpr float CURVE_L[CURVE_POINTS] = {0.08f, 0.125f, 0.20f, 0.30f, 0.50f, 0.93f};
  static constexpr float CURVE_RED[CURVE_POINTS] = {0.0f, 0.04f, 0.24f, 0.42f, 0.62f, 1.0f};
  static constexpr int LEVELS = 4096;  // luminance steps the curve is tabulated at

  uint16_t y_r[32], y_g[64], y_b[32];  // each channel's share of luminance, in LEVELS - 1 steps
  uint8_t red_of[LEVELS];               // red step (0-31) for each luminance step
  RedTables() {
    const float top = LEVELS - 1;
    for (int i = 0; i < 32; i++) {
      y_r[i] = static_cast<uint16_t>(linear(i / 31.0f) * 0.2126f * top + 0.5f);
      y_b[i] = static_cast<uint16_t>(linear(i / 31.0f) * 0.0722f * top + 0.5f);
    }
    for (int i = 0; i < 64; i++) y_g[i] = static_cast<uint16_t>(linear(i / 63.0f) * 0.7152f * top + 0.5f);
    for (int y = 0; y < LEVELS; y++) {
      const float red = curve(lightness(y / top));
      red_of[y] = static_cast<uint8_t>(red * 31 + 0.5f);
    }
  }
  static float linear(float v) { return v <= 0.04045f ? v / 12.92f : powf((v + 0.055f) / 1.055f, 2.4f); }
  static float lightness(float y) { return y > 216.0f / 24389 ? 1.16f * cbrtf(y) - 0.16f : y * 24389 / 2700; }
  static float curve(float l) {
    if (l <= CURVE_L[0]) return CURVE_RED[0];
    for (int i = 1; i < CURVE_POINTS; i++) {
      if (l <= CURVE_L[i])
        return CURVE_RED[i - 1] + (CURVE_RED[i] - CURVE_RED[i - 1]) * (l - CURVE_L[i - 1]) / (CURVE_L[i] - CURVE_L[i - 1]);
    }
    return CURVE_RED[CURVE_POINTS - 1];
  }
};

inline const RedTables RED_TABLES{};

inline uint16_t red565(uint32_t v) {
  const auto &t = RED_TABLES;
  uint32_t y = t.y_r[(v >> 11) & 0x1F] + t.y_g[(v >> 5) & 0x3F] + t.y_b[v & 0x1F];
  if (y >= RedTables::LEVELS) y = RedTables::LEVELS - 1;
  return static_cast<uint16_t>(t.red_of[y] << 11);
}

}  // namespace esphome::mipi_dsi
