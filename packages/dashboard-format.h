#pragma once

#include <cctype>
#include <cmath>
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
