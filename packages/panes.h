// The device lists of the panes: power and plugs, presence, doors and windows, leaks, batteries and air
// quality. Which devices there are comes from house.yaml: the generated bind_panes script (dashboard-house.yaml)
// fills the lists at boot, and dashboard-state.yaml's scripts call these functions when a reading changes.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <iterator>
#include <string>
#include <vector>

#include "esphome/components/binary_sensor/binary_sensor.h"
#include "esphome/components/sensor/sensor.h"
#include "esphome/components/text_sensor/text_sensor.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"
#include "lvgl.h"
#include "dashboard-format.h"
#include "dashboard-panes.h"
#include "dashboard-theme.h"

namespace tab5_panes {

using namespace esphome;
using namespace tab5_dashboard;

// Floor-plan widgets may be missing (a home without a plan, or a sensor not drawn on it): every one is optional.
inline void hide(lv_obj_t *obj, bool hidden) {
  if (obj != nullptr) lv_obj_set_hidden(obj, hidden);
}

struct Plug {  // a row of the Power pane
  const char *key, *label, *noun;  // command key (plug_<key>_on), the row's name, the name inside a sentence
  bool locked;             // a double tap and a confirmation to switch
  sensor::Sensor *watts;
  lv_obj_t *chip, *icon, *name, *bar, *value;
  std::string state{"unknown"};  // the switch, from Home Assistant (panel_plugs) or the last tap
};

struct Presence {
  binary_sensor::BinarySensor *sensor;
  lv_obj_t *chip, *time;                                       // Doors & Alerts list
  lv_obj_t *tile, *glow1, *glow2, *badge, *person, *label;     // floor plan
  std::string since{};  // HH:MM of the last change, from Home Assistant (panel_contacts)
};

struct Contact {  // a door or window
  text_sensor::TextSensor *sensor;
  const char *banner;  // the Home banner while open, or nullptr
  lv_obj_t *chip;
  std::vector<lv_obj_t *> marks;  // its bars on the plan's walls
  lv_obj_t *leaf, *swing;         // a door drawn swinging open, or nullptr
};

struct Leak {
  text_sensor::TextSensor *sensor;
  const char *banner, *offline;  // Home banner on a leak, and while the sensor is offline
  lv_obj_t *chip, *marker, *drop;
};

struct Battery {
  sensor::Sensor *sensor;
  const char *banner;
  float low;  // %, at or below which it needs attention
  lv_obj_t *chip;
};

enum class Measure : uint8_t { PM25, CO2 };

struct Quality {  // an air-quality reading on an Air & Comfort card
  sensor::Sensor *sensor;
  Measure measure;
  lv_obj_t *chip;
};

// The main light, the purifier and the media player have one place each on the panes; the Status dialog's choices.
// Lists in the order of their steps and options (dashboard-panes.h).
struct Controls {
  std::vector<lv_obj_t *> light;   // every main-light control: enabled while the light reports on or off
  std::vector<lv_obj_t *> levels, tones;  // its brightness and white-tone presets
  std::vector<lv_obj_t *> fan;     // every purifier control
  std::vector<lv_obj_t *> speeds;  // its speed presets; fan_off: the Off button
  lv_obj_t *fan_off{nullptr};
  std::vector<lv_obj_t *> media;   // the media player's controls
  std::vector<lv_obj_t *> savers;  // the screensaver delays
  std::vector<std::pair<lv_obj_t *, lv_obj_t *>> themes;  // (button, icon)
};

// Widgets the hand-written YAML updates (dashboard-sources.yaml, dashboard-state.yaml); nullptr when the pane they
// are on is left out of house.yaml.
struct Labels {
  lv_obj_t *fc_condition{nullptr}, *fc_now{nullptr}, *fc_wind{nullptr}, *fc_humidity{nullptr}, *fc_updated{nullptr};
  lv_obj_t *air_fan_state{nullptr};
  lv_obj_t *tv_brightness{nullptr}, *tv_tone{nullptr}, *tv_group_state{nullptr}, *tv_group_toggle{nullptr};
  lv_obj_t *tv_media_state{nullptr};
};

struct Widgets {
  lv_obj_t *watts_total{nullptr};
  lv_obj_t *home_alert{nullptr}, *home_alert_bar{nullptr}, *alerts_count{nullptr};
  lv_obj_t *confirm{nullptr}, *confirm_title{nullptr}, *confirm_body{nullptr}, *confirm_ok{nullptr};
};

struct State {
  bool bound{false};  // set last by bind_panes: sensors publishing during setup arrive before the lists exist
  std::vector<Plug> plugs;
  std::vector<Presence> presence;
  std::vector<Contact> contacts;
  std::vector<Leak> leaks;
  std::vector<Battery> batteries;
  std::vector<Quality> quality;
  std::vector<lv_obj_t *> switches;  // the other lights' switches, disabled while Home Assistant is away
  std::vector<lv_obj_t *> links;     // each pane's connection pill
  Controls controls;
  Labels labels;
  Widgets w;
};
inline State s;

inline void enable_all(const std::vector<lv_obj_t *> &widgets, bool enabled) {
  for (auto *widget : widgets) {
    if (widget == nullptr) continue;
    if (enabled) lv_obj_remove_state(widget, LV_STATE_DISABLED);
    else lv_obj_add_state(widget, LV_STATE_DISABLED);
  }
}

// Checks the preset nearest `value` (none when it isn't a number).
template<size_t N> void check_nearest(const std::vector<lv_obj_t *> &buttons, const float (&steps)[N], float value) {
  const int chosen = std::isfinite(value) ? nearest(value, steps) : -1;
  for (size_t i = 0; i < buttons.size() && i < N; i++) check(buttons[i], static_cast<int>(i) == chosen);
}

// Home Assistant went away: every control waits for it to report its entity again.
inline void disable_switches() {
  enable_all(s.switches, false);
  enable_all(s.controls.light, false);
  enable_all(s.controls.fan, false);
  enable_all(s.controls.media, false);
}

// The purifier's state and speed (%): the Off button, or the speed preset nearest the speed.
inline void show_fan(const std::string &state, float speed) {
  check(s.controls.fan_off, state == "off");
  check_nearest(s.controls.speeds, tab5_layout::FAN_SPEEDS, state == "on" ? speed : NAN);
}

// The Status dialog's screensaver and theme buttons follow the selects.
inline void show_choices(const std::string &saver, const std::string &theme) {
  for (size_t i = 0; i < s.controls.savers.size() && i < std::size(tab5_layout::SCREENSAVER); i++)
    check(s.controls.savers[i], saver == tab5_layout::SCREENSAVER[i]);
  for (size_t i = 0; i < s.controls.themes.size() && i < std::size(tab5_layout::THEMES); i++) {
    const bool chosen = theme == tab5_layout::THEMES[i];
    check(s.controls.themes[i].first, chosen);
    style_image_recolor(s.controls.themes[i].second, lv_color_hex(chosen ? 0xFFFEFA : c(INK)));
  }
}

// ------------------------------------------------------------------ Power

inline void update_power() {
  if (!s.bound) return;
  float total = 0, peak = 0;
  bool any = false;
  for (const auto &plug : s.plugs) {
    const float watts = plug.watts->state;
    if (std::isfinite(watts)) {
      total += watts;
      peak = std::max(peak, watts);
      any = true;
    }
  }
  for (const auto &plug : s.plugs) {
    const float watts = plug.watts->state;
    const bool off = plug.state == "off";
    const bool known = std::isfinite(watts);
    const bool active = !off && known && watts >= 0.5f;
    tab5_dashboard::label_text(plug.value, off ? "Off" : known ? str_sprintf("%.0f W", watts).c_str() : "--");
    if (plug.bar != nullptr) lv_bar_set_value(plug.bar, active && peak > 0 ? std::lround(watts * 100 / peak) : 0, LV_ANIM_OFF);
    const auto ink = lv_color_hex(c(active ? INK : MUTED));
    tab5_dashboard::style_text_color(plug.value, ink, LV_PART_MAIN);
    tab5_dashboard::style_text_color(plug.name, ink, LV_PART_MAIN);
    tab5_dashboard::style_bg_color(plug.chip, lv_color_hex(c(active ? WARM_CHIP : NEUTRAL)), LV_PART_MAIN);
    tab5_dashboard::style_image_recolor(plug.icon, lv_color_hex(c(active ? WARM_INK : MUTED)), LV_PART_MAIN);
  }
  tab5_dashboard::label_text(s.w.watts_total, any ? str_sprintf("%.0f W", total).c_str() : "--");
}

// Switch states from Home Assistant, in row order.
inline void set_plug_states(const std::vector<std::string> &states) {
  for (size_t i = 0; i < s.plugs.size(); i++) {
    s.plugs[i].state = i < states.size() ? states[i] : std::string("unknown");
  }
}

// Flips a plug at once and returns the command for Home Assistant, or "" when its state is not known.
inline std::string toggle_plug(int index) {
  if (!s.bound || index < 0 || index >= static_cast<int>(s.plugs.size())) return "";
  auto &plug = s.plugs[index];
  if (plug.state != "on" && plug.state != "off") {
    ESP_LOGW("plugs", "Plug %s state is %s; ignoring the tap", plug.key, plug.state.c_str());
    return "";
  }
  const bool turn_on = plug.state == "off";
  plug.state = turn_on ? "on" : "off";
  update_power();
  return std::string("plug_") + plug.key + (turn_on ? "_on" : "_off");
}

enum class Tap : uint8_t { NONE, TOGGLE, HINT, CONFIRM };

// A tap on a row's icon. A locked plug shows a hint on a single tap and asks to confirm on a double tap;
// the others switch on a single tap.
inline Tap tap_plug(int index, bool double_tap) {
  if (!s.bound || index < 0 || index >= static_cast<int>(s.plugs.size())) return Tap::NONE;
  const auto &plug = s.plugs[index];
  if (!plug.locked) return double_tap ? Tap::NONE : Tap::TOGGLE;
  if (!double_tap) return Tap::HINT;
  if (plug.state != "on" && plug.state != "off") {
    ESP_LOGW("plugs", "Plug %s state is %s; not asking to switch it", plug.key, plug.state.c_str());
    return Tap::NONE;
  }
  const bool on = plug.state == "on";
  tab5_dashboard::label_text(s.w.confirm_title, str_sprintf("Turn %s the %s?", on ? "off" : "on", plug.noun).c_str());
  tab5_dashboard::label_text(s.w.confirm_body,
                    (on ? str_sprintf("The %s plug is locked. Turning it off cuts power to everything plugged into it.",
                                      plug.noun)
                        : str_sprintf("The %s plug is off. Turning it on powers everything plugged into it.", plug.noun))
                        .c_str());
  tab5_dashboard::label_text(s.w.confirm_ok, on ? "Turn off" : "Turn on");
  tab5_dashboard::style_text_color(s.w.confirm_ok, lv_color_hex(c(on ? ALERT_INK : INK)), LV_PART_MAIN);
  lv_obj_set_hidden(s.w.confirm, false);
  return Tap::CONFIRM;
}

// ------------------------------------------------------------------ Presence

inline void set_since(size_t index, const std::string &since) {
  if (s.bound && index < s.presence.size()) s.presence[index].since = since;
}

template<typename Time> void refresh_presence(const Time &now) {
  if (!s.bound) return;
  for (const auto &room : s.presence) {
    const bool known = room.sensor->has_state();
    const bool occupied = known && room.sensor->state;
    // Minutes since the last change, when Home Assistant sent it as HH:MM (a change today when it was sent; an
    // earlier time of day than now means it was sent before midnight).
    std::string duration;
    int hour = 0, minute = 0;
    if (now.is_valid() && room.since.size() == 5 && sscanf(room.since.c_str(), "%d:%d", &hour, &minute) == 2) {
      int minutes = now.hour * 60 + now.minute - (hour * 60 + minute);
      if (minutes < 0) minutes += 24 * 60;
      duration = minutes < 60 ? str_sprintf(" · %d min", minutes) : str_sprintf(" · %d h", minutes / 60);
    }
    const char *word = !known ? "Unavailable" : occupied ? "Occupied" : "Clear";
    if (room.label != nullptr) {
      tab5_dashboard::label_text(room.label, (std::string(word) + (known ? duration : std::string())).c_str());
      tab5_dashboard::style_text_color(room.label, lv_color_hex(c(occupied ? ACCENT_INK : MUTED)), LV_PART_MAIN);
    }
    if (room.tile != nullptr) {
      tab5_dashboard::style_bg_color(room.tile, lv_color_hex(c(occupied ? OCCUPIED : ROOM)), LV_PART_MAIN);
      tab5_dashboard::style_border_color(room.tile, lv_color_hex(c(ACCENT)), LV_PART_MAIN);
      tab5_dashboard::style_border_width(room.tile, occupied ? 2 : 0, LV_PART_MAIN);
    }
    hide(room.glow1, !occupied);
    hide(room.glow2, !occupied);
    if (room.badge != nullptr) {
      tab5_dashboard::style_border_color(room.badge, lv_color_hex(c(occupied ? ACCENT : DOT)), LV_PART_MAIN);
      tab5_dashboard::style_bg_opa(room.badge, occupied ? LV_OPA_COVER : LV_OPA_TRANSP, LV_PART_MAIN);
    }
    if (room.person != nullptr) {
      tab5_dashboard::style_image_recolor(room.person, lv_color_hex(c(occupied ? ACCENT_INK : DOT)), LV_PART_MAIN);
    }
    tab5_dashboard::label_text(room.chip, word);
    if (occupied) {
      paint(room.chip, c(ACCENT), 0xFFFEFA);
    } else {
      paint(room.chip, c(NEUTRAL), c(MUTED));
    }
    const std::string when = room.since.empty() ? std::string("--") : occupied ? "since " + room.since : room.since;
    tab5_dashboard::label_text(room.time, when.c_str());
  }
}

// ------------------------------------------------------------------ Doors, windows, leaks, batteries

// The Home banner (the most pressing problem first), the Doors & Alerts chips and plan markers, and the count
// of what needs attention.
inline void refresh_alert() {
  if (!s.bound) return;
  const char *alert = nullptr;
  for (const auto &leak : s.leaks)
    if (alert == nullptr && leak.sensor->state == "on") alert = leak.banner;
  for (const auto &contact : s.contacts)
    if (alert == nullptr && contact.banner != nullptr && contact.sensor->state == "on") alert = contact.banner;
  for (const auto &battery : s.batteries)
    if (alert == nullptr && std::isfinite(battery.sensor->state) && battery.sensor->state <= battery.low)
      alert = battery.banner;
  for (const auto &leak : s.leaks)
    if (alert == nullptr && !leak.sensor->state.empty() && !available(leak.sensor->state)) alert = leak.offline;
  if (alert != nullptr) {
    tab5_dashboard::label_text(s.w.home_alert, alert);
  }
  hide(s.w.home_alert_bar, alert == nullptr);

  int attention = 0;
  // Doors and windows: closed shows on the wall; an open door swings its leaf into the room.
  for (const auto &contact : s.contacts) {
    const auto &state = contact.sensor->state;
    const bool open = state == "on";
    Shade mark = DOT;
    if (open) {
      paint(contact.chip, c(OPEN_CHIP), c(OPEN_INK));
      mark = OPEN;
      attention++;
    } else if (state == "off") {
      paint(contact.chip, c(SAGE), c(ACCENT_INK));
      mark = ACCENT;
    } else {
      paint(contact.chip, c(NEUTRAL), c(MUTED));
    }
    tab5_dashboard::label_text(contact.chip, tab5_dashboard::contact(state, "Open", "Closed"));
    const bool swung = open && contact.leaf != nullptr;
    for (auto *marker : contact.marks) {
      tab5_dashboard::style_bg_color(marker, lv_color_hex(c(mark)), LV_PART_MAIN);
      hide(marker, swung);
    }
    if (contact.leaf != nullptr) {
      lv_obj_set_hidden(contact.leaf, !swung);
      lv_obj_set_hidden(contact.swing, !swung);
      tab5_dashboard::style_bg_color(contact.leaf, lv_color_hex(c(OPEN)), LV_PART_MAIN);
      tab5_dashboard::style_arc_color(contact.swing, lv_color_hex(c(OPEN)), LV_PART_MAIN);
    }
  }
  // Leak sensors: a leak and an offline sensor are different problems, with different words and colours.
  for (const auto &leak : s.leaks) {
    const auto &state = leak.sensor->state;
    Shade fill = NEUTRAL, border = DOT, ink = DOT;
    if (state == "off") {
      tab5_dashboard::label_text(leak.chip, "Dry");
      paint(leak.chip, c(SAGE), c(ACCENT_INK));
      fill = SAGE;
      border = ink = ACCENT_INK;
    } else if (state == "on") {
      tab5_dashboard::label_text(leak.chip, "Leak");
      paint(leak.chip, c(ALERT_INK), c(SURFACE));
      fill = ALERT;
      border = ink = ALERT_INK;
      attention++;
    } else if (!state.empty()) {
      tab5_dashboard::label_text(leak.chip, "Offline");
      paint(leak.chip, c(NEUTRAL), c(MUTED));
      attention++;
    } else {
      paint(leak.chip, c(NEUTRAL), c(MUTED));
    }
    if (leak.marker != nullptr) {
      tab5_dashboard::style_bg_color(leak.marker, lv_color_hex(c(fill)), LV_PART_MAIN);
      tab5_dashboard::style_border_color(leak.marker, lv_color_hex(c(border)), LV_PART_MAIN);
      tab5_dashboard::style_image_recolor(leak.drop, lv_color_hex(c(ink)), LV_PART_MAIN);
    }
  }
  for (const auto &battery : s.batteries) {
    const float level = battery.sensor->state;
    tab5_dashboard::label_text(battery.chip, std::isfinite(level) ? str_sprintf("%.0f %%", level).c_str() : "Unavailable");
    if (std::isfinite(level) && level <= battery.low) {
      paint(battery.chip, c(ALERT), c(ALERT_INK));
      attention++;
    } else {
      paint(battery.chip, c(NEUTRAL), c(std::isfinite(level) ? INK : MUTED));
    }
  }
  if (attention > 0) {
    tab5_dashboard::label_text(s.w.alerts_count, attention == 1 ? "1 needs attention"
                                                       : str_sprintf("%d need attention", attention).c_str());
  }
  hide(s.w.alerts_count, attention == 0);
}

// ------------------------------------------------------------------ Air quality

// PM2.5 against the US EPA 2024 AQI breakpoints, CO2 against common indoor guidance.
inline void update_levels() {
  if (!s.bound) return;
  auto level = [](lv_obj_t *chip, const char *text, Shade background, Shade ink) {
    tab5_dashboard::label_text(chip, text);
    paint(chip, c(background), c(ink));
  };
  for (const auto &q : s.quality) {
    const float x = q.sensor->state;
    if (!std::isfinite(x)) {
      level(q.chip, "--", NEUTRAL, MUTED);
    } else if (q.measure == Measure::PM25) {
      if (x <= 9.0f) level(q.chip, "Clean", SAGE, ACCENT_INK);
      else if (x <= 35.4f) level(q.chip, "Moderate", WARM_CHIP, WARM_INK);
      else level(q.chip, "Poor", OPEN_CHIP, OPEN_INK);
    } else {
      if (x < 800) level(q.chip, "Good", SAGE, ACCENT_INK);
      else if (x < 1000) level(q.chip, "Fair", WARM_CHIP, WARM_INK);
      else level(q.chip, x < 1500 ? "Stuffy" : "Poor", OPEN_CHIP, OPEN_INK);
    }
  }
}

// ------------------------------------------------------------------ for Yoshi (scene.yaml)

inline bool anyone_home() {
  return s.bound && std::any_of(s.presence.begin(), s.presence.end(), [](const Presence &p) { return p.sensor->state; });
}

inline bool any_leak() {
  return s.bound && std::any_of(s.leaks.begin(), s.leaks.end(), [](const Leak &l) { return l.sensor->state == "on"; });
}

// A door or window that raises the Home banner is open.
inline bool watched_open() {
  return s.bound && std::any_of(s.contacts.begin(), s.contacts.end(), [](const Contact &c) {
           return c.banner != nullptr && c.sensor->state == "on";
         });
}

}  // namespace tab5_panes
