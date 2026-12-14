#pragma once

#include "esphome/components/image/image.h"

namespace esphome::lz4_image {

/// An image whose data is LVGL's compressed layout (12-byte header, then an LZ4 block); see image.py. LVGL's binary
/// decoder decompresses it into the image cache when it is first drawn. packed_size 0 means stored uncompressed.
class LZ4Image : public image::Image {
 public:
  LZ4Image(const uint8_t *data, int width, int height, image::ImageType type, image::Transparency transparency,
           uint32_t packed_size)
      : Image(data, width, height, type, transparency), packed_size_(packed_size) {}

#ifdef USE_LVGL
  lv_image_dsc_t *get_lv_image_dsc() override {
    const bool fresh = this->dsc_.data != this->data_start_;  // Image fills the descriptor in on first use
    lv_image_dsc_t *dsc = Image::get_lv_image_dsc();
    if (fresh && this->packed_size_ != 0) {
      dsc->data_size = this->packed_size_;
      dsc->header.flags |= LV_IMAGE_FLAGS_COMPRESSED;
    }
    return dsc;
  }
#endif

 protected:
  uint32_t packed_size_;
};

}  // namespace esphome::lz4_image
