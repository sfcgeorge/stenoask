// =============================================================================
// Stenoask Mockup 16: 3x Vertical Kailh Choc v1 (PG1350) Low-Profile Switches
// =============================================================================
// Purpose: Visual & dimensional fit check for 3 low-profile mechanical switches
//          recessed into the flat +Y wall beside the XIAO nRF52840 Sense hatch.
//
// Dimensions modeled from Kailh Choc v1 (PG1350) + MBK 1U keycap specs:
//   - Switch housing footprint : 15.0 x 15.0 mm (13.8 x 13.8 mm plate cutout)
//   - Plate thickness          : 1.2 mm (retention clip spec)
//   - PCB top -> cap top       : ~11.0 mm (housing ~5.6 mm + stem/cap travel ~3.0 mm + cap ~2.4 mm)
//   - Switch pins below PCB    : ~3.0 mm (soldered/bent flat if no PCB)
//   - MBK 1U keycap footprint  : 17.5 x 16.5 mm
//   - Native Choc spacing      : 18.0 mm (17.5 mm side) x 17.0 mm (16.5 mm side)
//
// Orientation choice:
//   Rotated 90 deg so the narrower 16.5 mm keycap side runs across X (better
//   clearance between the XIAO hatch at X = -5.9 and the rounded -X/+Y grip
//   corner) and the 17.5 mm side runs along Z at 18.0 mm vertical pitch.
//
// Switch view modes (`mockup_view`):
//   "xray"    : Translucent shell + XIAO + maze + 3x colored Choc switches/caps
//   "solid"   : Solid body with recessed switch pockets + hatch + switches/caps
//   "cutaway" : Vertical section right through switch center X (`X = switch_col_x`)
//               to inspect pocket depth vs the 11.0 mm +Y wall thickness!

include <BOSL2/std.scad>
include <../params.scad>
include <../breath_maze.scad>
include <../xiao_mount.scad>

// --- Mockup Controls ---
mockup_view          = "xray"; // "xray" | "solid" | "cutaway"

// Vertical column placement on the flat +Y wall (left of XIAO hatch edge X = -5.9)
switch_col_x         = -15.0;  // Cap X span: [-23.25, -6.75] (0.85 mm gap to hatch!)
switch_mid_z         = 59.0;   // Middle switch Z (3 switches span Z = 32.25 .. 85.75)
switch_pitch_z       = 18.0;   // Native Choc spacing along 17.5 mm cap axis (0.5 mm gap)

// Depth relative to outer +Y wall surface (`y_local = 0` at outer shell face):
// Positive = protrudes outward from wall; Negative = recessed inside wall.
// With +2.5 mm protrusion, switch bottom/PCB sits at -8.5 mm, leaving ~2.5 mm
// solid barrier wall inside the existing 11.0 mm +Y wall!
// Set to 0.0 to see a flush cap (notice how deep it eats into the 11 mm wall!).
cap_protrusion_y     = 2.5;

// --- Kailh Choc v1 (PG1350) + MBK 1U Keycap Nominal Dimensions ---
choc_body_xy         = [15.0, 15.0];
choc_cutout_xy       = [13.8, 13.8];
choc_cap_xy          = [16.5, 17.5]; // Rotated 90 deg: 16.5 wide (X), 17.5 tall (Z)
choc_plate_t         = 1.2;
choc_pcb_to_cap_top  = 11.0;         // Bottom of switch housing/PCB top -> top of MBK cap
choc_housing_h       = 5.6;          // Bottom housing -> top housing shoulder
choc_stem_above_h    = 2.4;          // Housing shoulder -> resting stem base inside cap
choc_cap_skirt_h     = 3.4;          // Outer skirt height of MBK-style cap
choc_pin_len         = 2.6;          // Metal pins protruding below housing (bent/flush wired)

// Bezel clearance around each keycap in the recessed pocket
pocket_cap_margin    = 0.8;          // Per-side clearance around 16.5 x 17.5 mm cap

