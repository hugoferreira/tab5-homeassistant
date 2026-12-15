// The Home scene's behaviour: day and night, the weather in the sky, Christmas lights, festivities and the household's
// celebrations, Yoshi's poses, hats and bed hours, and the animation of fireworks, lanterns, bats, petals and his run. The numbers and the widgets come from
// dashboard-scene.h (generated from tools/dashboard/sky.py, festive.py and golden.py); packages/scene.yaml
// calls these functions from sensors, timers and debug actions.
//
// The scene has two views with widgets of their own: the Home hero, and full screen (the screensaver). Only the view
// on show is kept up to date and moves; show_view switches, and the caller then runs update_scene so the view
// catches up. Numbers in dashboard-scene.h are in hero units; a view's Layout (g) turns them into its pixels.
#pragma once

#include <cctype>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "esphome/core/hal.h"
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"
#include "lvgl.h"
#include "dashboard-format.h"
#include "dashboard-scene.h"

namespace tab5_scene {

// Home Assistant's weather states fall into seven skies.
enum class Sky : uint8_t { NONE, CLEAR, PART, CLOUD, RAIN, SNOW, FOG, STORM };

inline Sky sky_of(const std::string &state) {
  if (state == "sunny" || state == "clear-night" || state == "windy") return Sky::CLEAR;
  if (state == "partlycloudy") return Sky::PART;
  if (state == "cloudy" || state == "windy-variant" || state == "exceptional") return Sky::CLOUD;
  if (state == "rainy" || state == "pouring" || state == "hail") return Sky::RAIN;
  if (state == "snowy" || state == "snowy-rainy") return Sky::SNOW;
  if (state == "fog") return Sky::FOG;
  if (state == "lightning" || state == "lightning-rainy") return Sky::STORM;
  return Sky::NONE;
}

// The local date and time, or valid = false before the clock is set.
struct Date {
  bool valid{false};
  int year{0}, month{0}, day{0}, hour{0}, minute{0};
  int64_t timestamp{0};
};

template<typename Time> Date date_of(const Time &t) {  // from ESPHome's time (ESPTime)
  return t.is_valid() ? Date{true, t.year, t.month, t.day_of_month, t.hour, t.minute, static_cast<int64_t>(t.timestamp)} : Date{};
}

// What the house is doing, for Yoshi's pose.
struct Senses {
  bool home, in_bed, leak, entrance_open, known;  // known: the clock or the sun has been read, so a wake is real
};

// A trip: legs played in turn, a step every ANNIVERSARY_TICKS while the scene moves. WALK and RUN go to (x, y) in a
// pose stepped a frame a step, facing the way he goes; HOLD plays a pose for `steps`, turning him first if `face`.
enum class Move : uint8_t { HOLD, WALK, RUN };
struct Leg {
  Move move;
  const char *pose;
  float x, y;
  int steps;
  int8_t face;  // -1 left, 1 right, 0 as he is
};
struct Trip {
  static constexpr int MAX = 2 * PLAY_LAPS + 2;
  Leg legs[MAX];
  int count{0}, at{0}, steps{0};
  bool loop{false};   // again from the first leg (the anniversary's run)
  bool night{false};  // to tonight's spot
  void clear() { *this = Trip{}; }
  bool active() const { return count > 0; }
  Trip &hold(const char *pose, int n, int8_t face = 0) {
    if (count < MAX) legs[count++] = Leg{Move::HOLD, pose, 0, 0, n, face};
    return *this;
  }
  Trip &go(Move move, const char *pose, float x, float y) {
    if (count < MAX) legs[count++] = Leg{move, pose, x, y, 0, 0};
    return *this;
  }
};
inline constexpr int STEP_MS = 80 * ANNIVERSARY_TICKS;
inline constexpr int CIRCLING_STEPS = (CIRCLING_MS + STEP_MS - 1) / STEP_MS;

struct State {
  bool bound{false};  // set by bind_scene: sensors publishing during setup can reach the scene before it has widgets
  bool drawn{false};
  bool night{false};
  int moon{-1};  // tonight's phase, 0 new … 4 full … 7
  Sky sky{Sky::NONE};
  int fest{NONE};
  int celebration{-1};  // today's in celebrations when fest is BIRTHDAY or ANNIVERSARY; -1 for none (debug)
  int fest_override{-1}, celebration_override{-1}, xmas_override{-1}, daylight_override{-1};  // debug: -1 follows the calendar or the sun
  int bed_override{-1};  // debug: 0 up, 1 in bed, -1 follows the bed hours
  const Pose *pose{nullptr};
  // Yoshi
  float x{YOSHI_X}, y{YOSHI_Y};  // where he is: his frame's corner, hero units
  int8_t facing{-1};             // -1 left, 1 right
  int frame{0};                  // a stepped pose's frame, in its playback order
  Trip trip;
  Senses senses{};
  int spot{0};                         // tonight's spot (SPOTS), the sleeping pose and the way he faces there
  const char *night_pose{"asleep"};
  int8_t night_facing{-1};
  bool animating{false};  // the scene is on screen and the panel awake, so things move (animate)
};
inline State s;
inline int shown = HERO;  // the view on show: HERO, or FULL while the screensaver is up
inline View &view() { return views[shown]; }

// A list a view has fewer of than the other ends in nullptr: these skip it.
inline void show(lv_obj_t *obj, bool on) {
  if (obj != nullptr) lv_obj_set_hidden(obj, !on);
}

inline void set_bg(lv_obj_t *obj, uint32_t colour) {
  if (obj != nullptr) tab5_dashboard::style_bg_color(obj, lv_color_hex(colour), LV_PART_MAIN);
}

inline void tint(lv_obj_t *obj, uint32_t colour, lv_opa_t opa = LV_OPA_COVER) {
  if (obj == nullptr) return;
  tab5_dashboard::style_image_recolor(obj, lv_color_hex(colour), LV_PART_MAIN);
  tab5_dashboard::style_image_opa(obj, opa, LV_PART_MAIN);
}

inline void darken_at_night(lv_obj_t *obj) {
  tab5_dashboard::style_image_recolor(obj, lv_color_black(), LV_PART_MAIN);
  tab5_dashboard::style_image_recolor_opa(obj, s.night ? NIGHT_DARKEN : static_cast<lv_opa_t>(LV_OPA_TRANSP), LV_PART_MAIN);
}

// Days since the new moon of 2000-01-06 18:14 UTC, over the mean synodic month, in eighths.
inline int moon_phase(int64_t timestamp) {
  constexpr double SYNODIC = 29.530588853;
  const double days = (static_cast<double>(timestamp) - 947182440.0) / 86400.0;
  const double age = std::fmod(std::fmod(days, SYNODIC) + SYNODIC, SYNODIC);
  return static_cast<int>(std::floor(age / SYNODIC * 8.0 + 0.5)) % 8;
}

// ------------------------------------------------------------------ Yoshi
// He rests by the door by day and in tonight's spot (SPOTS) in bed. A trip takes him somewhere and back a step at a
// time, with the scene's motion: an outing, the anniversary's run, the walk to a sleeping spot. Poses face left; one
// played facing right is its mirrored twin (the name and BACK), where golden.py draws one.
inline int rnd(int n) { return static_cast<int>(esphome::random_uint32() % n); }

// Whether the view on show is on the screen: Home's page for the hero, the screensaver for full screen.
inline bool on_screen() {
  const Widgets &w = view().w;
  if (w.sky == nullptr) return false;
  return w.screen != nullptr ? !lv_obj_is_hidden(w.screen) : lv_obj_get_screen(w.sky) == lv_screen_active();
}

inline void place_hat() {
  const Widgets &w = view().w;
  const Pictures &pic = view().pic;
  const Layout &g = view().g;
  lv_obj_t *hat = w.hat;
  const Hat which = s.fest < FEST_COUNT ? HAT_OF[s.fest] : HAT_NONE;
  if (which == HAT_NONE || s.pose == nullptr || s.pose->hat_x < 0) {
    show(hat, false);
    return;
  }
  const lv_image_dsc_t *src = which == HAT_PARTY ? pic.hat_party : pic.hat_witch;
  const int hat_w = src->header.w, hat_h = src->header.h;  // HAT_W x HAT_H at the view's scale
  tab5_dashboard::image_src(hat, src);
  lv_obj_set_pos(hat, lv_obj_get_x(w.yoshi) + g.px(s.pose->hat_x) - hat_w / 2,
                 lv_obj_get_y(w.yoshi) + g.px(s.pose->hat_y) - hat_h + g.px(3));
  lv_image_set_pivot(hat, hat_w / 2, hat_h);
  lv_image_set_rotation(hat, s.pose->hat_deg * 10);
  darken_at_night(hat);
  show(hat, true);
}

inline int pose_index(const char *name) {
  for (int p = 0; p < POSE_COUNT; p++)
    if (std::strcmp(POSES[p].name, name) == 0) return p;
  return -1;
}

inline void place_yoshi() {
  const Widgets &w = view().w;
  const Layout &g = view().g;
  lv_obj_set_pos(w.yoshi, lv_obj_get_x(w.sky) + g.px(s.x), lv_obj_get_y(w.sky) + g.px(s.y));
}

inline void show_frame(int k) {  // a stepped pose's frame: k counts in the pose's playback order
  const int p = static_cast<int>(s.pose - POSES);
  s.frame = k % s.pose->frames;
  lv_image_set_src(view().w.yoshi, view().pic.frames[p][s.pose->order[s.frame]]);
}

// Plays a pose where Yoshi is, facing his way when it has a twin, unless it is already playing.
inline void set_pose(const char *name) {
  if (!s.bound) return;
  int p = -1;
  if (s.facing > 0) {
    char twin[40];
    std::snprintf(twin, sizeof twin, "%s%s", name, BACK);
    p = pose_index(twin);
  }
  if (p < 0) p = pose_index(name);
  if (p < 0) return;
  place_yoshi();
  const Pose &pose = POSES[p];
  if (s.pose == &pose) return;
  const Widgets &w = view().w;
  static const void *frames[MAX_FRAMES];
  for (int k = 0; k < pose.frames; k++) frames[k] = view().pic.frames[p][pose.order[k]];
  s.pose = &pose;
  lv_animimg_set_src(w.yoshi, frames, pose.frames);
  lv_animimg_set_duration(w.yoshi, pose.ms * pose.frames);
  lv_animimg_set_repeat_count(w.yoshi, LV_ANIM_REPEAT_INFINITE);
  lv_animimg_start(w.yoshi);
  if (pose.stepped) {  // the trip steps its frames with his movement
    lv_anim_delete(w.yoshi, nullptr);
    show_frame(0);
  }
  place_hat();
}

// Whether Yoshi is in bed: from BEDTIME to WAKE by the clock (house.yaml: scene), whatever the sun does. Before the
// clock is set, from sunset to sunrise.
inline bool in_bed(const Date &d, bool night_by_sun) {
  if (s.bed_override >= 0) return s.bed_override == 1;
  if (!d.valid) return night_by_sun;
  const int minute = d.hour * 60 + d.minute;
  return BEDTIME > WAKE ? minute >= BEDTIME || minute < WAKE : minute >= BEDTIME && minute < WAKE;
}

struct Place {
  float x, y;
};
inline Place door() { return {YOSHI_X, YOSHI_Y}; }
inline Place spot() {  // tonight's; one beyond the hero's edge is the door's while the hero shows
  const Spot &p = SPOTS[SPOTS[s.spot].full_only && shown != FULL ? 0 : s.spot];
  return {static_cast<float>(p.x), static_cast<float>(p.y)};
}
inline bool at(Place p) { return std::fabs(s.x - p.x) < 0.5f && std::fabs(s.y - p.y) < 0.5f; }

// ---- butterflies: in with an outing, around Yoshi (or ahead of him, chased), off to the top right when it ends
struct Flutter {
  bool on{false}, leaving{false}, chased{false};
  int tick{0};
  float x[BUTTERFLIES]{}, y[BUTTERFLIES]{};
};
inline Flutter flutter;

inline void butterflies_in(bool chased) {
  const Layout &g = view().g;
  flutter = Flutter{true, false, chased};
  for (int i = 0; i < BUTTERFLIES; i++) {
    flutter.x[i] = g.w + 20 + 40 * i;
    flutter.y[i] = 260 + 40 * i;
  }
  show(view().w.butterflies, true);
}

inline void butterflies_out(bool now) {
  if (!flutter.on) return;
  flutter.leaving = true;
  if (now) {
    flutter.on = false;
    show(view().w.butterflies, false);
  }
}

inline void animate_butterflies() {
  if (!flutter.on) return;
  Flutter &f = flutter;
  const Layout &g = view().g;
  lv_obj_t *layer = view().w.butterflies;
  f.tick++;
  const float head_x = s.x + 64, head_y = s.y + 20;  // the middle of his frame, about his head's height
  bool gone = true;
  for (int i = 0; i < BUTTERFLIES; i++) {
    float tx, ty, speed;
    if (f.leaving) {
      tx = g.w + 80, ty = -60, speed = 9;
    } else if (f.chased) {  // ahead of him whichever way he runs, just out of reach
      tx = head_x + s.facing * 90 + 25 * sinf(f.tick * 0.3f + i * 2);
      ty = head_y - 10 + 18 * sinf(f.tick * 0.25f + i);
      speed = RUN_STEP * 1.2f;
    } else {  // wandering about in front of him
      tx = head_x + 80 * sinf(f.tick * 0.045f + i * 2.1f);
      ty = head_y - 40 + 28 * sinf(f.tick * 0.07f + i * 1.3f);
      speed = 6;
    }
    const float dx = tx - f.x[i], dy = ty - f.y[i], d = std::sqrt(dx * dx + dy * dy);
    if (d > 80) speed = std::max(speed, 12.0f);  // on their way in
    if (d > speed) {
      f.x[i] += dx / d * speed;
      f.y[i] += dy / d * speed;
    } else {
      f.x[i] = tx, f.y[i] = ty;
    }
    gone = gone && (f.x[i] > g.w + 20 || f.y[i] < -BUTTERFLY_H);
    lv_obj_set_pos(lv_obj_get_child(layer, i), g.px(f.x[i] - BUTTERFLY_W / 2.0f),
                   g.px(f.y[i] + 4 * sinf(f.tick * 0.9f + i * 2)));
  }
  if (f.leaving && gone) butterflies_out(true);
}

// ---- trips
inline void cancel_trip() {
  s.trip.clear();
  butterflies_out(!s.animating);
}

// Nobody is watching: jump to where the trip ends.
inline void finish_trip() {
  const Trip &t = s.trip;
  for (int i = t.count - 1; i >= 0 && !t.loop; i--)
    if (t.legs[i].move != Move::HOLD) {
      s.x = t.legs[i].x, s.y = t.legs[i].y;
      break;
    }
  cancel_trip();
}

inline void refresh_yoshi(const Senses &now);

inline void next_leg() {
  Trip &t = s.trip;
  t.steps = 0;
  if (++t.at < t.count) return;
  if (t.loop) {
    t.at = 0;
    return;
  }
  cancel_trip();
  refresh_yoshi(s.senses);  // he has arrived: his resting pose
}

// A step of the trip, every ANNIVERSARY_TICKS while the scene moves: a frame, and a stride on the move.
inline void step_trip() {
  Trip &t = s.trip;
  if (!t.active()) return;
  const Leg &l = t.legs[t.at];
  if (l.move == Move::HOLD) {
    if (t.steps == 0) {
      if (l.face != 0) s.facing = l.face;
      set_pose(l.pose);
    }
    if (s.pose != nullptr && s.pose->stepped && flutter.on) {  // watching: he looks the way the first one is
      const float d = flutter.x[0] - (s.x + 64);
      show_frame(d < -25 ? 0 : d > 25 ? 2 : 1);  // left, up, right (golden.watching)
    }
    if (++t.steps >= l.steps) next_leg();
    return;
  }
  const float speed = l.move == Move::RUN ? RUN_STEP : WALK_STEP;
  const float dx = l.x - s.x, dy = l.y - s.y, d = std::sqrt(dx * dx + dy * dy);
  if (std::fabs(dx) > 0.5f) s.facing = dx > 0 ? 1 : -1;
  const bool arrived = d <= speed;
  if (arrived) {
    s.x = l.x, s.y = l.y;
  } else {
    s.x += dx / d * speed, s.y += dy / d * speed;
  }
  set_pose(l.pose);  // the twin facing his way, if it changed; places him
  show_frame(s.frame + 1);
  place_yoshi();
  if (arrived) next_leg();
}

// Butterflies need a dry day.
inline bool butterfly_weather() {
  return !s.night && (s.sky == Sky::NONE || s.sky == Sky::CLEAR || s.sky == Sky::PART || s.sky == Sky::CLOUD);
}

inline void play_run(const char *pose, Trip &t) {
  for (int i = 0; i < PLAY_LAPS; i++)
    t.go(Move::RUN, pose, RUN_FROM, YOSHI_Y).go(Move::RUN, pose, RUN_TO, YOSHI_Y);
  t.go(Move::RUN, pose, YOSHI_X, YOSHI_Y);
}

// An outing from the door: a play run with a toy, the pine, the pond (full screen; the pine in the hero), the
// butterflies watched or chased (on a dry day; else a play run).
inline void start_outing(Outing o) {
  cancel_trip();
  s.x = YOSHI_X, s.y = YOSHI_Y, s.facing = -1;
  if (o == POND && shown != FULL) o = PINE;
  if ((o == WATCH || o == CHASE) && !butterfly_weather()) o = PLAY;
  Trip &t = s.trip;
  switch (o) {
    case PLAY:
      play_run(TOYS[rnd(TOY_COUNT)], t);
      break;
    case PINE:
      t.go(Move::WALK, "walking", PINE_X, PINE_Y).hold("sniff_pine", HOLD_SNIFF_PINE).hold("peeing", HOLD_PEEING, -1);
      t.go(Move::WALK, "walking", YOSHI_X, YOSHI_Y);
      break;
    case POND:
      t.go(Move::WALK, "walking", POND_X, POND_Y).hold("sniff_pond", HOLD_SNIFF_POND);
      t.go(Move::WALK, "walking", YOSHI_X, YOSHI_Y);
      break;
    case WATCH:
      butterflies_in(false);
      t.hold("watching", HOLD_WATCHING);
      break;
    case CHASE:
      butterflies_in(true);
      play_run("running_tongue", t);
      break;
  }
}

// Tonight's spot: another one, a sleeping pose and a way to face, at random. He walks there and circles before
// he lies down, if the scene shows; otherwise he is simply there.
inline void new_night_spot() {
  int next = s.spot;
  for (int tries = 0; tries < 10 && (next == s.spot || (SPOTS[next].full_only && shown != FULL)); tries++)
    next = rnd(SPOT_COUNT);
  s.spot = next;
  s.night_pose = NIGHT_SPOTS[rnd(NIGHT_SPOT_COUNT)];
  s.night_facing = rnd(2) ? 1 : -1;
  cancel_trip();
  if (!s.bound || !s.animating) return;
  const Place p = spot();
  s.trip.night = true;
  s.trip.go(Move::WALK, "walking", p.x, p.y).hold("circling", CIRCLING_STEPS, s.night_facing);
}

// Most pressing first: a leak, the entrance open, someone just arrived (30 s), getting up (a stretch, where he
// slept), bed (tonight's spot), the anniversary (running with the bouquet), else resting by the door (lying down
// when someone is home, sitting otherwise) and, every so often, an outing.
inline void refresh_yoshi(const Senses &now) {
  if (!s.bound) return;
  s.senses = now;
  // A pose held for a while after an event. The deadline counts only while armed: millis() wraps after 49.7 days,
  // and an old deadline compared against it would read as in the future again for half of that.
  struct Hold {
    uint32_t until{0};
    bool armed{false};
    void start(uint32_t ms, uint32_t length) { until = ms + length, armed = true; }
    bool active(uint32_t ms) { return armed = armed && static_cast<int32_t>(until - ms) > 0; }
  };
  static Hold happy, stretch;
  static bool was_home = false, was_in_bed = true;
  const uint32_t ms = esphome::millis();
  static bool settled = false;  // no greeting for states restored at boot; latched, as millis() wraps
  settled = settled || ms > 60000;
  if (now.home && !was_home && settled) happy.start(ms, 30000);
  if (!now.in_bed && was_in_bed && settled && now.known) stretch.start(ms, 6000);
  was_home = now.home;
  was_in_bed = now.in_bed;
  Trip &t = s.trip;
  if (t.active() && !s.animating) finish_trip();
  const char *urgent = now.leak ? "sniffing" : now.entrance_open ? "alert" : happy.active(ms) ? "happy" : nullptr;
  if (urgent != nullptr) {  // at the door
    cancel_trip();
    const Place d = door();
    s.x = d.x, s.y = d.y, s.facing = -1;
    set_pose(urgent);
    return;
  }
  if (stretch.active(ms)) {
    cancel_trip();
    set_pose("stretch");
    return;
  }
  if (now.in_bed) {
    if (t.active() && !t.night) cancel_trip();
    if (t.active()) return;
    if (!at(spot())) {
      if (s.animating) {  // back to his spot (from the door, or bedtime)
        const Place p = spot();
        t.night = true;
        t.go(Move::WALK, "walking", p.x, p.y).hold("circling", CIRCLING_STEPS, s.night_facing);
        return;
      }
      const Place p = spot();
      s.x = p.x, s.y = p.y;
    }
    s.facing = s.night_facing;
    set_pose(s.night_pose);
    return;
  }
  if (t.active() && (t.night || t.loop != (s.fest == ANNIVERSARY))) cancel_trip();
  if (t.active()) return;
  if (s.fest == ANNIVERSARY) {
    if (s.animating) {
      t.loop = true;
      t.go(Move::RUN, "running", RUN_FROM, YOSHI_Y).go(Move::RUN, "running", RUN_TO, YOSHI_Y);
    } else {
      set_pose("running");
    }
    return;
  }
  if (!at(door())) {
    if (s.animating) {
      t.go(Move::WALK, "walking", YOSHI_X, YOSHI_Y);
      return;
    }
    const Place d = door();
    s.x = d.x, s.y = d.y;
  }
  s.facing = -1;
  set_pose(now.home ? "lying" : "awake");
  // The next outing: due OUTING_MIN_MS to OUTING_MAX_MS after the last, and taken once the scene shows.
  static uint32_t due = 0;
  static bool scheduled = false;
  if (!scheduled) due = ms + OUTING_MIN_MS + esphome::random_uint32() % (OUTING_MAX_MS - OUTING_MIN_MS), scheduled = true;
  if (static_cast<int32_t>(ms - due) >= 0 && s.animating) {
    scheduled = false;
    start_outing(OUTINGS[rnd(OUTING_COUNT)]);
  }
}

// Debug: an outing now ("play", "pine", "pond", "watch", "chase"), or "spot" for a new sleeping spot.
inline void debug_outing(const std::string &name) {
  if (name == "spot") return new_night_spot();
  for (int o = 0; o < OUTING_KINDS; o++)
    if (name == OUTING_NAMES[o]) start_outing(static_cast<Outing>(o));
}

// ------------------------------------------------------------------ the sky
inline void update_sky() {
  const Widgets &w = view().w;
  const Layout &g = view().g;
  const bool night = s.night;
  const Sky sky = s.sky;
  const Tints &t = night ? TINTS_NIGHT : TINTS_DAY;
  // The moon goes behind the clouds on a cloudy night and is hidden by rain, snow and storms.
  show(w.moon, night && s.moon >= 0 && (sky == Sky::CLEAR || sky == Sky::PART || sky == Sky::CLOUD ||
                                        sky == Sky::FOG || sky == Sky::NONE));
  show(w.stars, night && (sky == Sky::NONE || sky == Sky::CLEAR || sky == Sky::PART));
  // Rain, snow and storms tint the sky and the landscape; the weather, the land's snow, puddles and Yoshi stay crisp.
  const Shade shade = sky == Sky::RAIN ? SHADE_RAIN[night] : sky == Sky::SNOW ? SHADE_SNOW[night]
                      : sky == Sky::STORM ? SHADE_STORM[night] : Shade{0, LV_OPA_TRANSP};
  tab5_dashboard::style_bg_color(w.sky, lv_color_mix(lv_color_hex(shade.colour), lv_color_hex(night ? SKY_NIGHT : SKY_DAY),
                                                shade.opa), LV_PART_MAIN);
  tab5_dashboard::style_image_recolor(w.land, lv_color_hex(shade.colour), LV_PART_MAIN);
  tab5_dashboard::style_image_recolor_opa(w.land, shade.opa, LV_PART_MAIN);
  const bool sun = !night && (sky == Sky::CLEAR || sky == Sky::PART || sky == Sky::FOG);
  show(w.sun, sun);
  show(w.halo, !night && sky == Sky::CLEAR);
  if (sun) {
    const Disc &d = sky == Sky::PART ? SUN_PART : SUN_CLEAR;
    const int r = g.px(d.r);
    lv_obj_set_pos(w.sun, lv_obj_get_x(w.sky) + g.px(d.cx) - r, lv_obj_get_y(w.sky) + g.px(d.cy) - r);
    lv_obj_set_size(w.sun, 2 * r, 2 * r);
    tab5_dashboard::style_radius(w.sun, r, LV_PART_MAIN);
  }
  show(w.cloud_back, sky == Sky::CLOUD || sky == Sky::RAIN || sky == Sky::SNOW || sky == Sky::STORM);
  show(w.cloud_front, sky >= Sky::PART);
  show(w.cloud_far, sky == Sky::PART || sky == Sky::CLOUD);
  tint(w.cloud_back, sky == Sky::STORM ? t.heavy : sky == Sky::RAIN ? t.dark : t.mid);
  tint(w.cloud_front, sky == Sky::STORM ? t.dark : sky == Sky::RAIN ? t.mid : t.pale,
       sky == Sky::FOG ? OPA_FOG_CLOUD : static_cast<lv_opa_t>(LV_OPA_COVER));
  tint(w.cloud_far, t.pale, OPA_FAR_CLOUD);
  for (lv_obj_t *rain : {w.rain, w.rain_near}) {  // far, behind the land, and near, in front of it
    show(rain, sky == Sky::RAIN || sky == Sky::STORM);
    tint(rain, t.rain, OPA_RAIN);
  }
  for (lv_obj_t *snow : {w.snow, w.snow_near}) {
    show(snow, sky == Sky::SNOW);
    tint(snow, SNOWFLAKES, OPA_SNOW);
  }
  show(w.bolt, sky == Sky::STORM);
  tint(w.bolt, BOLT);
  for (lv_obj_t *band : w.fog) {
    show(band, sky == Sky::FOG);
    set_bg(band, t.fog);
  }
  show(w.roof_snow, sky == Sky::SNOW);
  tint(w.roof_snow, t.snow_cover);
  for (lv_obj_t *cover : w.pine_snow) {
    show(cover, sky == Sky::SNOW);
    tint(cover, t.snow_cover);
  }
  for (lv_obj_t *puddle : w.puddles) {
    show(puddle, sky == Sky::RAIN || sky == Sky::STORM);
    set_bg(puddle, t.puddle);
  }
}

inline void set_weather(const std::string &state) {
  s.sky = sky_of(state);
  if (s.bound && s.drawn) update_sky();
}

// ------------------------------------------------------------------ the calendar
inline bool is_easter(int y, int m, int d) {  // Sunday by the anonymous Gregorian algorithm, and the Monday after
  const int a = y % 19, b = y / 100, c = y % 100, h = (19 * a + b - b / 4 - (b - (b + 8) / 25 + 1) / 3 + 15) % 30;
  const int l = (32 + 2 * (b % 4) + 2 * (c / 4) - h - c % 4) % 7, q = (a + 11 * h + 22 * l) / 451;
  const int em = (h + l - 7 * q + 114) / 31, ed = (h + l - 7 * q + 114) % 31 + 1;
  return (m == em && d == ed) || (em == 3 && ed == 31 ? m == 4 && d == 1 : m == em && d == ed + 1);
}

// The household's birthdays and anniversaries. Their dates are personal, so they are not in the repository: the
// `celebrations` secret (secrets.yaml) lists them as "birthday 2020-03-14 Rex; anniversary 2015-09-05 Wedding",
// and load_celebrations reads it once at boot. `year` is of the birth or the wedding; `key`, the name in lower
// case with _ for anything else, is what debug_festivity takes.
struct Celebration {
  uint8_t month, day;
  Fest fest;
  int year;
  std::string key, name;
};
inline std::vector<Celebration> celebrations;

inline void load_celebrations(const std::string &text) {
  celebrations.clear();
  size_t start = 0;
  while (start <= text.size()) {
    size_t end = text.find(';', start);
    if (end == std::string::npos) end = text.size();
    std::string entry = text.substr(start, end - start);
    start = end + 1;
    const size_t first = entry.find_first_not_of(" \t");
    if (first == std::string::npos) continue;
    entry = entry.substr(first, entry.find_last_not_of(" \t") + 1 - first);
    char kind[16] = {0};
    int year, month, day, used = 0;
    if (std::sscanf(entry.c_str(), "%15s %d-%d-%d %n", kind, &year, &month, &day, &used) < 4 || used == 0 ||
        used >= static_cast<int>(entry.size()) || month < 1 || month > 12 || day < 1 || day > 31 ||
        (std::strcmp(kind, "birthday") != 0 && std::strcmp(kind, "anniversary") != 0)) {
      ESP_LOGW("scene", "celebrations: can't read \"%s\" (want \"birthday YYYY-MM-DD Name\")", entry.c_str());
      continue;
    }
    Celebration c{static_cast<uint8_t>(month), static_cast<uint8_t>(day),
                  std::strcmp(kind, "birthday") == 0 ? BIRTHDAY : ANNIVERSARY, year, "", entry.substr(used)};
    for (char ch : c.name) {
      const bool word = std::isalnum(static_cast<unsigned char>(ch));
      if (word) c.key += static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
      else if (!c.key.empty() && c.key.back() != '_') c.key += '_';
    }
    while (!c.key.empty() && c.key.back() == '_') c.key.pop_back();
    celebrations.push_back(c);
  }
  ESP_LOGI("scene", "%u celebrations", static_cast<unsigned>(celebrations.size()));
}

// The household's celebration on a date (the first listed), or -1.
inline int celebration_on(const Date &d) {
  if (!d.valid) return -1;
  for (size_t i = 0; i < celebrations.size(); i++)
    if (celebrations[i].month == d.month && celebrations[i].day == d.day) return static_cast<int>(i);
  return -1;
}

// A celebration wins over a festivity on the same day.
inline int festivity_on(const Date &d) {
  if (!d.valid) return NONE;
  const int c = celebration_on(d);
  if (c >= 0) return celebrations[c].fest;
  const int m = d.month, day = d.day;
  return m == 12 && day == 31 ? NYE : m == 1 && day == 1 ? NEWYEAR : m == 6 && (day == 23 || day == 24) ? SAOJOAO
         : is_easter(d.year, m, day) ? EASTER : m == 10 && day == 31 ? HALLOWEEN : m == 11 && day == 5 ? BONFIRE
         : m == 2 && day == 14 ? VALENTINE : NONE;
}

// For debug_festivity: a festivity's name or a celebration's key; anything else follows the calendar again.
// "birthday" and "anniversary" alone name nobody: the birthday sign then reads "Birthday" (the doc captures).
inline void override_festivity(const std::string &name) {
  s.fest_override = s.celebration_override = -1;
  for (size_t i = 0; i < celebrations.size(); i++)
    if (name == celebrations[i].key) {
      s.fest_override = celebrations[i].fest;
      s.celebration_override = static_cast<int>(i);
      return;
    }
  for (int i = 0; i < FEST_COUNT; i++)
    if (name == FEST_NAMES[i]) s.fest_override = i;
}

inline void update_festivity(const Date &d) {
  const Widgets &w = view().w;
  const Pictures &pic = view().pic;
  const int fest = s.fest_override >= 0 ? s.fest_override : festivity_on(d);
  const bool night = s.night;
  s.fest = fest;
  s.celebration = s.fest_override >= 0 ? s.celebration_override : celebration_on(d);
  show(w.fireworks, night && (fest == NYE || fest == NEWYEAR || fest == BONFIRE));
  show(w.lanterns, night && fest == SAOJOAO);
  show(w.bats, night && fest == HALLOWEEN);
  show(w.saojoao, fest == SAOJOAO);
  show(w.easter, fest == EASTER);
  show(w.halloween, fest == HALLOWEEN);
  show(w.bonfire, night && fest == BONFIRE);
  show(w.valentine, fest == VALENTINE || fest == ANNIVERSARY);
  show(w.newyear, fest == NEWYEAR);
  show(w.confetti, fest == NEWYEAR || fest == BIRTHDAY);
  show(w.birthday, fest == BIRTHDAY);
  show(w.petals, fest == ANNIVERSARY);
  // Halloween: the pumpkin is lit and glows at night; the bars of the orange windows take the wall's colour.
  tab5_dashboard::image_src(w.pumpkin, night ? pic.pumpkin_lit : pic.pumpkin);
  show(w.pumpkin_glow, night);
  show(w.bonfire_glow, night);
  for (lv_obj_t *bar : w.window_bars) set_bg(bar, night ? WALL_NIGHT : WALL_DAY);
  tab5_dashboard::label_text(w.year, esphome::str_sprintf("%d", d.valid ? d.year : 2027).c_str());
  if (fest == BIRTHDAY && s.celebration < 0) {
    tab5_dashboard::label_text(w.name, "Birthday");
  } else if (fest == BIRTHDAY) {  // the name, and the age when the year is known
    const Celebration &c = celebrations[s.celebration];
    const int age = d.valid ? d.year - c.year : 0;
    tab5_dashboard::label_text(w.name, (age > 0 ? esphome::str_sprintf("%s %d", c.name.c_str(), age) : c.name).c_str());
  }
  place_hat();
}

inline void update_xmas(const Date &d) {
  show(view().w.xmas, s.xmas_override >= 0 ? s.xmas_override == 1 : d.valid && d.month == 12 && d.day <= 30);
}

// Day or night, tonight's moon, the weather and the calendar: call on a change of sun, each minute and from debug.
inline void update(bool night_by_sun, const Date &d) {
  if (!s.bound) return;
  const Widgets &w = view().w;
  const Pictures &pic = view().pic;
  const bool night = s.daylight_override >= 0 ? s.daylight_override == 1 : night_by_sun;
  const int moon = d.valid ? moon_phase(d.timestamp) : s.moon;
  if (!s.drawn || night != s.night || moon != s.moon) {
    s.drawn = true;
    s.night = night;
    s.moon = moon;
    tab5_dashboard::image_src(w.land, night ? pic.land_night : pic.land_day);
    if (moon >= 0) tab5_dashboard::image_src(w.moon, pic.moon[moon]);
    darken_at_night(w.yoshi);
  }
  update_sky();
  update_xmas(d);
  update_festivity(d);
}

// ------------------------------------------------------------------ text, update screen
// The condition and forecast lines start right of the temperature, however wide it is, and stop short of the rain.
// Both views: their texts change together.
inline void place_weather_text() {
  if (!s.bound) return;
  for (const View &v : views) {
    const Widgets &w = v.w;
    lv_obj_update_layout(w.temperature);
    const int32_t left = lv_obj_get_x(w.temperature) + lv_obj_get_width(w.temperature) + v.g.px(36);
    const int32_t right = lv_obj_get_x(w.sky) + v.g.px(TEXT_RIGHT);
    for (lv_obj_t *line : {w.condition, w.forecast}) {
      lv_obj_set_x(line, left);
      lv_obj_set_width(line, right - left);
    }
  }
}

// Yoshi asleep at 3x on black with the progress underneath, drawn at once: the loop that would normally draw it
// is busy writing flash. His picture is the full-screen frame, scaled up the rest of the way.
inline void show_update_screen(const char *message) {
  if (!s.bound) return;
  const UpdateScreen &u = update_screen;
  show(u.screen, true);
  lv_image_set_scale(u.yoshi, static_cast<uint32_t>(std::lround(3 * LV_SCALE_NONE / LAYOUTS[FULL].k)));
  lv_image_set_antialias(u.yoshi, true);
  tab5_dashboard::label_text(u.progress, message);
  lv_refr_now(nullptr);
}

// ------------------------------------------------------------------ motion
// Each firework burst is one object; this draws its sparks for the burst's age, so a tick changes a number and
// invalidates one object instead of moving a dozen.
struct Burst {
  int age, wait;
  bool live;
  uint32_t colour;
  float spin;
};
inline constexpr int BURST_LIFE = 18;  // ticks of 80 ms
inline Burst bursts[BURSTS];  // the view on show's; the other view's bursts are hidden

inline void draw_burst(lv_event_t *event) {
  const auto *b = static_cast<const Burst *>(lv_event_get_user_data(event));
  if (!b->live) return;
  const Layout &g = view().g;
  lv_area_t box;
  lv_obj_get_coords(lv_event_get_target_obj(event), &box);
  const float t = static_cast<float>(b->age) / BURST_LIFE, r = g.k * BURST_R * (1.0f - (1.0f - t) * (1.0f - t));
  const int size = g.px(SPARK);
  const int cx = box.x1 + g.px(BURST_R + SPARK), cy = box.y1 + g.px(BURST_R + SPARK) + static_cast<int>(g.k * SPARK_FALL * t * t);
  lv_draw_rect_dsc_t spark;
  lv_draw_rect_dsc_init(&spark);
  spark.bg_color = lv_color_hex(b->colour);
  spark.bg_opa = static_cast<lv_opa_t>(t < 0.55f ? 255.0f : 255 * (1.0f - t) / 0.45f);
  spark.radius = LV_RADIUS_CIRCLE;
  for (int k = 0; k < SPARKS; k++) {
    const float angle = 6.2832f * k / SPARKS + b->spin;
    lv_area_t at;
    at.x1 = cx + static_cast<int>(r * cosf(angle)) - size / 2;
    at.y1 = cy + static_cast<int>(r * sinf(angle)) - size / 2;
    at.x2 = at.x1 + size - 1;
    at.y2 = at.y1 + size - 1;
    lv_draw_rect(lv_event_get_layer(event), &spark, &at);
  }
}

// How many bursts may be in the air, and how long a slot rests between them (ticks): sparse on New Year's Eve from
// 21:00, a volley from 23:55 to 00:10, sparse again until 00:30; Bonfire Night until 23:00; three while debugging.
inline void firework_rate(const Date &d, int &slots, int &pause) {
  const int minute = d.valid ? d.hour * 60 + d.minute : 0;
  slots = 0;
  pause = 40;
  if (s.fest_override >= 0) slots = 3;
  else if (s.fest == NYE && minute >= 23 * 60 + 55) { slots = BURSTS; pause = 6; }
  else if (s.fest == NYE && minute >= 21 * 60) slots = 2;
  else if (s.fest == NEWYEAR && minute < 10) { slots = BURSTS; pause = 6; }
  else if (s.fest == NEWYEAR && minute < 30) slots = 2;
  else if (s.fest == BONFIRE && minute < 23 * 60) slots = 3;
}

inline void animate_fireworks(const Date &d) {
  const Widgets &w = view().w;
  const Layout &g = view().g;
  int slots, pause;
  firework_rate(d, slots, pause);
  constexpr int ZONES = sizeof(BURST_ZONES[0]) / sizeof(BURST_ZONES[0][0]);
  constexpr int COLOURS = sizeof(FIREWORK_COLOURS) / sizeof(FIREWORK_COLOURS[0]);
  for (int i = 0; i < BURSTS; i++) {
    lv_obj_t *burst = lv_obj_get_child(w.fireworks, i);
    Burst &b = bursts[i];
    if (b.live) {
      if (++b.age >= BURST_LIFE) {
        b.live = false;
        b.wait = pause / 2 + rnd(pause);
        show(burst, false);
      } else {
        lv_obj_invalidate(burst);
      }
    } else if (i < slots && --b.wait <= 0) {
      const int16_t *zone = BURST_ZONES[shown][rnd(ZONES)];
      const int size = lv_obj_get_width(burst);
      lv_obj_set_pos(burst, g.px(zone[0] + rnd(zone[2] - zone[0])) - size / 2,
                     g.px(zone[1] + rnd(zone[3] - zone[1])) - size / 2);
      b = Burst{0, 0, true, FIREWORK_COLOURS[rnd(COLOURS)], static_cast<float>(rnd(628)) / 100};
      show(burst, true);
    }
  }
}

// Lanterns and bats, in hero units; started again when the view changes.
struct Motion {
  bool lanterns_started{false}, bats_started{false};
  uint32_t lantern_tick{0}, bat_tick{0};
  bool petals_started{false};
  uint32_t petal_tick{0};
  float lantern_x[LANTERNS]{}, lantern_y[LANTERNS]{}, bat_x[BATS]{}, bat_base[BATS]{}, petal_x[PETALS]{}, petal_y[PETALS]{};
};
inline Motion motion;

inline void animate_lanterns() {  // rising slowly behind the hills, swaying; back to the hills past the top
  const Widgets &w = view().w;
  const Layout &g = view().g;
  Motion &m = motion;
  m.lantern_tick++;
  for (int i = 0; i < LANTERNS; i++) {
    if (!m.lanterns_started) { m.lantern_x[i] = 40 + rnd(g.w - 80); m.lantern_y[i] = 20 + rnd(330); }
    m.lantern_y[i] -= 0.35f;
    if (m.lantern_y[i] < -30) { m.lantern_x[i] = 40 + rnd(g.w - 80); m.lantern_y[i] = LANTERN_RISE_LOW + rnd(LANTERN_RISE_HIGH - LANTERN_RISE_LOW); }
    lv_obj_set_pos(lv_obj_get_child(w.lanterns, i), g.px(m.lantern_x[i] + 6 * sinf(m.lantern_tick * 0.02f + i)),
                   g.px(m.lantern_y[i]));
  }
  m.lanterns_started = true;
}

inline void animate_bats() {  // crossing right to left at random heights, bobbing
  const Widgets &w = view().w;
  const Layout &g = view().g;
  Motion &m = motion;
  m.bat_tick++;
  for (int i = 0; i < BATS; i++) {
    if (!m.bats_started) { m.bat_x[i] = g.w + 60 + 170 * i; m.bat_base[i] = 30 + rnd(170); }
    m.bat_x[i] -= 2.2f;
    if (m.bat_x[i] < -40) { m.bat_x[i] = g.w + 20 + rnd(300); m.bat_base[i] = 30 + rnd(170); }
    lv_obj_set_pos(lv_obj_get_child(w.bats, i), g.px(m.bat_x[i]),
                   g.px(m.bat_base[i] + 8 * sinf(m.bat_tick * 0.12f + i * 2)));
  }
  m.bats_started = true;
}

// The anniversary's petals and Yoshi's run step together every ANNIVERSARY_TICKS, so each step is one redraw.
// The petals are not rotated: a transformed picture is drawn through a layer, which cost more than the rest.
inline void animate_petals() {  // drifting down and to the left, fluttering; back to the top past the grass
  const Widgets &w = view().w;
  const Layout &g = view().g;
  Motion &m = motion;
  m.petal_tick++;
  for (int i = 0; i < PETALS; i++) {
    if (!m.petals_started) { m.petal_x[i] = rnd(g.w + 120); m.petal_y[i] = rnd(500); }
    m.petal_y[i] += (0.9f + 0.1f * (i % 4)) * ANNIVERSARY_TICKS;
    m.petal_x[i] -= 0.5f * ANNIVERSARY_TICKS;
    if (m.petal_y[i] > 515) { m.petal_x[i] = 40 + rnd(g.w + 80); m.petal_y[i] = -10; }
    lv_obj_set_pos(lv_obj_get_child(w.petals, i),
                   g.px(m.petal_x[i] + 7 * sinf(m.petal_tick * 0.07f * ANNIVERSARY_TICKS + i * 1.7f)), g.px(m.petal_y[i]));
  }
  m.petals_started = true;
}

// Every 80 ms. Motion only while the scene is on screen, and held in sleep mode.
inline void animate(const Date &d, bool sleeping) {
  s.animating = s.bound && !sleeping && on_screen();
  if (!s.animating) return;
  const Widgets &w = view().w;
  if (!lv_obj_is_hidden(w.fireworks)) animate_fireworks(d);
  if (!lv_obj_is_hidden(w.lanterns)) animate_lanterns();
  if (!lv_obj_is_hidden(w.bats)) animate_bats();
  static uint8_t tick = 0;
  if (++tick >= ANNIVERSARY_TICKS) {
    tick = 0;
    if (!lv_obj_is_hidden(w.petals)) animate_petals();
    step_trip();
    animate_butterflies();
  }
}

// Every 800 ms: the Christmas lights twinkle in two alternating sets (one opacity for each bulb and its glow).
inline void twinkle(bool sleeping) {
  if (!s.bound || sleeping || !on_screen()) return;
  const Widgets &w = view().w;
  if (lv_obj_is_hidden(w.xmas)) return;
  static bool phase = false;
  phase = !phase;
  for (int i = 0; i < XMAS_BULBS; i++)
    tab5_dashboard::style_opa(lv_obj_get_child(w.xmas, XMAS_WIRES + i), (i % 2 == 0) == phase ? LV_OPA_COVER : 110, LV_PART_MAIN);
}

// ------------------------------------------------------------------ views
// The end of bind_scene: hooks each view's burst drawing, then lets the scene run.
inline void bound() {
  for (View &v : views)
    for (int i = 0; i < BURSTS; i++)
      lv_obj_add_event_cb(lv_obj_get_child(v.w.fireworks, i), draw_burst, LV_EVENT_DRAW_MAIN, &bursts[i]);
  s.bound = true;
}

// Shows the scene in the hero (HERO) or full screen (FULL). The view left behind stops: its Yoshi, fireworks,
// lanterns and bats. The caller then runs update_scene, which draws the new view's sky, calendar and Yoshi.
inline void show_view(int next) {
  if (!s.bound || next == shown || next < 0 || next >= VIEWS) return;
  const Widgets &old = view().w;
  lv_anim_delete(old.yoshi, nullptr);
  for (int i = 0; i < BURSTS; i++) {
    bursts[i] = Burst{};
    show(lv_obj_get_child(old.fireworks, i), false);
  }
  motion = Motion{};
  finish_trip();  // the new view's Yoshi starts where the trip ends; its butterflies come with the next outing
  show(old.butterflies, false);
  flutter = Flutter{};
  shown = next;
  show(views[FULL].w.screen, next == FULL);
  s.drawn = false;     // update() sets the new view's landscape, moon and Yoshi's shade
  s.pose = nullptr;    // and set_pose starts his animation there
}

}  // namespace tab5_scene
