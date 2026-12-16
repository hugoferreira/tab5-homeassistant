// The Tube pane: live trains on a schematic of the lines near home, and departure cards beside it.
//
// What the pane shows is tube_logic (tools/logic/tube_logic.py, shared with the Tab M8): which trains each card
// lists, the one to catch, the words and colours, the card's stop and direction, and where each train is on the map
// from TfL's description of where it is ("At Leyton", "Between Leyton and Stratford"). This file hands it Home
// Assistant's snapshot (panel_tube) and applies what it works out to the widgets, which bind_panes
// (dashboard-house.yaml) lists at boot.
#pragma once

#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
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
#include "tube_logic.h"

namespace tab5_tube {

using namespace esphome;
using namespace tab5_dashboard;
namespace logic = tube_logic;

constexpr int ROWS = logic::ROWS;  // trains on a card (tube.py)
static_assert(ROWS == tab5_layout::TUBE_ROWS, "tube_logic and the widgets count the same rows");

struct Line {  // a line's widgets, in tube_logic's order
  lv_obj_t *layer, *chip, *chip_label;  // layer: nullptr if the line isn't drawn
};

struct Row {
  lv_obj_t *box, *dest, *note, *mins, *unit;
};

struct View {  // 0: the active card; 1: the next one, peeking below
  lv_obj_t *box, *bar, *bar2, *name, *station, *station_label, *dir[2], *dir_label[2];
  std::array<Row, ROWS> rows;
  std::string laid_out;  // the line name the station button was last placed beside
};

// What a marker shows: one drawn the same again is left alone.
struct Look {
  int x{0}, y{0}, heading{0};
  char text[8]{};  // its minutes, or "Due"
  bool badge{false}, catching{false}, faded{false}, dark{false};
  uint32_t colour{0}, surface{0};

