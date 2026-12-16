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
#include "scene-logic.h"
#include "yoshi-logic.h"

// The generated logic draws its random numbers here.
inline int festive_logic::rnd(int n) { return static_cast<int>(esphome::random_uint32() % static_cast<uint32_t>(n)); }
inline int yoshi_logic::rnd(int n) { return static_cast<int>(esphome::random_uint32() % static_cast<uint32_t>(n)); }

namespace tab5_scene {

// festive_logic numbers the festivities as dashboard-scene.h's Fest does: both come from festive.NAMES.
static_assert(NONE == festive_logic::NONE && NYE == festive_logic::NYE && ANNIVERSARY == festive_logic::ANNIVERSARY &&
              BIRTHDAY == festive_logic::BIRTHDAY && FEST_COUNT == festive_logic::ANNIVERSARY + 1, "festivities");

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
  const Pose *pose{nullptr};  // the pose Yoshi's view plays
  bool animating{false};  // the scene is on screen and the panel awake, so things move (animate)
  uint32_t clock{0};      // millis() when Yoshi's logic was last told the time
};
inline State s;
// Yoshi: what he does is yoshi_logic (yoshi-logic.h, transpiled from tools/dashboard/yoshi_logic.py); this file
// shows it on the view's widgets.
inline yoshi_logic::Yoshi yoshi;
static_assert(yoshi_logic::POSE_COUNT == POSE_COUNT && yoshi_logic::ACTIVITIES == ACTIVITY_COUNT &&
              yoshi_logic::STATES == STATE_COUNT && yoshi_logic::BUTTERFLIES == BUTTERFLIES, "Yoshi's tables");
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
// The machine is yoshi_logic (yoshi.yaml, docs/yoshi-behaviour.md): this part tells it the time, the senses and the
// view, and shows where he is, his pose and his visitors. Poses face left; one played facing right is its mirrored
// twin, which the logic picks.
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

// A widget at hero units (x, y) on the view's scene.
inline void place_at(lv_obj_t *obj, float x, float y) {
  const Widgets &w = view().w;
  const Layout &g = view().g;
  lv_obj_set_pos(obj, lv_obj_get_x(w.sky) + g.px(x), lv_obj_get_y(w.sky) + g.px(y));
}
inline void place_yoshi() { place_at(view().w.yoshi, yoshi.x, yoshi.y); }

inline void show_frame(int k) {  // a stepped pose's frame: k counts in the pose's playback order
  const int p = static_cast<int>(s.pose - POSES);
  lv_image_set_src(view().w.yoshi, view().pic.frames[p][s.pose->order[k % s.pose->frames]]);
}

// Plays a pose (an index in POSES) where Yoshi is, unless it is already playing.
inline void play_pose(int p) {
  if (!s.bound || p < 0 || p >= POSE_COUNT) return;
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
  if (pose.stepped) {  // the logic steps its frames with his movement
    lv_anim_delete(w.yoshi, nullptr);
    show_frame(0);
  }
  place_hat();
}

// Debug: a pose by name, held for DEBUG_POSE_MS against the logic's own (pose sheets, captures).
inline constexpr uint32_t DEBUG_POSE_MS = 8000;
inline uint32_t debug_pose_until = 0;
inline void set_pose(const char *name) {
  debug_pose_until = esphome::millis() + DEBUG_POSE_MS;
  if (debug_pose_until == 0) debug_pose_until = 1;  // 0 means none
  play_pose(pose_index(name));
}
inline bool debug_pose() {
  if (debug_pose_until == 0) return false;
  if (static_cast<int32_t>(debug_pose_until - esphome::millis()) > 0) return true;
  debug_pose_until = 0;
  s.pose = nullptr;  // and then the logic's pose again
  return false;
}

// Whether Yoshi is in bed: from BEDTIME to WAKE by the clock (yoshi_logic.in_bed), whatever the sun does. Before the
// clock is set, from sunset to sunrise.
inline bool in_bed(const Date &d, bool night_by_sun) {
  if (s.bed_override >= 0) return s.bed_override == 1;
  if (!d.valid) return night_by_sun;
  return yoshi_logic::in_bed(d.hour * 60 + d.minute);
}

