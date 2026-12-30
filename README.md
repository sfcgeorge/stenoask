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

Merges to `main` automatically build `stenoask-xiao-nrf52840-sense.uf2` in GitHub Actions (`.github/workflows/ci.yml`) and publish it to the [`latest` GitHub Release](https://github.com/sfcgeorge/stenoask/releases/latest) — no local Zephyr SDK install required.

To flash on macOS, double-tap the XIAO reset button so it mounts at `/Volumes/XIAO-SENSE`, then download `stenoask-xiao-nrf52840-sense.uf2` from the latest release (or via CLI) and copy it onto the drive:

```bash
gh release download latest -p '*.uf2' --clobber && cp stenoask-xiao-nrf52840-sense.uf2 /Volumes/XIAO-SENSE/
```

## Enclosure Notes

- **Body & Weight Budget:** Standard PETG (avoiding fiber-filled filaments near the mouth/face). Prioritize **perimeters over infill** (`4–5 perimeters` / `~1.6–2.0 mm` inner & outer skins with modest `15–20%` gyroid infill, using slicer modifiers as needed) to maximize airtightness and shell bending stiffness while keeping handheld weight light (`<200 g`).
- **Shape & Interior:** Single-piece, foam-free, washable shell — matchbox/soap-bar oblong proportions with flat ends (standing base at the bottom, sculpted mouthpiece at the top), 3 generously rounded grip corners, 1 crisp aesthetic/asymmetric corner, and a gentle `~15%` taper (`~92 × 60 mm` top to `~79 × 50 mm` lozenge base). Interior chamber walls use BOSL2 random-faceted texturing to diffuse high-frequency reflections without wet internal foam liners.
- **Breath Exhaust Maze:** Modeled-in self-supporting (`≥45°` teardrop roofs), 100% downhill self-draining **4-channel broadband labyrinth** (`4× Ø6.2 mm` tubes, `~121 mm²` total cross-section) in the lower `~34 mm` base:
  - Non-integer staggered channel lengths (`~44 / 64 / 98 / 135 mm`) recombining into a single bottom plenum create **6 overlapping Herschel-Quincke destructive-interference pairs** (`~1.88 kHz – 8.5 kHz` with no uncancelled harmonic pass-bands).
  - Reactive **expansion muffler bellies** on the two shorter arms block high-frequency line-of-sight bypass, paired with an upward-sloped **quarter-wave blind resonator stub** (`~3.0 kHz` ear-sensitivity notch).
- **Mouthpiece seal:** Removable/washable soft face seal (e.g. coated/washable TPU or silicone cushion, ideally shaped from a face scan).
- **Mic placement, Moisture isolation & Bottom USB-C Exit:** XIAO recessed into an external **dry pocket** on the flat side wall under a **100% solid, screw-fastened flush hatch** (`M2.5` or `M3` heat-set inserts, zero cable cutouts on the side wall), with an internal `12.6 × 6.8 mm` vertical pass-through tunnel routing the USB-C plug and flexible silicone cable straight out the **flat bottom (`Z = 0`)**. Sound enters from the voice chamber through a small `~2.6 mm` off-axis port sealed with an **ePTFE hydrophobic acoustic vent sticker** and an optional **2–3 mm EVA craft-foam ring gasket** seated in a stepped cup around the MEMS mic.
- **Cable:** Flexible silicone USB-C cable to reduce wire/handling noise.

## Project Structure

- `firmware/` — Zephyr RTOS firmware for XIAO nRF52840 Sense (composite USB Audio + HID Keyboard).
- `enclosure/` — Parametric **OpenSCAD + BOSL2** enclosure CAD:
  - `enclosure/stenoask.scad` — Main assembly: **F5 Preview** shows translucent X-ray shell + colored maze + XIAO MCU; **F6 Render** automatically switches to `$fa = 1, $fs = 1`, subtracts the maze/cavity, hides the MCU, and outputs the solid body + non-touching hatch lid ready to "Split to Objects" in your slicer.
  - `enclosure/params.scad` — Central dimensions, tolerances, inner facet toggle, and `M2.5` / `M3` heat-set insert presets.
  - `enclosure/breath_maze.scad` — Self-supporting `45°` teardrop-roofed 4-channel broadband labyrinth, expansion bellies, and quarter-wave stub.
  - `enclosure/xiao_mount.scad` — External dry pocket, ePTFE/foam-gasket mic port, heat-set insert bosses, and flush screw-on hatch lid.
  - `enclosure/tests/check_maze.py` — Automated geometric, acoustic tuning, wall-clearance, and Manifold binary-STL mesh verification suite (runs in CI via `.github/workflows/ci.yml`).
  - `enclosure/mockups/` — Early acoustic labyrinth geometry explorations.

### Exporting & Verifying Printable STL

```bash
python3 enclosure/tests/check_maze.py

# Left-handed (default)
openscad --backend=Manifold --export-format=binstl -D 'handedness="left"' -o enclosure/stenoask-left.stl enclosure/stenoask.scad

# Right-handed (mirrored)
openscad --backend=Manifold --export-format=binstl -D 'handedness="right"' -o enclosure/stenoask-right.stl enclosure/stenoask.scad
```
*(Outputs 2 disconnected watertight shells — main body and hatch cover — ready to **Split to Objects** in PrusaSlicer / Bambu Studio / OrcaSlicer. Changes under `enclosure/` automatically render and verify both binary STLs in `.github/workflows/ci.yml`, and merges to `main` publish them to the [`latest` GitHub Release](https://github.com/sfcgeorge/stenoask/releases/latest).)*

## Hardware

- Seeed Studio XIAO nRF52840 Sense (onboard PDM mic, USB-C)
- Momentary push button(s)
