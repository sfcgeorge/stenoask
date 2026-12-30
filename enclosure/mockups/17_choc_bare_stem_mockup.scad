// =============================================================================
// Stenoask Mockup 17: 3x Vertical Bare Kailh Choc v1 (PG1350) Switches (No Caps)
// =============================================================================
// Concept: Use Kailh Choc v1 switches bare (no keycaps), rotated 90 deg so the
//          wide ~9.6 x 4.6 mm rectangular stem/slider itself is the finger button.
//
// Huge packaging win vs capped Choc v1 (Mockup 16):
//   - Total height (housing bottom -> stem top) : ~8.6 mm (vs ~11.0 mm w/ MBK cap)
//   - With housing shoulder flush at outer +Y wall (`y_local = 0`):
//       * Bare stem protrudes +3.0 mm (presses flush on bottom-out!)
//       * Switch housing bottom sits at -5.6 mm (pins/post end at -8.2 mm)
//       * Leaves ~2.8 mm solid barrier wall inside the existing 11.0 mm +Y wall
//         — NO shell thickening required!
//   - Footprint drops from 16.5 x 17.5 mm cap to 15.0 x 15.0 mm body
//     (13.8 x 13.8 mm cutout), fitting far more cleanly beside the XIAO hatch.
//
// View modes (`mockup_view`):
//   "xray"    : Translucent shell + XIAO + maze + 3x bare Choc v1 switches
//   "solid"   : Solid body with flush pockets + hatch + bare Choc v1 switches
//   "cutaway" : Vertical section right down X = switch_col_x to verify wall depth!

include <BOSL2/std.scad>
include <../params.scad>
include <../breath_maze.scad>
include <../xiao_mount.scad>

// --- Mockup Controls ---
mockup_view          = "xray"; // "xray" | "solid" | "cutaway"

// Vertical column placement on the flat +Y wall (left of XIAO hatch edge X = -5.9)
switch_col_x         = -15.0;  // 15.0 mm body spans [-22.5, -7.5] (1.6 mm gap to hatch!)
switch_mid_z         = 59.0;   // Middle switch Z
switch_pitch_z       = 17.5;   // Comfortable finger pitch (2.5 mm solid rib between housings!)

// Housing top shoulder position relative to outer +Y wall (`0.0` = flush!)
// Negative values recess the housing deeper; positive lets the housing sit proud.
housing_top_y        = 0.0;

// --- Kailh Choc v1 (PG1350) Nominal Dimensions (Bare, No Keycap) ---
choc_body_xy         = [15.0, 15.0];
choc_cutout_xy       = [13.8, 13.8];
choc_housing_h       = 5.6;    // Bottom housing -> top housing shoulder
choc_stem_travel     = 3.0;    // Resting stem height above top housing (total travel = 3.0 mm)
// Bare Choc v1 "pig-nose" slider rotated 90 deg so the wide axis runs horizontally across X
// (5.7 mm slot spacing + ~1.95 mm outer wall per side ≈ 9.6 mm wide x 4.6 mm tall)
choc_stem_xy         = [9.6, 4.6];
choc_slot_spacing    = 5.7;
choc_slot_xy         = [1.2, 3.0];
choc_pin_len         = 2.6;    // Metal pins + center guide post below housing

// --- Exact Enclosure Helpers (copied from stenoask.scad) ---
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
                            // Keep inner +Y wall flat behind XIAO/USB AND behind switch column
                            near_usb_col    = (pt.y > 10 && abs(pt.x - xiao_center_x) < 12),
                            near_switch_col = (pt.y > 10 && abs(pt.x - switch_col_x) < 10),
                            amp = (near_usb_col || near_switch_col) ? 0 : jit[k]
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

// --- Bare Kailh Choc v1 Switch (Housing + Wide Stem with Dual Slots) ---
module choc_v1_bare_switch(stem_color = "#ff595e") {
    pcb_y       = housing_top_y - choc_housing_h;

    // 1. Lower black housing
    color("#2b2d42")
        translate([0, pcb_y + 1.4, 0])
            cuboid([choc_body_xy.x, 2.8, choc_body_xy.y], rounding = 0.4, edges = "Y", $fn = 12);

    // 2. Upper translucent housing (top sits at housing_top_y)
    color([0.85, 0.88, 0.92, 0.72])
        translate([0, pcb_y + 2.8 + (choc_housing_h - 2.8) / 2, 0])
            cuboid([choc_body_xy.x - 0.5, choc_housing_h - 2.8, choc_body_xy.y - 0.5],
                   rounding = 0.4, edges = "Y", $fn = 12);

