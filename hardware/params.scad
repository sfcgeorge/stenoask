// =============================================================================
// Stenoask Parametric Configuration (OpenSCAD + BOSL2)
// =============================================================================

// --- Smart Tessellation Resolution (Preview F5 vs Render F6) ---
// High visual fidelity ($fa=1, $fs=0.8) on visible exterior shell, hatch & screw holes;
// moderate dedicated `maze_fn` on hidden internal pipes so STLs stay lean and slice fast!
$fa     = $preview ? 6   : 1;
$fs     = $preview ? 1.5 : 0.8;
maze_fn = $preview ? 18  : 28;

// --- Render & Preview Mode ---
// "auto"        : F5 Preview = X-ray shell + colored maze + XIAO + USB tunnel + hatch;
//                 F6 Render  = Printable solid body (maze + USB bottom shaft subtracted) +
//                              non-touching solid hatch (MCU hidden!)
// "cutaway_y"   : Vertical section through voice cavity & 4-channel maze
// "cutaway_usb" : Vertical section right through the XIAO pocket & bottom USB-C shaft (`X = 11 mm`)
// "cutaway_z"   : Horizontal plan cutaway slicing mid-maze (`Z = 19 mm`)
// "print_body"  : Body only (without hatch)
// "print_hatch" : Hatch only (laid flat on Z=0 build plate)
render_mode          = "auto";

// --- Handedness ---
// "left"  : Squared-off corner at (+X, +Y), XIAO hatch on +X side (default)
// "right" : Mirrors the entire assembly across X=0 (squared-off corner at (-X, +Y))
handedness           = "left"; // ["left", "right"]

// Faceted interior acoustic diffusion walls
enable_inner_facets  = true;
inner_facet_amp      = 1.25; // Normal vertex jitter (+/- mm) for diffusing high-freq reflections
inner_facet_segs     = 64;   // Uniformly resampled perimeter vertices (~3.1 mm wide facets around walls & corners)

// --- Outer Shell ("Tapered Asymmetric Matchbox-to-Lozenge") ---
total_h              = 93.0; // Total standing height (Z=0 flat bottom to Z=93 mouth rim)
maze_h               = 38.0; // Lower 38 mm breath-exhaust block (~8.6-12 mm solid floor above pipes)
wall_t               = 8.5;  // Uniform wall thickness on -X, +X, -Y, and all rounded corners
mcu_wall_extra       = 2.5;  // Extra wall thickness added ONLY to the +Y MCU/USB side wall (total = 11.0 mm)

top_size             = [92.0, 60.0]; // Mouth end X (wide), Y (narrow)
bot_size             = [79.0, 50.0]; // Standing lozenge base (~15% gentle linear taper)

// BOSL2 rect(..., rounding = [r_TR(+X,+Y), r_TL(-X,+Y), r_BL(-X,-Y), r_BR(+X,-Y)])
// Corner 0 (+X, +Y) is the ONE crisp aesthetic/asymmetric corner;
// Corners 1, 2, 3 are generously rounded for a comfortable palm grip.
top_rounding         = [2.5, 22.0, 22.0, 22.0];
// Scale bottom corner radii proportionally with the bottom profile taper (min X/Y ratio).
bot_rounding         = top_rounding * min(bot_size.x / top_size.x, bot_size.y / top_size.y);

// --- Acoustic Breath-Exhaust Maze Parameters ---
maze_tube_d          = 6.2;  // 4 channels (~130 mm^2 total breath area)
plenum_d             = 12.6;
stub_tube_d          = 5.8;  // Upward quarter-wave ~3.1 kHz ear-sensitivity trap

// --- Seeed Studio XIAO nRF52840 Sense & Bottom-Exit USB-C Tunnel ---
// Real XIAO Sense stackup: 21.0 x 17.8 x 1.6 mm PCB; BOTH the 3.2 mm tall USB-C port and
// 1.0 mm tall MEMS PDM mic sit on the inward (-Y) component face!
xiao_pcb_size        = [17.8, 1.6, 21.0];
xiao_clear_w         = 18.8;
xiao_clear_h         = 22.2;
xiao_pocket_depth    = 5.0;  // 1.6 mm PCB + 3.2 mm USB-C shell + 0.2 mm clearance

// Internal vertical USB-C pass-through shaft running inside the +Y wall all the way out Z=0!
// Sized 12.6 x 6.8 mm so a standard overmolded USB-C plug slides straight up from the bottom!
usb_shaft_w          = 12.6;
usb_shaft_d          = 6.8;  // Centered on USB-C receptacle centerline -> fits plug overmold cleanly

// Acoustic MEMS mic port + EVA craft-foam ring gasket seat (2-3mm foam)
xiao_mic_z_offset    = 4.5;  // MEMS mic center relative to XIAO PCB center (USB-C pointing -Z)
mic_port_d           = 2.6;  // Pierces inner barrier wall (covered on wet side by ePTFE vent sticker)
foam_gasket_od       = 9.0;  // Circular seat for 2-3 mm EVA craft-foam ring around MEMS mic
foam_gasket_depth    = 1.2;  // Gives ~2.2mm total space between PCB face and gasket floor for 2.5-3mm foam!

// Flush Screw-On Solid Hatch Lid & Heat-Set Insert Fasteners ("M2.5" or "M3")
fastener_Preset      = "M2.5"; // Switch between "M2.5" and "M3"

hatch_lid_t          = 2.0;  // Solid flush outer lid thickness (zero cable cutouts on side wall!)
hatch_fit_tol        = 0.25; // Per-side XY clearance around flush inset lid
hatch_split_gap_y    = 0.35; // Outward air gap in assembled STL so "Split to Objects" never merges faces

insert_hole_d        = (fastener_Preset == "M3") ? 4.4 : 3.6;
insert_hole_depth    = (fastener_Preset == "M3") ? 5.0 : 4.5;
screw_clear_d        = (fastener_Preset == "M3") ? 3.4 : 2.8;
screw_head_d         = (fastener_Preset == "M3") ? 6.0 : 5.0;
screw_head_sink      = (fastener_Preset == "M3") ? 1.3 : 1.1;

// Placement of XIAO hatch & vertical USB-C shaft on the flat +Y side wall
xiao_center_x        = 11.0; // Centered cleanly between Amber (x <= 1.6) and Blue (x >= 20.1) maze lanes!
xiao_center_z        = 64.0;
