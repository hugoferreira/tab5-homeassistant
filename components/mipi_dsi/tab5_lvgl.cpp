// SPDX-License-Identifier: GPL-3.0-or-later
#ifdef USE_ESP32_VARIANT_ESP32P4
#include "mipi_dsi.h"
#include "red_filter.h"

#ifdef USE_LVGL
#include <algorithm>
#include <cstring>
#include <esp_heap_caps.h>
#include <esp_cache.h>

namespace esphome::mipi_dsi {

// Grow `into` to the bounding box of both areas (LVGL keeps its own join private).
static lv_area_t joined(const lv_area_t &a, const lv_area_t &b) {
  lv_area_t into{};
  into.x1 = std::min(a.x1, b.x1);
  into.y1 = std::min(a.y1, b.y1);
  into.x2 = std::max(a.x2, b.x2);
  into.y2 = std::max(a.y2, b.y2);
  return into;
}

void MipiDsi::Areas::add(lv_area_t next) {
  for (;;) {
    // Merge with a rectangle when the merged one has no more pixels than the two apart, i.e. they
    // overlap or touch along a whole edge, and start again with the merged one.
    int best = -1;
    int64_t best_cost = INT64_MAX;
    for (uint8_t i = 0; i < this->count; i++) {
      const lv_area_t merged = joined(this->area[i], next);
      const int64_t cost = static_cast<int64_t>(lv_area_get_size(&merged)) - lv_area_get_size(&this->area[i]) -
                           lv_area_get_size(&next);
      if (cost < best_cost) {
        best_cost = cost;
        best = i;
      }
    }
    if (best < 0 || (best_cost > 0 && this->count < MAX)) {
      this->area[this->count++] = next;
      return;
    }
    next = joined(this->area[best], next);
    this->area[best] = this->area[--this->count];
  }
}

uint32_t MipiDsi::Areas::pixels() const {
  uint32_t total = 0;
  for (uint8_t i = 0; i < this->count; i++) {
    total += lv_area_get_size(&this->area[i]);
  }
  return total;
}

void MipiDsi::attach_lvgl(lv_display_t *display) {
  if (!this->synchronized_lvgl_ || this->is_failed() || display == nullptr) {
    return;
  }
  const size_t frame_size = this->width_ * this->height_ * sizeof(uint16_t);
  if (lv_display_get_horizontal_resolution(display) != this->height_ ||
      lv_display_get_vertical_resolution(display) != this->width_ ||
      lv_display_get_color_format(display) != LV_COLOR_FORMAT_RGB565 ||
      this->color_depth_ != display::COLOR_BITNESS_565 || this->big_endian_ ||
      lv_display_get_draw_buf_size(display) < frame_size || lv_display_get_refr_timer(display) == nullptr) {
    ESP_LOGE(TAG, "Synchronized LVGL requires landscape RGB565 and a full draw buffer");
    return;
  }
  // Direct mode keeps one complete frame in LVGL's buffer and redraws only invalidated areas into it.
  // Each flush then rotates just those areas into the DPI framebuffer being prepared.
  auto *draw_buf = lv_display_get_buf_active(display);
  if (draw_buf == nullptr || draw_buf->header.stride != this->height_ * sizeof(uint16_t)) {
    ESP_LOGE(TAG, "Synchronized LVGL requires an unpadded full draw buffer");
    return;
  }
  lv_display_set_render_mode(display, LV_DISPLAY_RENDER_MODE_DIRECT);
  for (uint8_t i = 0; i < SYNC_BUFFER_COUNT; i++) {
    this->stale_[i].clear();
    this->stale_[i].add(this->full_area_());
  }

  this->incoming_frame_ = heap_caps_aligned_alloc(LV_DRAW_BUF_ALIGN, frame_size, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (this->incoming_frame_ == nullptr) {
    ESP_LOGW(TAG, "Could not allocate a pane snapshot; using the standard LVGL animation");
  } else {
    this->copy_done_ = xSemaphoreCreateBinary();
    async_memcpy_config_t copy_config{};
    copy_config.backlog = 2;
    copy_config.dma_burst_size = 64;
    if (this->copy_done_ == nullptr || esp_async_memcpy_install_gdma_axi(&copy_config, &this->copy_dma_) != ESP_OK) {
      ESP_LOGW(TAG, "Pane copy DMA unavailable; using CPU copies");
    }
  }

  ppa_client_config_t ppa_config{};
  ppa_config.oper_type = PPA_OPERATION_SRM;
  ppa_config.max_pending_trans_num = 1;
  if (ppa_register_client(&ppa_config, &this->ppa_client_) != ESP_OK) {
    ESP_LOGW(TAG, "PPA unavailable; using CPU rotation");
  }

  this->lvgl_display_ = display;
  lv_display_set_driver_data(display, this);
  lv_display_set_flush_cb(display, flush_lvgl);
  lv_display_add_event_cb(display, defer_lvgl_refresh, LV_EVENT_REFR_REQUEST, this);
  ESP_LOGI(TAG, "Synchronized LVGL scanout enabled (partial redraw)");
  lv_obj_invalidate(lv_display_get_screen_active(display));
}

lv_area_t MipiDsi::full_area_() const {
  lv_area_t area{};
  area.x1 = 0;
  area.y1 = 0;
  area.x2 = this->height_ - 1;
  area.y2 = this->width_ - 1;
  return area;
}

void MipiDsi::mark_stale_(const Areas &areas) {
  for (uint8_t i = 0; i < SYNC_BUFFER_COUNT; i++) {
    for (uint8_t k = 0; k < areas.count; k++) {
      this->stale_[i].add(areas.area[k]);
    }
  }
}

void MipiDsi::mark_all_stale_except_(uint8_t index) {
  for (uint8_t i = 0; i < SYNC_BUFFER_COUNT; i++) {
    this->stale_[i].clear();
    if (i != index) {
      this->stale_[i].add(this->full_area_());
    }
  }
}

void MipiDsi::defer_lvgl_refresh(lv_event_t *event) {
  auto *self = static_cast<MipiDsi *>(lv_event_get_user_data(event));
  if (self->slide_state_ == SlideState::PLAYING) {
    // LVGL's built-in refresh-request handler resumes its timer when an area is invalidated. Keep it paused: the
    // invalidated areas wait in LVGL's list, and stop_slide_ resumes the timer to draw them.
    lv_timer_pause(lv_display_get_refr_timer(self->lvgl_display_));
  }
}

void MipiDsi::flush_lvgl(lv_display_t *display, const lv_area_t *area, uint8_t *pixels) {
  auto *self = static_cast<MipiDsi *>(lv_display_get_driver_data(display));
  if (self->slide_state_ == SlideState::PLAYING) {
    // Even a forced refresh must leave both snapshots unchanged. LVGL has drawn these areas and forgotten them,
    // so the whole pane is redrawn once the slide ends.
    self->refresh_after_slide_ = true;
    lv_display_flush_ready(display);
    return;
  }
  // In direct mode LVGL flushes each redrawn area of the one full buffer; present once per refresh.
  self->frame_dirty_.add(*area);
  if (lv_display_flush_is_last(display)) {
    self->render_lvgl_frame_(pixels, self->frame_dirty_);
    self->frame_dirty_.clear();
  }
  lv_display_flush_ready(display);
}

bool MipiDsi::wait_for_swap_() {
  if (!this->swap_pending_) {
    return true;
  }
  if (xSemaphoreTake(this->frame_done_, pdMS_TO_TICKS(52)) != pdTRUE) {
    ESP_LOGW(TAG, "DPI framebuffer switch timed out");
    return false;
  }
  if (this->queued_buffer_ != this->visible_buffer_) this->previous_buffer_ = this->visible_buffer_;
  this->visible_buffer_ = this->queued_buffer_;
  this->swap_pending_ = false;
  this->has_presented_ = true;
  return true;
}

// Outside a slide, the buffer just taken off screen: its stale list holds two frames of changes (the one on
// screen and this one). Cycling through all three would repair three. A slide keeps the outgoing pane in its
// buffer, so it uses whichever is neither on screen nor outgoing.
uint8_t MipiDsi::writable_buffer_() const {
  if (!this->is_sliding()) {
    return this->previous_buffer_;
  }
  uint8_t next = (this->visible_buffer_ + 1) % SYNC_BUFFER_COUNT;
  if (next == this->outgoing_buffer_) {
    next = (next + 1) % SYNC_BUFFER_COUNT;
  }
  return next;
}

bool MipiDsi::queue_buffer_(uint8_t index) {
  auto error = esp_lcd_panel_draw_bitmap(this->handle_, 0, 0, this->width_, this->height_, this->frame_buffers_[index]);
  if (error != ESP_OK) {
    ESP_LOGE(TAG, "Could not queue the DPI framebuffer: %s", esp_err_to_name(error));
    return false;
  }
  // The next DMA re-arm after queuing retires the previously visible buffer. Don't wait for it here: whoever
  // writes a framebuffer next waits first (wait_for_swap_), and by then the panel has usually switched.
  xSemaphoreTake(this->frame_done_, 0);
  this->queued_buffer_ = index;
  this->swap_pending_ = true;
  return true;
}

void MipiDsi::rotate_area_(const uint8_t *pixels, const lv_area_t &area, void *destination) {
  // Landscape LVGL pixel (x, y) maps to native column y, row (height - 1 - x).
  const uint16_t block_w = lv_area_get_width(&area);
  const uint16_t block_h = lv_area_get_height(&area);
  if (this->ppa_client_ != nullptr && !this->ppa_failed_) {
    ppa_srm_oper_config_t rotate{};
    rotate.in.buffer = pixels;
    rotate.in.pic_w = this->height_;
    rotate.in.pic_h = this->width_;
    rotate.in.block_w = block_w;
    rotate.in.block_h = block_h;
    rotate.in.block_offset_x = area.x1;
    rotate.in.block_offset_y = area.y1;
    rotate.in.srm_cm = PPA_SRM_COLOR_MODE_RGB565;
    rotate.out.buffer = destination;
    rotate.out.buffer_size = this->width_ * this->height_ * sizeof(uint16_t);
    rotate.out.pic_w = this->width_;
    rotate.out.pic_h = this->height_;
    rotate.out.block_offset_x = area.y1;
    rotate.out.block_offset_y = this->height_ - 1 - area.x2;
    rotate.out.srm_cm = PPA_SRM_COLOR_MODE_RGB565;
    rotate.rotation_angle = PPA_SRM_ROTATION_ANGLE_90;
    rotate.scale_x = 1.0f;
    rotate.scale_y = 1.0f;
    rotate.mode = PPA_TRANS_MODE_BLOCKING;
    auto error = ppa_do_scale_rotate_mirror(this->ppa_client_, &rotate);
    if (error == ESP_OK) {
      if (this->maps_pixels_()) {
        this->apply_pixel_map_(area, destination, true);
      }
      return;
    }
    ESP_LOGW(TAG, "PPA rotation failed (%s); using CPU rotation", esp_err_to_name(error));
    this->ppa_failed_ = true;
  }

  const auto *source = reinterpret_cast<const uint16_t *>(pixels);
  auto *target = static_cast<uint16_t *>(destination);
  for (int32_t row = this->height_ - 1 - area.x2; row <= this->height_ - 1 - area.x1; row++) {
    for (int32_t column = area.y1; column <= area.y2; column++) {
      target[row * this->width_ + column] = source[column * this->height_ + (this->height_ - 1 - row)];
    }
  }
  if (this->maps_pixels_()) {
    this->apply_pixel_map_(area, destination, false);
  }
}

// Sleep mode's red (red_filter.h) or the colour correction, row by row over the rotated area in the destination,
// after the PPA has written it.
void MipiDsi::apply_pixel_map_(const lv_area_t &area, void *destination, bool written_by_dma) {
  const int32_t first_row = this->height_ - 1 - area.x2, last_row = this->height_ - 1 - area.x1;
  auto *base = static_cast<uint16_t *>(destination);
  // The PPA wrote memory directly; drop any cached copy before reading it (cache-line aligned).
#ifdef CONFIG_CACHE_L2_CACHE_LINE_SIZE
  const uintptr_t line = CONFIG_CACHE_L2_CACHE_LINE_SIZE;
#else
  const uintptr_t line = 128;
#endif
  const uintptr_t start = reinterpret_cast<uintptr_t>(base + first_row * this->width_) & ~(line - 1);
  const uintptr_t end = (reinterpret_cast<uintptr_t>(base + (last_row + 1) * this->width_) + line - 1) & ~(line - 1);
  if (written_by_dma) {
    esp_cache_msync(reinterpret_cast<void *>(start), end - start, ESP_CACHE_MSYNC_FLAG_DIR_M2C | ESP_CACHE_MSYNC_FLAG_TYPE_DATA);
  }
  if (this->pixel_lut_ready_) {
    const uint16_t *lut = this->pixel_lut_;
    this->map_rows_(base, first_row, last_row, area, [lut](uint32_t v) -> uint32_t { return lut[v]; });
  } else if (this->red_filter_) {
    this->map_rows_(base, first_row, last_row, area, [](uint32_t v) -> uint32_t { return red565(v); });
  } else {
    const uint16_t *r = this->colour_red_, *g = this->colour_green_, *b = this->colour_blue_;
    this->map_rows_(base, first_row, last_row, area, [r, g, b](uint32_t v) -> uint32_t {
      return r[(v >> 11) & 0x1F] | g[(v >> 5) & 0x3F] | b[v & 0x1F];
    });
  }
  // Write back so later DMA copies (slides) and the scanout see the mapped pixels.
  esp_cache_msync(reinterpret_cast<void *>(start), end - start, ESP_CACHE_MSYNC_FLAG_DIR_C2M | ESP_CACHE_MSYNC_FLAG_TYPE_DATA);
}

// Fill the table with whichever map is active. 64K entries take about a millisecond; done only when the map
// changes (sleep mode, the correction switch).
void MipiDsi::build_pixel_lut_() {
  this->pixel_lut_ready_ = false;
  if (!this->maps_pixels_()) {
    return;
  }
  if (this->pixel_lut_ == nullptr) {
    this->pixel_lut_ = static_cast<uint16_t *>(
        heap_caps_malloc(65536 * sizeof(uint16_t), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT));
    if (this->pixel_lut_ == nullptr) {
      ESP_LOGW(TAG, "No internal RAM for the pixel table; mapping per channel");
      return;
    }
  }
  uint16_t *lut = this->pixel_lut_;
  if (this->red_filter_) {
    for (uint32_t v = 0; v < 65536; v++) lut[v] = red565(v);
  } else {
    const uint16_t *r = this->colour_red_, *g = this->colour_green_, *b = this->colour_blue_;
    for (uint32_t v = 0; v < 65536; v++) lut[v] = r[(v >> 11) & 0x1F] | g[(v >> 5) & 0x3F] | b[v & 0x1F];
  }
  this->pixel_lut_ready_ = true;
}

void MipiDsi::set_colour_tables(const uint16_t *red, const uint16_t *green, const uint16_t *blue) {
  if (red == nullptr || green == nullptr || blue == nullptr) {
    red = green = blue = nullptr;
  }
  if (red == this->colour_red_) {
    return;
  }
  this->colour_red_ = red;
  this->colour_green_ = green;
  this->colour_blue_ = blue;
  ESP_LOGI(TAG, "Colour correction %s", red != nullptr ? "on" : "off");
  this->build_pixel_lut_();
  if (this->lvgl_display_ == nullptr) {
    return;
  }
  this->mark_all_stale_except_(SYNC_BUFFER_COUNT);
  lv_obj_invalidate(lv_display_get_screen_active(this->lvgl_display_));
}

void MipiDsi::set_red_filter(bool on) {
  if (this->red_filter_ == on) {
    return;
  }
  this->red_filter_ = on;
  ESP_LOGI(TAG, "Red night-stand colours %s", on ? "on" : "off");
  this->build_pixel_lut_();
  if (this->lvgl_display_ == nullptr) {
    return;
  }
  // Every framebuffer still holds the old colours: repaint them all from LVGL's complete buffer.
  this->mark_all_stale_except_(SYNC_BUFFER_COUNT);
  lv_obj_invalidate(lv_display_get_screen_active(this->lvgl_display_));
}

void MipiDsi::render_lvgl_frame_(const uint8_t *pixels, const Areas &dirty) {
  const uint32_t waiting = micros();
  const bool ready = this->wait_for_copy_() && this->wait_for_swap_();
  this->repair_wait_us_ += micros() - waiting;
  if (!ready) {
    this->mark_stale_(dirty);
    return;
  }
  if (!this->is_sliding()) {
    this->mark_stale_(dirty);
    const auto index = this->writable_buffer_();
    auto &stale = this->stale_[index];
    const uint32_t started = micros();
    for (uint8_t k = 0; k < stale.count; k++) {
      this->rotate_area_(pixels, stale.area[k], this->frame_buffers_[index]);
    }
    this->repair_us_ += micros() - started;
    this->repair_pixels_ += stale.pixels();
    this->repair_rects_ += stale.count;
    stale.clear();
    this->queue_buffer_(index);
    if (this->repair_frames_ == 0) {
      this->repair_started_ms_ = millis();
    }
    if (++this->repair_frames_ == 64) {
      const uint32_t elapsed = std::max<uint32_t>(1, millis() - this->repair_started_ms_);
      ESP_LOGD(TAG, "Partial redraw: 64 frames in %u ms (%.1f fps), %u%% of the screen in %.1f rectangles, per frame "
               "%u us rotation and %u us waiting for the panel",
               static_cast<unsigned>(elapsed), 64000.0f / elapsed,
               static_cast<unsigned>(this->repair_pixels_ * 100 / (64ULL * this->width_ * this->height_)),
               this->repair_rects_ / 64.0f, static_cast<unsigned>(this->repair_us_ / 64),
               static_cast<unsigned>(this->repair_wait_us_ / 64));
      this->repair_rects_ = 0;
      this->repair_frames_ = 0;
      this->repair_pixels_ = 0;
      this->repair_us_ = 0;
      this->repair_wait_us_ = 0;
    }
    return;
  }
  // A pane load invalidates the whole screen, so the buffer now holds the complete incoming pane.
  this->rotate_area_(pixels, this->full_area_(), this->incoming_frame_);
  this->cancel_timeout("tab5_slide_render");
  this->slide_state_ = SlideState::PLAYING;
  lv_timer_pause(lv_display_get_refr_timer(this->lvgl_display_));
  this->slide_started_ms_ = millis();
  this->set_interval("tab5_slide_frame", 16, [this] { this->advance_slide_(); });
}

bool MipiDsi::start_slide(bool left, uint32_t duration_ms) {
  if (this->lvgl_display_ == nullptr || this->incoming_frame_ == nullptr || !this->has_presented_ ||
      this->is_sliding() || duration_ms == 0 || !this->wait_for_copy_() || !this->wait_for_swap_()) {
    return false;
  }
  this->slide_state_ = SlideState::AWAITING_RENDER;
  this->slide_left_ = left;
  this->slide_duration_ms_ = duration_ms;
  this->outgoing_buffer_ = this->visible_buffer_;
  this->last_displacement_ = 0;
  this->slide_frames_ = 0;
  this->slide_copy_ms_ = 0;
  this->set_timeout("tab5_slide_render", 500, [this] {
    ESP_LOGW(TAG, "Timed out waiting for the next pane to render");
    this->stop_slide_();
    if (this->lvgl_display_ != nullptr) {
      lv_obj_invalidate(lv_display_get_screen_active(this->lvgl_display_));
    }
  });
  return true;
}

bool IRAM_ATTR MipiDsi::notify_copy_ready(async_memcpy_handle_t dma, async_memcpy_event_t *event, void *context) {
  BaseType_t wake = pdFALSE;
  xSemaphoreGiveFromISR(static_cast<SemaphoreHandle_t>(context), &wake);
  return wake == pdTRUE;
}

bool MipiDsi::wait_for_copy_() {
  if (!this->copy_pending_) {
    return true;
  }
  if (xSemaphoreTake(this->copy_done_, pdMS_TO_TICKS(52)) != pdTRUE) {
    ESP_LOGW(TAG, "Pane copy DMA timed out");
    return false;
  }
  this->copy_pending_ = false;
  return true;
}

bool MipiDsi::copy_rows_(const void *source, void *destination, uint16_t source_row, uint16_t destination_row,
                         uint16_t rows) {
  if (rows == 0) {
    return true;
  }
  const size_t stride = this->width_ * sizeof(uint16_t);
  const size_t bytes = rows * stride;
  const auto *from = static_cast<const uint8_t *>(source) + source_row * stride;
  auto *to = static_cast<uint8_t *>(destination) + destination_row * stride;
  if (this->copy_dma_ != nullptr &&
      esp_async_memcpy(this->copy_dma_, to, const_cast<uint8_t *>(from), bytes, notify_copy_ready, this->copy_done_) ==
          ESP_OK) {
    this->copy_pending_ = true;
    return this->wait_for_copy_();
  }
  std::memcpy(to, from, bytes);
  return true;
}

void MipiDsi::advance_slide_() {
  const uint32_t elapsed = millis() - this->slide_started_ms_;
  if (elapsed > this->slide_duration_ms_ + 300) {
    ESP_LOGW(TAG, "Pane slide timed out");
    this->stop_slide_();
    lv_obj_invalidate(lv_display_get_screen_active(this->lvgl_display_));
    return;
  }
  if (!this->wait_for_copy_() || !this->wait_for_swap_()) {
    return;
  }
  const bool finished = elapsed >= this->slide_duration_ms_;
  const uint16_t rows = this->height_;
  uint16_t displacement = rows;
  if (!finished) {
    const uint64_t duration = this->slide_duration_ms_;
    // Snap to four rows to keep all PSRAM copy spans cache-line aligned.
    displacement = (rows * elapsed * (2 * duration - elapsed) / (duration * duration)) & ~3U;
  }
  if (displacement == this->last_displacement_) {
    return;
  }

  const auto index = this->writable_buffer_();
  void *destination = this->frame_buffers_[index];
  const void *outgoing = this->frame_buffers_[this->outgoing_buffer_];
  const uint16_t retained = rows - displacement;
  const uint32_t copy_started = millis();
  // A horizontal screen slide becomes a move along native scanlines after CCW rotation.
  const bool copied = this->slide_left_
                          ? this->copy_rows_(this->incoming_frame_, destination, retained, 0, displacement) &&
                                this->copy_rows_(outgoing, destination, 0, displacement, retained)
                          : this->copy_rows_(outgoing, destination, displacement, 0, retained) &&
                                this->copy_rows_(this->incoming_frame_, destination, 0, retained, displacement);
  if (!copied || !this->queue_buffer_(index)) {
    return;
  }
  this->slide_copy_ms_ += millis() - copy_started;
  this->last_displacement_ = displacement;
  this->slide_frames_++;
  if (finished) {
    ESP_LOGI(TAG, "Slide presented %u frames over %u ms (copy %u ms/frame)",
             static_cast<unsigned>(this->slide_frames_), static_cast<unsigned>(millis() - this->slide_started_ms_),
             static_cast<unsigned>(this->slide_copy_ms_ / this->slide_frames_));
    this->stop_slide_();
  }
}

void MipiDsi::stop_slide_() {
  this->cancel_timeout("tab5_slide_render");
  this->cancel_interval("tab5_slide_frame");
  this->slide_state_ = SlideState::IDLE;
  // Only the buffer on screen (or queued for it) holds the finished pane; the others still show older frames.
  this->mark_all_stale_except_(this->swap_pending_ ? this->queued_buffer_ : this->visible_buffer_);
  if (this->refresh_after_slide_) {
    this->refresh_after_slide_ = false;
    ESP_LOGD(TAG, "Refreshing pane after a dropped flush");
    lv_obj_invalidate(lv_display_get_screen_active(this->lvgl_display_));
  }
  // Draw what was invalidated during the slide (the timer pauses itself again when nothing is left).
  lv_timer_resume(lv_display_get_refr_timer(this->lvgl_display_));
}

}  // namespace esphome::mipi_dsi
#endif
#endif