    // 3. Central guide post + two contact pins below housing
    color("#495057")
        translate([0, pcb_y - choc_pin_len / 2, 0])
            ycyl(d = 3.4, h = choc_pin_len, $fn = 14);
    color("#d4a373")
        for (p = [[0.0, -5.0], [2.2, 5.0]]) // Rotated 90 deg with switch
            translate([p[0], pcb_y - choc_pin_len / 2, p[1]])
                ycyl(d = 1.0, h = choc_pin_len, $fn = 8);

    // 4. Bare wide rectangular Choc v1 stem/slider with its two signature keycap slots
    color(stem_color)
        difference() {
            translate([0, housing_top_y + choc_stem_travel / 2, 0])
                cuboid([choc_stem_xy.x, choc_stem_travel, choc_stem_xy.y],
                       rounding = 0.4, $fn = 12);
            for (sx = [-1, 1]) {
                translate([sx * choc_slot_spacing / 2, housing_top_y + choc_stem_travel - 1.1, 0])
                    cuboid([choc_slot_xy.x, 2.6, choc_slot_xy.y]);
            }
        }
}

// --- Clean Flush Pocket Cutout for a Bare Choc v1 Switch ---
// Simple 15.2 x 15.2 mm shallow lip (for flush housing flange) + 14.0 x 14.0 mm
// body pocket down to PCB/pin depth.
module choc_bare_pocket_cutout(z_pos) {
    pcb_y      = housing_top_y - choc_housing_h;
    body_depth = abs(pcb_y) + choc_pin_len + 0.4; // Clears pins cleanly inside 11 mm wall!

    switch_wall_frame(z_pos) {
        // Outer flange recess (lets top rim of housing sit flush at y = housing_top_y)
        lip_depth = abs(housing_top_y) + 0.8;
        translate([0, -lip_depth / 2 + 1.0, 0])
            cuboid([choc_body_xy.x + 0.4, lip_depth + 2.0, choc_body_xy.y + 0.4],
                   rounding = 0.6, edges = "Y", $fn = 12);

        // Main switch body + pin wiring cavity
        translate([0, -body_depth / 2 + 0.4, 0])
            cuboid([choc_cutout_xy.x + 0.4, body_depth + 0.8, choc_cutout_xy.y + 0.4],
                   rounding = 0.5, edges = "Y", $fn = 12);
    }
}

// --- Assembly ---
// Top (Index) = PTT, Middle = Submit/Enter, Bottom (Ring) = Cancel/Esc
switch_specs = [
    [switch_mid_z + switch_pitch_z, "#2a9d8f"], // Index:  PTT (F13)
    [switch_mid_z,                  "#e9c46a"], // Middle: Send (F14)
    [switch_mid_z - switch_pitch_z, "#e76f51"]  // Ring:   Cancel (F15)
];

module stenoask_body_with_bare_switches() {
    difference() {
        vnf_polyhedron(stenoask_outer_vnf());
        vnf_polyhedron(stenoask_voice_cavity_vnf());
        breath_maze_negative(colorize = false);
        xiao_pocket_cutouts();
        for (s = switch_specs)
            choc_bare_pocket_cutout(s[0]);
    }
}

module all_bare_switches() {
    for (s = switch_specs)
        switch_wall_frame(s[0])
            choc_v1_bare_switch(stem_color = s[1]);
}

if (mockup_view == "solid") {
    color("#8d99ae") stenoask_body_with_bare_switches();
    color("#ced4da") xiao_hatch_lid_solid(in_place = true);
    all_bare_switches();

} else if (mockup_view == "cutaway") {
    // Slices cleanly down X = switch_col_x to verify solid wall behind pins!
    difference() {
        union() {
            color("#5c677d") stenoask_body_with_bare_switches();
            color("#adb5bd") xiao_hatch_lid_solid(in_place = true);
        }
        translate([switch_col_x - 100, 0, total_h / 2])
            cuboid([200, 200, total_h + 10]);
    }
    all_bare_switches();

} else {
    // Default "xray" view
    %stenoask_body_with_bare_switches();
    color([0.45, 0.72, 1.0, 0.16])
        vnf_polyhedron(stenoask_voice_cavity_vnf());
    breath_maze_negative(colorize = true);
    xiao_reference_visual();
    color([0.85, 0.88, 0.92, 0.45])
        xiao_hatch_lid_solid(in_place = true);
    all_bare_switches();
}
