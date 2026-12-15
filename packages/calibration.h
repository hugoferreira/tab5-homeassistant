// Colour calibration mode: one patch full screen, three sliders for what the display actually sends (in its RGB565
// steps), matched by eye against the swatch with the same ID on a colour-managed screen. A tap on the colour hides
// the controls. Save keeps the match on the device (store, restored across restarts), reports it through on_save
// and moves to the next patch. Each patch opens at its last match: saved on the device, else the one in the
// repository's calibration files, else the uncorrected colour.
//
// The patch list is calibration-patches.h, generated from tools/dashboard/calibration.py with the swatch sheet.
#pragma once

#include <algorithm>
#include <cstdio>
#include <functional>

#include "calibration-patches.h"
#include "esphome/core/log.h"
#include "lvgl.h"

namespace tab5_calibration {

struct Steps {
  int r, g, b;  // red and blue 0-31, green 0-63
};

inline Steps nearest(uint32_t srgb) {
  const int r = (srgb >> 16) & 0xFF, g = (srgb >> 8) & 0xFF, b = srgb & 0xFF;
  return {(r * 31 + 127) / 255, (g * 63 + 127) / 255, (b * 31 + 127) / 255};
}

inline Steps unpack(uint32_t v) { return {int(v & 0xFF), int((v >> 8) & 0xFF), int((v >> 16) & 0xFF)}; }
inline uint32_t pack(const Steps &st) { return uint32_t(st.r) | uint32_t(st.g) << 8 | uint32_t(st.b) << 16; }
inline constexpr uint32_t STORED = 1u << 24;  // marks a store entry in use

// The 8-bit colour that LVGL turns back into exactly these steps.
inline lv_color_t colour(const Steps &s) {
  return lv_color_make((s.r << 3) | (s.r >> 2), (s.g << 2) | (s.g >> 4), (s.b << 3) | (s.b >> 2));
}

struct State {
  bool bound{false};
  int index{0};
  Steps steps[PATCH_COUNT];
  bool saved[PATCH_COUNT]{};  // saved on the device (this session or before)
  uint32_t *store{nullptr};   // PATCH_COUNT entries kept across restarts: pack(steps) | STORED, or 0
  lv_obj_t *root{nullptr}, *controls{nullptr}, *title{nullptr}, *progress{nullptr};
  lv_obj_t *sliders[3]{}, *values[3]{};
  std::function<void(const Patch &, const Steps &)> on_save;
  std::function<void()> on_exit;
};
inline State s;
inline bool active = false;  // read by the backlight, sleep-mode and screensaver scripts

inline int *channel(Steps &st, int c) { return c == 0 ? &st.r : c == 1 ? &st.g : &st.b; }
inline int get(const Steps &st, int c) { return c == 0 ? st.r : c == 1 ? st.g : st.b; }
inline constexpr int MAX[3] = {31, 63, 31};
inline constexpr const char *NAMES[3] = {"R", "G", "B"};

inline void show() {
  if (!s.bound) return;
  const Patch &p = PATCHES[s.index];
  Steps &st = s.steps[s.index];
  lv_obj_set_style_bg_color(s.root, colour(st), LV_PART_MAIN);
  const Steps want = nearest(p.srgb);
  char text[96];
  snprintf(text, sizeof text, "%s  %s  #%06X%s", p.id, p.name, (unsigned) p.srgb, s.saved[s.index] ? "  (saved)" : "");
  lv_label_set_text(s.title, text);
  int done = 0;
  for (bool v : s.saved) done += v;
  snprintf(text, sizeof text, "%d of %d    saved %d", s.index + 1, PATCH_COUNT, done);
  lv_label_set_text(s.progress, text);
  for (int c = 0; c < 3; c++) {
    const int v = get(st, c), start = get(want, c);
    lv_slider_set_value(s.sliders[c], v, LV_ANIM_OFF);
    snprintf(text, sizeof text, "%s %d/%d (%+d)", NAMES[c], v, MAX[c], v - start);
    lv_label_set_text(s.values[c], text);
  }
}

inline void go(int index) {
  s.index = (index + PATCH_COUNT) % PATCH_COUNT;
  show();
}

inline void nudge(int c, int by) {
  int *v = channel(s.steps[s.index], c);
  *v = std::max(0, std::min(MAX[c], *v + by));
  show();
}

inline void reset() {
  s.steps[s.index] = nearest(PATCHES[s.index].srgb);
  show();
}

inline void save() {
  const Patch &p = PATCHES[s.index];
  const Steps &st = s.steps[s.index];
  s.saved[s.index] = true;
  if (s.store != nullptr) s.store[s.index] = pack(st) | STORED;
  ESP_LOGI("calibration", "Match %s #%06X: r%d g%d b%d", p.id, (unsigned) p.srgb, st.r, st.g, st.b);
  if (s.on_save) s.on_save(p, st);
  go(s.index + 1);
}

inline lv_obj_t *button(lv_obj_t *parent, const char *text, const lv_font_t *font, lv_event_cb_t cb, void *data) {
  lv_obj_t *b = lv_button_create(parent);
  lv_obj_set_style_bg_color(b, lv_color_hex(0x2A2A2A), LV_PART_MAIN);
  lv_obj_set_style_radius(b, 12, LV_PART_MAIN);
  lv_obj_set_style_shadow_width(b, 0, LV_PART_MAIN);
  lv_obj_set_style_pad_hor(b, 22, LV_PART_MAIN);
  lv_obj_set_size(b, 144, 56);
  lv_obj_add_event_cb(b, cb, LV_EVENT_CLICKED, data);
  lv_obj_t *l = lv_label_create(b);
  lv_obj_set_style_text_font(l, font, LV_PART_MAIN);
  lv_obj_set_style_text_color(l, lv_color_hex(0xFFFFFF), LV_PART_MAIN);
  lv_label_set_text(l, text);
  lv_obj_center(l);
  return b;
}

inline lv_obj_t *label(lv_obj_t *parent, const lv_font_t *font) {
  lv_obj_t *l = lv_label_create(parent);
  lv_obj_set_style_text_font(l, font, LV_PART_MAIN);
  lv_obj_set_style_text_color(l, lv_color_hex(0xFFFFFF), LV_PART_MAIN);
  return l;
}

// Builds the screen, hidden, on LVGL's top layer. on_exit runs when Exit is pressed.
inline void bind(const lv_font_t *font, uint32_t *store, std::function<void(const Patch &, const Steps &)> on_save,
                 std::function<void()> on_exit) {
  s.store = store;
  for (int i = 0; i < PATCH_COUNT; i++) {
    s.saved[i] = store != nullptr && (store[i] & STORED) != 0;
    s.steps[i] = s.saved[i] ? unpack(store[i]) : PATCHES[i].matched >= 0 ? unpack(PATCHES[i].matched)
                                                                          : nearest(PATCHES[i].srgb);
  }
  s.on_save = std::move(on_save);
  s.on_exit = std::move(on_exit);
  lv_obj_t *root = s.root = lv_obj_create(lv_layer_top());
  lv_obj_remove_style_all(root);
  lv_obj_set_size(root, LV_PCT(100), LV_PCT(100));
  lv_obj_set_style_bg_opa(root, LV_OPA_COVER, LV_PART_MAIN);
  lv_obj_set_clickable(root, true);
  lv_obj_set_scrollable(root, false);
  lv_obj_add_event_cb(root, [](lv_event_t *e) {
    if (lv_event_get_target(e) == s.root) {
      lv_obj_set_hidden(s.controls, !lv_obj_is_hidden(s.controls));
    }
  }, LV_EVENT_CLICKED, nullptr);
  lv_obj_set_hidden(root, true);

  // The controls sit on the swatch sheet's surround grey, which is no patch's colour.
  lv_obj_t *box = s.controls = lv_obj_create(root);
  lv_obj_remove_style_all(box);
  lv_obj_set_size(box, 1200, 330);
  lv_obj_align(box, LV_ALIGN_BOTTOM_MID, 0, -20);
  lv_obj_set_style_bg_color(box, lv_color_hex(0x707070), LV_PART_MAIN);
  lv_obj_set_style_bg_opa(box, LV_OPA_COVER, LV_PART_MAIN);
  lv_obj_set_style_radius(box, 18, LV_PART_MAIN);
  lv_obj_set_scrollable(box, false);

  s.title = label(box, font);
  lv_obj_set_pos(s.title, 24, 16);
  s.progress = label(box, font);
  lv_obj_align(s.progress, LV_ALIGN_TOP_RIGHT, -24, 16);

  static int channels[3] = {0, 1, 2};
  for (int c = 0; c < 3; c++) {
    const int y = 62 + c * 66;
    lv_obj_t *minus = button(box, "-", font, [](lv_event_t *e) {
      nudge(*static_cast<int *>(lv_event_get_user_data(e)), -1);
    }, &channels[c]);
    lv_obj_set_pos(minus, 24, y);
    lv_obj_set_width(minus, 64);
    lv_obj_t *slider = s.sliders[c] = lv_slider_create(box);
    lv_slider_set_range(slider, 0, MAX[c]);
    lv_obj_set_size(slider, 760, 14);
    lv_obj_set_pos(slider, 124, y + 21);
    const uint32_t tint = c == 0 ? 0xE04040 : c == 1 ? 0x40C040 : 0x4060E0;
    lv_obj_set_style_bg_color(slider, lv_color_hex(0x505050), LV_PART_MAIN);
    lv_obj_set_style_bg_color(slider, lv_color_hex(tint), LV_PART_INDICATOR);
    lv_obj_set_style_bg_color(slider, lv_color_hex(0xF0F0F0), LV_PART_KNOB);
    lv_obj_set_style_pad_all(slider, 12, LV_PART_KNOB);
    lv_obj_add_event_cb(slider, [](lv_event_t *e) {
      const int c = *static_cast<int *>(lv_event_get_user_data(e));
      *channel(s.steps[s.index], c) = lv_slider_get_value(static_cast<lv_obj_t *>(lv_event_get_target(e)));
      show();
    }, LV_EVENT_VALUE_CHANGED, &channels[c]);
    lv_obj_t *plus = button(box, "+", font, [](lv_event_t *e) {
      nudge(*static_cast<int *>(lv_event_get_user_data(e)), 1);
    }, &channels[c]);
    lv_obj_set_pos(plus, 920, y);
    lv_obj_set_width(plus, 64);
    s.values[c] = label(box, font);
    lv_obj_set_pos(s.values[c], 1004, y + 14);
  }

  // The action row, laid out by hand (the build has no flex layout).
  const int y = 260;
  lv_obj_set_pos(button(box, "< Back", font, [](lv_event_t *) { go(s.index - 1); }, nullptr), 24, y);
  lv_obj_set_pos(button(box, "Skip >", font, [](lv_event_t *) { go(s.index + 1); }, nullptr), 184, y);
  lv_obj_set_pos(button(box, "Reset", font, [](lv_event_t *) { reset(); }, nullptr), 344, y);
  lv_obj_t *keep = button(box, "Save and next", font, [](lv_event_t *) { save(); }, nullptr);
  lv_obj_set_style_bg_color(keep, lv_color_hex(0x1F6B45), LV_PART_MAIN);
  lv_obj_set_pos(keep, 504, y);
  lv_obj_set_width(keep, 480);
  lv_obj_t *quit = button(box, "Exit", font, [](lv_event_t *) {
    if (s.on_exit) s.on_exit();
  }, nullptr);
  lv_obj_set_pos(quit, 1004, y);
  lv_obj_set_width(quit, 172);
  s.bound = true;
}

inline void enter() {
  if (!s.bound) return;
  active = true;
  lv_obj_set_hidden(s.controls, false);
  lv_obj_set_hidden(s.root, false);
  lv_obj_move_foreground(s.root);
  show();
}

inline void leave() {
  active = false;
  if (s.bound) lv_obj_set_hidden(s.root, true);
}

}  // namespace tab5_calibration