  bool operator==(const Look &o) const {
    return x == o.x && y == o.y && heading == o.heading && std::strcmp(text, o.text) == 0 && badge == o.badge &&
           catching == o.catching && faded == o.faded && dark == o.dark && colour == o.colour && surface == o.surface;
  }
};

struct Marker {  // a train on the map
  lv_obj_t *obj, *text, *arrow;
  lv_point_precise_t points[3];
  Look drawn;
};

struct Widgets {
  lv_obj_t *updated, *trains;
};

struct State {
  State() { logic::setup(t); }
  bool bound{false};  // set last by bind_panes
  std::vector<Line> lines;
  std::vector<View> views;
  std::vector<lv_obj_t *> dots;
  std::vector<Marker> markers;
  Widgets w;
  logic::Tube t;  // the feed, the cards, and what tube_logic last worked out
  bool shown{false};
  uint32_t received{0};  // millis() of the last panel_tube
};
inline State s;

inline lv_opa_t opacity(int percent) { return static_cast<lv_opa_t>(percent * 255 / 100); }

// ------------------------------------------------------------------ binding (bind_panes)

// The train markers, made once on the map's train layer: a badge with minutes, or a dot, each with an arrow.
inline void make_markers(const lv_font_t *font) {
  s.markers.resize(logic::MARKERS);
  for (auto &m : s.markers) {
    m.obj = lv_obj_create(s.w.trains);
    lv_obj_remove_style_all(m.obj);
    lv_obj_set_clickable(m.obj, false);
    lv_obj_set_scrollable(m.obj, false);
    tab5_dashboard::style_bg_opa(m.obj, LV_OPA_COVER, LV_PART_MAIN);
    tab5_dashboard::style_border_width(m.obj, logic::MARKER_BORDER, LV_PART_MAIN);
    lv_obj_set_hidden(m.obj, true);
    m.arrow = lv_line_create(m.obj);
    lv_obj_set_size(m.arrow, logic::ARROW, logic::ARROW);
    lv_obj_set_style_line_width(m.arrow, logic::ARROW_LINE, LV_PART_MAIN);
    lv_obj_set_style_line_rounded(m.arrow, true, LV_PART_MAIN);
    m.text = lv_label_create(m.obj);
    lv_obj_set_style_text_font(m.text, font, LV_PART_MAIN);
  }
}

// ------------------------------------------------------------------ data

// Strings and numbers arrive as ESPHome's vectors (FixedVector in an API action): any indexable list will do.
// `minute`: the minute of the day it arrived, -1 before the clock is set. `vehicles` may be shorter, or empty, as
// on the Tab M8: a train without one has none.
template<typename Texts, typename Numbers>
void receive(const Texts &stops, const Texts &lines, const Texts &dirs, const Texts &dests, const Texts &wheres,
             const Numbers &secs, const Texts &vehicles, int minute) {
  logic::clear(s.t);
  const size_t n = std::min({stops.size(), lines.size(), dirs.size(), dests.size(), wheres.size(), secs.size()});
  for (size_t i = 0; i < n; i++)
    logic::add(s.t, stops[i], lines[i], dirs[i], dests[i], wheres[i], i < vehicles.size() ? std::string_view(vehicles[i]) : std::string_view(),
               static_cast<int>(secs[i]));
  s.received = millis();
  logic::received(s.t, minute);
  ESP_LOGD("tube", "%d of %u trains", s.t.n, static_cast<unsigned>(n));
}

// Seconds since the snapshot arrived.
inline int age() { return static_cast<int>((millis() - s.received) / 1000); }

// ------------------------------------------------------------------ the map

inline void place(Marker &m, const logic::Marker &d) {
  lv_obj_t *obj = m.obj;
  Look look;
  look.x = d.x;
  look.y = d.y;
  look.heading = static_cast<int>(std::lround(d.angle * 36 / M_PI));  // in 5° steps
  std::snprintf(look.text, sizeof(look.text), "%s", d.text.c_str());
  look.badge = d.badge;
  look.catching = d.catching;
  look.faded = d.faded;
  look.dark = dark_mode;
  look.colour = static_cast<uint32_t>(d.colour);
  look.surface = c(SURFACE);
  if (look == m.drawn && !lv_obj_is_hidden(obj)) return;
  m.drawn = look;
  lv_obj_set_size(obj, d.w, d.h);
  lv_obj_set_pos(obj, d.x, d.y);
  tab5_dashboard::style_radius(obj, d.h / 2, LV_PART_MAIN);
  tab5_dashboard::style_border_color(obj, lv_color_hex(shade(d.border, look.colour)), LV_PART_MAIN);
  tab5_dashboard::style_bg_color(obj, lv_color_hex(shade(d.fill, look.colour)), LV_PART_MAIN);
  tab5_dashboard::style_opa(obj, d.faded ? opacity(logic::FADED_OPA) : static_cast<lv_opa_t>(LV_OPA_COVER), LV_PART_MAIN);
  const uint32_t ink = shade(d.ink, look.colour);  // a theme shade, or OWN: the line's
  tab5_dashboard::style_text_color(m.text, lv_color_hex(ink), LV_PART_MAIN);
  tab5_dashboard::style_line_color(m.arrow, lv_color_hex(ink), LV_PART_MAIN);
  for (int i = 0; i < 3; i++) {
    m.points[i].x = d.chevron_x[i];
    m.points[i].y = d.chevron_y[i];
  }
  lv_line_set_points(m.arrow, m.points, 3);
  lv_obj_set_pos(m.arrow, d.arrow_x, d.arrow_y);
  tab5_dashboard::label_text(m.text, d.text.c_str());
  lv_obj_align(m.text, LV_ALIGN_CENTER, logic::TEXT_SHIFT, 0);
  lv_obj_set_hidden(m.text, !d.badge);
  lv_obj_set_hidden(obj, false);
}

inline void render_map() {
  for (size_t l = 0; l < s.lines.size(); l++) {
    if (s.lines[l].layer == nullptr) continue;
    lv_obj_set_hidden(s.lines[l].layer, s.t.layer_opa[l] == 0);
    tab5_dashboard::style_opa(s.lines[l].layer, opacity(s.t.layer_opa[l]), LV_PART_MAIN);
  }
  for (size_t i = 0; i < s.markers.size(); i++) {
    if (s.t.markers[i].shown) place(s.markers[i], s.t.markers[i]);
    else lv_obj_set_hidden(s.markers[i].obj, true);
  }
}

// ------------------------------------------------------------------ cards

inline void render_card(View &v, const logic::View &d) {
  // The line's mark: a slim bar, or twin bars.
  tab5_dashboard::style_bg_color(v.bar, lv_color_hex(d.colour), LV_PART_MAIN);
  tab5_dashboard::style_bg_color(v.bar2, lv_color_hex(d.colour), LV_PART_MAIN);
  lv_obj_set_width(v.bar, d.bar_w);
  tab5_dashboard::style_radius(v.bar, d.bar_radius, LV_PART_MAIN);
  lv_obj_set_hidden(v.bar2, !d.twin);
  tab5_dashboard::label_text(v.name, d.name.c_str());
  tab5_dashboard::label_text(v.station_label, d.station.c_str());
  // The station button starts right of the name and ends before the direction switch.
  if (v.laid_out != d.name) {  // the name's width needs a layout pass: only when it changes
    v.laid_out = d.name;
    lv_obj_update_layout(v.name);
    using namespace tab5_layout;
    const int32_t left = std::max<int32_t>(lv_obj_get_x(v.name) + lv_obj_get_width(v.name) + TUBE_STATION_NAME_GAP,
                                           TUBE_STATION_MIN_X);
    const int32_t right = lv_obj_get_x(lv_obj_get_parent(v.dir[0])) - TUBE_STATION_GAP;
    lv_obj_set_x(v.station, left);
    lv_obj_set_width(v.station, right - left);
    lv_obj_set_width(v.station_label, right - left - TUBE_STATION_TEXT);
  }
  for (int k = 0; k < 2; k++) {
    tab5_dashboard::label_text(v.dir_label[k], d.dir_text[k].c_str());
    fill(v.dir[k], d.dir_fill[k]);
    ink(v.dir_label[k], d.dir_ink[k]);
    tab5_dashboard::style_text_decor(v.dir_label[k], d.dir_struck[k] ? LV_TEXT_DECOR_STRIKETHROUGH : LV_TEXT_DECOR_NONE,
                                     LV_PART_MAIN);
  }
  for (int r = 0; r < ROWS; r++) {
    const Row &row = v.rows[r];
    const logic::Row &e = d.rows[r];
    fill(row.box, e.fill);
    tab5_dashboard::label_text(row.dest, e.dest.c_str());
    ink(row.dest, e.dest_ink);
    tab5_dashboard::label_text(row.note, e.note.c_str());
    tab5_dashboard::label_text(row.mins, e.mins.c_str());
    tab5_dashboard::label_text(row.unit, e.unit.c_str());
    if (e.train < 0) continue;
    ink(row.note, e.note_ink);
    ink(row.mins, e.mins_ink);
    lv_obj_set_x(row.mins, e.due ? tab5_layout::TUBE_UNIT_X : tab5_layout::TUBE_MINS_X);
  }
}

inline void render() {
  if (!s.bound || !s.shown) return;  // shown(true) renders on arrival
  logic::update(s.t, age());
  if (s.w.updated != nullptr) {
    tab5_dashboard::label_text(s.w.updated, s.t.header.c_str());
    fill(s.w.updated, s.t.header_fill);
    ink(s.w.updated, s.t.header_ink);
  }
  if (logic::CARDS == 0) return;
  for (size_t l = 0; l < s.lines.size(); l++) {
    tab5_dashboard::style_bg_opa(s.lines[l].chip, s.t.line_on[l] ? LV_OPA_COVER : LV_OPA_TRANSP, LV_PART_MAIN);
    ink(s.lines[l].chip_label, s.t.chip_ink[l]);
  }
  render_card(s.views[0], s.t.views[0]);
  lv_obj_set_hidden(s.views[1].box, !s.t.more);
  if (s.t.more) render_card(s.views[1], s.t.views[1]);
  for (size_t i = 0; i < s.dots.size(); i++) {
    lv_obj_set_height(s.dots[i], s.t.dot_h[i]);
    background(s.dots[i], s.t.dot_fill[i]);
  }
  render_map();
}

// ------------------------------------------------------------------ calls from the widgets and Home Assistant

inline void shown(bool on) {
  s.shown = on;
  if (!on) return;
  logic::show(s.t, age());  // drops trains from an earlier visit
  render();
}

inline void tick() {  // every few seconds: minutes count down, trains move on
  if (s.shown) render();
}

inline void pick(int card) {
  logic::pick(s.t, card);
  render();
}

inline void next_card(int step) {
  logic::next_card(s.t, step);
  render();
}

inline void open_peek() { next_card(1); }

inline void toggle_line(int line) {
  logic::toggle_line(s.t, line);
  render();
}

// The station button: the next stop that serves the card's line.
inline void next_stop() {
  logic::next_stop(s.t);
  render();
}

inline void set_direction(int half) {
  logic::set_direction(s.t, half);
  render();
}

}  // namespace tab5_tube
