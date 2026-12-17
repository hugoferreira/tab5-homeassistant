# Build, flash and check the Tab5 panel. `make` lists the targets.
# DEVICE is the panel's address for uploads and the device scripts; PANEL builds another screen profile (README).

DEVICE  ?= m5stack-tab5.local
PANEL   ?=
# `make venv` puts the pinned tools (requirements-dev.txt) in .venv; the Makefile uses them once they are there.
VENV    := .venv/bin
PYTHON  ?= $(if $(wildcard $(VENV)/python),$(VENV)/python,python3)
ESPHOME ?= $(if $(wildcard $(VENV)/esphome),$(VENV)/esphome,esphome)
CONFIG  := tab5.yaml
TMP     := $(or $(TMPDIR),/tmp)

# The commit the firmware is built from, + when the tree has changes: the Status dialog shows it. Pass COMMIT when
# building from a copy without .git.
COMMIT       ?= $(shell git rev-parse --short HEAD 2>/dev/null)$(shell git diff --quiet HEAD 2>/dev/null || echo +)
ESPHOME_ARGS := $(if $(PANEL),-s panel $(PANEL)) $(if $(COMMIT),-s firmware_commit $(COMMIT))
# The device scripts read the address from TAB5_HOST; an exported one wins over DEVICE.
DEVICE_ENV   := TAB5_HOST=$(or $(TAB5_HOST),$(DEVICE))

# The captures in docs/: weather (sky:tod:state) and festivities (fest:tod:name), named <tod>-<value>.png.
WEATHER_SHOTS := sky:day:sunny sky:day:partlycloudy sky:day:cloudy sky:day:rainy sky:day:lightning-rainy \
                 sky:day:snowy sky:day:fog sky:night:clear-night sky:night:cloudy sky:night:rainy \
                 sky:night:snowy sky:night:fog
FEST_SHOTS    := fest:day:christmas fest:day:newyear fest:day:valentine fest:day:easter fest:day:saojoao \
                 fest:day:halloween fest:night:christmas fest:night:nye fest:night:saojoao \
                 fest:night:halloween fest:night:bonfire fest:day:birthday fest:day:anniversary

.DEFAULT_GOAL := help
.PHONY: help venv generate check test ci images gifs config compile upload flash logs boot-log doc-shots pose-sheet \
        panel-check screens calibration-swatches calibration-uncorrected calibrate import-ha
# Steps that depend on each other's output run in order even under make -j.
.NOTPARALLEL:

help: ## List the targets
	@awk 'BEGIN { FS = ":.*## " } /^[a-z-]+:.*## / { printf "  %-12s %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

# Source

venv: ## Install the pinned Python tools into .venv (cairosvg also needs the cairo library)
	python3 -m venv .venv
	$(VENV)/pip install -q -r requirements-dev.txt

generate: ## Write the generated packages from tools/dashboard
	$(PYTHON) tools/lay_out_panes.py

check: ## pyflakes, and fail if a generated file is stale or orphaned
	$(PYTHON) -m pyflakes tools images components tests
	$(PYTHON) tools/lay_out_panes.py --check

test: ## The generator's tests (tests/)
	$(PYTHON) -m pytest -q tests

ci: check test ## What CI runs: check, test, and esphome config for every panel and for house.example.yaml
	for panel in ili9881c st7123 st7121; do $(ESPHOME) -q -s panel $$panel config $(CONFIG) > /dev/null || exit 1; done
	rm -rf $(TMP)/tab5-example && mkdir -p $(TMP)/tab5-example
	git ls-files | rsync -a --files-from=- . $(TMP)/tab5-example/
	cp secrets.yaml $(TMP)/tab5-example/ 2>/dev/null || cp secrets.example.yaml $(TMP)/tab5-example/secrets.yaml
	cd $(TMP)/tab5-example && TAB5_HOUSE=house.example.yaml $(abspath $(PYTHON)) tools/lay_out_panes.py \
	    && $(abspath $(ESPHOME)) -q config $(CONFIG) > /dev/null
	@echo ci passed

