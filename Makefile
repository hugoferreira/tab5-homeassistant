# Build, flash and check the Tab5 panel. `make` lists the targets.
# DEVICE is the panel's address for uploads and the device scripts; PANEL builds another screen profile (README).

DEVICE  ?= m5stack-tab5.local
PANEL   ?=
ESPHOME ?= esphome
PYTHON  ?= python3
CONFIG  := tab5.yaml
TMP     := $(or $(TMPDIR),/tmp)

ESPHOME_ARGS := $(if $(PANEL),-s panel $(PANEL))
# The device scripts read the address from TAB5_HOST; an exported one wins over DEVICE.
DEVICE_ENV   := TAB5_HOST=$(or $(TAB5_HOST),$(DEVICE))

# The captures in docs/: weather (sky:tod:state) and festivities (fest:tod:name), named <tod>-<value>.png.
WEATHER_SHOTS := sky:day:sunny sky:day:partlycloudy sky:day:cloudy sky:day:rainy sky:day:lightning-rainy \
                 sky:day:snowy sky:day:fog sky:night:clear-night sky:night:cloudy sky:night:rainy \
                 sky:night:snowy sky:night:fog
FEST_SHOTS    := fest:day:christmas fest:day:newyear fest:day:valentine fest:day:easter fest:day:saojoao \
                 fest:day:halloween fest:night:christmas fest:night:nye fest:night:saojoao \
                 fest:night:halloween fest:night:bonfire

.DEFAULT_GOAL := help
.PHONY: help generate check images gifs config compile upload flash logs boot-log doc-shots pose-sheet panel-check

help: ## List the targets
	@awk 'BEGIN { FS = ":.*## " } /^[a-z-]+:.*## / { printf "  %-12s %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

# Source

generate: ## Write the generated packages from tools/dashboard
	$(PYTHON) tools/lay_out_panes.py

check: ## pyflakes, and fail if a generated file is stale
	$(PYTHON) -m pyflakes tools images components
	$(PYTHON) tools/lay_out_panes.py --check

images: ## Redraw every picture in images/ (needs cairosvg)
	$(PYTHON) images/render.py images

gifs: ## Redraw Yoshi's pose GIFs in docs/golden (needs cairosvg)
	$(PYTHON) tools/golden_gifs.py

# Firmware

config: ## Validate the ESPHome configuration
	$(ESPHOME) $(ESPHOME_ARGS) config $(CONFIG)

compile: ## Compile the firmware
	$(ESPHOME) $(ESPHOME_ARGS) compile $(CONFIG)

upload: ## Upload the last compiled firmware to DEVICE over the air
	$(ESPHOME) $(ESPHOME_ARGS) upload $(CONFIG) --device $(DEVICE)

flash: compile upload ## Compile, upload to DEVICE, and fail unless the new firmware boots
	$(MAKE) boot-log

logs: ## Follow DEVICE's log
	$(ESPHOME) $(ESPHOME_ARGS) logs $(CONFIG) --device $(DEVICE)

# Panel (needs aioesphomeapi, Pillow, secrets.yaml and the screenshot package)

boot-log: ## Follow the boot after a flash; fail on a crash or rollback
	$(DEVICE_ENV) $(PYTHON) tools/device/boot_log.py 120 --until-safe

doc-shots: ## Recapture the weather and festivity crops in docs/
	$(DEVICE_ENV) $(PYTHON) tools/device/doc_shots.py docs/weather $(WEATHER_SHOTS)
	$(DEVICE_ENV) $(PYTHON) tools/device/doc_shots.py docs/festivities $(FEST_SHOTS)

pose-sheet: ## Capture Yoshi in every pose, by day and night, to a PNG in the temporary folder
	$(DEVICE_ENV) $(PYTHON) tools/device/pose_shots.py $(TMP)/tab5-poses.png
	@echo $(TMP)/tab5-poses.png

panel-check: ## Compare LVGL's frame with what the panel shows (MODE=sleep for sleep mode)
	$(DEVICE_ENV) $(PYTHON) tools/device/panel_check.py $(or $(MODE),awake)
