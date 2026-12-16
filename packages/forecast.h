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
  lv_obj_t *summary, *rain, *rain_caption, *updated, *now_marker;
};

// The wind's compass and the sun's arc (forecast_logic.dial and sun). A line's points must outlive it: they are here.
struct Wind {
  lv_obj_t *speed, *unit, *below, *dot, *tail, *shaft, *head, *dial;
};
struct Sun {
  lv_obj_t *title, *time, *other, *band, *curve, *day, *horizon, *dot;
};
struct Points {
  lv_point_precise_t tail[2], shaft[2], head[3], curve[forecast_logic::SUN_POINTS], day[forecast_logic::SUN_DAY_POINTS];
};

struct State {
  bool bound{false};
  std::array<Hour, FORECAST_HOURS> hours{};
  std::array<Day, FORECAST_DAYS> days{};
  std::array<const lv_image_dsc_t *, forecast_logic::ICONS> icons{};  // in forecast_logic::ICON_NAMES order
  Widgets w{};
  Wind wind{};
  Sun sun{};
  Points points{};
  forecast_logic::Forecast f;
  forecast_logic::Dial dial;
  forecast_logic::Sun arc;
};
inline State s;

static_assert(forecast_logic::HOURS == FORECAST_HOURS && forecast_logic::DAYS == FORECAST_DAYS &&
              forecast_logic::TRACK == FORECAST_TRACK, "forecast_logic's counts are the widgets'");

// How many entries the panel_forecast action's lists give: the shortest list's, at most `most`. ESPHome hands an
// action's lists over as its own vector type: any list with size() will do.
template<typename... Lists> int count(int most, const Lists &...lists) {
  return static_cast<int>(std::min({static_cast<size_t>(most), static_cast<size_t>(lists.size())...}));
}

template<size_t N> void set_line(lv_obj_t *line, lv_point_precise_t (&points)[N], const int *xy) {
  for (size_t i = 0; i < N; i++) points[i] = {static_cast<lv_value_precise_t>(xy[2 * i]), static_cast<lv_value_precise_t>(xy[2 * i + 1])};
  lv_line_set_points(line, points, N);
}

// The wind now (dashboard-sources.yaml's update_wind): the compass's needle and words.
inline void apply_wind(float speed, const std::string &unit, float bearing, float gust) {
  if (!s.bound || s.wind.speed == nullptr) return;
  auto &d = s.dial;
  lv_obj_update_layout(s.wind.dial);  // its size: 0 until LVGL has laid it out (at boot, the wind comes first)
  forecast_logic::dial(d, speed, std::isfinite(speed), unit, bearing, std::isfinite(bearing), gust, std::isfinite(gust),
                       lv_obj_get_width(s.wind.dial));
  label_text(s.wind.speed, d.speed.c_str());
  label_text(s.wind.unit, d.unit.c_str());
  label_text(s.wind.below, d.below.c_str());
  for (auto *w : {s.wind.dot, s.wind.tail, s.wind.shaft, s.wind.head}) lv_obj_set_hidden(w, !d.shown);
  if (!d.shown) return;
  lv_obj_set_pos(s.wind.dot, d.dot_x - lv_obj_get_width(s.wind.dot) / 2, d.dot_y - lv_obj_get_height(s.wind.dot) / 2);
  set_line(s.wind.tail, s.points.tail, d.tail);
  set_line(s.wind.shaft, s.points.shaft, d.shaft);
  set_line(s.wind.head, s.points.head, d.head);
}

// The sun's arc at a minute of the day (each minute, and as a forecast comes), from the forecast's sunrise and sunset.
inline void apply_sun(int now) {
  if (!s.bound || s.sun.band == nullptr) return;
  auto &a = s.arc;
  lv_obj_update_layout(s.sun.band);  // its size, likewise
  forecast_logic::sun(a, s.f.sunrise, s.f.sunset, now, lv_obj_get_width(s.sun.band), lv_obj_get_height(s.sun.band));
  label_text(s.sun.title, a.title.c_str());
  label_text(s.sun.time, a.time.c_str());
  label_text(s.sun.other, a.other.c_str());
  for (auto *w : {s.sun.curve, s.sun.day, s.sun.horizon, s.sun.dot}) lv_obj_set_hidden(w, !a.shown);
  if (!a.shown) return;
  set_line(s.sun.curve, s.points.curve, a.curve);
  set_line(s.sun.day, s.points.day, a.day);
  lv_obj_set_y(s.sun.horizon, a.horizon);
  lv_obj_set_pos(s.sun.dot, a.dot_x - lv_obj_get_width(s.sun.dot) / 2, a.dot_y - lv_obj_get_height(s.sun.dot) / 2);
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
  apply_sun(now);

  label_text(s.w.home_line, f.home_line.c_str());
  label_text(s.w.home_line_fs, f.home_line.c_str());
  label_text(s.w.summary, f.summary.c_str());
  label_text(s.w.rain, f.rain_chip.c_str());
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
