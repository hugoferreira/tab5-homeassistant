#pragma once

#include <cctype>
#include <cmath>
#include <cstddef>
#include <cstring>
#include <initializer_list>
#include <string>
#include <string_view>

#include "lvgl.h"

namespace tab5_dashboard {

inline bool available(std::string_view state) {
  return !state.empty() && state != "unknown" && state != "unavailable";
}

inline std::string display_state(std::string_view state) {
  if (!available(state)) {
    return "Unavailable";
  }
  std::string label(state);
  for (char &character : label) {
    if (character == '_' || character == '-') {
      character = ' ';
    }
  }
  label.front() = static_cast<char>(std::toupper(static_cast<unsigned char>(label.front())));
  return label;
}

inline std::string weather_text(std::string_view state) {
  struct Name {
    const char *state, *text;
  };
  static const Name NAMES[] = {
      {"clear-night", "Clear"},       {"partlycloudy", "Partly cloudy"}, {"rainy", "Rain"},
      {"pouring", "Heavy rain"},      {"snowy-rainy", "Sleet"},          {"snowy", "Snow"},
      {"lightning", "Thunder"},       {"lightning-rainy", "Thunderstorms"}, {"windy-variant", "Windy"},
      {"exceptional", "Unusual weather"},
  };
  for (const auto &name : NAMES) {
    if (state == name.state) {
      return name.text;
    }
  }
  return display_state(state);
}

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

inline void paint(lv_obj_t *widget, uint32_t background, uint32_t text) {
  tab5_dashboard::style_bg_color(widget, lv_color_hex(background), LV_PART_MAIN);
  tab5_dashboard::style_text_color(widget, lv_color_hex(text), LV_PART_MAIN);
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

inline const char *contact(std::string_view state, const char *active, const char *inactive) {
  if (state == "on") {
    return active;
  }
  if (state == "off") {
    return inactive;
  }
  return "Unavailable";
}

}  // namespace tab5_dashboard
