#pragma once

#include <cctype>
#include <cmath>
#include <cstddef>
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

inline void set_text(std::initializer_list<lv_obj_t *> widgets, const char *text) {
  for (auto *widget : widgets) {
    lv_label_set_text(widget, text);
  }
}

inline void enable(std::initializer_list<lv_obj_t *> widgets, bool enabled) {
  for (auto *widget : widgets) {
    if (enabled) {
      lv_obj_remove_state(widget, LV_STATE_DISABLED);
    } else {
      lv_obj_add_state(widget, LV_STATE_DISABLED);
    }
  }
}

inline void paint(lv_obj_t *widget, uint32_t background, uint32_t text) {
  lv_obj_set_style_bg_color(widget, lv_color_hex(background), LV_PART_MAIN);
  lv_obj_set_style_text_color(widget, lv_color_hex(text), LV_PART_MAIN);
}

inline void check(lv_obj_t *widget, bool checked) { lv_obj_set_state(widget, LV_STATE_CHECKED, checked); }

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
