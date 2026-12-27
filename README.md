# Stenoask

A DIY wired stenomask-style microphone built around the **Seeed Studio XIAO nRF52840 Sense**, designed for private voice dictation ("steno" + "ask") with AI coding agents on macOS (`sfcgeorge/stenoask`).

## Goals

- **Audio:** Expose the onboard PDM microphone as a standard USB Audio Class 2.0 (UAC2) microphone (`16 kHz` / 16-bit mono).
- **Controls:** Physical push-to-talk button(s) mapped as USB HID keyboard keys (e.g. `F13`–`F20`) to trigger dictation on macOS without shortcut collisions, paired with hardware-level digital zero-muting when released.
- **USB Profile:** Present both as a **composite USB device** (UAC2 + HID Keyboard), plug-and-play on macOS with no custom drivers.
- **Enclosure:** A 3D-printed stenomask-style acoustic case modeled parametrically in **OpenSCAD + BOSL2**.

## Firmware

- **Primary stack:** Zephyr RTOS (`xiao_ble/nrf52840/sense` board target, native `dmic` PDM driver, and declarative `usbd_next` UAC2 + HID composite USB stack; builds UF2 binaries via GitHub Actions or local `west` for drag-and-drop flashing).
- **Fallback:** Bare-metal CMake + upstream TinyUSB + `nrfx` (`nrfx_pdm` + `nrfx_usbd`, avoiding Arduino wrapper limitations).

### Building & Flashing (CI)

Merges to `main` automatically build `stenoask-xiao-nrf52840-sense.uf2` in GitHub Actions (`.github/workflows/build-firmware.yml`) and publish it to the [`latest` GitHub Release](https://github.com/sfcgeorge/stenoask/releases/latest) — no local Zephyr SDK install required.

To flash on macOS, double-tap the XIAO reset button so it mounts at `/Volumes/XIAO-SENSE`, then download `stenoask-xiao-nrf52840-sense.uf2` from the latest release (or via CLI) and copy it onto the drive:

```bash
gh release download latest -p '*.uf2' --clobber && cp stenoask-xiao-nrf52840-sense.uf2 /Volumes/XIAO-SENSE/
```

## Enclosure Notes

- **Body & Weight Budget:** Standard PETG (avoiding fiber-filled filaments near the mouth/face). Prioritize **perimeters over infill** (`4–5 perimeters` / `~1.6–2.0 mm` inner & outer skins with modest `15–20%` gyroid infill, using slicer modifiers as needed) to maximize airtightness and shell bending stiffness while keeping handheld weight light (`<200 g`).
- **Shape & Interior:** Single-piece, foam-free, washable shell — rounded oblong with one flat side, tapering down like a reverse megaphone, with BOSL2 random-faceted / textured interior chamber walls to diffuse high-frequency reflections without wet internal foam liners.
- **Breath Exhaust Maze:** Modeled-in self-supporting (`≥45°` teardrop roofs) multi-channel labyrinth in the tapered lower section, splitting breath flow across staggered-length narrow channels and recombining at a bottom exit (Herschel-Quincke destructive phase cancellation + gravity condensation drain, with an optional coarse filter sponge plug at the exit).
- **Mouthpiece seal:** Removable/washable soft face seal (e.g. coated/washable TPU or silicone cushion, ideally shaped from a face scan).
- **Mic placement & Moisture isolation:** XIAO recessed into an external **dry pocket** on the flat side wall under a solid, screw-fastened flush hatch (`M2.5` or `M3` heat-set inserts), with the USB-C cable exiting cleanly out the bottom of the hatch. Sound enters from the voice chamber through a small `~2–3 mm` off-axis port sealed with an **ePTFE hydrophobic acoustic vent sticker** and an optional **2–3 mm EVA craft-foam ring gasket** around the MEMS mic.
- **Cable:** Flexible silicone USB-C cable to reduce wire/handling noise.

## Planned Structure

- `firmware/` — XIAO nRF52840 Sense firmware (composite USB Audio + HID Keyboard).
- `hardware/` — 3D-printable enclosure CAD/STLs and wiring notes.

## Hardware

- Seeed Studio XIAO nRF52840 Sense (onboard PDM mic, USB-C)
- Momentary push button(s)
