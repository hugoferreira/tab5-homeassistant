//
// Created by Clyde Stubbs on 29/10/2023.
//
#pragma once

// only applicable on ESP32-P4
#ifdef USE_ESP32_VARIANT_ESP32P4
#include "esphome/core/component.h"
#include "esphome/core/helpers.h"
#include "esphome/core/application.h"
#include "esphome/core/log.h"
#include "esphome/core/gpio.h"

#include "esphome/components/display/display.h"
#ifdef USE_LVGL
#include <driver/ppa.h>
#include <esp_async_memcpy.h>
#include <lvgl.h>
#endif
#include "esphome/components/display/display_color_utils.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_panel_io.h"

#include "esp_lcd_mipi_dsi.h"

#include <utility>

namespace esphome::mipi_dsi {

ESPHOME_LOG_TAG(TAG, "display.mipi_dsi");
const uint8_t SW_RESET_CMD = 0x01;
const uint8_t SLEEP_OUT = 0x11;
const uint8_t SDIR_CMD = 0xC7;
const uint8_t MADCTL_CMD = 0x36;
const uint8_t INVERT_OFF = 0x20;
const uint8_t INVERT_ON = 0x21;
const uint8_t DISPLAY_ON = 0x29;
const uint8_t CMD2_BKSEL = 0xFF;
const uint8_t DELAY_FLAG = 0xFF;
const uint8_t MADCTL_BGR = 0x08;
const uint8_t MADCTL_MX = 0x40;
const uint8_t MADCTL_MY = 0x80;
const uint8_t MADCTL_MV = 0x20;     // row/column swap
const uint8_t MADCTL_XFLIP = 0x02;  // Mirror the display horizontally
const uint8_t MADCTL_YFLIP = 0x01;  // Mirror the display vertically

class MipiDsi final : public display::Display {
 public:
  MipiDsi(size_t width, size_t height, display::ColorBitness color_depth, uint8_t pixel_mode)
      : width_(width), height_(height), color_depth_(color_depth), pixel_mode_(pixel_mode) {}
  void set_big_endian(bool big_endian) { this->big_endian_ = big_endian; }
  void set_invert_colors(bool invert_colors) { this->invert_colors_ = invert_colors; }
  display::DisplayType get_display_type() override { return display::DisplayType::DISPLAY_TYPE_COLOR; }

  void set_reset_pin(GPIOPin *reset_pin) { this->reset_pin_ = reset_pin; }
  void set_enable_pins(std::vector<GPIOPin *> enable_pins) { this->enable_pins_ = std::move(enable_pins); }
  void set_pclk_frequency(float pclk_frequency) { this->pclk_frequency_ = pclk_frequency; }
  int get_width_internal() override { return this->width_; }
  int get_height_internal() override { return this->height_; }
  void set_hsync_back_porch(uint16_t hsync_back_porch) { this->hsync_back_porch_ = hsync_back_porch; }
  void set_hsync_front_porch(uint16_t hsync_front_porch) { this->hsync_front_porch_ = hsync_front_porch; }
  void set_hsync_pulse_width(uint16_t hsync_pulse_width) { this->hsync_pulse_width_ = hsync_pulse_width; }
  void set_vsync_pulse_width(uint16_t vsync_pulse_width) { this->vsync_pulse_width_ = vsync_pulse_width; }
  void set_vsync_back_porch(uint16_t vsync_back_porch) { this->vsync_back_porch_ = vsync_back_porch; }
  void set_vsync_front_porch(uint16_t vsync_front_porch) { this->vsync_front_porch_ = vsync_front_porch; }
  void set_init_sequence(const uint8_t *init_sequence, size_t len) {
    this->init_sequence_ = init_sequence;
    this->init_sequence_len_ = len;
  }
  void set_model(const char *model) { this->model_ = model; }
  void set_lane_bit_rate(float lane_bit_rate) { this->lane_bit_rate_ = lane_bit_rate; }
  void set_lanes(uint8_t lanes) { this->lanes_ = lanes; }

#ifdef USE_LVGL
  void enable_synchronized_lvgl() { this->synchronized_lvgl_ = true; }
  void attach_lvgl(lv_display_t *display);
  bool start_slide(bool left, uint32_t duration_ms);
  bool is_sliding() const { return this->slide_state_ != SlideState::IDLE; }
  // Night-stand colours: every pixel keeps its brightness as a shade of red.
  void set_red_filter(bool on);
  bool red_filter() const { return this->red_filter_; }
  // Per-channel colour correction (calibration): each RGB565 channel through its table, already shifted into
  // place (red << 11, green << 5, blue). nullptr: none. The red filter, when on, takes its place.
  void set_colour_tables(const uint16_t *red, const uint16_t *green, const uint16_t *blue);
  // The DPI framebuffer on the panel now (portrait, width x height RGB565), for debug captures.
  // The frame on the panel: a queued buffer is shown from the next refresh, and nothing may wait for that swap
  // (a static pane renders nothing more), so count it as shown.
  const void *visible_frame() const {
    return this->frame_buffers_[this->swap_pending_ ? this->queued_buffer_ : this->visible_buffer_];
  }
  uint32_t panel_width() const { return this->width_; }
  uint32_t panel_height() const { return this->height_; }
  // Log late refreshes and scanout underruns seen since the last call (both are counted in interrupts).
  void report_scanout();
#endif

