# AGENTS.md

## Project Overview

This repository is for a DIY wired stenomask microphone using a **Seeed Studio XIAO nRF52840 Sense**, presenting a composite USB device (USB microphone + USB HID keyboard) to macOS for dictation.

## Guidelines

- Keep documentation and solutions simple and concise while the project is in early setup.
- Target hardware: **Seeed Studio XIAO nRF52840 Sense** (nRF52840, onboard PDM microphone, USB-C).
- Host OS: **macOS** (plug-and-play USB Audio + HID, no custom drivers).
- Confirm framework/toolchain choice (e.g., Zephyr/nRF Connect SDK vs. TinyUSB/Arduino) with the user before scaffolding firmware.
- Confirm CAD tool/format preferences (e.g., OpenSCAD, Fusion 360, STEP/STL) before generating enclosure files.
