// The Journeys pane: one card per person, each row one way to work or home laid out in time.
//
// Who the cards are for comes from house.yaml: bind_panes (dashboard-house.yaml) fills the lists at boot. Each card
// faces To work before `home_after` and Home after it; a tap on its switch overrides that until the next half-day.
// The panel publishes the directions (journey_directions) and Home Assistant answers with some people's places and
// options, segment by segment (panel_journeys): transit every few minutes, drives less often (Waze's request quota).
// Here the rows are sorted, the fastest marked, the bars drawn to one scale per card, and the arrival times kept up to
// date between updates.
#pragma once

#include <algorithm>
#include <cmath>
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

namespace tab5_journeys {

using namespace esphome;
using namespace tab5_dashboard;

constexpr int SEGS = tab5_layout::JOURNEY_SEGS;      // segments a row's bar can show (journeys.py)
constexpr int SEG_GAP = tab5_layout::JOURNEY_SEG_GAP;
constexpr int TRACK = tab5_layout::JOURNEY_TRACK;    // the bar's width
constexpr int STALE_POLLS = 3;  // a card not updated for this many polls and a minute while the pane shows: say so
constexpr uint32_t WHITE = 0xFFFFFF, GREY_LINE = 0x7D8C84;
constexpr uint32_t TRAFFIC[] = {0x3F8C64, 0xD9952E, 0xC8452E};  // usual, slow, queue
constexpr float SLOW = 1.15f, QUEUE = 1.5f;  // time now over the usual time, per stretch
const char *const TRAFFIC_WORD[] = {"", "slow", "queue"};

enum class Kind : uint8_t { Walk, Gap, Ride, Road };

struct LineInfo {
  const char *key, *name;
  uint32_t colour;
};

struct Segment {
  Kind kind;
  int mins, usual;
  std::string label;  // a ride's TfL line id, or a stretch of road's name
};

struct Option {  // one way to go, as Home Assistant sent it
  int person;
  char dir;
  std::string name, note, caption;
  bool alert;
  std::vector<Segment> segs;
  int total;
  int at;  // minutes after midnight when it arrived, -1 if the clock wasn't set
};

struct SegView {  // one piece of a bar: a block with its text, a dotted line for a walk, a caption under it
  lv_obj_t *block, *text, *walk, *caption;
  lv_point_precise_t points[2]{};  // x 0 until first set
};

struct RowView {
  lv_obj_t *box, *name, *fastest, *note, *track, *captions, *caption, *total, *unit, *arrive;
  std::vector<SegView> segs;
};

struct Person {
  const char *key;
  bool drive;
  lv_obj_t *subtitle, *dir[2], *dir_label[2];
  std::vector<RowView> rows;
  char chosen{0};       // a tap's direction, kept until `chosen_half` passes; 0: by the time of day
  int chosen_half{-1};
  char answered{0};     // the direction Home Assistant last answered for
  std::string place, address;
  uint32_t received{0};  // millis() of its last update, 0: none yet

  uint32_t stale_ms() const {
    return (STALE_POLLS * (drive ? tab5_layout::JOURNEY_DRIVE_EVERY : tab5_layout::JOURNEY_TRANSIT_EVERY) + 1) * 60000u;
  }
  uint32_t age() const { return received ? millis() - received : 0; }
  bool stale() const { return received && age() > stale_ms(); }
};

struct Widgets {
  lv_obj_t *updated;
};

struct State {
  bool bound{false};  // set last by bind_panes
  std::vector<LineInfo> lines;
  std::vector<Person> people;
  std::vector<Option> options;
  Widgets w;
  int home_after{720};  // minutes after midnight
  int now{-1}, day{-1};  // minutes after midnight and day of the year, -1 until the clock is set
  bool shown{false};
};
inline State s;

inline const char *DIRS = "WH";  // the switch's halves: To work, Home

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
        tab5_dashboard::style_text_color(sv.text, lv_color_hex(WHITE), LV_PART_MAIN);
        lv_obj_center(sv.text);
        sv.walk = lv_line_create(row.track);
        lv_obj_set_style_line_width(sv.walk, 6, LV_PART_MAIN);
        lv_obj_set_style_line_rounded(sv.walk, true, LV_PART_MAIN);
        lv_obj_set_style_line_dash_width(sv.walk, 6, LV_PART_MAIN);
        lv_obj_set_style_line_dash_gap(sv.walk, 5, LV_PART_MAIN);
        lv_obj_set_hidden(sv.walk, true);
        sv.caption = lv_label_create(row.captions);
        lv_obj_set_style_text_font(sv.caption, caption_font, LV_PART_MAIN);
        lv_obj_set_style_text_align(sv.caption, LV_TEXT_ALIGN_CENTER, LV_PART_MAIN);
        lv_label_set_long_mode(sv.caption, LV_LABEL_LONG_DOT);
        lv_obj_set_hidden(sv.caption, true);
      }
    }
  }
}

