// The device lists of the panes: power and plugs, presence, doors and windows, leaks, batteries and air
// quality. Which devices there are comes from house.yaml: the generated bind_panes script (dashboard-house.yaml)
// fills the lists at boot, and dashboard-state.yaml's scripts call these functions when a reading changes.
#pragma once

#include <array>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

#include "esphome/components/binary_sensor/binary_sensor.h"
#include "esphome/components/number/number.h"
#include "esphome/components/select/select.h"
#include "esphome/components/switch/switch.h"
#include "esphome/components/sensor/sensor.h"
#include "esphome/components/text_sensor/text_sensor.h"
#include "esphome/core/helpers.h"
#include "esphome/core/time.h"
#include "esphome/core/log.h"
#include "lvgl.h"
#include "dashboard-format.h"
#include "dashboard-panes.h"
#include "dashboard-theme.h"
#include "alerts_logic.h"
#include "comfort_logic.h"
#include "power_logic.h"
#include "panel_logic.h"
#include "controls_logic.h"

namespace tab5_panes {

using namespace esphome;
using namespace tab5_dashboard;

// Floor-plan widgets may be missing (a home without a plan, or a sensor not drawn on it): every one is optional.
inline void hide(lv_obj_t *obj, bool hidden) {
  if (obj != nullptr) lv_obj_set_hidden(obj, hidden);
}

struct Plug {  // a row of the Power pane, in power_logic's order
  const char *label;  // the row's name
  sensor::Sensor *watts;
  lv_obj_t *chip, *icon, *name, *bar, *value;
};

struct Presence {
  binary_sensor::BinarySensor *sensor;
  lv_obj_t *chip, *time;                                       // Doors & Alerts list
  lv_obj_t *tile, *glow1, *glow2, *badge, *person, *label;     // floor plan
};

struct Contact {  // a door or window
  text_sensor::TextSensor *sensor;
  lv_obj_t *chip;
  std::vector<lv_obj_t *> marks;  // its bars on the plan's walls
  lv_obj_t *leaf, *swing;         // a door drawn swinging open, or nullptr
  lv_obj_t *time;                 // when it last changed
};

struct Leak {
  text_sensor::TextSensor *sensor;
  lv_obj_t *chip, *marker, *drop;
};

struct Battery {
  sensor::Sensor *sensor;
  lv_obj_t *chip;
};

struct Quality {  // an air-quality reading on an Air & Comfort card
  sensor::Sensor *sensor;
  int measure;  // comfort_logic's
  lv_obj_t *reading, *chip;
};

struct AirHistory {  // a room's air quality over the last 24 hours, under its card (panel_air)
  int measure;  // comfort_logic's
  lv_obj_t *peak;
  std::array<lv_obj_t *, comfort_logic::HOURS> bars;
  std::array<lv_obj_t *, comfort_logic::TICKS> ticks;
};

// The main light, the purifier and the media player have one place each on the panes; the Status dialog's choices.
// Lists in the order of their steps and options (dashboard-panes.h).
struct Controls {
  std::vector<lv_obj_t *> light;   // every main-light control: enabled while the light reports on or off
  std::vector<lv_obj_t *> levels, tones;  // its brightness and white-tone presets
  std::vector<lv_obj_t *> fan;     // every purifier control
  std::vector<lv_obj_t *> speeds;  // its speed presets; fan_off: the Off button
  lv_obj_t *fan_off{nullptr};
  lv_obj_t *fan_icon{nullptr};      // Home's purifier icon, an animimg: spins while it runs (controls_logic.fan_spins)
  const void *fan_rest{nullptr};    // ... and its first frame, which it rests on
  bool fan_spinning{false};
  std::vector<lv_obj_t *> media;   // the media player's controls
  std::vector<lv_obj_t *> savers;  // the screensaver delays
  std::vector<std::pair<lv_obj_t *, lv_obj_t *>> themes;  // (button, icon)
  struct Level { number::Number *setting; lv_obj_t *slider, *value; };
  std::array<Level, panel_logic::BRIGHTNESS_LEVELS> brightness{};  // panel_logic's levels, in its order
  std::vector<std::pair<switch_::Switch *, lv_obj_t *>> status_switches;  // (setting, the Status dialog's switch)
  select::Select *photo_interval{nullptr};  // the photo screensaver's interval and its buttons, with house.yaml photos
  std::vector<lv_obj_t *> photo_every;
};

// Widgets the hand-written YAML updates (dashboard-sources.yaml, dashboard-state.yaml); nullptr when the pane they
// are on is left out of house.yaml.
struct Labels {
  lv_obj_t *fc_condition{nullptr}, *fc_now{nullptr}, *fc_humidity{nullptr}, *fc_updated{nullptr};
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
  std::vector<AirHistory> histories;
  std::vector<lv_obj_t *> switches;  // the other lights' switches, disabled while Home Assistant is away
  std::vector<lv_obj_t *> links;     // each pane's connection pill
  Controls controls;
  Labels labels;
  Widgets w;
  alerts_logic::Alerts alerts;  // the alerts' readings, and what alerts_logic last worked out (house.yaml's order)
  power_logic::Power power;     // the plugs' readings (their switches from Home Assistant or the last tap), likewise
  // When each contact and presence sensor last changed, from Home Assistant (panel_contacts): seconds since 1970,
  // 0 unknown. Read into alerts_logic's Change on each refresh, by the clock's time zone then.
  std::array<int32_t, alerts_logic::CONTACTS> contact_changed{};
  std::array<int32_t, alerts_logic::PRESENCE> presence_changed{};
};
inline State s;

inline void enable_all(const std::vector<lv_obj_t *> &widgets, bool enabled) {
  for (auto *widget : widgets) {
    if (widget == nullptr) continue;
    if (enabled) lv_obj_remove_state(widget, LV_STATE_DISABLED);
    else lv_obj_add_state(widget, LV_STATE_DISABLED);
  }
}

// Checks preset `chosen` of a row (controls_logic's index; NONE: none).
inline void check_preset(const std::vector<lv_obj_t *> &buttons, int chosen) {
  for (size_t i = 0; i < buttons.size(); i++) check(buttons[i], static_cast<int>(i) == chosen);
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
  auto &c = s.controls;
  const bool spins = controls_logic::fan_spins(state);
  if (c.fan_icon != nullptr && spins != c.fan_spinning) {
    c.fan_spinning = spins;
    if (spins) {
      lv_animimg_set_repeat_count(c.fan_icon, LV_ANIM_REPEAT_INFINITE);
      lv_animimg_start(c.fan_icon);
    } else {
      lv_anim_delete(c.fan_icon, nullptr);
      lv_image_set_src(c.fan_icon, c.fan_rest);
    }
  }
  check(s.controls.fan_off, controls_logic::fan_off(state));
  check_preset(s.controls.speeds, controls_logic::speed(state, speed, std::isfinite(speed)));
}

// The Status dialog follows the settings: its sliders and values, the screensaver and theme buttons, the switches.
inline void show_status(std::string_view saver, std::string_view theme) {
  if (!s.bound) return;
  for (const auto &level : s.controls.brightness) {
    if (!level.setting->has_state()) continue;
    lv_slider_set_value(level.slider, std::lround(level.setting->state), LV_ANIM_OFF);
    label_text(level.value, text_logic::level(static_cast<int>(std::lround(level.setting->state))).c_str());
  }
  const int saver_index = panel_logic::screensaver_of(saver), theme_index = panel_logic::theme_of(theme);
  for (size_t i = 0; i < s.controls.savers.size(); i++) check(s.controls.savers[i], static_cast<int>(i) == saver_index);
  for (size_t i = 0; i < s.controls.themes.size(); i++) {
    const bool chosen = static_cast<int>(i) == theme_index;
    check(s.controls.themes[i].first, chosen);
    recolor(s.controls.themes[i].second, chosen ? theme_logic::WHITE : theme_logic::INK);
  }
  for (const auto &[setting, widget] : s.controls.status_switches) check(widget, setting->state);
  if (s.controls.photo_interval != nullptr) {
    const auto chosen = s.controls.photo_interval->active_index();
    for (size_t i = 0; i < s.controls.photo_every.size(); i++) check(s.controls.photo_every[i], chosen && *chosen == i);
  }
}

// The brightness setting for panel_logic's level `level`.
inline number::Number *brightness(int level) {
  return s.bound && level >= 0 && level < panel_logic::BRIGHTNESS_LEVELS ? s.controls.brightness[level].setting : nullptr;
}

// ------------------------------------------------------------------ Power
//
// What each row shows and what a tap does is power_logic (tools/logic/power_logic.py, shared with the Tab M8).

inline void update_power() {
  if (!s.bound) return;
  for (size_t i = 0; i < s.plugs.size(); i++) {
    s.power.plugs[i].known = std::isfinite(s.plugs[i].watts->state);
    s.power.plugs[i].watts = s.plugs[i].watts->state;
  }
  power_logic::update(s.power);
  for (size_t i = 0; i < s.plugs.size(); i++) {
    const auto &plug = s.plugs[i];
    const auto &d = s.power.plugs[i];
    tab5_dashboard::label_text(plug.value, d.value.c_str());
    if (plug.bar != nullptr) lv_bar_set_value(plug.bar, d.bar, LV_ANIM_OFF);
    ink(plug.value, d.ink);
    ink(plug.name, d.ink);
    background(plug.chip, d.chip);
    recolor(plug.icon, d.icon);
  }
  tab5_dashboard::label_text(s.w.watts_total, s.power.total.c_str());
}

// Switches and their states from Home Assistant, in row order: plugs on one relay switch together.
inline void set_plug_states(const std::vector<std::string> &switches, const std::vector<std::string> &states) {
  for (size_t i = 0; i < s.plugs.size(); i++) {
    s.power.plugs[i].relay = i < switches.size() ? switches[i] : std::string();
    s.power.plugs[i].state = i < states.size() ? states[i] : std::string();
  }
}

// Flips a plug at once and returns the command for Home Assistant, or "" when its state is not known.
inline std::string toggle_plug(int index) {
  if (!s.bound) return "";
  const auto command = power_logic::toggle(s.power, index);
  if (command.empty()) ESP_LOGW("plugs", "Plug %d state is not known; ignoring the tap", index);
  else update_power();
  return command;
}

enum class Tap : uint8_t { NONE, TOGGLE, HINT, CONFIRM };

// A tap on a row's icon. A locked plug, or one on its relay, shows a hint on a single tap and asks to confirm on a
// double tap; the others switch on a single tap.
inline Tap tap_plug(int index, bool double_tap) {
  if (!s.bound || index < 0 || index >= power_logic::PLUGS) return Tap::NONE;
  switch (power_logic::tap(s.power, index, double_tap)) {
    case power_logic::SWITCH: return Tap::TOGGLE;
    case power_logic::HINT: return Tap::HINT;
    case power_logic::CONFIRM: break;
    default: return Tap::NONE;
  }
  tab5_dashboard::label_text(s.w.confirm_title, s.power.title.c_str());
  tab5_dashboard::label_text(s.w.confirm_body, s.power.body.c_str());
  tab5_dashboard::label_text(s.w.confirm_ok, s.power.ok.c_str());
  ink(s.w.confirm_ok, s.power.ok_ink);
  lv_obj_set_hidden(s.w.confirm, false);
  return Tap::CONFIRM;
}

// ------------------------------------------------------------------ Presence, doors, windows, leaks, batteries
//
// What each shows is alerts_logic (tools/logic/alerts_logic.py, shared with the Tab M8): these hand it the readings
// and apply its words and colours.

// When a door, window or presence sensor last changed (panel_contacts): Home Assistant's time, seconds since 1970.
inline void set_since(size_t index, int32_t stamp) {
  if (s.bound && index < s.presence_changed.size()) s.presence_changed[index] = stamp;
}

inline void set_changed(size_t index, int32_t stamp) {
  if (s.bound && index < s.contact_changed.size()) s.contact_changed[index] = stamp;
}

// A time as alerts_logic counts it: the local day, the minute of the day, the date.
template<typename Time> void set_change(alerts_logic::Change &change, const Time &t) {
  change.day = t.is_valid() ? days_from_civil(t.year, t.month, t.day_of_month) : -1;
  change.minute = t.hour * 60 + t.minute;
  change.mday = t.day_of_month;
  change.month = t.month;
}

// The time now and when each sensor last changed, for alerts_logic.
template<typename Time> void read_times(const Time &now) {
  s.alerts.today = now.is_valid() ? days_from_civil(now.year, now.month, now.day_of_month) : -1;
  s.alerts.minute = now.hour * 60 + now.minute;
  for (size_t i = 0; i < s.contacts.size() && i < s.contact_changed.size(); i++) {
    if (s.contact_changed[i] > 0) set_change(s.alerts.contacts[i].changed, ESPTime::from_epoch_local(s.contact_changed[i]));
    else s.alerts.contacts[i].changed.day = -1;
  }
  for (size_t i = 0; i < s.presence.size() && i < s.presence_changed.size(); i++) {
    if (s.presence_changed[i] > 0) set_change(s.alerts.presence[i].changed, ESPTime::from_epoch_local(s.presence_changed[i]));
    else s.alerts.presence[i].changed.day = -1;
  }
}

inline void read_readings() {
  for (size_t i = 0; i < s.contacts.size(); i++) s.alerts.contacts[i].state = s.contacts[i].sensor->state;
  for (size_t i = 0; i < s.leaks.size(); i++) s.alerts.leaks[i].state = s.leaks[i].sensor->state;
  for (size_t i = 0; i < s.batteries.size(); i++) {
    s.alerts.batteries[i].known = std::isfinite(s.batteries[i].sensor->state);
    s.alerts.batteries[i].level = s.batteries[i].sensor->state;
  }
  for (size_t i = 0; i < s.presence.size(); i++) {
    s.alerts.presence[i].known = s.presence[i].sensor->has_state();
    s.alerts.presence[i].on = s.presence[i].sensor->state;
  }
}

// Presence, doors and windows, leaks and batteries, from one run of alerts_logic: the Doors & Alerts chips and plan
// markers, when each sensor last changed ("08:15", "3 Dec", "Occupied · 12 min"), the Home banner (the most pressing
// problem first) and the count of what needs attention. Called on each reading and each minute, so the times follow
// the clock past midnight.
template<typename Time> void refresh_alerts(const Time &now) {
  if (!s.bound) return;
  read_readings();
  read_times(now);
  alerts_logic::update(s.alerts);
  const auto &a = s.alerts;
  for (size_t i = 0; i < s.presence.size(); i++) {
    const auto &room = s.presence[i];
    const auto &d = a.presence[i];
    if (room.label != nullptr) {
      tab5_dashboard::label_text(room.label, d.label.c_str());
      ink(room.label, d.label_ink);
    }
    if (room.tile != nullptr) {
      background(room.tile, d.tile);
      border(room.tile, d.tile_edge);
      tab5_dashboard::style_border_width(room.tile, d.tile_border, LV_PART_MAIN);
    }
    hide(room.glow1, !d.glow);
    hide(room.glow2, !d.glow);
    if (room.badge != nullptr) {
      border(room.badge, d.badge_border);
      fill(room.badge, d.badge_fill);
    }
    recolor(room.person, d.person_ink);
    tab5_dashboard::label_text(room.chip, d.text.c_str());
    paint(room.chip, d.fill, d.ink);
    tab5_dashboard::label_text(room.time, d.when.c_str());
  }
  if (!a.banner.empty()) tab5_dashboard::label_text(s.w.home_alert, a.banner.c_str());
  hide(s.w.home_alert_bar, a.banner.empty());
  for (size_t i = 0; i < s.contacts.size(); i++) {
    const auto &contact = s.contacts[i];
    const auto &d = a.contacts[i];
    tab5_dashboard::label_text(contact.chip, d.text.c_str());
    paint(contact.chip, d.fill, d.ink);
    tab5_dashboard::label_text(contact.time, d.when.c_str());
    const bool swung = d.open && contact.leaf != nullptr;
    for (auto *marker : contact.marks) {
      background(marker, d.mark);
      hide(marker, swung);
    }
    if (contact.leaf != nullptr) {
      lv_obj_set_hidden(contact.leaf, !swung);
      lv_obj_set_hidden(contact.swing, !swung);
      background(contact.leaf, d.leaf);
      tab5_dashboard::style_arc_color(contact.swing, lv_color_hex(shade(d.leaf)), LV_PART_MAIN);
    }
  }
  for (size_t i = 0; i < s.leaks.size(); i++) {
    const auto &leak = s.leaks[i];
    const auto &d = a.leaks[i];
    tab5_dashboard::label_text(leak.chip, d.text.c_str());
    paint(leak.chip, d.fill, d.ink);
    if (leak.marker != nullptr) {
      background(leak.marker, d.marker);
      border(leak.marker, d.marker_ink);
      recolor(leak.drop, d.marker_ink);
    }
  }
  for (size_t i = 0; i < s.batteries.size(); i++) {
    tab5_dashboard::label_text(s.batteries[i].chip, a.batteries[i].text.c_str());
    paint(s.batteries[i].chip, a.batteries[i].fill, a.batteries[i].ink);
  }
  if (a.count > 0) tab5_dashboard::label_text(s.w.alerts_count, a.count_text.c_str());
  hide(s.w.alerts_count, a.count == 0);
}

// ------------------------------------------------------------------ Air quality

// The reading and its grade: comfort_logic, shared with the Tab M8.
inline void update_levels() {
  if (!s.bound) return;
  comfort_logic::Air air;
  for (const auto &q : s.quality) {
    air.measure = q.measure;
    air.value = q.sensor->state;
    air.known = std::isfinite(air.value);
    comfort_logic::grade(air);
    tab5_dashboard::label_text(q.reading, air.reading.c_str());
    tab5_dashboard::label_text(q.chip, air.word.c_str());
    paint(q.chip, air.fill, air.ink);
  }
}

// A room's hourly means over the last 24 hours (panel_air), oldest first: comfort_logic.history draws them.
template<typename Values, typename Known> void apply_air_history(size_t room, const Values &values,
                                                                  const Known &known, int first) {
  if (!s.bound || room >= s.histories.size()) return;
  const auto &w = s.histories[room];
  comfort_logic::History h;
  h.measure = w.measure;
  h.first = first;
  for (int i = 0; i < comfort_logic::HOURS; i++) {
    h.known[i] = i < static_cast<int>(known.size()) && known[i] && i < static_cast<int>(values.size());
    h.value[i] = h.known[i] ? values[i] : 0.0f;
  }
  comfort_logic::history(h);
  for (int i = 0; i < comfort_logic::HOURS; i++) lv_bar_set_value(w.bars[i], h.bar[i], LV_ANIM_OFF);
  for (int k = 0; k < comfort_logic::TICKS; k++) tab5_dashboard::label_text(w.ticks[k], h.tick[k].c_str());
  tab5_dashboard::label_text(w.peak, h.peak.c_str());
}

// ------------------------------------------------------------------ for Yoshi (scene.yaml)

inline bool anyone_home() {
  if (!s.bound) return false;
  read_readings();
  return alerts_logic::someone_home(s.alerts);
}

inline bool any_leak() {
  if (!s.bound) return false;
  read_readings();
  return alerts_logic::leaking(s.alerts);
}

// A door or window that raises the Home banner is open.
inline bool watched_open() {
  if (!s.bound) return false;
  read_readings();
  return alerts_logic::watched_open(s.alerts);
}

}  // namespace tab5_panes
