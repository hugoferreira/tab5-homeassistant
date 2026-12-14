// The Tube pane: live trains on a schematic of the lines near home, and departure cards beside it.
//
// Which lines, stops, cards and map there are comes from house.yaml: bind_panes (dashboard-house.yaml) fills the
// lists at boot. Home Assistant polls TfL while the pane shows and sends the next trains at every stop and
// direction (panel_tube); the panel picks what each card shows, counts the minutes down between updates and
// places each train on the map from TfL's description of where it is ("At Leyton", "Between Leyton and
// Stratford").
#pragma once

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"
#include "lvgl.h"
#include "dashboard-format.h"
#include "dashboard-panes.h"
#include "dashboard-theme.h"

namespace tab5_tube {

using namespace esphome;
using namespace tab5_dashboard;

constexpr int ROWS = tab5_layout::TUBE_ROWS;  // trains on a card (tube.py)
constexpr uint32_t STALE_MS = 180000;  // no update for this long while the pane shows: say so in the header
constexpr uint32_t WHITE = 0xFFFEFA;

struct Station {
  std::string name;  // lower case, to match TfL's location text
  float s;           // distance along the line's path
};

struct Line {
  const char *key, *name;
  uint32_t colour;
  bool twin;
  char axis[2];                  // the card's direction switch: 'W','E' or 'N','S'
  std::vector<lv_point_t> path;  // map pixels; empty if the line isn't drawn
  std::vector<Station> stations;  // longest name first (so "Stratford International" wins over "Stratford")
  float length{-1};               // of the path, once measured
  lv_obj_t *layer, *chip, *chip_label;
  bool on{true};
};

struct Stop {
  const char *key, *name, *short_name;
  int walk;                               // minutes from home; 0: no "leave in" hint
  std::vector<int> lines;
  std::vector<std::pair<int, char>> ends;  // (line, the one direction it runs from here)
};

struct Card {  // what a card shows; its stop and direction can be changed on the panel
  int line, stop;
  char dir;
};

struct Row {
  lv_obj_t *box, *dest, *note, *mins, *unit;
};

struct View {  // 0: the active card; 1: the next one, peeking below
  lv_obj_t *box, *bar, *bar2, *name, *station, *station_label, *dir[2], *dir_label[2];
  std::array<Row, ROWS> rows;
  const char *laid_out{nullptr};  // the line name the station button was last placed beside
};

struct Arrival {
  int stop, line;
  char dir;
  std::string dest, where, vehicle;
  int secs;  // to the stop, when it was received
  std::string where_lower;  // `where` in lower case, to match station names
};

struct Marker {  // a train on the map
  lv_obj_t *obj, *text, *arrow;
  lv_point_precise_t points[3];
  std::string drawn;  // what it shows now (position, text, look), so an unchanged marker is left alone
};

struct Widgets {
  lv_obj_t *updated, *trains;
};

struct State {
  bool bound{false};  // set last by bind_panes
  std::vector<Line> lines;
  std::vector<Stop> stops;
  std::vector<Card> cards;
  std::vector<View> views;
  std::vector<lv_obj_t *> dots;
  std::vector<Marker> markers;
  std::vector<Arrival> arrivals;
  Widgets w;
  int active{0};
  bool shown{false};
  uint32_t received{0};  // millis() of the last panel_tube, 0: none yet
  std::string received_at;  // HH:MM
};
inline State s;

inline int index_of(const char *key, bool line) {
  if (line) {
    for (size_t i = 0; i < s.lines.size(); i++) if (key == std::string(s.lines[i].key)) return i;
  } else {
    for (size_t i = 0; i < s.stops.size(); i++) if (key == std::string(s.stops[i].key)) return i;
  }
  return -1;
}

inline std::string lower(std::string text) {
  for (auto &ch : text) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
  return text;
}

// ------------------------------------------------------------------ binding (bind_panes)

inline void add_station(int line, const char *name, float along) {
  auto &list = s.lines[line].stations;
  list.push_back({lower(name), along});
  std::stable_sort(list.begin(), list.end(), [](const Station &a, const Station &b) { return a.name.size() > b.name.size(); });
}

// The train markers, made once on the map's train layer: a badge with minutes, or a dot, each with an arrow.
inline void make_markers(int count, const lv_font_t *font) {
  s.markers.resize(count);
  for (auto &m : s.markers) {
    m.obj = lv_obj_create(s.w.trains);
    lv_obj_remove_style_all(m.obj);
    lv_obj_set_clickable(m.obj, false);
    lv_obj_set_scrollable(m.obj, false);
    tab5_dashboard::style_bg_opa(m.obj, LV_OPA_COVER, LV_PART_MAIN);
    tab5_dashboard::style_border_width(m.obj, 3, LV_PART_MAIN);
    lv_obj_set_hidden(m.obj, true);
    m.arrow = lv_line_create(m.obj);
    lv_obj_set_size(m.arrow, 10, 10);
    lv_obj_set_style_line_width(m.arrow, 2, LV_PART_MAIN);
    lv_obj_set_style_line_rounded(m.arrow, true, LV_PART_MAIN);
    tab5_dashboard::style_line_color(m.arrow, lv_color_hex(WHITE), LV_PART_MAIN);
    m.text = lv_label_create(m.obj);
    lv_obj_set_style_text_font(m.text, font, LV_PART_MAIN);
    tab5_dashboard::style_text_color(m.text, lv_color_hex(WHITE), LV_PART_MAIN);
  }
}

// ------------------------------------------------------------------ data

// Strings and numbers arrive as ESPHome's vectors (FixedVector in an API action): any indexable list will do.
template<typename Texts, typename Numbers>
void receive(const Texts &stops, const Texts &lines, const Texts &dirs, const Texts &dests, const Texts &wheres,
             const Numbers &secs, const Texts &vehicles, const std::string &clock) {
  s.arrivals.clear();
  const size_t n = std::min({stops.size(), lines.size(), dirs.size(), dests.size(), wheres.size(), secs.size(),
                             vehicles.size()});
  for (size_t i = 0; i < n; i++) {
    const int stop = index_of(stops[i].c_str(), false), line = index_of(lines[i].c_str(), true);
    if (stop < 0 || line < 0 || dirs[i].empty()) continue;
    s.arrivals.push_back({stop, line, dirs[i][0], dests[i], wheres[i], vehicles[i], static_cast<int>(secs[i]),
                          lower(wheres[i])});
  }
  s.received = millis();
  s.received_at = clock;
  ESP_LOGD("tube", "%u trains", static_cast<unsigned>(s.arrivals.size()));
}

inline int seconds_left(const Arrival &a) {
  return a.secs - static_cast<int>((millis() - s.received) / 1000);
}

// A card's trains, soonest first. Trains already gone are left out.
inline std::vector<const Arrival *> trains(const Card &card) {
  std::vector<const Arrival *> out;
  for (const auto &a : s.arrivals)
    if (a.stop == card.stop && a.line == card.line && a.dir == card.dir && seconds_left(a) > -30) out.push_back(&a);
  std::sort(out.begin(), out.end(), [](const Arrival *a, const Arrival *b) { return a->secs < b->secs; });
  if (out.size() > ROWS) out.resize(ROWS);
  return out;
}

inline int minutes(const Arrival &a) { return std::max(0, seconds_left(a)) / 60; }

// The first train due at or after the walk is the one to catch; earlier ones are too soon.
inline int catch_index(const Card &card, const std::vector<const Arrival *> &list) {
  const int walk = s.stops[card.stop].walk;
  if (walk <= 0) return -1;
  for (size_t i = 0; i < list.size(); i++) if (minutes(*list[i]) >= walk) return i;
  return -1;
}

inline char only_direction(const Card &card) {
  for (const auto &[line, dir] : s.stops[card.stop].ends) if (line == card.line) return dir;
  return 0;
}

// ------------------------------------------------------------------ the map

struct Place {
  float x, y, angle;  // angle of travel, radians, 0 = east, clockwise (screen y grows down)
};

// The point `along` the line's path, and the path's angle there, facing the way of `forward`.
inline Place at(const Line &line, float along, bool forward) {
  float s0 = 0;
  for (size_t i = 0; i + 1 < line.path.size(); i++) {
    const float dx = line.path[i + 1].x - line.path[i].x, dy = line.path[i + 1].y - line.path[i].y;
    const float length = std::sqrt(dx * dx + dy * dy);
    const bool last = i + 2 == line.path.size();
    if (along <= s0 + length || last) {
      const float t = length > 0 ? std::clamp((along - s0) / length, 0.0f, 1.0f) : 0;
      const float angle = std::atan2(dy, dx) + (forward ? 0.0f : static_cast<float>(M_PI));
      return {line.path[i].x + t * dx, line.path[i].y + t * dy, angle};
    }
    s0 += length;
  }
  return {0, 0, 0};
}

inline float find(const Line &line, const std::string &text, size_t from = 0, size_t *end = nullptr) {
  size_t best = std::string::npos;
  float along = -1;
  for (const auto &st : line.stations) {  // longest name first, so the earliest of equals is the longest
    const size_t pos = text.find(st.name, from);
    if (pos != std::string::npos && (best == std::string::npos || pos < best)) {
      best = pos;
      along = st.s;
      if (end) *end = pos + st.name.size();
    }
  }
  return along;
}

inline float station_along(const Line &line, const char *name) {
  const auto key = lower(name);
  for (const auto &st : line.stations) if (st.name == key) return st.s;
  return -1;
}

inline float path_length(Line &line) {
  if (line.length < 0) {
    line.length = 0;
    for (size_t i = 0; i + 1 < line.path.size(); i++)
      line.length += std::hypot(line.path[i + 1].x - line.path[i].x, line.path[i + 1].y - line.path[i].y);
  }
  return line.length;
}

// Where TfL says a train is, on this line's path; false when it is off the map. The train heads for `target`
// (its stop); one at the stop leaves it the way its direction points, or by the path's only way out.
inline bool locate(Line &line, const Arrival &a, float target, Place *out) {
  if (line.path.empty() || target < 0) return false;
  const auto &text = a.where_lower;
  float along = -1, towards = target;
  if (text.rfind("between ", 0) == 0) {  // "Between A and B": from A, half way to B
    size_t end = 0;
    const float from = find(line, text, 8, &end), to = find(line, text, end);
    if (from >= 0 && to >= 0) along = (from + to) / 2, towards = to;
  } else {
    along = find(line, text);
    if (along < 0 && text.find("platform") != std::string::npos) along = target;  // "At Platform": at the stop
    if (along >= 0 && (text.rfind("left ", 0) == 0 || text.rfind("leaving ", 0) == 0 || text.rfind("departed ", 0) == 0)) {
      along += (target > along ? 1 : -1) * std::min(15.0f, std::abs(target - along) / 2);  // just past it
    }
  }
  if (along < 0) return false;
  bool forward = towards > along;
  if (std::abs(towards - along) < 1) {
    const float total = path_length(line);
    if (along < 1) {
      forward = true;
    } else if (along > total - 1) {
      forward = false;
    } else {
      const float angle = at(line, along, true).angle;
      const float cx = a.dir == 'E' ? 1 : a.dir == 'W' ? -1 : 0, cy = a.dir == 'S' ? 1 : a.dir == 'N' ? -1 : 0;
      forward = std::cos(angle) * cx + std::sin(angle) * cy >= 0;
    }
  }
  *out = at(line, along, forward);
  return true;
}

inline void place(Marker &m, const Line &line, const Place &p, const char *text, bool listed, bool catchable,
                  bool faded) {
  lv_obj_t *obj = m.obj;
  const bool badge = listed;
  const int w = !badge ? 22 : text[0] == 'D' ? 58 : std::strlen(text) < 2 ? 44 : 52, h = badge ? 28 : 22;
  const long x = std::lround(p.x - w / 2.0f), y = std::lround(p.y - h / 2.0f);
  const int heading = static_cast<int>(std::lround(p.angle * 36 / M_PI));  // in 5° steps
  auto drawn = str_sprintf("%ld,%ld,%d,%s,%d%d%d,%u,%u,%d", x, y, heading, text, badge, catchable, faded,
                           static_cast<unsigned>(line.colour), static_cast<unsigned>(c(SURFACE)), dark_mode);
  if (drawn == m.drawn && !lv_obj_is_hidden(obj)) return;
  m.drawn = std::move(drawn);
  lv_obj_set_size(obj, w, h);
  lv_obj_set_pos(obj, x, y);
  tab5_dashboard::style_radius(obj, h / 2, LV_PART_MAIN);
  tab5_dashboard::style_border_color(obj, lv_color_hex(badge ? line.colour : c(SURFACE)), LV_PART_MAIN);
  tab5_dashboard::style_bg_color(obj, lv_color_hex(!badge ? line.colour : catchable ? c(ACCENT) : c(INK)), LV_PART_MAIN);
  tab5_dashboard::style_opa(obj, faded ? LV_OPA_40 : LV_OPA_COVER, LV_PART_MAIN);
  const uint32_t ink = badge && !catchable ? c(SURFACE) : WHITE;
  tab5_dashboard::style_text_color(m.text, lv_color_hex(ink), LV_PART_MAIN);
  tab5_dashboard::style_line_color(m.arrow, lv_color_hex(ink), LV_PART_MAIN);
  // The arrow: a chevron in a 10 px square, turned to the direction of travel.
  static const float CHEVRON[3][2] = {{-2.5f, -3.5f}, {2.0f, 0.0f}, {-2.5f, 3.5f}};
  const float cs = std::cos(p.angle), sn = std::sin(p.angle);
  for (int i = 0; i < 3; i++) {
    m.points[i].x = 5 + CHEVRON[i][0] * cs - CHEVRON[i][1] * sn;
    m.points[i].y = 5 + CHEVRON[i][0] * sn + CHEVRON[i][1] * cs;
  }
  lv_line_set_points(m.arrow, m.points, 3);
  tab5_dashboard::label_text(m.text, badge ? text : "");
  lv_obj_align(m.arrow, badge ? LV_ALIGN_LEFT_MID : LV_ALIGN_CENTER, badge ? 4 : 0, 0);
  lv_obj_align(m.text, LV_ALIGN_CENTER, 6, 0);
  lv_obj_set_hidden(m.text, !badge);
  lv_obj_set_hidden(obj, false);
}

inline void render_map() {
  const Card &active = s.cards[s.active];
  for (auto &line : s.lines) {
    if (line.layer == nullptr) continue;
    lv_obj_set_hidden(line.layer, !line.on);
    tab5_dashboard::style_opa(line.layer, &line == &s.lines[active.line] ? LV_OPA_COVER : LV_OPA_30, LV_PART_MAIN);
  }
  const auto listed = trains(active);
  const int catching = catch_index(active, listed);
  size_t used = 0;
  std::vector<std::pair<int, std::string>> seen;  // (line, vehicle): one marker per train
  auto draw = [&](const Arrival &a, bool in_list, bool is_catch) {
    if (used >= s.markers.size()) return;
    Line &line = s.lines[a.line];
    if (!line.on) return;
    if (!a.vehicle.empty()) {
      for (const auto &[l, v] : seen) if (l == a.line && v == a.vehicle) return;
      seen.emplace_back(a.line, a.vehicle);
    }
    Place p;
    if (!locate(line, a, station_along(line, s.stops[a.stop].name), &p)) return;
    const int m = minutes(a);
    const std::string text = m == 0 ? "Due" : std::to_string(m);
    place(s.markers[used++], line, p, text.c_str(), in_list, is_catch, a.line != active.line);
  };
  for (size_t i = 0; i < listed.size(); i++) draw(*listed[i], true, static_cast<int>(i) == catching);
  for (const auto &a : s.arrivals) if (seconds_left(a) > 0) draw(a, false, false);
  for (size_t i = used; i < s.markers.size(); i++) lv_obj_set_hidden(s.markers[i].obj, true);
}

// ------------------------------------------------------------------ cards

inline void paint_direction(lv_obj_t *button, lv_obj_t *label, bool on, bool unavailable) {
  tab5_dashboard::style_bg_opa(button, unavailable ? LV_OPA_TRANSP : LV_OPA_COVER, LV_PART_MAIN);
  tab5_dashboard::style_bg_color(button, lv_color_hex(on ? c(ACCENT) : c(SURFACE)), LV_PART_MAIN);
  tab5_dashboard::style_text_color(label, lv_color_hex(on ? WHITE : unavailable ? c(DOT) : c(INK)), LV_PART_MAIN);
  tab5_dashboard::style_text_decor(label, unavailable ? LV_TEXT_DECOR_STRIKETHROUGH : LV_TEXT_DECOR_NONE, LV_PART_MAIN);
}

inline void render_card(View &v, const Card &card) {
  const Line &line = s.lines[card.line];
  const Stop &stop = s.stops[card.stop];
  // The line's mark: a slim bar, or twin bars.
  tab5_dashboard::style_bg_color(v.bar, lv_color_hex(line.colour), LV_PART_MAIN);
  tab5_dashboard::style_bg_color(v.bar2, lv_color_hex(line.colour), LV_PART_MAIN);
  lv_obj_set_width(v.bar, line.twin ? 4 : 6);
  tab5_dashboard::style_radius(v.bar, line.twin ? 0 : 3, LV_PART_MAIN);
  lv_obj_set_hidden(v.bar2, !line.twin);
  tab5_dashboard::label_text(v.name, line.name);
  tab5_dashboard::label_text(v.station_label, stop.short_name);
  // The station button starts right of the name and ends before the direction switch.
  if (v.laid_out != line.name) {  // the name's width needs a layout pass: only when it changes
    v.laid_out = line.name;
    lv_obj_update_layout(v.name);
    using namespace tab5_layout;
    const int32_t left = std::max<int32_t>(lv_obj_get_x(v.name) + lv_obj_get_width(v.name) + 10, TUBE_STATION_MIN_X);
    const int32_t right = lv_obj_get_x(lv_obj_get_parent(v.dir[0])) - TUBE_STATION_GAP;
    lv_obj_set_x(v.station, left);
    lv_obj_set_width(v.station, right - left);
    lv_obj_set_width(v.station_label, right - left - TUBE_STATION_TEXT);
  }
  const char only = only_direction(card);
  for (int k = 0; k < 2; k++) {
    const char d = line.axis[k];
    const char text[2] = {d, 0};
    tab5_dashboard::label_text(v.dir_label[k], text);
    paint_direction(v.dir[k], v.dir_label[k], d == card.dir, only != 0 && d != only);
  }
  const auto list = trains(card);
  const int catching = catch_index(card, list);
  for (int r = 0; r < ROWS; r++) {
    const Row &row = v.rows[r];
    const bool known = r < static_cast<int>(list.size());
    const bool soon = known && stop.walk > 0 && minutes(*list[r]) < stop.walk, is_catch = r == catching;
    tab5_dashboard::style_bg_opa(row.box, is_catch ? LV_OPA_COVER : LV_OPA_TRANSP, LV_PART_MAIN);
    tab5_dashboard::style_bg_color(row.box, lv_color_hex(c(SAGE)), LV_PART_MAIN);
    if (!known) {
      tab5_dashboard::label_text(row.dest, r == 0 ? (s.received ? "No trains listed" : "Waiting for trains") : "");
      tab5_dashboard::style_text_color(row.dest, lv_color_hex(c(MUTED)), LV_PART_MAIN);
      for (auto *label : {row.note, row.mins, row.unit}) tab5_dashboard::label_text(label, "");
      continue;
    }
    const Arrival &a = *list[r];
    const int m = minutes(a);
    tab5_dashboard::label_text(row.dest, a.dest.c_str());
    tab5_dashboard::style_text_color(row.dest, lv_color_hex(soon ? c(MUTED) : c(INK)), LV_PART_MAIN);
    tab5_dashboard::style_text_color(row.mins, lv_color_hex(soon ? c(MUTED) : c(INK)), LV_PART_MAIN);
    const std::string note = soon ? std::string("Too soon to catch")
                             : is_catch ? str_sprintf("Leave in %d min", m - stop.walk) : a.where;
    tab5_dashboard::label_text(row.note, note.c_str());
    tab5_dashboard::style_text_color(row.note, lv_color_hex(is_catch ? c(ACCENT_INK) : c(MUTED)), LV_PART_MAIN);
    tab5_dashboard::label_text(row.mins, m == 0 ? "Due" : std::to_string(m).c_str());
    tab5_dashboard::label_text(row.unit, m == 0 ? "" : "min");
    lv_obj_set_x(row.mins, m == 0 ? tab5_layout::TUBE_UNIT_X : tab5_layout::TUBE_MINS_X);
  }
}

inline void render_header() {
  if (s.w.updated == nullptr) return;
  const uint32_t age = s.received ? millis() - s.received : 0;
  const bool stale = s.received && age > STALE_MS;
  std::string text = !s.received ? std::string("Waiting for trains")
                     : stale ? str_sprintf("No update for %u min", static_cast<unsigned>(age / 60000))
                             : "Updated " + s.received_at;
  tab5_dashboard::label_text(s.w.updated, text.c_str());
  tab5_dashboard::style_bg_opa(s.w.updated, stale ? LV_OPA_COVER : LV_OPA_TRANSP, LV_PART_MAIN);
  tab5_dashboard::style_bg_color(s.w.updated, lv_color_hex(c(ALERT)), LV_PART_MAIN);
  tab5_dashboard::style_text_color(s.w.updated, lv_color_hex(stale ? c(ALERT_INK) : c(MUTED)), LV_PART_MAIN);
}

inline void render() {
  if (!s.bound || s.cards.empty() || !s.shown) return;  // shown(true) renders on arrival
  render_header();
  for (auto &line : s.lines) {
    if (line.chip == nullptr) continue;
    tab5_dashboard::style_bg_opa(line.chip, line.on ? LV_OPA_COVER : LV_OPA_TRANSP, LV_PART_MAIN);
    tab5_dashboard::style_text_color(line.chip_label, lv_color_hex(line.on ? c(INK) : c(MUTED)), LV_PART_MAIN);
  }
  render_card(s.views[0], s.cards[s.active]);
  const bool more = s.cards.size() > 1;
  lv_obj_set_hidden(s.views[1].box, !more);
  if (more) render_card(s.views[1], s.cards[(s.active + 1) % s.cards.size()]);
  for (size_t i = 0; i < s.dots.size(); i++) {
    const bool on = static_cast<int>(i) == s.active;
    lv_obj_set_height(s.dots[i], on ? 36 : 10);
    tab5_dashboard::style_bg_color(s.dots[i], lv_color_hex(on ? c(ACCENT) : c(DOT)), LV_PART_MAIN);
  }
  render_map();
}

// ------------------------------------------------------------------ calls from the widgets and Home Assistant

inline void shown(bool on) {
  s.shown = on;
  if (!on) return;
  // Home Assistant polls only while the pane shows: trains from an earlier visit are gone, not late.
  if (s.received && millis() - s.received > STALE_MS) {
    s.arrivals.clear();
    s.received = 0;
  }
  render();
}

inline void tick() {  // every few seconds: minutes count down, trains move on
  if (s.shown) render();
}

inline void pick(int card) {
  if (card < 0 || card >= static_cast<int>(s.cards.size())) return;
  s.active = card;
  render();
}

inline void next_card(int step) {
  const int n = s.cards.size();
  if (n) pick(((s.active + step) % n + n) % n);
}

inline void open_peek() { next_card(1); }

inline void toggle_line(int line) {
  if (line < 0 || line >= static_cast<int>(s.lines.size())) return;
  s.lines[line].on = !s.lines[line].on;
  render();
}

// The station button: the next stop that serves the card's line.
inline void next_stop() {
  if (s.cards.empty()) return;
  Card &card = s.cards[s.active];
  const int n = s.stops.size();
  for (int step = 1; step < n; step++) {
    const int stop = (card.stop + step) % n;
    const auto &lines = s.stops[stop].lines;
    if (std::find(lines.begin(), lines.end(), card.line) != lines.end()) {
      card.stop = stop;
      if (const char only = only_direction(card)) card.dir = only;
      break;
    }
  }
  render();
}

inline void set_direction(int half) {
  if (s.cards.empty()) return;
  Card &card = s.cards[s.active];
  const char d = s.lines[card.line].axis[half & 1];
  const char only = only_direction(card);
  if (only && d != only) return;
  card.dir = d;
  render();
}

}  // namespace tab5_tube