  void smark_failed(const LogString *message, esp_err_t err);

  void update() override;

  void setup() override;

  void draw_pixel_at(int x, int y, Color color) override;
  void fill(Color color) override;
  int get_width() override;
  int get_height() override;

  void dump_config() override;

 protected:
  // A few rectangles, merged only when that costs no extra pixels (or when the list is full, at the
  // smallest cost), so scattered small changes are rotated one by one rather than as one bounding box.
  struct Areas {
    static constexpr uint8_t MAX = 16;
    lv_area_t area[MAX]{};
    uint8_t count{0};
    void add(lv_area_t next);
    void clear() { this->count = 0; }
    bool empty() const { return this->count == 0; }
    uint32_t pixels() const;
  };
  static bool notify_color_ready(esp_lcd_panel_handle_t panel, esp_lcd_dpi_panel_event_data_t *data, void *context);
#ifdef USE_LVGL
  enum class SlideState : uint8_t { IDLE, AWAITING_RENDER, PLAYING };
  static constexpr uint8_t SYNC_BUFFER_COUNT = 3;
  static bool notify_frame_ready(esp_lcd_panel_handle_t panel, esp_lcd_dpi_panel_event_data_t *data, void *context);
  static bool notify_copy_ready(async_memcpy_handle_t dma, async_memcpy_event_t *event, void *context);
  static void defer_lvgl_refresh(lv_event_t *event);
  static void flush_lvgl(lv_display_t *display, const lv_area_t *area, uint8_t *pixels);
  void render_lvgl_frame_(const uint8_t *pixels, const Areas &dirty);
  void rotate_area_(const uint8_t *pixels, const lv_area_t &area, void *destination);
  void apply_pixel_map_(const lv_area_t &area, void *destination, bool written_by_dma);
  bool maps_pixels_() const { return this->red_filter_ || this->colour_red_ != nullptr; }
  void build_pixel_lut_();
  // Every pixel of the rotated area's rows through map, two pixels per 32-bit access where aligned.
  template<typename Map>
  void map_rows_(uint16_t *base, int32_t first_row, int32_t last_row, const lv_area_t &area, Map map) {
    for (int32_t row = first_row; row <= last_row; row++) {
      uint16_t *p = base + row * this->width_ + area.y1;
      int32_t n = area.y2 - area.y1 + 1;
      if ((reinterpret_cast<uintptr_t>(p) & 2) != 0) {
        *p = map(*p);
        p++;
        n--;
      }
      auto *pair = reinterpret_cast<uint32_t *>(p);
      for (; n >= 2; n -= 2, pair++) {
        const uint32_t v = *pair;
        *pair = map(v & 0xFFFF) | (map(v >> 16) << 16);
      }
      if (n > 0) {
        p = reinterpret_cast<uint16_t *>(pair);
        *p = map(*p);
      }
    }
  }
  void mark_stale_(const Areas &areas);
  void mark_all_stale_except_(uint8_t index);
  lv_area_t full_area_() const;
  bool copy_rows_(const void *source, void *destination, uint16_t source_row, uint16_t destination_row, uint16_t rows);
  bool wait_for_copy_();
  void advance_slide_();
  void stop_slide_();
  uint8_t writable_buffer_() const;
  bool queue_buffer_(uint8_t index);
  bool wait_for_swap_();