// ------------------------------------------------------------------ data

inline int person_index(const std::string &key) {
  for (size_t i = 0; i < s.people.size(); i++) if (key == s.people[i].key) return i;
  return -1;
}

inline Kind kind_of(const std::string &text) {
  return text == "walk" ? Kind::Walk : text == "ride" ? Kind::Ride : text == "road" ? Kind::Road : Kind::Gap;
}

// A bar holds SEGS segments: fold a longer trip's tail into its last one, so the bar still spans the whole trip.
inline void fit(std::vector<Segment> &segs) {
  while (segs.size() > static_cast<size_t>(SEGS)) {
    Segment last = std::move(segs.back());
    segs.pop_back();
    Segment &into = segs.back();
    if (last.mins > into.mins) std::swap(into.kind, last.kind), std::swap(into.label, last.label);
    into.mins += last.mins;
    into.usual += last.usual;
  }
}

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
    const int p = person_index(who[i]);
    if (p < 0) continue;
    updated[p] = true;
    s.people[p].answered = dirs[i].empty() ? 0 : dirs[i][0];
    s.people[p].place = places[i];
    s.people[p].address = addresses[i];
    s.people[p].received = std::max<uint32_t>(1, millis());
  }
  s.options.erase(std::remove_if(s.options.begin(), s.options.end(), [&](const Option &o) { return updated[o.person]; }),
                  s.options.end());
  const size_t n = std::min({opt_people.size(), opt_dirs.size(), opt_names.size(), opt_notes.size(),
                             opt_captions.size(), opt_alerts.size(), opt_segs.size()});
  const size_t m = std::min({seg_kinds.size(), seg_mins.size(), seg_labels.size(), seg_usual.size()});
  size_t next = 0;
  for (size_t i = 0; i < n; i++) {
    const size_t count = std::max<int>(0, opt_segs[i]);
    Option o{person_index(opt_people[i]), opt_dirs[i].empty() ? '\0' : opt_dirs[i][0], opt_names[i], opt_notes[i],
             opt_captions[i], opt_alerts[i] != 0, {}, 0, s.now};
    for (size_t k = 0; k < count && next < m; k++, next++) {
      o.segs.push_back({kind_of(seg_kinds[next]), std::max<int>(0, seg_mins[next]), std::max<int>(0, seg_usual[next]),
                        seg_labels[next]});
      o.total += o.segs.back().mins;
    }
    fit(o.segs);
    if (o.person >= 0 && updated[o.person] && !o.segs.empty()) s.options.push_back(std::move(o));
  }
  ESP_LOGD("journeys", "%u options", static_cast<unsigned>(s.options.size()));
}

inline int half_day() { return s.now < 0 ? -1 : s.day * 2 + (s.now >= s.home_after); }

inline char direction(const Person &person) {
  if (person.chosen && person.chosen_half == half_day()) return person.chosen;
  return s.now >= s.home_after ? 'H' : 'W';
}

// "W H": each card's direction, in house.yaml's order (journey_directions).
inline std::string directions() {
  std::string out;
  for (const auto &person : s.people) {
    if (!out.empty()) out += ' ';
    out += direction(person);
  }
  return out;
}

