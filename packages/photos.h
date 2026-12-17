// The photo screensaver (docs/adr/0001): Home Assistant prepares each photo for the screen and posts it here.
//
// While the screensaver shows and the Photo screensaver switch is on, the panel asks for a photo by publishing its
// address and a new one-time code on the Photo request text sensor. Home Assistant's Tab5 Photos automation runs its
// script, which picks the next photo of house.yaml's folder, fits it to the screen as a baseline JPEG and posts it to
// PHOTO_PORT with that code. A task here takes the upload only with the code outstanding, decodes it with the P4's
// JPEG decoder into the frame not on show, and the main loop shows it over the scene, which is hidden meanwhile so it
// stops redrawing. Without a photo yet, or with Home Assistant away, the scene shows.
//
// Nothing runs until the generated bind_panes calls bind(), which it does only for a home with `photos`.
#pragma once

#include <cstdio>
#include <cstring>
#include <functional>
#include <mutex>
#include <string>

#include "driver/jpeg_decode.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_random.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lvgl.h"
#include "lwip/sockets.h"
#include "esphome/core/hal.h"
#include "esphome/components/api/api_server.h"
#include "esphome/components/network/ip_address.h"
#include "esphome/components/text_sensor/text_sensor.h"
#include "esphome/components/wifi/wifi_component.h"
#include "dashboard-panes.h"

// LVGL's image cache, which lvgl.h does not export: a frame's descriptor stays the same while its pixels change.
extern "C" void lv_image_cache_drop(const void *src);