// Tells the logic how much time has passed (millis() wraps after 49.7 days; the difference does not).
inline void tell_time() {
  const uint32_t now = esphome::millis();
  const uint32_t ms = now - s.clock;
  s.clock = now;
  yoshi_logic::elapse(yoshi, static_cast<int>(std::min<uint32_t>(ms, 3600000)));
}

// His visitors where the logic has them: the toy behind him, the butterflies, the squirrel and the bird in front.
inline void show_visitors() {
  const Widgets &w = view().w;
  const Pictures &pic = view().pic;
  const Layout &g = view().g;
  const yoshi_logic::Flutter &f = yoshi.flutter;
  show(w.butterflies, f.on);
  if (f.on)
    for (int i = 0; i < BUTTERFLIES; i++)
      lv_obj_set_pos(lv_obj_get_child(w.butterflies, i), g.px(f.x[i] - BUTTERFLY_W / 2.0f),
                     g.px(f.y[i] + 4 * sinf(f.tick * 0.9f + i * 2)));
  const yoshi_logic::Critter &sq = yoshi.squirrel, &bd = yoshi.bird;
  show(w.squirrel, sq.phase != yoshi_logic::C_OFF);
  if (sq.phase != yoshi_logic::C_OFF) {
    lv_image_set_src(w.squirrel, pic.squirrel[sq.frame]);
    place_at(w.squirrel, sq.x - SQUIRREL_W / 2.0f, sq.y - SQUIRREL_W);
  }
  show(w.bird, bd.phase != yoshi_logic::C_OFF);
  if (bd.phase != yoshi_logic::C_OFF) {
    lv_image_set_src(w.bird, pic.bird[bd.frame]);
    place_at(w.bird, bd.x - BIRD_W / 2.0f, bd.y - BIRD_W / 2.0f);
  }
  const int toy = yoshi.toy - (yoshi_logic::V_BIRD + 1);  // the toys follow the bird in yoshi.yaml, as in TOY_BOX
  show(w.toy, toy >= 0);
  if (toy >= 0) {
    tab5_dashboard::image_src(w.toy, pic.toys[toy]);
    place_at(w.toy, yoshi_logic::V_X[yoshi.toy], yoshi_logic::V_Y[yoshi.toy]);
  }
}

// Yoshi as the logic has him: his pose (a stepped one at its frame), where he is, his hat and his visitors.
inline void show_yoshi() {
  static int state = -1, activity = -1;
  if (yoshi.state != state) ESP_LOGD("yoshi", "state %s", yoshi.state >= 0 ? STATE_NAMES[yoshi.state] : "-");
  if (yoshi.activity != activity && yoshi.activity >= 0) ESP_LOGD("yoshi", "activity %s", ACTIVITY_NAMES[yoshi.activity]);
  state = yoshi.state, activity = yoshi.activity;
  if (!s.bound || debug_pose()) return;
  play_pose(yoshi.pose);
  if (s.pose != nullptr && s.pose->stepped) show_frame(yoshi.frame);
  place_yoshi();
  place_hat();
  show_visitors();
}

// Called whenever the house changes and every few seconds.
inline void refresh_yoshi(bool home, bool bed, bool leak, bool entrance_open, bool known) {
  if (!s.bound) return;
  tell_time();
  yoshi_logic::sense(yoshi, home, bed, leak, entrance_open, known);
  show_yoshi();
}