inline const LineInfo *line(const std::string &key) {
  for (const auto &l : s.lines) if (key == l.key) return &l;
  return nullptr;
}

inline int traffic(const Segment &seg) {
  const float ratio = seg.usual > 0 ? static_cast<float>(seg.mins) / seg.usual : 1.0f;
  return ratio > QUEUE ? 2 : ratio > SLOW ? 1 : 0;
}

// A drive's note: what the traffic adds now, and where it is worst.
inline std::string drive_note(const Option &o, bool *alert) {
  int usual = 0, worst = -1;
  float worst_ratio = 0;
  for (size_t i = 0; i < o.segs.size(); i++) {
    const auto &seg = o.segs[i];
    usual += seg.usual;
    const float ratio = seg.usual > 0 ? static_cast<float>(seg.mins) / seg.usual : 1.0f;
    if (traffic(seg) > 0 && ratio > worst_ratio) worst_ratio = ratio, worst = i;
  }
  const int extra = o.total - usual;
  *alert = worst >= 0 && extra > 0;
  if (*alert)
    return str_sprintf("+%d min: %s %s", extra, o.segs[worst].label.c_str(), TRAFFIC_WORD[traffic(o.segs[worst])]);
  return "Usual traffic";
}

// ------------------------------------------------------------------ drawing

inline std::string clock(int minutes) {
  minutes = ((minutes % 1440) + 1440) % 1440;
  return str_sprintf("%02d:%02d", minutes / 60, minutes % 60);
}

// Widths for a row's segments at `scale` pixels a minute: at least 10 px (42 for a stretch of road, to hold its
// name), shrunk to fit the bar when the minimums push it over.
inline std::vector<int> widths(const Option &o, float scale) {
  const int count = std::min<int>(o.segs.size(), SEGS);
  const int room = TRACK - SEG_GAP * (count - 1);
  std::vector<int> out(count);
  for (int pass = 0; pass < 4; pass++) {
    int used = 0;
    for (int i = 0; i < count; i++) {
      const int least = o.segs[i].kind == Kind::Road ? 42 : 10;
      out[i] = std::max(least, static_cast<int>(std::lround(o.segs[i].mins * scale)));
      used += out[i];
    }
    if (used <= room) break;
    scale *= static_cast<float>(room) / used;
  }
  return out;
}

inline void draw_bar(RowView &row, const Option &o, float scale) {
  const auto w = widths(o, scale);
  int x = 0;
  for (int i = 0; i < SEGS; i++) {
    SegView &sv = row.segs[i];
    const bool used = i < static_cast<int>(w.size());
    lv_obj_set_hidden(sv.block, !used || o.segs[i].kind == Kind::Walk);
    lv_obj_set_hidden(sv.walk, !used || o.segs[i].kind != Kind::Walk);
    lv_obj_set_hidden(sv.caption, !used || o.segs[i].kind != Kind::Road);
    if (!used) continue;
    const Segment &seg = o.segs[i];
    const int width = w[i];
    if (seg.kind == Kind::Walk) {
      lv_obj_set_pos(sv.walk, x, 9);
      lv_obj_set_size(sv.walk, width, 6);
      const auto end = static_cast<lv_value_precise_t>(std::max(3, width - 3));
      if (sv.points[1].x != end || sv.points[0].x != 3) {  // setting the points always repaints the line
        sv.points[0] = {3, 3};
        sv.points[1] = {end, 3};
        lv_line_set_points(sv.walk, sv.points, 2);
      }
      tab5_dashboard::style_line_color(sv.walk, lv_color_hex(c(WALK)), LV_PART_MAIN);
    } else {
      const int h = seg.kind == Kind::Gap ? 8 : 24;
      lv_obj_set_pos(sv.block, x, (24 - h) / 2);
      lv_obj_set_size(sv.block, width, h);
      tab5_dashboard::style_radius(sv.block, seg.kind == Kind::Gap ? 4 : 6, LV_PART_MAIN);
      uint32_t colour = c(CHANGE);
      std::string text;
      if (seg.kind == Kind::Ride) {
        const LineInfo *info = line(seg.label);
        colour = info ? info->colour : GREY_LINE;
        const std::string name = info ? info->name : seg.label;
        text = width >= 70 ? name + " " + std::to_string(seg.mins) : width >= 34 ? std::to_string(seg.mins) : "";
      } else if (seg.kind == Kind::Road) {
        colour = TRAFFIC[traffic(seg)];
        text = width >= 34 ? std::to_string(seg.mins) : "";
        lv_obj_set_pos(sv.caption, x, 0);
        lv_obj_set_width(sv.caption, width);
        tab5_dashboard::label_text(sv.caption, width >= 30 ? seg.label.c_str() : "");
        tab5_dashboard::style_text_color(sv.caption, lv_color_hex(c(MUTED)), LV_PART_MAIN);
      }
      tab5_dashboard::style_bg_color(sv.block, lv_color_hex(colour), LV_PART_MAIN);
      tab5_dashboard::label_text(sv.text, text.c_str());
    }
    x += width + SEG_GAP;
  }
}