namespace tab5_photos {

static const char *const TAG = "photos";
using tab5_layout::PHOTO_W;
using tab5_layout::PHOTO_H;
using tab5_layout::PHOTO_PORT;
using tab5_layout::PHOTO_MAX_BYTES;
static constexpr uint32_t PREPARE_MS = 5000;   // ask this long before a photo's time is up: preparing takes seconds
static constexpr uint32_t ANSWER_MS = 60000;   // a request unanswered this long is asked again with a new code
static constexpr size_t FRAME_BYTES = PHOTO_W * PHOTO_H * 2;

struct Frame {
  uint8_t *pixels = nullptr;
  size_t capacity = 0;
  lv_image_dsc_t dsc{};
  char taken[48] = "";  // the date the photo was taken, as the script words it; "" without one
};

struct State {
  bool bound = false;
  bool wanted = false;         // the Photo screensaver switch
  uint32_t every_ms = 30000;   // the Photo interval select
  lv_obj_t *scene = nullptr;   // the screensaver's scene, hidden while a photo covers it
  lv_obj_t *photo = nullptr, *date = nullptr;
  esphome::text_sensor::TextSensor *request = nullptr;
  std::function<void()> touched;
  bool started = false;        // buffers, decoder and task are in place
  bool covering = false;
  bool waiting = false;        // a request is outstanding
  uint32_t requested_at = 0, shown_at = 0;
  int front = -1;              // the frame on show; -1 before the first
};

inline State s;
inline Frame frames[2];

// Between the receiving task and the main loop. The task decodes into a frame other than the one on show, and hands
// it over in `ready`; the main loop takes it from there. `frame_lock` guards the two indices.
inline std::mutex code_lock;
inline char code[33] = "";  // the code of the request outstanding; "" none
inline std::mutex frame_lock;
inline int front_frame = -1;  // the frame on show
inline int ready = -1;        // a decoded frame not shown yet
inline uint8_t *input = nullptr;  // the upload, in memory the JPEG decoder can read
inline size_t input_capacity = 0;
inline jpeg_decoder_handle_t decoder = nullptr;

// The frame to decode into: one not shown yet is replaced, else the one not on show.
inline int claim() {
  std::lock_guard<std::mutex> guard(frame_lock);
  const int into = ready >= 0 ? ready : front_frame < 0 ? 0 : 1 - front_frame;
  ready = -1;
  return into;
}

inline void hand_over(int frame) {
  std::lock_guard<std::mutex> guard(frame_lock);
  ready = frame;
}

// The main loop: a decoded frame to show, now on show; -1 none.
inline int take() {
  std::lock_guard<std::mutex> guard(frame_lock);
  const int frame = ready;
  if (frame >= 0) {
    front_frame = frame;
    ready = -1;
  }
  return frame;
}

// ------------------------------------------------------------------ the receiving task

inline bool send_text(int fd, const char *status, const char *body) {
  char reply[192];
  const int n = snprintf(reply, sizeof(reply), "HTTP/1.0 %s\r\nContent-Type: text/plain\r\nContent-Length: %u\r\n\r\n%s",
                         status, (unsigned) strlen(body), body);
  return lwip_send(fd, reply, n, 0) == n;
}

// A header's value from the request head `head` (lower-cased names; the head is lower-cased only up to each colon).
inline bool header(const char *head, const char *name, char *out, size_t size) {
  const size_t len = strlen(name);
  for (const char *line = strstr(head, "\r\n"); line != nullptr; line = strstr(line + 2, "\r\n")) {
    const char *at = line + 2;
    if (strncasecmp(at, name, len) != 0 || at[len] != ':') continue;
    at += len + 1;
    while (*at == ' ') at++;
    size_t n = 0;
    while (at[n] != '\0' && at[n] != '\r' && n + 1 < size) n++;
    memcpy(out, at, n);
    out[n] = '\0';
    return true;
  }
  return false;
}

inline void serve(int fd) {
  timeval timeout{10, 0};
  lwip_setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
  char head[1024];
  size_t got = 0;
  const char *end = nullptr;
  while (got + 1 < sizeof(head)) {
    const int n = lwip_recv(fd, head + got, sizeof(head) - 1 - got, 0);
    if (n <= 0) return;
    got += n;
    head[got] = '\0';
    if ((end = strstr(head, "\r\n\r\n")) != nullptr) break;
  }
  if (end == nullptr || strncmp(head, "POST /photo ", 12) != 0) {
    send_text(fd, "400 Bad Request", "POST /photo\n");
    return;
  }
  char given[40] = "", length_text[16] = "", taken[48] = "";
  header(head, "x-code", given, sizeof(given));
  header(head, "content-length", length_text, sizeof(length_text));
  header(head, "x-taken", taken, sizeof(taken));
  {
    std::lock_guard<std::mutex> guard(code_lock);
    if (code[0] == '\0' || strcmp(given, code) != 0) {
      send_text(fd, "403 Forbidden", "not the photo asked for\n");
      ESP_LOGW(TAG, "Refused a photo without the code asked for");
      return;
    }
    code[0] = '\0';  // spent: one upload per request
  }
  const long length = strtol(length_text, nullptr, 10);
  if (length <= 0 || static_cast<size_t>(length) > input_capacity) {
    send_text(fd, "413 Payload Too Large", "too large\n");
    return;
  }
  const uint32_t started = millis();
  size_t have = got - (end + 4 - head);
  if (have > static_cast<size_t>(length)) have = length;
  memcpy(input, end + 4, have);
  while (have < static_cast<size_t>(length)) {
    const int n = lwip_recv(fd, input + have, length - have, 0);
    if (n <= 0) {
      ESP_LOGW(TAG, "Upload ended after %u of %ld bytes", (unsigned) have, length);
      return;
    }
    have += n;
  }
  const uint32_t received = millis();
  jpeg_decode_picture_info_t info{};
  if (jpeg_decoder_get_info(input, length, &info) != ESP_OK || info.width != PHOTO_W || info.height != PHOTO_H) {
    send_text(fd, "422 Unprocessable Content", "not a baseline JPEG of the screen's size\n");
    ESP_LOGW(TAG, "Refused a photo of %u x %u", (unsigned) info.width, (unsigned) info.height);
    return;
  }
  const int into = claim();
  Frame &frame = frames[into];
  jpeg_decode_cfg_t config{};
  config.output_format = JPEG_DECODE_OUT_FORMAT_RGB565;
  config.rgb_order = JPEG_DEC_RGB_ELEMENT_ORDER_BGR;  // little-endian RGB565, as LVGL stores it
  config.conv_std = JPEG_YUV_RGB_CONV_STD_BT601;
  uint32_t written = 0;
  const esp_err_t err = jpeg_decoder_process(decoder, &config, input, length, frame.pixels, frame.capacity, &written);
  if (err != ESP_OK || written < FRAME_BYTES) {
    send_text(fd, "422 Unprocessable Content", "could not decode\n");
    ESP_LOGW(TAG, "Could not decode the photo: %s", esp_err_to_name(err));
    return;
  }
  snprintf(frame.taken, sizeof(frame.taken), "%s", taken);
  hand_over(into);
  send_text(fd, "204 No Content", "");
  ESP_LOGI(TAG, "Photo of %ld bytes: received in %u ms, decoded in %u ms%s%s", length,
           (unsigned) (received - started), (unsigned) (millis() - received), taken[0] ? ", taken " : "", taken);
}

inline void server_task(void *) {
  const int listener = lwip_socket(AF_INET, SOCK_STREAM, 0);
  sockaddr_in address{};
  address.sin_family = AF_INET;
  address.sin_port = htons(PHOTO_PORT);
  address.sin_addr.s_addr = htonl(INADDR_ANY);
  int reuse = 1;
  lwip_setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse));
  if (listener < 0 || lwip_bind(listener, reinterpret_cast<sockaddr *>(&address), sizeof(address)) != 0 ||
      lwip_listen(listener, 1) != 0) {
    ESP_LOGE(TAG, "Could not listen on port %u", (unsigned) PHOTO_PORT);
    vTaskDelete(nullptr);
    return;
  }
  ESP_LOGI(TAG, "Waiting for photos on port %u", (unsigned) PHOTO_PORT);
  for (;;) {
    const int client = lwip_accept(listener, nullptr, nullptr);
    if (client < 0) continue;
    serve(client);
    lwip_close(client);
  }
}

