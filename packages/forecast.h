// The forecast from Home Assistant (the panel_forecast action): Home's summary line and the Forecast pane's twelve
// hours and week. bind_panes (dashboard-house.yaml) hands over the widgets at boot; the counts and the week's
// track width come from the generator (dashboard-panes.h), so the rows and this code can't disagree.
#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <string>

#include "esphome/core/helpers.h"
#include "lvgl.h"
#include "dashboard-format.h"
#include "dashboard-panes.h"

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

struct Icon {
  const char *name;  // as the automation sends it: sun, part, cloud, rain, moon, mooncloud, snow, fog, storm
  const lv_image_dsc_t *image;
};

struct Widgets {
  lv_obj_t *home_line, *home_line_fs;  // Home's summary, on the hero and the screensaver
  lv_obj_t *summary, *rain, *daylight, *rain_caption, *updated, *now_marker;
};

struct State {
  bool bound{false};
  std::array<Hour, FORECAST_HOURS> hours{};
  std::array<Day, FORECAST_DAYS> days{};
  std::vector<Icon> icons;  // the first is the fallback
  Widgets w{};
};
inline State s;

inline const void *icon(const std::string &name) {
  for (const auto &i : s.icons)
    if (name == i.name) return i.image;
  return s.icons.empty() ? nullptr : s.icons.front().image;
}

// Home has room for the short form of the rain note: "Dry" or "Rain at 15:00".
inline std::string home_line(const std::string &summary, std::string note) {
  if (note.rfind("Dry", 0) == 0) note = "Dry";
  else if (note.rfind("Rain from ", 0) == 0) note = "Rain at " + note.substr(10);
  return note.empty() ? summary : summary + " · " + note;
}

// ESPHome hands an action's lists over as its own vector type: any indexable list will do.
template<typename Texts, typename Numbers>
void receive(const std::string &summary, const std::string &rain_note, const std::string &rain_chip,
             const std::string &daylight, const std::string &rain_unit, const Texts &hours, const Texts &hour_icons,
             const Numbers &hour_temps, const Numbers &hour_rain, const Texts &days, const Texts &day_icons,
             const Numbers &day_lows, const Numbers &day_highs, const Numbers &day_rain, const char *updated,
             float current) {
  if (!s.bound) return;
  const auto line = home_line(summary, rain_note);
  label_text(s.w.home_line, line.c_str());
  label_text(s.w.home_line_fs, line.c_str());
  label_text(s.w.summary, summary.c_str());
  label_text(s.w.rain, rain_chip.c_str());
  label_text(s.w.daylight, daylight.c_str());
  const bool percent = rain_unit == "%";
  label_text(s.w.rain_caption, percent ? "Rain chance" : "Rain, mm");
  label_text(s.w.updated, updated);

  auto rain_text = [&](float value) -> std::string {
    if (!std::isfinite(value)) return "";
    if (percent) return str_sprintf("%.0f%%", value);
    return value >= 0.05f ? str_sprintf("%.1f", value) : std::string("0");
  };
  auto rain_level = [&](float value) -> int {
    if (!std::isfinite(value)) return 0;
    return std::clamp<int>(std::lround(percent ? value : value * 25.0f), 0, 100);
  };

  if (s.hours[0].time == nullptr) return;  // no Forecast pane in this home: Home's line only
  for (size_t i = 0; i < FORECAST_HOURS; i++) {
    const auto &w = s.hours[i];
    const bool known = i < hours.size() && i < hour_icons.size() && i < hour_temps.size() && i < hour_rain.size();
    label_text(w.time, known ? hours[i].c_str() : "--");
    image_src(w.icon, icon(known ? hour_icons[i] : std::string()));
    label_text(w.temp, known && std::isfinite(hour_temps[i]) ? str_sprintf("%.0f°", hour_temps[i]).c_str() : "--");
    lv_bar_set_value(w.bar, known ? rain_level(hour_rain[i]) : 0, LV_ANIM_OFF);
    label_text(w.rain, known ? rain_text(hour_rain[i]).c_str() : "");
  }

  // The week's bars share one scale, from the lowest low to the highest high.
  const size_t count = std::min({days.size(), day_icons.size(), day_lows.size(), day_highs.size(), day_rain.size(),
                                 static_cast<size_t>(FORECAST_DAYS)});
  float lowest = NAN, highest = NAN;
  for (size_t i = 0; i < count; i++) {
    if (std::isfinite(day_lows[i])) lowest = std::isfinite(lowest) ? std::min(lowest, day_lows[i]) : day_lows[i];
    if (std::isfinite(day_highs[i])) highest = std::isfinite(highest) ? std::max(highest, day_highs[i]) : day_highs[i];
  }
  const float span = std::isfinite(lowest) && std::isfinite(highest) && highest > lowest ? highest - lowest : 1.0f;
  for (size_t i = 0; i < FORECAST_DAYS; i++) {
    const auto &w = s.days[i];
    const bool listed = i < count, known = listed && std::isfinite(day_lows[i]) && std::isfinite(day_highs[i]);
    label_text(w.day, listed ? days[i].c_str() : "--");
    image_src(w.icon, icon(listed ? day_icons[i] : std::string()));
    label_text(w.rain, listed ? rain_text(day_rain[i]).c_str() : "");
    label_text(w.low, known ? str_sprintf("%.0f°", day_lows[i]).c_str() : "");
    label_text(w.high, known ? str_sprintf("%.0f°", day_highs[i]).c_str() : "");
    const int32_t x = known ? std::lround((day_lows[i] - lowest) / span * FORECAST_TRACK) : 0;
    const int32_t width =
        known ? std::max<int32_t>(8, std::lround((day_highs[i] - day_lows[i]) / span * FORECAST_TRACK)) : 0;
    lv_obj_set_pos(w.range, std::min<int32_t>(x, FORECAST_TRACK - width), 0);
    lv_obj_set_width(w.range, width);
  }
  // Today's row marks the temperature now on the week's scale.
  const bool marker = count > 0 && std::isfinite(current) && std::isfinite(lowest);
  if (marker) {
    lv_obj_set_x(s.w.now_marker,
                 std::clamp<int32_t>(std::lround((current - lowest) / span * FORECAST_TRACK) - 6, -6, FORECAST_TRACK - 6));
  }
  lv_obj_set_hidden(s.w.now_marker, !marker);
}

}  // namespace tab5_forecast