inline void clear_row(RowView &row, const char *name) {
  tab5_dashboard::label_text(row.name, name);
  tab5_dashboard::style_text_color(row.name, lv_color_hex(c(MUTED)), LV_PART_MAIN);
  tab5_dashboard::style_bg_opa(row.box, LV_OPA_TRANSP, LV_PART_MAIN);
  lv_obj_set_hidden(row.fastest, true);
  for (auto *label : {row.note, row.caption, row.total, row.unit, row.arrive}) tab5_dashboard::label_text(label, "");
  for (auto &sv : row.segs) {
    lv_obj_set_hidden(sv.block, true);
    lv_obj_set_hidden(sv.walk, true);
    lv_obj_set_hidden(sv.caption, true);
  }
}

inline void render_person(int index) {
  Person &person = s.people[index];
  const char dir = direction(person);
  const bool to_work = dir == 'W';
  // The subtitle: where to, or where from.
  std::string subtitle;
  if (!person.place.empty()) {
    subtitle = to_work ? "to " + person.place + (person.address.empty() ? "" : ", " + person.address)
                       : "home from " + person.place;
  }
  tab5_dashboard::label_text(person.subtitle, subtitle.c_str());
  for (int k = 0; k < 2; k++) {
    const bool on = DIRS[k] == dir;
    tab5_dashboard::style_bg_color(person.dir[k], lv_color_hex(on ? c(ACCENT) : c(SURFACE)), LV_PART_MAIN);
    tab5_dashboard::style_text_color(person.dir_label[k], lv_color_hex(on ? WHITE : c(INK)), LV_PART_MAIN);
  }
  // Its options in this direction, quickest first.
  std::vector<const Option *> list;
  for (const auto &o : s.options) if (o.person == index && o.dir == dir) list.push_back(&o);
  std::stable_sort(list.begin(), list.end(), [](const Option *a, const Option *b) { return a->total < b->total; });
  // One scale for the card, so its bars compare: the one that needs the most room fills the bar.
  float scale = TRACK;
  for (const auto *o : list) {
    const int gaps = SEG_GAP * (std::min<int>(o->segs.size(), SEGS) - 1);
    scale = std::min(scale, static_cast<float>(TRACK - gaps) / std::max(1, o->total));
  }
  for (size_t r = 0; r < person.rows.size(); r++) {
    RowView &row = person.rows[r];
    if (r >= list.size()) {
      const bool waiting = !person.received || person.answered != dir;
      clear_row(row, r > 0 ? "" : waiting ? "Waiting for journeys" : "No routes found");
      continue;
    }
    const Option &o = *list[r];
    const bool fastest = list.size() > 1 && r == 0;
    bool alert = o.alert;
    const std::string note = person.drive ? drive_note(o, &alert) : o.note;
    tab5_dashboard::label_text(row.name, o.name.c_str());
    tab5_dashboard::style_text_color(row.name, lv_color_hex(c(INK)), LV_PART_MAIN);
    tab5_dashboard::style_bg_opa(row.box, fastest ? LV_OPA_COVER : LV_OPA_TRANSP, LV_PART_MAIN);
    tab5_dashboard::style_bg_color(row.box, lv_color_hex(c(SAGE)), LV_PART_MAIN);
    lv_obj_set_hidden(row.fastest, !fastest);
    tab5_dashboard::label_text(row.note, note.c_str());
    tab5_dashboard::style_text_color(row.note, lv_color_hex(alert ? c(ALERT_INK) : c(MUTED)), LV_PART_MAIN);
    tab5_dashboard::label_text(row.caption, o.caption.c_str());
    lv_obj_set_hidden(row.caption, person.drive);
    draw_bar(row, o, scale);
    if (o.total < 60) {
      tab5_dashboard::label_text(row.total, std::to_string(o.total).c_str());
      tab5_dashboard::label_text(row.unit, "min");
    } else {
      tab5_dashboard::label_text(row.total, str_sprintf("%d h %02d", o.total / 60, o.total % 60).c_str());
      tab5_dashboard::label_text(row.unit, "");
    }
    // A drive leaves whenever you do; a transit trip's total runs to a timetabled arrival, counted from its update.
    const int from = person.drive || o.at < 0 ? s.now : o.at;
    const std::string arrive = from < 0 ? std::string("") : "arrive " + clock(from + o.total);
    tab5_dashboard::label_text(row.arrive, arrive.c_str());
  }
}

