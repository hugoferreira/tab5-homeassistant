// The forecast from Home Assistant (the panel_forecast action): Home's summary line and the Forecast pane's twelve
// hours and week. What they show is forecast_logic (generated/logic/forecast_logic.h, shared with the Tab M8). The
// action, generated into dashboard-house.yaml from entities.FORECAST_FIELDS, reads its lists into s.f; this applies
// the result. bind_panes (dashboard-house.yaml) hands over the widgets at boot.
#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <string>

#include "esphome/core/helpers.h"
#include "lvgl.h"
#include "dashboard-format.h"
#include "dashboard-panes.h"
#include "forecast_logic.h"

namespace tab5_forecast {

using namespace esphome;
using namespace tab5_dashboard;
using tab5_layout::FORECAST_DAYS;
using tab5_layout::FORECAST_HOURS;
using tab5_layout::FORECAST_TRACK;

struct Hour {
  lv_obj_t *time, *icon, *temp, *bar, *rain;
};

struct Day {
  lv_obj_t *day, *icon, *rain, *low, *range, *high;
};

struct Widgets {
  lv_obj_t *home_line, *home_line_fs;  // Home's summary, on the hero and the screensaver
  lv_obj_t *summary, *rain, *daylight, *rain_caption, *updated, *now_marker;
};

struct State {
  bool bound{false};
  std::array<Hour, FORECAST_HOURS> hours{};
  std::array<Day, FORECAST_DAYS> days{};
  std::array<const lv_image_dsc_t *, forecast_logic::ICONS> icons{};  // in forecast_logic::ICON_NAMES order
  Widgets w{};
  forecast_logic::Forecast f;
};
inline State s;

static_assert(forecast_logic::HOURS == FORECAST_HOURS && forecast_logic::DAYS == FORECAST_DAYS &&
              forecast_logic::TRACK == FORECAST_TRACK, "forecast_logic's counts are the widgets'");

// How many entries the panel_forecast action's lists give: the shortest list's, at most `most`. ESPHome hands an
// action's lists over as its own vector type: any list with size() will do.
template<typename... Lists> int count(int most, const Lists &...lists) {
  return static_cast<int>(std::min({static_cast<size_t>(most), static_cast<size_t>(lists.size())...}));
}

// The panel_forecast action (entities.FORECAST_FIELDS; firmware.py writes it) reads Home Assistant's lists into s.f,
// then calls this with the time now (minutes after midnight, -1 before the clock is set) and the temperature now.
inline void apply(int now, float current) {
  if (!s.bound) return;
  auto &f = s.f;
  f.now = now;
  f.current = current;
  f.current_known = std::isfinite(current);
  forecast_logic::update(f);

  label_text(s.w.home_line, f.home_line.c_str());
  label_text(s.w.home_line_fs, f.home_line.c_str());
  label_text(s.w.summary, f.summary.c_str());
  label_text(s.w.rain, f.rain_chip.c_str());
  label_text(s.w.daylight, f.daylight.c_str());
  label_text(s.w.rain_caption, f.rain_caption.c_str());
  label_text(s.w.updated, f.updated.c_str());
  if (s.hours[0].time == nullptr) return;  // no Forecast pane in this home: Home's line only
  for (size_t i = 0; i < FORECAST_HOURS; i++) {
    const auto &w = s.hours[i];
    const auto &r = f.hour[i];
    label_text(w.time, r.time.c_str());
    image_src(w.icon, s.icons[r.icon]);
    label_text(w.temp, r.temp.c_str());
    lv_bar_set_value(w.bar, r.bar, LV_ANIM_OFF);
    label_text(w.rain, r.rain.c_str());
  }
  for (size_t i = 0; i < FORECAST_DAYS; i++) {
    const auto &w = s.days[i];
    const auto &r = f.day[i];
    label_text(w.day, r.day.c_str());
    image_src(w.icon, s.icons[r.icon]);
    label_text(w.rain, r.rain.c_str());
    label_text(w.low, r.low.c_str());
    label_text(w.high, r.high.c_str());
    lv_obj_set_pos(w.range, r.x, 0);
    lv_obj_set_width(w.range, r.width);
  }
  // Today's row marks the temperature now on the week's scale.
  if (f.marker_shown) lv_obj_set_x(s.w.now_marker, f.marker - lv_obj_get_width(s.w.now_marker) / 2);
  lv_obj_set_hidden(s.w.now_marker, !f.marker_shown);
}

}  // namespace tab5_forecast