// ------------------------------------------------------------------ the main loop

// The buffers (about 4.7 MB of PSRAM), the decoder and the task, the first time a photo is wanted.
inline bool start() {
  if (s.started) return true;
  jpeg_decode_memory_alloc_cfg_t in{.buffer_direction = JPEG_DEC_ALLOC_INPUT_BUFFER};
  jpeg_decode_memory_alloc_cfg_t out{.buffer_direction = JPEG_DEC_ALLOC_OUTPUT_BUFFER};
  if (input == nullptr) input = static_cast<uint8_t *>(jpeg_alloc_decoder_mem(PHOTO_MAX_BYTES, &in, &input_capacity));
  for (Frame &frame : frames) {
    if (frame.pixels == nullptr)
      frame.pixels = static_cast<uint8_t *>(jpeg_alloc_decoder_mem(FRAME_BYTES, &out, &frame.capacity));
  }
  jpeg_decode_engine_cfg_t engine{};
  engine.intr_priority = 0;
  engine.timeout_ms = 1000;
  if (decoder == nullptr && jpeg_new_decoder_engine(&engine, &decoder) != ESP_OK) decoder = nullptr;
  if (input == nullptr || frames[0].pixels == nullptr || frames[1].pixels == nullptr || decoder == nullptr) {
    ESP_LOGE(TAG, "No memory or JPEG decoder for photos");
    return false;
  }
  for (Frame &frame : frames) {
    frame.dsc.header.magic = LV_IMAGE_HEADER_MAGIC;
    frame.dsc.header.cf = LV_COLOR_FORMAT_RGB565;
    frame.dsc.header.w = PHOTO_W;
    frame.dsc.header.h = PHOTO_H;
    frame.dsc.header.stride = PHOTO_W * 2;
    frame.dsc.data = frame.pixels;
    frame.dsc.data_size = FRAME_BYTES;
  }
  xTaskCreate(server_task, "photos", 4096, nullptr, 3, nullptr);
  s.started = true;
  return true;
}

// Asks Home Assistant for the next photo: the panel's address and a new code on the Photo request sensor.
inline void ask() {
  const auto addresses = esphome::wifi::global_wifi_component->get_ip_addresses();
  char ip[esphome::network::IP_ADDRESS_BUFFER_SIZE] = "";
  for (const auto &address : addresses) {
    if (address.is_ip4()) {
      address.str_to(ip);
      break;
    }
  }
  if (ip[0] == '\0') return;
  char fresh[33];
  for (int i = 0; i < 4; i++) snprintf(fresh + 8 * i, 9, "%08lx", static_cast<unsigned long>(esp_random()));
  {
    std::lock_guard<std::mutex> guard(code_lock);
    memcpy(code, fresh, sizeof(code));
  }
  s.waiting = true;
  s.requested_at = esphome::millis();
  s.request->publish_state(std::string(ip) + ":" + std::to_string(PHOTO_PORT) + " " + fresh);
}