// --- Exact Enclosure Helpers (copied from stenoask.scad to avoid top-level render) ---
function stenoask_profile_2d(t, inset = 0, extra_pos_y = 0, n_segs = undef, uniform = false) =
    let(
        outer_sz = lerp(bot_size, top_size, t),
        sz       = [outer_sz.x - 2 * inset, outer_sz.y - 2 * inset - extra_pos_y],
        max_r    = min(sz.x, sz.y) / 2 - 0.5,
        rn       = [for (r = lerp(bot_rounding, top_rounding, t)) max(0.8, min(max_r, r - inset))],
        segs     = is_undef(n_segs) ? ($preview ? 96 : 200) : n_segs,
        raw_path = rect(sz, rounding = rn),
        path     = uniform
                     ? resample_path(raw_path, n = segs, closed = true)
                     : subdivide_path(raw_path, n = segs)
    )
    move([0, -extra_pos_y / 2], p = path);

function stenoask_outer_vnf(slices = ($preview ? 24 : 36)) =
    let(
        profs = [for (i = [0 : slices])
            let(t = i / slices, z = total_h * t)
            path3d(stenoask_profile_2d(t, inset = 0, extra_pos_y = 0), z)
        ]
    )
    skin(profs, slices = 0, caps = true);

function stenoask_voice_cavity_vnf(slices = 20) =
    let(
        profs = [for (i = [0 : slices])
            let(
                u = i / slices,
                z = lerp(maze_h, total_h + 0.2, u),
                t = z / total_h,
                floor_inset = (i == 0) ? 7.5 : (i == 1) ? 2.5 : 0,
                base_2d = stenoask_profile_2d(
                    t,
                    inset       = wall_t + floor_inset,
                    extra_pos_y = mcu_wall_extra,
                    n_segs      = enable_inner_facets ? inner_facet_segs : undef,
                    uniform     = enable_inner_facets
                ),
                tex_2d = (!enable_inner_facets || i <= 1 || i >= slices - 1) ? base_2d :
                    let(
                        jit  = rands(-inner_facet_amp, inner_facet_amp, len(base_2d), seed = 420 + i * 17),
                        nrms = path_normals(base_2d, closed = true)
                    )
                    [for (k = [0 : len(base_2d) - 1])
                        let(
                            pt = base_2d[k],
                            near_usb_col = (pt.y > 10 && abs(pt.x - xiao_center_x) < 12),
                            amp = near_usb_col ? 0 : jit[k]
                        )
                        pt + amp * nrms[k]
                    ]
            )
            path3d(tex_2d, z)
        ]
    )
    skin(profs, slices = 0, caps = true);

// --- Local Frame on the Flat +Y Wall ---
module switch_wall_frame(z_pos) {
    wy = flat_wall_outer_y(z_pos);
    translate([switch_col_x, wy, z_pos])
        xrot(-xiao_wall_tilt_deg)
            children();
}

// --- Rough Geometric Model of a Kailh Choc v1 Switch + MBK 1U Keycap ---
// Origin: X,Z centered on switch; Y=0 sits at outer +Y wall surface.
module choc_v1_switch_and_cap(cap_color = "#2b2d42", stem_color = "#e63946", tactile_rib = false) {
    pcb_y       = cap_protrusion_y - choc_pcb_to_cap_top;
    housing_top = pcb_y + choc_housing_h;
    cap_top     = cap_protrusion_y;

    // 1. Lower housing (dark base) + upper translucent cover
    color("#343a40")
        translate([0, pcb_y + 1.4, 0])
            cuboid([choc_body_xy.x, 2.8, choc_body_xy.y], rounding = 0.4, edges = "Y", $fn = 12);
    color([0.85, 0.88, 0.92, 0.65])
        translate([0, pcb_y + 2.8 + (choc_housing_h - 2.8) / 2, 0])
            cuboid([choc_body_xy.x - 0.6, choc_housing_h - 2.8, choc_body_xy.y - 0.6],
                   rounding = 0.5, edges = "Y", $fn = 12);

    // 2. Central guide post + two contact pins below housing (shows required wiring depth)
    color("#495057")
        translate([0, pcb_y - choc_pin_len / 2, 0])
            ycyl(d = 3.4, h = choc_pin_len, $fn = 14);
    color("#d4a373")
        for (p = [[-5.0, 2.2], [5.0, 0.0]])
            translate([p[0], pcb_y - choc_pin_len / 2, p[1]])
                ycyl(d = 1.0, h = choc_pin_len, $fn = 8);

