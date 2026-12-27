# Stenomask

A DIY wired stenomask-style microphone built around the **Seeed Studio XIAO nRF52840 Sense**, designed for private voice dictation with AI coding agents on macOS.

## Goals

- **Audio:** Expose the onboard PDM microphone as a standard USB Audio Class (UAC) microphone.
- **Controls:** One or more physical buttons mapped as USB HID keyboard keys/combos to trigger dictation in a macOS dictation app.
- **USB Profile:** Present both as a **composite USB device** (UAC + HID Keyboard), plug-and-play on macOS with no custom drivers.
- **Enclosure:** A 3D-printed stenomask-style case.

## Firmware

- **Primary stack:** Zephyr RTOS (`xiao_ble/nrf52840/sense` board target, native `dmic` PDM driver, and declarative `usbd_next` UAC2 + HID composite USB stack; builds UF2 binaries for drag-and-drop flashing).
- **Fallback:** Bare-metal CMake + upstream TinyUSB + `nrfx` (`nrfx_pdm` + `nrfx_usbd`, avoiding Arduino wrapper limitations).

### Building & Flashing (CI)

Merges to `main` automatically build `stenomask-xiao-nrf52840-sense.uf2` in GitHub Actions (`.github/workflows/build-firmware.yml`) and publish it to the [`latest` GitHub Release](https://github.com/sfcgeorge/stenoask/releases/latest) — no local Zephyr SDK install required.

To flash on macOS, double-tap the XIAO reset button so it mounts at `/Volumes/XIAO-SENSE`, then download `stenomask-xiao-nrf52840-sense.uf2` from the latest release (or via CLI) and copy it onto the drive:

```bash
gh release download latest -p '*.uf2' --clobber && cp stenomask-xiao-nrf52840-sense.uf2 /Volumes/XIAO-SENSE/
```

## Enclosure Notes

- **Body:** PETG or fiber-filled PETG (to help dampen vibrations), thick walls with minimal infill to roughly simulate an air-gapped double wall.
- **Shape:** Uneven to break up internal reflections — rounded oblong with one flat/square side, tapering down like a reverse megaphone.
- **Mouthpiece seal:** 3D-printed foaming TPU, ideally shaped from a face scan.
- **Mic placement:** XIAO mounted on the side (out of direct airflow), isolated with rubber flanges or similar.
- **Moisture protection:** Mesh / pop filter on a removable plastic frame.
- **Cable:** Silicone USB-C cable to reduce wire/handling noise.

## Planned Structure

- `firmware/` — XIAO nRF52840 Sense firmware (composite USB Audio + HID Keyboard).
- `hardware/` — 3D-printable enclosure CAD/STLs and wiring notes.

## Hardware

- Seeed Studio XIAO nRF52840 Sense (onboard PDM mic, USB-C)
- Momentary push button(s)