inline void cover(bool on, bool full) {
  if (on == s.covering) return;
  s.covering = on;
  lv_obj_set_hidden(s.photo, !on);
  if (s.scene != nullptr && full) lv_obj_set_hidden(s.scene, on);
}

// Each quarter second, and as the screensaver starts and ends: `full` while it shows. Shows a photo that has arrived,
// covers the scene while one is there, and asks for the next one in time to show it when the interval is up.
inline void update(bool full) {
  if (!s.bound) return;
  // One asked for early waits for the photo on show to have its time.
  const bool turn = s.front < 0 || !s.covering || esphome::millis() - s.shown_at >= s.every_ms;
  const int arrived = turn ? take() : -1;
  if (arrived >= 0) {
    Frame &frame = frames[arrived];
    lv_image_cache_drop(&frame.dsc);  // the same descriptor, new pixels
    lv_image_set_src(s.photo, &frame.dsc);
    lv_label_set_text(s.date, frame.taken);
    lv_obj_set_hidden(s.date, frame.taken[0] == '\0');
    if (s.front >= 0) lv_image_cache_drop(&frames[s.front].dsc);
    s.front = arrived;
    s.shown_at = esphome::millis();
    s.waiting = false;
    lv_obj_invalidate(s.photo);
  }
  const bool active = s.wanted && full && esphome::api::global_api_server != nullptr &&
                      esphome::api::global_api_server->is_connected();
  cover(s.wanted && full && s.front >= 0, full);
  if (!active || !start()) {
    s.waiting = false;
    return;
  }
  const uint32_t now = esphome::millis();
  const bool due = s.front < 0 || now - s.shown_at + PREPARE_MS >= s.every_ms;
  if ((!s.waiting && due) || (s.waiting && now - s.requested_at >= ANSWER_MS)) ask();
}

// The settings: the switch and the select's seconds (dashboard-house.yaml).
inline void set_wanted(bool on) { s.wanted = on; }
inline void set_every(int seconds) { s.every_ms = static_cast<uint32_t>(seconds) * 1000; }

inline void on_press(lv_event_t *) {
  if (s.touched) s.touched();
}

// Called by bind_panes: the screensaver's scene box, the request sensor, the font for the date and what a touch does.
inline void bind(lv_obj_t *scene, esphome::text_sensor::TextSensor *request, const lv_font_t *font,
                 std::function<void()> touched) {
  s.scene = scene;
  s.request = request;
  s.touched = std::move(touched);
  // Over the scene, under the update screen: the top layer's next child after the scene.
  s.photo = lv_image_create(lv_layer_top());
  lv_obj_move_to_index(s.photo, lv_obj_get_index(scene) + 1);
  lv_obj_set_pos(s.photo, 0, 0);
  lv_obj_set_size(s.photo, PHOTO_W, PHOTO_H);
  lv_obj_set_style_bg_color(s.photo, lv_color_black(), LV_PART_MAIN);
  lv_obj_set_style_bg_opa(s.photo, LV_OPA_COVER, LV_PART_MAIN);
  lv_obj_set_clickable(s.photo, true);
  lv_obj_set_hidden(s.photo, true);
  lv_obj_add_event_cb(s.photo, on_press, LV_EVENT_PRESSED, nullptr);
  // The date taken, bottom right, on a dark pill so it reads on any photo.
  s.date = lv_label_create(s.photo);
  lv_obj_set_style_text_font(s.date, font, LV_PART_MAIN);
  lv_obj_set_style_text_color(s.date, lv_color_white(), LV_PART_MAIN);
  lv_obj_set_style_text_opa(s.date, LV_OPA_90, LV_PART_MAIN);
  lv_obj_set_style_bg_color(s.date, lv_color_black(), LV_PART_MAIN);
  lv_obj_set_style_bg_opa(s.date, LV_OPA_40, LV_PART_MAIN);
  lv_obj_set_style_radius(s.date, LV_RADIUS_CIRCLE, LV_PART_MAIN);
  lv_obj_set_style_pad_hor(s.date, 16, LV_PART_MAIN);
  lv_obj_set_style_pad_ver(s.date, 6, LV_PART_MAIN);
  lv_obj_align(s.date, LV_ALIGN_BOTTOM_RIGHT, -PHOTO_H / 32, -PHOTO_H / 32);
  lv_obj_set_hidden(s.date, true);
  s.bound = true;
}

}  // namespace tab5_photos