    // 3. Stem collar (colored like Choc Red/Brown/Pink)
    color(stem_color)
        translate([0, housing_top + choc_stem_above_h / 2, 0])
            cuboid([6.8, choc_stem_above_h, 4.4], rounding = 0.3, edges = "Y", $fn = 10);

    // 4. MBK 1U low-profile keycap (subtle concave top bevel + optional PTT ridge)
    color(cap_color) {
        translate([0, cap_top - choc_cap_skirt_h / 2, 0])
            cuboid([choc_cap_xy.x, choc_cap_skirt_h, choc_cap_xy.y],
                   rounding = 0.7, $fn = 16);
        if (tactile_rib) {
            translate([0, cap_top + 0.35, 0])
                cuboid([8.5, 0.7, 1.4], rounding = 0.3, $fn = 10);
        }
    }
}

// --- Stepped Pocket Cutout for a Single Recessed Choc Switch ---
// Outer pocket clears the 16.5 x 17.5 mm keycap; inner shelf leaves a 13.8 x 13.8 mm
// mounting cutout for the switch body.
module choc_pocket_cutout(z_pos) {
    pcb_y      = cap_protrusion_y - choc_pcb_to_cap_top;
    cap_well_d = max(0.8, -(cap_protrusion_y - choc_cap_skirt_h) + 0.4); // Depth below outer wall

    switch_wall_frame(z_pos) {
        // Outer keycap recess well
        translate([0, -cap_well_d / 2 + 1.0, 0])
            cuboid([choc_cap_xy.x + 2 * pocket_cap_margin,
                    cap_well_d + 2.0,
                    choc_cap_xy.y + 2 * pocket_cap_margin],
                   rounding = 1.4, edges = "Y", $fn = 16);

        // Inner switch body cavity down to PCB / housing base (+ 1 mm clearance for bent pins)
        body_depth = abs(pcb_y) + 1.0;
        translate([0, -body_depth / 2 + 0.5, 0])
            cuboid([choc_cutout_xy.x + 0.4, body_depth + 1.0, choc_cutout_xy.y + 0.4],
                   rounding = 0.6, edges = "Y", $fn = 12);
    }
}

// --- Assembly ---
// Top (Index) = PTT, Middle = Submit/Enter, Bottom (Ring) = Cancel/Esc
switch_specs = [
    [switch_mid_z + switch_pitch_z, "#2a9d8f", "#ff595e", true ], // Index:  PTT (F13) + tactile rib
    [switch_mid_z,                  "#264653", "#ffca3a", false], // Middle: Send (F14)
    [switch_mid_z - switch_pitch_z, "#4a4e69", "#8ac926", false]  // Ring:   Cancel (F15)
];

module stenoask_body_with_switches() {
    difference() {
        vnf_polyhedron(stenoask_outer_vnf());
        vnf_polyhedron(stenoask_voice_cavity_vnf());
        breath_maze_negative(colorize = false);
        xiao_pocket_cutouts();
        for (s = switch_specs)
            choc_pocket_cutout(s[0]);
    }
}

module all_choc_switches() {
    for (s = switch_specs)
        switch_wall_frame(s[0])
            choc_v1_switch_and_cap(cap_color = s[1], stem_color = s[2], tactile_rib = s[3]);
}

if (mockup_view == "solid") {
    color("#8d99ae") stenoask_body_with_switches();
    color("#ced4da") xiao_hatch_lid_solid(in_place = true);
    all_choc_switches();

} else if (mockup_view == "cutaway") {
    // Slices cleanly down X = switch_col_x to show wall thickness vs switch pocket depth!
    difference() {
        union() {
            color("#5c677d") stenoask_body_with_switches();
            color("#adb5bd") xiao_hatch_lid_solid(in_place = true);
        }
        translate([switch_col_x - 100, 0, total_h / 2])
            cuboid([200, 200, total_h + 10]);
    }
    all_choc_switches();

} else {
    // Default "xray" view
    %stenoask_body_with_switches();
    color([0.45, 0.72, 1.0, 0.16])
        vnf_polyhedron(stenoask_voice_cavity_vnf());
    breath_maze_negative(colorize = true);
    xiao_reference_visual();
    color([0.85, 0.88, 0.92, 0.45])
        xiao_hatch_lid_solid(in_place = true);
    all_choc_switches();
}
