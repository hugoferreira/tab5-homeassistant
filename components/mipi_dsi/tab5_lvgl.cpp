// SPDX-License-Identifier: GPL-3.0-or-later
#ifdef USE_ESP32_VARIANT_ESP32P4
#include "mipi_dsi.h"

#ifdef USE_LVGL
#include <algorithm>
#include <cstring>
#include <esp_heap_caps.h>

namespace esphome::mipi_dsi {

void MipiDsi::attach_lvgl(lv_display_t *display) {
  if (!this->synchronized_lvgl_ || this->is_failed() || display == nullptr) {
    return;
  }
  const size_t frame_size = this->width_ * this->height_ * sizeof(uint16_t);
  if (lv_display_get_horizontal_resolution(display) != this->height_ ||
      lv_display_get_vertical_resolution(display) != this->width_ ||
      lv_display_get_color_format(display) != LV_COLOR_FORMAT_RGB565 ||
      this->color_depth_ != display::COLOR_BITNESS_565 || this->big_endian_ ||
      lv_display_get_render_mode(display) != LV_DISPLAY_RENDER_MODE_FULL ||
      lv_display_get_draw_buf_size(display) < frame_size || lv_display_get_refr_timer(display) == nullptr) {
    ESP_LOGE(TAG, "Synchronized LVGL requires landscape RGB565 and a full draw buffer");
    return;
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
  this->original_flush_ = lv_display_get_flush_cb(display);
  lv_display_set_driver_data(display, this);
  lv_display_set_flush_cb(display, flush_lvgl);
  lv_display_add_event_cb(display, defer_lvgl_refresh, LV_EVENT_REFR_REQUEST, this);
  ESP_LOGI(TAG, "Synchronized LVGL scanout enabled");
}

void MipiDsi::defer_lvgl_refresh(lv_event_t *event) {
  auto *self = static_cast<MipiDsi *>(lv_event_get_user_data(event));
  if (self->slide_state_ == SlideState::PLAYING) {
    self->refresh_after_slide_ = true;
    // LVGL's built-in refresh-request handler resumes its timer when an area is invalidated.
    lv_timer_pause(lv_display_get_refr_timer(self->lvgl_display_));
  }
}

void MipiDsi::flush_lvgl(lv_display_t *display, const lv_area_t *area, uint8_t *pixels) {
  auto *self = static_cast<MipiDsi *>(lv_display_get_driver_data(display));
  if (self->slide_state_ == SlideState::PLAYING) {
    // Even a forced refresh must leave both snapshots unchanged.
    self->refresh_after_slide_ = true;
    lv_display_flush_ready(display);
    return;
  }
  if (area->x1 == 0 && area->y1 == 0 && lv_area_get_width(area) == self->height_ &&
      lv_area_get_height(area) == self->width_) {
    self->render_lvgl_frame_(pixels);
  } else if (self->wait_for_copy_() && self->wait_for_swap_() && self->original_flush_ != nullptr) {
    ESP_LOGW(TAG, "Unexpected partial flush; restoring the standard LVGL flush callback");
    self->stop_slide_();
    self->lvgl_display_ = nullptr;
    xSemaphoreTake(self->io_lock_, 0);
    lv_display_remove_event_cb_with_user_data(display, defer_lvgl_refresh, self);
    lv_display_set_flush_cb(display, self->original_flush_);
    self->original_flush_(display, area, pixels);
    return;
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
  this->visible_buffer_ = this->queued_buffer_;
  this->swap_pending_ = false;
  this->has_presented_ = true;
  return true;
}

uint8_t MipiDsi::writable_buffer_() const {
  uint8_t next = (this->visible_buffer_ + 1) % SYNC_BUFFER_COUNT;
  if (this->is_sliding() && next == this->outgoing_buffer_) {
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
  // The next DMA re-arm after queuing retires the previously visible buffer.
  xSemaphoreTake(this->frame_done_, 0);
  this->queued_buffer_ = index;
  this->swap_pending_ = true;
  return this->wait_for_swap_();
}

void MipiDsi::rotate_frame_(const uint8_t *pixels, void *destination) {
  if (this->ppa_client_ != nullptr && !this->ppa_failed_) {
    ppa_srm_oper_config_t rotate{};
    rotate.in.buffer = pixels;
    rotate.in.pic_w = this->height_;
    rotate.in.pic_h = this->width_;
    rotate.in.block_w = this->height_;
    rotate.in.block_h = this->width_;
    rotate.in.srm_cm = PPA_SRM_COLOR_MODE_RGB565;
    rotate.out.buffer = destination;
    rotate.out.buffer_size = this->width_ * this->height_ * sizeof(uint16_t);
    rotate.out.pic_w = this->width_;
    rotate.out.pic_h = this->height_;
    rotate.out.srm_cm = PPA_SRM_COLOR_MODE_RGB565;
    rotate.rotation_angle = PPA_SRM_ROTATION_ANGLE_90;
    rotate.scale_x = 1.0f;
    rotate.scale_y = 1.0f;
    rotate.mode = PPA_TRANS_MODE_BLOCKING;
    auto error = ppa_do_scale_rotate_mirror(this->ppa_client_, &rotate);
    if (error == ESP_OK) {
      return;
    }
    ESP_LOGW(TAG, "PPA rotation failed (%s); using CPU rotation", esp_err_to_name(error));
    this->ppa_failed_ = true;
  }

  const auto *source = reinterpret_cast<const uint16_t *>(pixels);
  auto *target = static_cast<uint16_t *>(destination);
  for (size_t row = 0; row < this->height_; row++) {
    for (size_t column = 0; column < this->width_; column++) {
      *target++ = source[column * this->height_ + (this->height_ - 1 - row)];
    }
  }
}

void MipiDsi::render_lvgl_frame_(const uint8_t *pixels) {
  if (!this->wait_for_copy_() || !this->wait_for_swap_()) {
    return;
  }
  if (!this->is_sliding()) {
    const auto index = this->writable_buffer_();
    this->rotate_frame_(pixels, this->frame_buffers_[index]);
    this->queue_buffer_(index);
    return;
  }
  this->rotate_frame_(pixels, this->incoming_frame_);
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
    ESP_LOGI(TAG, "Slide presented %u frames over %u ms (copy and scanout %u ms/frame)",
             static_cast<unsigned>(this->slide_frames_), static_cast<unsigned>(millis() - this->slide_started_ms_),
             static_cast<unsigned>(this->slide_copy_ms_ / this->slide_frames_));
    this->stop_slide_();
  }
}

void MipiDsi::stop_slide_() {
  this->cancel_timeout("tab5_slide_render");
  this->cancel_interval("tab5_slide_frame");
  this->slide_state_ = SlideState::IDLE;
  if (this->refresh_after_slide_) {
    this->refresh_after_slide_ = false;
    ESP_LOGD(TAG, "Refreshing pane after deferred LVGL updates");
    lv_obj_invalidate(lv_display_get_screen_active(this->lvgl_display_));
  }
}

}  // namespace esphome::mipi_dsi
#endif
#endif
