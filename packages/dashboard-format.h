#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <initializer_list>
#include <string>
#include <string_view>

#include "lvgl.h"
#include "dashboard-theme.h"
#include "panel_logic.h"
#include "text_logic.h"
#include "theme_logic.h"

namespace tab5_dashboard {

inline bool available(std::string_view state) { return text_logic::available(state); }

// sun.sun's state (sun_state keeps the last real one) as panel_logic's SUN_UNKNOWN, SUN_UP or SUN_DOWN.
inline int sun_code(std::string_view sun) { return panel_logic::sun_of(panel_logic::SUN_UNKNOWN, sun); }

// Night by Home Assistant's sun (sun.sun's state), by the clock while it is unknown: panel_logic, shared with the
// Tab M8. `now` is an ESPTime; before the clock is set, it counts as noon.
template <class Time> inline bool night(std::string_view sun, const Time &now) {
  const int code = sun_code(sun);
  return panel_logic::night(code != panel_logic::SUN_UNKNOWN, code == panel_logic::SUN_DOWN,
                            now.is_valid() ? now.hour : 12);
}

// A colour the pane logic picks (theme_logic): a shade of the theme shown, or the white on the accent.
inline uint32_t shade(int code) {
  return code == theme_logic::WHITE ? theme_logic::WHITE_RGB : c(static_cast<Shade>(code));
}

// The same, or the item's own colour `own` (an RGB the logic gives beside the code: a line's, a traffic level's)
// for theme_logic::OWN.
inline uint32_t shade(int code, uint32_t own) { return code == theme_logic::OWN ? own : shade(code); }

// Days since 1970-01-01 of a date (proleptic Gregorian): the local day alerts_logic compares.
inline int days_from_civil(int year, int month, int day) {
  year -= month <= 2;
  const int era = (year >= 0 ? year : year - 399) / 400;
  const int yoe = year - era * 400;
  const int doy = (153 * (month + (month > 2 ? -3 : 9)) + 2) / 5 + day - 1;
  return era * 146097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719468;
}

// LVGL's time since the last touch, in ms, for panel_logic's int: held at the largest int past 24.8 days, where a cast
// would turn negative.
inline int inactive_ms(lv_display_t *display) {
  return static_cast<int>(std::min<uint32_t>(lv_display_get_inactive_time(display), INT32_MAX));
}

// A Home Assistant state in words (text_logic.state_text, shared with the Tab M8): "Not home", "Unavailable".
inline std::string display_state(std::string_view state) { return text_logic::state_text(state, true); }

// ------------------------------------------------------------------ setters that skip unchanged values
// LVGL invalidates a widget on every style, text or picture set, even when the value doesn't change, and the area
// is then redrawn, rotated and shown. Code that repaints everything on each update (the scene each minute, the Tube
// every 10 s, the device lists on each reading) uses these: they compare with the widget's own (local) value first.

inline bool same(const lv_style_value_t &a, const lv_style_value_t &b, bool colour) {
  return colour ? a.color.red == b.color.red && a.color.green == b.color.green && a.color.blue == b.color.blue
                : a.num == b.num;
}

inline void set_local(lv_obj_t *obj, lv_style_prop_t prop, lv_style_value_t value, lv_style_selector_t selector,
                      bool colour) {
  if (obj == nullptr) return;
  lv_style_value_t now;
  if (lv_obj_get_local_style_prop(obj, prop, &now, selector) == LV_STYLE_RES_FOUND && same(now, value, colour)) return;
  lv_obj_set_local_style_prop(obj, prop, value, selector);
}

#define TAB5_COLOUR_SETTER(name, PROP)                                                                       \
  inline void style_##name(lv_obj_t *obj, lv_color_t value, lv_style_selector_t selector = LV_PART_MAIN) { \
    lv_style_value_t v{};                                                                                    \
    v.color = value;                                                                                         \
    set_local(obj, PROP, v, selector, true);                                                                 \
  }
#define TAB5_NUMBER_SETTER(name, PROP)                                                                       \
  inline void style_##name(lv_obj_t *obj, int32_t value, lv_style_selector_t selector = LV_PART_MAIN) {    \
    lv_style_value_t v{};                                                                                    \
    v.num = value;                                                                                           \
    set_local(obj, PROP, v, selector, false);                                                                \
  }
