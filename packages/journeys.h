// The Journeys pane: one card per person, each row one way to work or home laid out in time.
//
// What the cards show is journeys_logic (tools/logic/journeys_logic.py, shared with the Tab M8): which way each card
// faces, the rows sorted with the fastest marked, the bars to one scale per card, the drives' traffic, the arrival
// times and staleness. The panel publishes the directions (journey_directions) and Home Assistant answers with some
// people's places and options, segment by segment (panel_journeys): transit every few minutes, drives less often
// (Waze's request quota). This file hands those to the logic and applies what it works out to the widgets, which
// bind_panes (dashboard-house.yaml) lists at boot.
#pragma once

#include <algorithm>
#include <cstdint>
#include <string>
#include <vector>

#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"
#include "lvgl.h"
#include "dashboard-format.h"
#include "dashboard-panes.h"
#include "dashboard-theme.h"
#include "journeys_logic.h"

namespace tab5_journeys {

using namespace esphome;
using namespace tab5_dashboard;
namespace logic = journeys_logic;

constexpr int SEGS = logic::SEGS;  // segments a row's bar can show (journeys.py)
static_assert(SEGS == tab5_layout::JOURNEY_SEGS && logic::TRACK == tab5_layout::JOURNEY_TRACK,
              "journeys_logic and the widgets share the bar's size");

struct SegView {  // one piece of a bar: a block with its text, a dotted line for a walk, a caption under it
  lv_obj_t *block, *text, *walk, *caption;
  lv_point_precise_t points[2]{};  // x 0 until first set
};

struct RowView {
  lv_obj_t *box, *name, *fastest, *note, *track, *captions, *caption, *total, *unit, *arrive;
  std::vector<SegView> segs;
};

struct Person {  // a card's widgets, in journeys_logic's order
  lv_obj_t *subtitle, *dir[2], *dir_label[2];
  std::vector<RowView> rows;
  uint32_t received{0};  // millis() of its last update
};

struct Widgets {
  lv_obj_t *updated;
};

struct State {
  bool bound{false};  // set last by bind_panes
  std::vector<Person> people;
  Widgets w;
  logic::Journeys j;  // the people's options and directions, and what journeys_logic last worked out
  bool shown{false};
};
inline State s;

// ------------------------------------------------------------------ binding (bind_panes)

// Each row's segments, made once in its track and caption strip.
inline void make_segments(const lv_font_t *text_font, const lv_font_t *caption_font) {
  for (auto &person : s.people) {
    for (auto &row : person.rows) {
      row.segs.resize(SEGS);
      for (auto &sv : row.segs) {
        sv.block = lv_obj_create(row.track);
        lv_obj_remove_style_all(sv.block);
        lv_obj_set_clickable(sv.block, false);
        lv_obj_set_scrollable(sv.block, false);
        tab5_dashboard::style_bg_opa(sv.block, LV_OPA_COVER, LV_PART_MAIN);
        lv_obj_set_hidden(sv.block, true);
        sv.text = lv_label_create(sv.block);
        lv_obj_set_style_text_font(sv.text, text_font, LV_PART_MAIN);
        ink(sv.text, theme_logic::WHITE);
        lv_obj_center(sv.text);
        sv.walk = lv_line_create(row.track);
        lv_obj_set_style_line_width(sv.walk, logic::WALK_LINE, LV_PART_MAIN);
        lv_obj_set_style_line_rounded(sv.walk, true, LV_PART_MAIN);
        lv_obj_set_style_line_dash_width(sv.walk, logic::WALK_DASH, LV_PART_MAIN);
        lv_obj_set_style_line_dash_gap(sv.walk, logic::WALK_GAP, LV_PART_MAIN);
        lv_obj_set_hidden(sv.walk, true);
        sv.caption = lv_label_create(row.captions);
        lv_obj_set_style_text_font(sv.caption, caption_font, LV_PART_MAIN);
        lv_obj_set_style_text_align(sv.caption, LV_TEXT_ALIGN_CENTER, LV_PART_MAIN);
        lv_label_set_long_mode(sv.caption, LV_LABEL_LONG_DOT);
        lv_obj_set_height(sv.caption, lv_font_get_line_height(caption_font));  // one line: dots, not a wrap
        lv_obj_set_hidden(sv.caption, true);
      }
    }
  }
}

// ------------------------------------------------------------------ data

// Strings and numbers arrive as ESPHome's vectors (FixedVector in an API action): any indexable list will do.
// `who` lists the people this update is for; everyone else keeps their rows. Options and their segments come in two
// runs: option i has opt_segs[i] segments, taken in turn from the seg_ lists.
template<typename Texts, typename Numbers>
void receive(const Texts &who, const Texts &dirs, const Texts &places, const Texts &addresses,
             const Texts &opt_people, const Texts &opt_dirs, const Texts &opt_names, const Texts &opt_notes,
             const Texts &opt_captions, const Numbers &opt_alerts, const Numbers &opt_segs, const Texts &seg_kinds,
             const Numbers &seg_mins, const Texts &seg_labels, const Numbers &seg_usual) {
  std::vector<bool> updated(s.people.size(), false);
  for (size_t i = 0; i < std::min({who.size(), dirs.size(), places.size(), addresses.size()}); i++) {
    const int p = logic::person_of(who[i]);
    if (p < 0 || p >= static_cast<int>(s.people.size())) continue;
    updated[p] = true;
    logic::begin(s.j, p, dirs[i], places[i], addresses[i], s.j.now);
    s.people[p].received = millis();
  }
  const size_t n = std::min({opt_people.size(), opt_dirs.size(), opt_names.size(), opt_notes.size(),
                             opt_captions.size(), opt_alerts.size(), opt_segs.size()});
  const size_t m = std::min({seg_kinds.size(), seg_mins.size(), seg_labels.size(), seg_usual.size()});
  size_t next = 0;
  for (size_t i = 0; i < n; i++) {
    const int p = logic::person_of(opt_people[i]);
    const bool ours = p >= 0 && p < static_cast<int>(updated.size()) && updated[p];
    const int o = ours ? logic::option(s.j, p, opt_dirs[i], opt_names[i], opt_notes[i], opt_captions[i],
                                       opt_alerts[i] != 0)
                       : -1;
    for (int k = 0; k < opt_segs[i] && next < m; k++, next++)
      logic::segment(s.j, p, o, seg_kinds[next], seg_mins[next], seg_usual[next], seg_labels[next]);
  }
  ESP_LOGD("journeys", "%u options", static_cast<unsigned>(n));
}

// "W H": each card's direction, in house.yaml's order (journey_directions).
inline std::string directions() { return logic::directions(s.j); }

// ------------------------------------------------------------------ drawing

inline void draw_bar(RowView &row, const logic::RowView &d) {
  for (int i = 0; i < SEGS; i++) {
    SegView &sv = row.segs[i];
    const logic::SegView &e = d.segs[i];
    lv_obj_set_hidden(sv.block, !e.shown || e.walk);
    lv_obj_set_hidden(sv.walk, !e.shown || !e.walk);
    lv_obj_set_hidden(sv.caption, !e.shown || e.caption.empty());
    if (!e.shown) continue;
    if (e.walk) {
      // A line e.h thick down the middle of the box journeys_logic gives, its round ends inside it.
      lv_obj_set_pos(sv.walk, e.x, e.y);
      lv_obj_set_size(sv.walk, e.w, e.h);
      const auto half = static_cast<lv_value_precise_t>(e.h / 2);
      const auto end = static_cast<lv_value_precise_t>(std::max(e.h / 2, e.w - e.h / 2));
      if (sv.points[1].x != end || sv.points[0].x != half || sv.points[0].y != half) {  // setting points repaints
        sv.points[0] = {half, half};
        sv.points[1] = {end, half};
        lv_line_set_points(sv.walk, sv.points, 2);
      }
      tab5_dashboard::style_line_color(sv.walk, lv_color_hex(shade(e.fill)), LV_PART_MAIN);
      continue;
    }
    lv_obj_set_pos(sv.block, e.x, e.y);
    lv_obj_set_size(sv.block, e.w, e.h);
    tab5_dashboard::style_radius(sv.block, e.radius, LV_PART_MAIN);
    tab5_dashboard::style_bg_color(sv.block, lv_color_hex(shade(e.fill, static_cast<uint32_t>(e.rgb))), LV_PART_MAIN);
    // The line name with its minutes if it fits the block, else the minutes alone (journeys_logic's brief).
    lv_point_t size;
    lv_text_get_size(&size, e.text.c_str(), lv_obj_get_style_text_font(sv.text, LV_PART_MAIN), 0, 0, LV_COORD_MAX,
                     LV_TEXT_FLAG_NONE);
    const bool fits = size.x <= e.w - 2 * logic::BLOCK_PAD;
    tab5_dashboard::label_text(sv.text, (fits ? e.text : e.brief).c_str());
    if (!e.caption.empty()) {
      lv_obj_set_pos(sv.caption, e.x, 0);
      lv_obj_set_width(sv.caption, e.w);
      tab5_dashboard::label_text(sv.caption, e.caption.c_str());
      ink(sv.caption, e.caption_ink);
    }
  }
}

inline void render_person(int index) {
  Person &person = s.people[index];
  const logic::Card &d = s.j.cards[index];
  tab5_dashboard::label_text(person.subtitle, d.subtitle.c_str());
  for (int k = 0; k < 2; k++) {
    fill(person.dir[k], d.dir_fill[k]);
    ink(person.dir_label[k], d.dir_ink[k]);
  }
  for (size_t r = 0; r < person.rows.size(); r++) {
    RowView &row = person.rows[r];
    const logic::RowView &e = d.rows[r];
    tab5_dashboard::label_text(row.name, e.name.c_str());
    ink(row.name, e.name_ink);
    fill(row.box, e.fill);
    lv_obj_set_hidden(row.fastest, !e.fastest);
    tab5_dashboard::label_text(row.note, e.note.c_str());
    ink(row.note, e.note_ink);
    tab5_dashboard::label_text(row.caption, e.caption.c_str());
    lv_obj_set_hidden(row.caption, e.caption.empty());
    tab5_dashboard::label_text(row.total, e.total.c_str());
    tab5_dashboard::label_text(row.unit, e.unit.c_str());
    tab5_dashboard::label_text(row.arrive, e.arrive.c_str());
    draw_bar(row, e);
  }
}

// Each person's age: seconds since their last update.
inline void read_ages() {
  for (size_t p = 0; p < s.people.size(); p++)
    s.j.people[p].age = static_cast<int>((millis() - s.people[p].received) / 1000);
}

inline void render() {
  if (!s.bound || !s.shown) return;  // shown(true) renders on arrival
  read_ages();
  logic::update(s.j);
  if (s.w.updated != nullptr) {
    tab5_dashboard::label_text(s.w.updated, s.j.header.c_str());
    fill(s.w.updated, s.j.header_fill);
    ink(s.w.updated, s.j.header_ink);
  }
  for (size_t i = 0; i < s.people.size(); i++) render_person(i);
}

// ------------------------------------------------------------------ calls from the widgets and the clock

inline void shown(bool on) {
  s.shown = on;
  if (!on) return;
  read_ages();
  logic::show(s.j);  // drops a card's options from an earlier visit
  render();
}

inline void tick(int now, int day) {  // every few seconds: the clock, arrival times, the switch at noon, staleness
  if (!logic::tick(s.j, now, day)) return;  // nothing shown changes within a minute
  if (s.shown) render();
}

inline void set_direction(int person, int half) {
  logic::set_direction(s.j, person, half);
  render();
}

}  // namespace tab5_journeys