inline void render_header() {
  if (s.w.updated == nullptr) return;
  bool any = false, stale = false;
  uint32_t age = 0;
  for (const auto &person : s.people) {
    any |= person.received != 0;
    if (person.stale()) stale = true, age = std::max(age, person.age());
  }
  const std::string text = !any ? std::string("Waiting for journeys")
                           : stale ? str_sprintf("No update for %u min", static_cast<unsigned>(age / 60000))
                           : s.now < 0 ? std::string("Leaving now")
                                       : "Leaving now · " + clock(s.now);
  tab5_dashboard::label_text(s.w.updated, text.c_str());
  tab5_dashboard::style_bg_opa(s.w.updated, stale ? LV_OPA_COVER : LV_OPA_TRANSP, LV_PART_MAIN);
  tab5_dashboard::style_bg_color(s.w.updated, lv_color_hex(c(ALERT)), LV_PART_MAIN);
  tab5_dashboard::style_text_color(s.w.updated, lv_color_hex(stale ? c(ALERT_INK) : c(MUTED)), LV_PART_MAIN);
}

inline void render() {
  if (!s.bound || !s.shown) return;  // shown(true) renders on arrival
  render_header();
  for (size_t i = 0; i < s.people.size(); i++) render_person(i);
}

// ------------------------------------------------------------------ calls from the widgets and the clock

inline void shown(bool on) {
  s.shown = on;
  if (!on) return;
  // Home Assistant asks only while the pane shows: options from an earlier visit are out of date, not late.
  for (size_t p = 0; p < s.people.size(); p++) {
    if (!s.people[p].stale()) continue;
    s.people[p].received = 0;
    s.options.erase(std::remove_if(s.options.begin(), s.options.end(),
                                   [p](const Option &o) { return o.person == static_cast<int>(p); }),
                    s.options.end());
  }
  render();
}

inline void tick(int now, int day) {  // every few seconds: the clock, arrival times, the switch at noon, staleness
  if (now == s.now && day == s.day) return;  // nothing shown changes within a minute
  s.now = now;
  s.day = day;
  if (s.shown) render();
}

inline void set_direction(int person, int half) {
  if (person < 0 || person >= static_cast<int>(s.people.size())) return;
  Person &p = s.people[person];
  const char d = DIRS[half & 1];
  // Back to the time of day's own direction is no override at all.
  p.chosen = d == (s.now >= s.home_after ? 'H' : 'W') ? 0 : d;
  p.chosen_half = half_day();
  render();
}

}  // namespace tab5_journeys