TAB5_COLOUR_SETTER(bg_color, LV_STYLE_BG_COLOR)
TAB5_COLOUR_SETTER(text_color, LV_STYLE_TEXT_COLOR)
TAB5_COLOUR_SETTER(border_color, LV_STYLE_BORDER_COLOR)
TAB5_COLOUR_SETTER(image_recolor, LV_STYLE_IMAGE_RECOLOR)
TAB5_COLOUR_SETTER(line_color, LV_STYLE_LINE_COLOR)
TAB5_COLOUR_SETTER(arc_color, LV_STYLE_ARC_COLOR)
TAB5_NUMBER_SETTER(bg_opa, LV_STYLE_BG_OPA)
TAB5_NUMBER_SETTER(opa, LV_STYLE_OPA)
TAB5_NUMBER_SETTER(image_opa, LV_STYLE_IMAGE_OPA)
TAB5_NUMBER_SETTER(image_recolor_opa, LV_STYLE_IMAGE_RECOLOR_OPA)
TAB5_NUMBER_SETTER(border_width, LV_STYLE_BORDER_WIDTH)
TAB5_NUMBER_SETTER(radius, LV_STYLE_RADIUS)
TAB5_NUMBER_SETTER(text_decor, LV_STYLE_TEXT_DECOR)
#undef TAB5_COLOUR_SETTER
#undef TAB5_NUMBER_SETTER

inline void label_text(lv_obj_t *label, const char *text) {
  if (label != nullptr && std::strcmp(lv_label_get_text(label), text) != 0) lv_label_set_text(label, text);
}

inline void image_src(lv_obj_t *image, const void *src) {
  if (image != nullptr && lv_image_get_src(image) != src) lv_image_set_src(image, src);
}

inline void set_text(std::initializer_list<lv_obj_t *> widgets, const char *text) {
  for (auto *widget : widgets) {
    tab5_dashboard::label_text(widget, text);
  }
}

inline void enable(std::initializer_list<lv_obj_t *> widgets, bool enabled) {
  for (auto *widget : widgets) {
    if (widget == nullptr) continue;
    if (enabled) {
      lv_obj_remove_state(widget, LV_STATE_DISABLED);
    } else {
      lv_obj_add_state(widget, LV_STATE_DISABLED);
    }
  }
}

// A background's colour in a theme_logic colour, its opacity left as the widget's style has it.
inline void background(lv_obj_t *obj, int code) { style_bg_color(obj, lv_color_hex(shade(code)), LV_PART_MAIN); }

// A background the pane logic picks: a theme_logic colour, opaque, or CLEAR for none.
inline void fill(lv_obj_t *obj, int code) {
  style_bg_opa(obj, code == theme_logic::CLEAR ? LV_OPA_TRANSP : LV_OPA_COVER, LV_PART_MAIN);
  if (code != theme_logic::CLEAR) background(obj, code);
}

// A label's text in a theme_logic colour.
inline void ink(lv_obj_t *label, int code) { style_text_color(label, lv_color_hex(shade(code)), LV_PART_MAIN); }

// A border in a theme_logic colour.
inline void border(lv_obj_t *obj, int code) { style_border_color(obj, lv_color_hex(shade(code)), LV_PART_MAIN); }

// A mask picture tinted in a theme_logic colour.
inline void recolor(lv_obj_t *image, int code) { style_image_recolor(image, lv_color_hex(shade(code)), LV_PART_MAIN); }

// A chip: its background and text in theme_logic colours.
inline void paint(lv_obj_t *widget, int bg, int text) {
  background(widget, bg);
  ink(widget, text);
}

// A widget on a pane the home leaves out is bound as nullptr: these setters skip it.
inline void check(lv_obj_t *widget, bool checked) {
  if (widget != nullptr) lv_obj_set_state(widget, LV_STATE_CHECKED, checked);
}

// The index of the step closest to value: which of a row of preset buttons a reading matches.
template<size_t N> int nearest(float value, const float (&steps)[N]) {
  int best = 0;
  for (size_t i = 1; i < N; i++)
    if (std::fabs(value - steps[i]) < std::fabs(value - steps[best])) best = static_cast<int>(i);
  return best;
}

}  // namespace tab5_dashboard