  bool synchronized_lvgl_{false};
  bool red_filter_{false};
  const uint16_t *colour_red_{nullptr}, *colour_green_{nullptr}, *colour_blue_{nullptr};
  // The active pixel map (red filter or colour correction) for every RGB565 value, in internal RAM: one lookup per
  // pixel instead of three plus the shifts. Allocated on first use; nullptr if that failed, and the map is then
  // computed per pixel as before.
  uint16_t *pixel_lut_{nullptr};
  bool pixel_lut_ready_{false};
  bool swap_pending_{false};
  bool has_presented_{false};
  uint8_t visible_buffer_{0};
  uint8_t queued_buffer_{0};
  uint8_t previous_buffer_{1};  // the one on screen before visible_buffer_: written next outside slides
  void *frame_buffers_[SYNC_BUFFER_COUNT]{};
  SemaphoreHandle_t frame_done_{nullptr};
  async_memcpy_handle_t copy_dma_{nullptr};
  SemaphoreHandle_t copy_done_{nullptr};
  bool copy_pending_{false};
  ppa_client_handle_t ppa_client_{nullptr};
  bool ppa_failed_{false};
  lv_display_t *lvgl_display_{nullptr};
  void *incoming_frame_{nullptr};
  // Areas of each DPI framebuffer that no longer match LVGL's (always complete) draw buffer.
  Areas stale_[SYNC_BUFFER_COUNT]{};
  // The areas LVGL flushed in the current refresh.
  Areas frame_dirty_{};
  uint32_t repair_frames_{0};
  uint64_t repair_pixels_{0};
  uint32_t repair_us_{0};
  uint32_t repair_wait_us_{0};   // blocked on the previous swap or copy
  uint32_t repair_rects_{0};
  uint32_t repair_started_ms_{0};
  SlideState slide_state_{SlideState::IDLE};
  bool refresh_after_slide_{false};
  bool slide_left_{false};
  uint8_t outgoing_buffer_{0};
  uint16_t last_displacement_{0};
  uint32_t slide_duration_ms_{0};
  uint32_t slide_frames_{0};
  uint32_t slide_started_ms_{0};
  uint32_t slide_copy_ms_{0};
  // Scanout health, written by the frame-complete interrupt: microseconds between consecutive refreshes. A refresh
  // much longer than the shortest means the DMA was restarted late or starved, and the panel lost its picture.
  volatile uint32_t refresh_last_us_{0};
  volatile uint32_t refresh_min_us_{UINT32_MAX};
  volatile uint32_t refresh_max_us_{0};
  volatile uint32_t refresh_count_{0};
  volatile uint32_t refresh_late_{0};
  uint32_t refresh_period_us_{0};     // the shortest seen since boot: the panel's own refresh
#endif

  void draw_pixels_internal(int x_start, int y_start, int w, int h, const uint8_t *ptr, display::ColorBitness bitness,
                            bool big_endian, int x_offset, int y_offset, int x_pad) override;

  void write_to_display_(int x_start, int y_start, int w, int h, const uint8_t *ptr, int x_offset, int y_offset,
                         int x_pad);
  bool check_buffer_();
  /// Send the region touched since the last flush to the panel.
  void flush_dirty_();
  // Maps drawn coordinates to the buffer the way draw_pixel_at() stores them
  void rotate_(int &x, int &y) const {
    switch (this->rotation_) {
      case display::DISPLAY_ROTATION_0_DEGREES:
        break;
      case display::DISPLAY_ROTATION_90_DEGREES:
        std::swap(x, y);
        x = this->width_ - x - 1;
        break;
      case display::DISPLAY_ROTATION_180_DEGREES:
        x = this->width_ - x - 1;
        y = this->height_ - y - 1;
        break;
      case display::DISPLAY_ROTATION_270_DEGREES:
        std::swap(x, y);
        y = this->height_ - y - 1;
        break;
    }
  }
  void mark_dirty_(int x_start, int y_start, int w, int h);
  /// Pack a colour as the 565 value the panel's byte order expects in memory.
  uint16_t to_panel_565_(Color color) const {
    const uint16_t rgb565 = display::ColorUtil::color_to_565(color);
    return this->big_endian_ ? convert_big_endian(rgb565) : rgb565;
  }
  GPIOPin *reset_pin_{nullptr};
  std::vector<GPIOPin *> enable_pins_{};
  size_t width_{};
  size_t height_{};
  uint16_t hsync_pulse_width_ = 10;
  uint16_t hsync_back_porch_ = 10;
  uint16_t hsync_front_porch_ = 20;
  uint16_t vsync_pulse_width_ = 10;
  uint16_t vsync_back_porch_ = 10;
  uint16_t vsync_front_porch_ = 10;
  const char *model_{"Unknown"};
  // Shared PROGMEM table
  const uint8_t *init_sequence_{nullptr};
  size_t init_sequence_len_{0};
  float pclk_frequency_ = 16;  // in MHz
  float lane_bit_rate_{1500};  // in Mbps
  uint8_t lanes_{2};           // 1, 2, 3 or 4 lanes

  bool invert_colors_{};
  display::ColorBitness color_depth_;
  bool big_endian_{false};
  bool updating_{false};
  uint8_t pixel_mode_{};

  esp_lcd_panel_handle_t handle_{};
  esp_lcd_dsi_bus_handle_t bus_handle_{};
  esp_lcd_panel_io_handle_t io_handle_{};
  SemaphoreHandle_t io_lock_{};
  uint8_t *buffer_{nullptr};
  uint16_t x_low_{1};
  uint16_t y_low_{1};
  uint16_t x_high_{0};
  uint16_t y_high_{0};
};

}  // namespace esphome::mipi_dsi
#endif
