# AGENTS.md

## Project Overview

**Stenoask** (`sfcgeorge/stenoask`) is a DIY wired stenomask-style microphone using a **Seeed Studio XIAO nRF52840 Sense**, presenting a composite USB device (USB Audio Class 2.0 microphone + USB HID keyboard) to macOS for private voice dictation with AI coding agents.

## Guidelines

- Keep documentation and solutions simple and concise while the project is in early setup.
- Target hardware: **Seeed Studio XIAO nRF52840 Sense** (`xiao_ble/nrf52840/sense`, onboard PDM microphone, USB-C).
- Host OS: **macOS** (plug-and-play USB Audio + HID, no custom drivers).
- Firmware stack: **Zephyr RTOS** (primary, building `.uf2` binaries via `west` / GitHub Actions), with bare-metal CMake + upstream TinyUSB + `nrfx` as fallback.
- CAD toolchain: **OpenSCAD** with the **BOSL2** library (`include <BOSL2/std.scad>`).
