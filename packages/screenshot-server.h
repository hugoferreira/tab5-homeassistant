// Debug screenshot server: GET http://<tab5>:8765/ returns the LVGL frame as a 16-bit BMP; GET /panel returns
// the framebuffer the panel is showing (portrait, after rotation and the red filter), to check the display path.
// The frame is copied in the main loop (where LVGL renders) and sent from a separate task.
#pragma once

#include <atomic>
#include <cstring>
#include "esp_cache.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lvgl.h"
#include "lwip/sockets.h"

namespace tab5_screenshot {

static const char *const TAG = "screenshot";
static constexpr uint16_t PORT = 8765;

// One capture at a time, handed between the server task and the main loop. Each side touches `frame` only in
// the states it owns: the main loop in CAPTURING, the server task in READY.
enum State : uint8_t { IDLE, REQUESTED, CAPTURING, READY };
inline std::atomic<uint8_t> state{IDLE};
inline std::atomic<bool> running{false};
inline std::atomic<bool> capture_panel{false};
inline uint8_t *frame = nullptr;
inline uint32_t frame_w = 0, frame_h = 0;
inline TaskHandle_t task = nullptr;

// Call from the main loop: copies the complete LVGL draw buffer when a client asked for it.
inline void service(lv_display_t *display, bool red = false, const void *panel = nullptr, uint32_t panel_w = 0,
                    uint32_t panel_h = 0) {
  uint8_t expected = REQUESTED;
  if (!state.compare_exchange_strong(expected, CAPTURING)) return;
  if (capture_panel.load() && panel != nullptr) {
    frame_w = panel_w;
    frame_h = panel_h;
    const size_t size = panel_w * panel_h * 2;
    // The PPA wrote it by DMA: drop stale cache lines before reading.
    esp_cache_msync(const_cast<void *>(panel), size, ESP_CACHE_MSYNC_FLAG_DIR_M2C);
    frame = static_cast<uint8_t *>(heap_caps_malloc(size, MALLOC_CAP_SPIRAM));
    if (frame != nullptr) std::memcpy(frame, panel, size);
    state = READY;
    return;
  }
  auto *buf = display == nullptr ? nullptr : lv_display_get_buf_active(display);
  if (buf == nullptr || buf->data == nullptr || buf->header.cf != LV_COLOR_FORMAT_RGB565) {
    ESP_LOGW(TAG, "No RGB565 LVGL buffer to capture");
    state = READY;
    return;
  }
  frame_w = buf->header.w;
  frame_h = buf->header.h;
  const size_t row = frame_w * 2;
  frame = static_cast<uint8_t *>(heap_caps_malloc(row * frame_h, MALLOC_CAP_SPIRAM));
  if (frame != nullptr) {
    for (uint32_t y = 0; y < frame_h; y++) {
      std::memcpy(frame + y * row, buf->data + y * buf->header.stride, row);
    }
    if (red) {  // Match what the panel shows in sleep mode (same mapping as the display's red filter).
      auto *px = reinterpret_cast<uint16_t *>(frame);
      for (size_t i = 0; i < frame_w * frame_h; i++) {
        const uint32_t r = px[i] >> 11, g = (px[i] >> 5) & 0x3F, b = px[i] & 0x1F;
        int32_t v = ((307 * ((447 * r + 741 * g + 152 * b) >> 8)) >> 8) - 26;
        v = v < 0 ? 0 : v > 255 ? 255 : v;
        px[i] = static_cast<uint16_t>((v >> 3) << 11);
      }
    }
  } else {
    ESP_LOGW(TAG, "No memory for a %ux%u capture", (unsigned) frame_w, (unsigned) frame_h);
  }
  state = READY;
}

inline bool send_all(int fd, const void *data, size_t size) {
  auto *p = static_cast<const uint8_t *>(data);
  while (size > 0) {
    const int sent = lwip_send(fd, p, size > 16384 ? 16384 : size, 0);
    if (sent <= 0) return false;
    p += sent;
    size -= sent;
  }
  return true;
}

inline void put16(uint8_t *p, uint16_t v) { p[0] = v; p[1] = v >> 8; }
inline void put32(uint8_t *p, uint32_t v) { for (int i = 0; i < 4; i++) p[i] = v >> (8 * i); }

inline void serve_client(int fd) {
  char request[256];
  timeval timeout{2, 0};
  lwip_setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
  const int got = lwip_recv(fd, request, sizeof(request) - 1, 0);
  request[got > 0 ? got : 0] = 0;
  capture_panel = std::strstr(request, "GET /panel") != nullptr;

  state = REQUESTED;
  // The main loop copies the frame within a few of its 50 ms passes. Give up after 2 s unless it has started.
  for (int i = 0; i < 200 && state.load() != READY; i++) vTaskDelay(pdMS_TO_TICKS(10));
  uint8_t expected = REQUESTED;
  if (!state.compare_exchange_strong(expected, IDLE)) {
    while (state.load() != READY) vTaskDelay(pdMS_TO_TICKS(10));  // started copying: it finishes
  }
  if (state.load() != READY || frame == nullptr) {
    static const char busy[] = "HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\n\r\n";
    send_all(fd, busy, sizeof(busy) - 1);
  } else {
    // Top-down 16-bit BMP with RGB565 bit fields.
    const uint32_t image = frame_w * 2 * frame_h, offset = 14 + 40 + 12;
    uint8_t bmp[66] = {'B', 'M'};
    put32(bmp + 2, offset + image);
    put32(bmp + 10, offset);
    put32(bmp + 14, 40);
    put32(bmp + 18, frame_w);
    put32(bmp + 22, static_cast<uint32_t>(-static_cast<int32_t>(frame_h)));
    put16(bmp + 26, 1);
    put16(bmp + 28, 16);
    put32(bmp + 30, 3);  // BI_BITFIELDS
    put32(bmp + 34, image);
    put32(bmp + 54, 0xF800);
    put32(bmp + 58, 0x07E0);
    put32(bmp + 62, 0x001F);
    char header[128];
    const int n = snprintf(header, sizeof(header),
                           "HTTP/1.0 200 OK\r\nContent-Type: image/bmp\r\nContent-Length: %u\r\n\r\n",
                           (unsigned) (offset + image));
    const uint32_t started = xTaskGetTickCount();
    const bool ok = send_all(fd, header, n) && send_all(fd, bmp, sizeof(bmp)) && send_all(fd, frame, image);
    ESP_LOGI(TAG, "Sent %ux%u screenshot (%s, %u ms)", (unsigned) frame_w, (unsigned) frame_h, ok ? "ok" : "failed",
             (unsigned) pdTICKS_TO_MS(xTaskGetTickCount() - started));
  }
  if (state.load() == READY) {
    heap_caps_free(frame);  // nullptr when the copy failed
    frame = nullptr;
    state = IDLE;
  }
}

inline int open_listener() {
  const int listener = lwip_socket(AF_INET, SOCK_STREAM, 0);
  sockaddr_in address{};
  address.sin_family = AF_INET;
  address.sin_port = htons(PORT);
  address.sin_addr.s_addr = htonl(INADDR_ANY);
  int reuse = 1;
  lwip_setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse));
  timeval poll{1, 0};
  lwip_setsockopt(listener, SOL_SOCKET, SO_RCVTIMEO, &poll, sizeof(poll));
  if (listener < 0 || lwip_bind(listener, reinterpret_cast<sockaddr *>(&address), sizeof(address)) != 0 ||
      lwip_listen(listener, 1) != 0) {
    ESP_LOGE(TAG, "Could not listen on port %u", PORT);
    if (listener >= 0) lwip_close(listener);
    return -1;
  }
  ESP_LOGI(TAG, "Screenshot server listening on port %u", PORT);
  return listener;
}

// Started once and never deleted, so turning the switch off and on again quickly cannot lose the task: it
// listens while `running` and closes the port while not.
inline void server_task(void *) {
  int listener = -1;
  for (;;) {
    if (!running.load()) {
      if (listener >= 0) {
        lwip_close(listener);
        listener = -1;
        ESP_LOGI(TAG, "Screenshot server stopped");
      }
      vTaskDelay(pdMS_TO_TICKS(500));
      continue;
    }
    if (listener < 0 && (listener = open_listener()) < 0) {
      running = false;
      continue;
    }
    const int client = lwip_accept(listener, nullptr, nullptr);  // Returns every second to check `running`.
    if (client < 0) continue;
    serve_client(client);
    lwip_close(client);
  }
}

inline void start() {
  running = true;
  if (task == nullptr) xTaskCreate(server_task, "screenshot", 4096, nullptr, 3, &task);
}

inline void stop() { running = false; }

}  // namespace tab5_screenshot
