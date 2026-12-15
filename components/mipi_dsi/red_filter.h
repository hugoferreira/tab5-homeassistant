// SPDX-License-Identifier: GPL-3.0-or-later
// Sleep mode's red: each RGB565 pixel shown as a shade of red by its lightness (CIE L* of its Rec. 709 luminance),
// through a tone curve made for reading at night. The dark theme's canvas and card surfaces stay black, so the
// panel stays dark. Greys just above them (faded labels and lines, borders, off switches) rise steeply, because in
// red alone, behind a dimmed backlight, they would otherwise fall below what the eye picks out in a dark room;
// bright greys are compressed towards full red. Coloured fills keep a plain line, so large ones don't glare. The backlight, not this curve, sets how bright the panel is at night.
// The display builds its 64K pixel table from this; the debug screenshot server applies it to LVGL's frame so
// captures match the panel.
#pragma once

#include <cmath>
#include <cstdint>

namespace esphome::mipi_dsi {

struct RedTables {
  // Lightness in, red drive out (both 0-1). Greys take LIFT: the first points are the dark theme's canvas (L* 7)
  // and card surface (L* 12); faded map labels sit at about L* 28, off switches at 29, muted text at 70, ink at 93.
  static constexpr int LIFT_POINTS = 6;
  static constexpr float LIFT_L[LIFT_POINTS] = {0.08f, 0.125f, 0.20f, 0.30f, 0.50f, 0.93f};
  static constexpr float LIFT_RED[LIFT_POINTS] = {0.0f, 0.04f, 0.24f, 0.42f, 0.62f, 1.0f};
  // Coloured fills (the forecast card, the scene's sky, accent buttons) take a straight line from the same black
  // point: lifted like greys, large areas of them glare. Chroma here is max - min of the sRGB channels (0-255);
  // the theme's greys are below 12, its fills above 30.
  static constexpr float PLAIN_L0 = 0.08f, PLAIN_L1 = 0.93f;
  static constexpr int GREY_CHROMA = 14, COLOUR_CHROMA = 30;
  static constexpr int LEVELS = 4096;  // luminance steps the curves are tabulated at

  uint16_t y_r[32], y_g[64], y_b[32];        // each channel's share of luminance, in LEVELS - 1 steps
  uint8_t e_r[32], e_g[64], e_b[32];         // each channel as an sRGB code value, 0-255
  uint8_t lift_of[LEVELS], plain_of[LEVELS];  // red drive, 0-255, for each luminance step
  uint16_t grey_of[256];                      // how far each chroma takes the lift: 256 grey, 0 coloured
  RedTables() {
    const float top = LEVELS - 1;
    for (int i = 0; i < 32; i++) {
      e_r[i] = e_b[i] = static_cast<uint8_t>(i * 255 / 31);
      y_r[i] = static_cast<uint16_t>(linear(i / 31.0f) * 0.2126f * top + 0.5f);
      y_b[i] = static_cast<uint16_t>(linear(i / 31.0f) * 0.0722f * top + 0.5f);
    }
    for (int i = 0; i < 64; i++) {
      e_g[i] = static_cast<uint8_t>(i * 255 / 63);
      y_g[i] = static_cast<uint16_t>(linear(i / 63.0f) * 0.7152f * top + 0.5f);
    }
    for (int y = 0; y < LEVELS; y++) {
      const float l = lightness(y / top);
      lift_of[y] = static_cast<uint8_t>(lift(l) * 255 + 0.5f);
      float plain = (l - PLAIN_L0) / (PLAIN_L1 - PLAIN_L0);
      plain = plain < 0 ? 0 : plain > 1 ? 1 : plain;
      plain_of[y] = static_cast<uint8_t>(plain * 255 + 0.5f);
    }
    for (int c = 0; c < 256; c++) {
      grey_of[c] = c <= GREY_CHROMA    ? 256
                   : c >= COLOUR_CHROMA ? 0
                                        : static_cast<uint16_t>(256 * (COLOUR_CHROMA - c) / (COLOUR_CHROMA - GREY_CHROMA));
    }
  }
  static float linear(float v) { return v <= 0.04045f ? v / 12.92f : powf((v + 0.055f) / 1.055f, 2.4f); }
  static float lightness(float y) { return y > 216.0f / 24389 ? 1.16f * cbrtf(y) - 0.16f : y * 24389 / 2700; }
  static float lift(float l) {
    if (l <= LIFT_L[0]) return LIFT_RED[0];
    for (int i = 1; i < LIFT_POINTS; i++) {
      if (l <= LIFT_L[i])
        return LIFT_RED[i - 1] + (LIFT_RED[i] - LIFT_RED[i - 1]) * (l - LIFT_L[i - 1]) / (LIFT_L[i] - LIFT_L[i - 1]);
    }
    return LIFT_RED[LIFT_POINTS - 1];
  }
};

inline const RedTables RED_TABLES{};

inline uint16_t red565(uint32_t v) {
  const auto &t = RED_TABLES;
  const uint32_t r = (v >> 11) & 0x1F, g = (v >> 5) & 0x3F, b = v & 0x1F;
  uint32_t y = t.y_r[r] + t.y_g[g] + t.y_b[b];
  if (y >= RedTables::LEVELS) y = RedTables::LEVELS - 1;
  const int er = t.e_r[r], eg = t.e_g[g], eb = t.e_b[b];
  const int hi = er > eg ? (er > eb ? er : eb) : (eg > eb ? eg : eb);
  const int lo = er < eg ? (er < eb ? er : eb) : (eg < eb ? eg : eb);
  const int plain = t.plain_of[y], lifted = t.lift_of[y];
  const int red = plain + (((lifted - plain) * t.grey_of[hi - lo]) >> 8);
  return static_cast<uint16_t>(((red * 31 + 127) / 255) << 11);
}

}  // namespace esphome::mipi_dsi