images: ## Redraw every picture in images/ (needs cairosvg)
	$(PYTHON) images/render.py images

calibration-swatches: ## The colour calibration patches as an sRGB-tagged PNG (OUT, default the temporary folder)
	$(PYTHON) -c 'import sys; sys.path.insert(0, "tools"); from dashboard.calibration import swatch_sheet; swatch_sheet(sys.argv[1])' \
	    $(or $(OUT),$(TMP)/tab5-calibration-swatches.png)
	@echo $(or $(OUT),$(TMP)/tab5-calibration-swatches.png)

calibration-uncorrected: ## Home, light and dark, beside the same frames as the uncorrected panel shows them, in docs/uncorrected
	for theme in light dark; do $(PYTHON) -c 'import sys; sys.path.insert(0, "tools"); from dashboard.calibration import uncorrected_image; uncorrected_image(*sys.argv[1:])' \
	    docs/screens/1-home-$$theme.png docs/uncorrected/home-$$theme.png || exit 1; done

gifs: ## Redraw Yoshi's pose GIFs in docs/golden (needs cairosvg)
	$(PYTHON) tools/golden_gifs.py

import-ha: ## Re-import the Dashboard, Tube and Journeys YAML into Home Assistant
	@if $(PYTHON) -c 'import yaml' >/dev/null 2>&1; then \
	  $(PYTHON) -m tools.import_home_assistant; \
	else \
	  uv run --no-project --with pyyaml python -m tools.import_home_assistant; \
	fi

# Firmware

config: ## Validate the ESPHome configuration
	$(ESPHOME) $(ESPHOME_ARGS) config $(CONFIG)

compile: ## Compile the firmware
	$(ESPHOME) $(ESPHOME_ARGS) compile $(CONFIG)

upload: ## Upload the last compiled firmware to DEVICE over the air
	$(ESPHOME) $(ESPHOME_ARGS) upload $(CONFIG) --device $(DEVICE)

flash: check ## Check, compile, upload to DEVICE, and fail unless the new firmware boots
	$(MAKE) compile
	$(MAKE) upload
	$(MAKE) boot-log

logs: ## Follow DEVICE's log
	$(ESPHOME) $(ESPHOME_ARGS) logs $(CONFIG) --device $(DEVICE)

# Panel (needs aioesphomeapi, Pillow, secrets.yaml and the screenshot package)

boot-log: ## Follow the boot after a flash; fail on a crash or rollback
	$(DEVICE_ENV) $(PYTHON) tools/device/boot_log.py 120 --until-safe

doc-shots: ## Recapture the weather and festivity crops in docs/
	$(DEVICE_ENV) $(PYTHON) tools/device/doc_shots.py docs/weather $(WEATHER_SHOTS)
	$(DEVICE_ENV) $(PYTHON) tools/device/doc_shots.py docs/festivities $(FEST_SHOTS)

screens: ## Recapture the README's screenshots in docs/screens: every pane, the screensaver and the Status dialog (PHOTO: a photo for the photo screensaver)
	$(DEVICE_ENV) $(if $(PHOTO),PHOTO=$(abspath $(PHOTO))) $(PYTHON) tools/device/screens.py docs/screens

pose-sheet: ## Capture Yoshi in every pose, by day and night, to a PNG in the temporary folder
	$(DEVICE_ENV) $(PYTHON) tools/device/pose_shots.py $(TMP)/tab5-poses.png
	@echo $(TMP)/tab5-poses.png

calibrate: ## Colour calibration mode on the panel; records each saved match to calibration/matches.json until Ctrl-C
	$(DEVICE_ENV) $(PYTHON) tools/device/calibrate.py calibration/matches.json

panel-check: ## Compare LVGL's frame with what the panel shows (MODE=sleep for sleep mode)
	$(DEVICE_ENV) $(PYTHON) tools/device/panel_check.py $(or $(MODE),awake)