// Debug: an activity by name ("play" picks among play_ball, play_kong, ...), or "spot" for a new sleeping spot;
// it starts on the next step on screen.
inline void debug_outing(const std::string &name) {
  if (name == "spot") {
    yoshi.pending = -2;
    return;
  }
  int found[ACTIVITY_COUNT], n = 0;
  for (int i = 0; i < ACTIVITY_COUNT; i++) {
    const std::string a = ACTIVITY_NAMES[i];
    if (a == name) {
      yoshi.pending = i;
      return;
    }
    if (a.rfind(name + "_", 0) == 0) found[n++] = i;
  }
  if (n > 0) yoshi.pending = found[rnd(n)];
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

// The sky as Yoshi's logic needs it: activities by day and when dry, and the shake when the rain stops.
inline void tell_sky() {
  yoshi_logic::set_sky(yoshi, s.night, s.sky == Sky::RAIN, s.sky == Sky::SNOW, s.sky == Sky::STORM, s.sky == Sky::FOG);
}

inline void set_weather(const std::string &state) {
  s.sky = sky_of(state);
  if (s.bound && s.drawn) update_sky();
  tell_sky();
}

// ------------------------------------------------------------------ the calendar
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

// A celebration wins over a festivity on the same day (festive_logic.festivity_on).
inline int festivity_on(const Date &d) {
  if (!d.valid) return NONE;
  const int c = celebration_on(d);
  return festive_logic::festivity_on(d.year, d.month, d.day, c >= 0 ? celebrations[c].fest : festive_logic::NONE);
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
  yoshi.fest = fest;  // the anniversary's run
  namespace L = festive_logic;
  const int on = L::layers(fest, night);
  show(w.fireworks, on & L::L_FIREWORKS);
  show(w.lanterns, on & L::L_LANTERNS);
  show(w.bats, on & L::L_BATS);
  show(w.saojoao, on & L::L_SAOJOAO);
  show(w.easter, on & L::L_EASTER);
  show(w.halloween, on & L::L_HALLOWEEN);
  show(w.bonfire, on & L::L_BONFIRE);
  show(w.valentine, on & L::L_VALENTINE);
  show(w.newyear, on & L::L_NEWYEAR);
  show(w.confetti, on & L::L_CONFETTI);
  show(w.birthday, on & L::L_BIRTHDAY);
  show(w.petals, on & L::L_PETALS);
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
  show(view().w.xmas, s.xmas_override >= 0 ? s.xmas_override == 1 : d.valid && festive_logic::xmas_on(d.month, d.day));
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
  tell_sky();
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
// Each firework burst is one object; this draws its sparks for the burst's age (festive_logic), so a tick changes a
// number and invalidates one object instead of moving a dozen.
inline festive_logic::Fireworks fireworks;  // the view on show's; the other view's bursts are hidden

inline void draw_burst(lv_event_t *event) {
  const auto *b = static_cast<const festive_logic::Burst *>(lv_event_get_user_data(event));
  if (!b->live) return;
  const Layout &g = view().g;
  lv_area_t box;
  lv_obj_get_coords(lv_event_get_target_obj(event), &box);
  const float r = g.k * festive_logic::burst_radius(b->age);
  const int size = g.px(SPARK);
  const int cx = box.x1 + g.px(BURST_R + SPARK);
  const int cy = box.y1 + g.px(BURST_R + SPARK) + static_cast<int>(g.k * festive_logic::burst_fall(b->age));
  lv_draw_rect_dsc_t spark;
  lv_draw_rect_dsc_init(&spark);
  spark.bg_color = lv_color_hex(b->colour);
  spark.bg_opa = static_cast<lv_opa_t>(festive_logic::burst_opacity(b->age));
  spark.radius = LV_RADIUS_CIRCLE;
  for (int k = 0; k < SPARKS; k++) {
    const float angle = festive_logic::spark_angle(*b, k);
    lv_area_t at;
    at.x1 = cx + static_cast<int>(r * cosf(angle)) - size / 2;
    at.y1 = cy + static_cast<int>(r * sinf(angle)) - size / 2;
    at.x2 = at.x1 + size - 1;
    at.y2 = at.y1 + size - 1;
    lv_draw_rect(lv_event_get_layer(event), &spark, &at);
  }
}

// When and where bursts go up: festive_logic.firework_rate and fireworks_tick.
inline void animate_fireworks(const Date &d) {
  const Widgets &w = view().w;
  const Layout &g = view().g;
  festive_logic::firework_rate(fireworks, s.fest, d.valid ? d.hour * 60 + d.minute : 0, s.fest_override >= 0);
  festive_logic::fireworks_tick(fireworks, shown);
  for (int i = 0; i < BURSTS; i++) {
    lv_obj_t *burst = lv_obj_get_child(w.fireworks, i);
    const festive_logic::Burst &b = fireworks.bursts[i];
    if (!b.live) {
      show(burst, false);
      continue;
    }
    if (b.age == 0) {  // just gone up
      const int size = lv_obj_get_width(burst);
      lv_obj_set_pos(burst, g.px(b.x) - size / 2, g.px(b.y) - size / 2);
      show(burst, true);
    }
    lv_obj_invalidate(burst);
  }
}

// Lanterns, bats and petals (festive_logic), in hero units; started again when the view changes.
inline festive_logic::Drift lanterns, bats, petals;

inline void animate_lanterns() {
  const Layout &g = view().g;
  festive_logic::lanterns_tick(lanterns, g.w);
  for (int i = 0; i < LANTERNS; i++)
    lv_obj_set_pos(lv_obj_get_child(view().w.lanterns, i), g.px(lanterns.sx[i]), g.px(lanterns.sy[i]));
}

inline void animate_bats() {
  const Layout &g = view().g;
  festive_logic::bats_tick(bats, g.w);
  for (int i = 0; i < BATS; i++)
    lv_obj_set_pos(lv_obj_get_child(view().w.bats, i), g.px(bats.sx[i]), g.px(bats.sy[i]));
}

// The anniversary's petals and Yoshi's run step together every ANNIVERSARY_TICKS, so each step is one redraw.
// The petals are not rotated: a transformed picture is drawn through a layer, which cost more than the rest.
inline void animate_petals() {
  const Layout &g = view().g;
  festive_logic::petals_tick(petals, g.w);
  for (int i = 0; i < PETALS; i++)
    lv_obj_set_pos(lv_obj_get_child(view().w.petals, i), g.px(petals.sx[i]), g.px(petals.sy[i]));
}

// Every 80 ms. Motion only while the scene is on screen, and held in sleep mode.
inline void animate(const Date &d, bool sleeping) {
  const bool animating = s.bound && !sleeping && on_screen();
  if (animating != s.animating) {
    s.animating = animating;
    yoshi_logic::set_animating(yoshi, animating);  // off screen a trip jumps to its end
    show_yoshi();
  }
  if (!s.animating) return;
  const Widgets &w = view().w;
  if (!lv_obj_is_hidden(w.fireworks)) animate_fireworks(d);
  if (!lv_obj_is_hidden(w.lanterns)) animate_lanterns();
  if (!lv_obj_is_hidden(w.bats)) animate_bats();
  static uint8_t tick = 0;
  if (++tick >= ANNIVERSARY_TICKS) {
    tick = 0;
    if (!lv_obj_is_hidden(w.petals)) animate_petals();
    tell_time();
    yoshi_logic::step(yoshi);
    show_yoshi();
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
      lv_obj_add_event_cb(lv_obj_get_child(v.w.fireworks, i), draw_burst, LV_EVENT_DRAW_MAIN, &fireworks.bursts[i]);
  s.clock = esphome::millis();
  yoshi_logic::set_view(yoshi, false, LAYOUTS[HERO].w);
  s.bound = true;
}

// Shows the scene in the hero (HERO) or full screen (FULL). The view left behind stops: its Yoshi, fireworks,
// lanterns and bats. The caller then runs update_scene, which draws the new view's sky, calendar and Yoshi.
inline void show_view(int next) {
  if (!s.bound || next == shown || next < 0 || next >= VIEWS) return;
  const Widgets &old = view().w;
  lv_anim_delete(old.yoshi, nullptr);
  fireworks = festive_logic::Fireworks{};  // in place: the burst objects keep pointers into it
  for (int i = 0; i < BURSTS; i++) show(lv_obj_get_child(old.fireworks, i), false);
  lanterns = bats = petals = festive_logic::Drift{};
  for (lv_obj_t *obj : {old.butterflies, old.squirrel, old.bird, old.toy}) show(obj, false);
  // The new view's Yoshi starts where the trip ends, at the new view's place for him; visitors come with the next
  // activity.
  yoshi_logic::set_view(yoshi, next == FULL, LAYOUTS[next].w);
  shown = next;
  show(views[FULL].w.screen, next == FULL);
  s.drawn = false;     // update() sets the new view's landscape, moon and Yoshi's shade
  s.pose = nullptr;    // and show_yoshi starts his animation there
}

}  // namespace tab5_scene
