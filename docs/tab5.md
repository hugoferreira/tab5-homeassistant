# M5Stack Tab5

The Tab5 is a 5-inch touchscreen development terminal with an ESP32-P4 application processor and an ESP32-C6 radio coprocessor. M5Stack sells it as the C145 Tab5 and the K145 Tab5 Kit. Both have the same core features. The Kit includes the removable battery. [M5Stack product reference](https://docs.m5stack.com/en/core/Tab5)

## Processing and wireless

| Feature | Hardware and capabilities |
| --- | --- |
| Application processor | ESP32-P4NRW32 with two 32-bit RISC-V application cores rated at 360 MHz in M5Stack’s board spec, plus a 40 MHz low-power core. |
| Memory and storage | 16 MB flash, 32 MB octal PSRAM, and 768 KB of high-performance on-chip SRAM. A microSD slot supports both four-bit SD and SPI modes. |
| Graphics and media acceleration | The P4 has a pixel processing accelerator, 2D DMA, a camera image signal processor, a JPEG codec, and an H.264 hardware encoder. |
| Wireless coprocessor | The ESP32-C6-MINI-1U connects to the P4 over four-bit SDIO. Its radio supports 2.4 GHz Wi-Fi 6, Bluetooth Low Energy 5.3, and IEEE 802.15.4 for Thread and Zigbee. Available protocols depend on the host and coprocessor firmware. |
| Antennas | Built-in 3D antenna and two external MMCX connectors. The board routes the C6 radio to either the internal antenna or its external MMCX connector under firmware control. The second MMCX is routed for an expansion module. |

[M5Stack board specifications and pin map](https://docs.m5stack.com/en/core/Tab5#specifications) · [Board schematic](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1132/Tab5_Schematics_PDF.pdf) · [ESP32-P4](https://www.espressif.com/en/products/socs/esp32-p4) · [ESP32-C6 datasheet](https://www.espressif.com/sites/default/files/documentation/esp32-c6_datasheet_en.pdf#page=3) · [ESP-Hosted architecture](https://github.com/espressif/esp-hosted-mcu/blob/main/docs/architecture.md)

## Display, camera, audio, and sensors

| Feature | Hardware and capabilities |
| --- | --- |
| Display | 5-inch IPS TFT LCD, 1280 × 720, connected over two-lane MIPI DSI. The P4 controls the LED backlight brightness on GPIO22. |
| Touch | Capacitive multitouch with I²C control and an interrupt line. The controller varies by production revision. |
| Front camera | SmartSens SC2356, 2 MP at 1600 × 1200, connected over two-lane MIPI CSI with an I²C control bus. |
| Microphones | The ES7210 ADC takes inputs from the left and right microphones and the headset mic. It also receives an analog playback reference from the ES8388 for firmware acoustic echo cancellation. |
| Playback | ES8388 audio codec, built-in 1 W / 8 Ω speaker driven by an NS4150B amplifier, and a 3.5 mm stereo headset jack with microphone input and plug detection. |
| Motion | Bosch BMI270 six-axis IMU with a three-axis accelerometer, a three-axis gyroscope, and interrupt-driven wake-up. |
| Clock | Epson RX8130CE real-time clock with timed wake-up and a 70 mF / 3.3 V backup supercapacitor. |

[M5Stack hardware specifications](https://docs.m5stack.com/en/core/Tab5#specifications) · [Board pin map](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1132/C145_Pinmap_Overview.png) · [Espressif Tab5 board support package](https://components.espressif.com/components/espressif/m5stack_tab5)

### Display and touch revisions

| M5Stack revision date | Display and touch controller | Touch I²C address |
| --- | --- | --- |
| 2025-05-09 | ILI9881C LCD driver and separate GT911 touch controller | `0x14` |
| 2025-10-14 | ST7123 integrated LCD and touch controller | `0x55` |
| 2026-04-28 | ST7121 integrated LCD and touch controller | `0x55` |

The back sticker identifies the fitted controller. Both ST variants use the same touch address, so an I²C scan alone can't tell them apart. M5Stack specifies M5Unified 0.2.23 and M5GFX 0.2.30 or later for its updated ST7123/ST7121 reset handling. [M5Stack revision history and driver notes](https://docs.m5stack.com/en/core/Tab5#softwares)

## Ports and expansion

| Port or interface | What it provides |
| --- | --- |
| USB-C | USB 2.0 device connection for firmware flashing, serial, and JTAG, plus 5 V power input and battery charging. |
| USB-A | USB host for peripherals such as keyboards and mice, with a firmware-switchable 5 V supply. |
| USB expansion | Internal 1.25 mm four-pin header carrying the USB host data pair, power, and ground. Its data pair is shared with USB-A. |
| PWR485 (Ext.Port2) | Six-pin 1.25 mm connector with a SIT3088 RS-485 transceiver, a switchable 120 Ω termination resistor, a 6–24 V device power input, and access to the board’s shared I²C bus. |
| Port A | HY2.0-4P Grove-style connector for M5Stack Units, with 5 V, ground, and GPIO53/GPIO54 for an external I²C bus or GPIO. |
| Rear M5-Bus | 30-pin connector for M5Stack Modules, exposing SPI, UART, I²C, GPIO, and power rails. |
| Ext.Port1 | 10-pin, 2.54 mm side expansion connector with four GPIOs and 3.3 V, switchable 5 V, and HVIN power pins. The optional Tab5 Keyboard attaches here. |
| Stamp expansion pads | Internal pads for add-ons such as cellular Cat-M/NB-IoT and LoRaWAN modules. |
| GPIO expanders | Two PI4IOE5V6408 chips control the antenna path, speaker amplifier, panel and camera resets, charging and power signals, and the Wi-Fi, USB-A, and expansion power rails. The switchable expansion 5 V rail feeds Port A, Ext.Port1, and M5-Bus. |

The optional Tab5 Keyboard adds 70 physical keys, multi-key input, two RGB indicators, and an I²C interface with a key-event interrupt. Its firmware provides Normal, HID, and Character reporting modes. [M5Stack Tab5 Keyboard](https://docs.m5stack.com/en/tab5/Tab5_Keyboard)

[M5Stack port and pin reference](https://docs.m5stack.com/en/core/Tab5#pinmap) · [Board schematic](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1132/Tab5_Schematics_PDF.pdf)

## Power, controls, and enclosure

| Feature | Hardware and behavior |
| --- | --- |
| External power | 5 V over USB-C or 6–24 V through PWR485. The board uses an MP4560 regulator in the external power path. |
| Removable battery | Slide-in NP-F550 lithium-ion pack with a locking latch. The included Kit pack is rated 7.4 V, 2,000 mAh, or 14.8 Wh. M5Stack measured about six hours at 50% display brightness with Wi-Fi on and background tasks running. |
| Charging and monitoring | IP2326 charging controller and INA226 bus voltage and current monitor. M5Stack documents that onboard charging starts after the Tab5 powers on and initialises. |
| Power button and green LED | One press powers on or resets the unit. Two presses turn it off. With a USB data cable attached, holding the button until the green LED blinks enters firmware download mode. A PMS150G-U06 controller handles power-button and wake-up signals. |
| Mounting | Side ¼″-20 tripod thread and an M3 mounting hole shown in the product drawing. |
| C145 Tab5 | 128 × 80 × 12 mm, 120.9 g. Ships with a six-pin pigtail. |
| K145 Tab5 Kit | 128 × 80 × 26.7 mm, 217.6 g with the battery. Ships with the same pigtail and the 96.7 g battery pack. |

[M5Stack power notes and dimensions](https://docs.m5stack.com/en/core/Tab5#specifications) · [Product drawing](https://www.mouser.com/pdfDocs/Tab5.pdf#page=1) · [Power and interface block diagram](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1132/Tab5_Overall_Design_Block_Diagram.pdf)

## Firmware and the connected unit

- **Development** — ESP-IDF with the Tab5 BSP, Arduino or PlatformIO with M5Unified and M5GFX, and UiFlow2 for Blockly and MicroPython. [ESP-IDF BSP](https://components.espressif.com/components/espressif/m5stack_tab5) · [Arduino quick start](https://docs.m5stack.com/en/arduino/m5tab5/program) · [PlatformIO setup](https://docs.m5stack.com/en/core/Tab5#platformio) · [UiFlow2 quick start](https://docs.m5stack.com/en/uiflow2/Tab5/program)
- **Factory firmware** — M5Stack publishes the hardware demo source and recovery procedures for the P4 and the internal C6. [Factory demo](https://github.com/m5stack/M5Tab5-UserDemo) · [P4 restore](https://docs.m5stack.com/en/guide/tab5/restore_factory) · [C6 restore](https://docs.m5stack.com/en/guide/tab5/c6_wifi_restore)
- **Observed on this Mac, 2026-12-13** — Espressif USB JTAG/serial debug unit (`303a:1001`) at `/dev/cu.usbmodem2101`. A read-only probe confirmed ESP32-P4 silicon revision 1.0 and 16 MB of flash. The GT911 identifies the original ILI9881C display revision. The controller responded at `0x14` before ESPHome reset it and at `0x5D` afterwards. [Local ESPHome project](../README.md)
