// Shared BOSL2 "Tapered Asymmetric Matchbox" shell, inner voice cavity, and XIAO Sense pocket
// for Stenoask full-enclosure + breath-maze mockups.
//
// Geometry highlights matching Francis's spec:
// - Matchbox-like oblong proportions (wide X, narrower Y, flat standing bottom at Z=0, flat top at Z=H)
// - 3 generously rounded corners (comfortable grip side) + 1 crisp/nearly-square aesthetic corner (+X, +Y)
// - Moderate linear taper (~30-35% narrower at bottom):
//     * Top mouth end (Z = 96 mm):  92 x 60 mm asymmetric round-rect (3 corners R=21, 1 sharp corner R=2.5)
//     * Bottom standing end (Z = 0): 66 x 38 mm pill / lozenge (3 corners R=18.5 -> true pill ends!, 1 sharp corner R=2)
// - Inner voice cavity (`Z = 40 .. 96 mm`): built with BOSL2 `skin()` over resampled profiles so switching
//   to `vnf_vertex_array` / `texture("rough")` random inner facets later is a drop-in flag!
// - Lower solid block (`Z = 0 .. 40 mm`): houses the modeled-in breath exhaust maze (`Z = 0 .. 40 mm`).
// - Seeed XIAO nRF52840 Sense (`21.0 x 17.8 x 4.5 mm` + clearance -> `23.5 x 19.5 x 5.5 mm` pocket)
//   recessed into the flat +Y side wall adjacent to the sharp corner, with its 2.5 mm acoustic mic port
//   piercing into the upper voice cavity!

include <BOSL2/std.scad>

$fn = 36;

// --- Core Envelope Parameters ---
total_h      = 96;   // Total standing height (flat bottom Z=0 to flat mouth rim Z=96)
maze_h       = 40;   // Lower 40 mm reserved for breath exhaust maze (voice floor at Z=40)
wall_t       = 7.5;  // Generous wall thickness around voice chamber (houses XIAO dry pocket cleanly!)

top_size     = [92, 60];
bot_size     = [79, 50]; // Gentle ~15% taper (half as intense as before), roomy standing lozenge base

// BOSL2 rect(..., rounding=[r_TR, r_TL, r_BL, r_BR])
// Corner index 0 = (+X, +Y) = the ONE sharp aesthetic corner!
// Corners 1, 2, 3 = generously rounded grip corners.
top_round    = [2.5, 22, 22, 22];
bot_round    = [2.2, 21, 21, 21];

// Toggle placeholder flag for future inner random facet texture (kept false so preview renders stay instant)
enable_inner_facet_preview = false;

// Interpolated 2D cross-section of the outer matchbox/lozenge at normalized height t in [0..1]
function shell_profile_2d(t, inset = 0) =
    let(
        sz = lerp(bot_size, top_size, t) - [2 * inset, 2 * inset],
        max_r = min(sz.x, sz.y) / 2 - 0.4,
        rn = [for (r = lerp(bot_round, top_round, t)) max(0.8, min(max_r, r - inset * 0.75))]
    )
     subdivide_path(rect(sz, rounding = rn), n = 96);

// Usable maze-zone horizontal margin profile at height z (keeps >= 4.0 mm outer shell wall!)
module usable_maze_envelope_ghost(wall_margin = 4.0) {
    slices = 10;
    profiles = [for (i = [0 : slices])
        let(
            z = (maze_h * i) / slices,
            t = z / total_h
        )
        path3d(shell_profile_2d(t, inset = wall_margin), z)
    ];
    %vnf_polyhedron(skin(profiles, slices = 0, caps = true));
}

// Voice chamber VNF (`Z = maze_h .. total_h + 0.1`), structured via BOSL2 slice profiles
// so adding random vertex jitter (`enable_inner_facet_preview`) for acoustic diffusion is built right in!
function voice_cavity_vnf(slices = 14) =
    let(
        prof_list = [for (i = [0 : slices])
            let(
                z = lerp(maze_h, total_h + 0.2, i / slices),
                t = z / total_h,
                // Slight taper down toward central entry funnel at Z = maze_h
                funnel_extra = (i == 0) ? 4.5 : (i == 1) ? 1.8 : 0,
                base_2d = shell_profile_2d(t, inset = wall_t + funnel_extra),
                // Optional BOSL2 deterministic pseudo-random radial facet perturbation on interior walls
                faceted_2d = (!enable_inner_facet_preview || i == 0 || i == slices) ? base_2d :
                    let(jit = rands(-1.4, 1.4, len(base_2d), seed = 100 + i))
                    [for (k = [0 : len(base_2d) - 1])
                        base_2d[k] * (1 + jit[k] / norm(base_2d[k]))]
            )
            path3d(faceted_2d, z)
        ]
    )
    skin(prof_list, slices = 0, caps = true);

// Outer tapered matchbox-to-lozenge body VNF (`Z = 0 .. total_h`)
function outer_body_vnf(slices = 20) =
    let(
        prof_list = [for (i = [0 : slices])
            let(z = total_h * i / slices, t = i / slices)
            path3d(shell_profile_2d(t, inset = 0), z)
        ]
    )
    skin(prof_list, slices = 0, caps = true);

// Seeed XIAO nRF52840 Sense (`21.0 x 17.8 x 4.5 mm`) + clearance pocket (`23.6 x 19.8 x 5.6 mm`)
// Placed on the flat +Y side face, shifted slightly toward the crisp +X corner (`x = +12 mm`, `z = 64 mm`),
// leaving the rounded -X / -Y sides pure and uninterrupted for a comfortable palm grip!
xiao_pos_x = 12;
xiao_pos_z = 64;
xiao_tilt_deg = atan2((top_size.y - bot_size.y) / 2, total_h); // Matches exact +Y side-wall taper (~6.5 deg)!

function xiao_wall_y(z) = lerp(bot_size.y, top_size.y, z / total_h) / 2;

module xiao_cutout_and_board(as_cutout = false) {
    wy = xiao_wall_y(xiao_pos_z);
    translate([xiao_pos_x, wy, xiao_pos_z])
        xrot(xiao_tilt_deg) {
            if (as_cutout) {
                // Dry pocket recessed 5.2 mm into the 7.5 mm wall from the outside (+Y) face
                // Leaves a solid ~2.3 mm inner barrier wall between dry pocket and wet voice chamber!
                translate([0, -2.5, 0])
                    cuboid([20.0, 5.8, 23.8], rounding = 2.0, edges = "Y");
                // Ø2.6 mm acoustic microphone port piercing into the voice chamber
                // (On XIAO Sense, PDM mic sits on upper-center face above USB-C -> z_local = +4.5 mm)
                translate([0, -5.5, 4.5])
                    ycyl(d = 2.6, h = 10);
            } else {
                // Visual representation of the actual XIAO PCB + USB-C + MEMS mic port!
                // PCB (`17.8 x 1.6 x 21.0 mm`) + components (`~4.2 mm` total), USB-C pointing DOWN (-Z)
                color("#2ec4b6")
                    translate([0, -3.6, 0])
                        cuboid([17.8, 1.6, 21.0], rounding = 1.2, edges = "Y");
                // USB-C silver shell at bottom edge of XIAO (overhanging 1.3 mm downward)
                color("#ced4da")
                    translate([0, -2.1, -9.2])
                        cuboid([9.0, 3.2, 7.4], rounding = 1.1, edges = "Z");
                // Gold MEMS PDM mic can + magenta acoustic port highlight piercing into voice chamber
                color("#ffd166")
                    translate([0, -4.6, 4.5])
                        cuboid([3.5, 1.0, 2.7]);
                color("#ff007f")
                    translate([0, -6.2, 4.5])
                        ycyl(d = 2.6, h = 5.2);
            }
        }
}

// Translucent shell assembly (outer shell MINUS voice cavity & XIAO pocket) + visible XIAO + ghost cavity
module render_translucent_shell_context() {
    // Faint translucent outer shell with voice cavity and XIAO pocket actually subtracted via CSG
    %difference() {
        vnf_polyhedron(outer_body_vnf());
        vnf_polyhedron(voice_cavity_vnf());
        xiao_cutout_and_board(as_cutout = true);
    }
    // Subtle inner voice-chamber ghost tint so you can clearly see where the cavity floor ends (`Z = 40`)
    color([0.55, 0.75, 1.0, 0.16])
        vnf_polyhedron(voice_cavity_vnf());

    // Render XIAO Sense PCB + USB-C + magenta mic port inside its side-wall pocket
    xiao_cutout_and_board(as_cutout = false);
}

// Sweep a rounded rod along a 3D polyline (fast, bulletproof CSG negative-volume mockup)
module rod_path(pts, d = 7.0) {
    for (i = [0 : len(pts) - 2]) {
        hull() {
            translate(pts[i])     sphere(d = d);
            translate(pts[i + 1]) sphere(d = d);
        }
    }
}

// Shared central entry (at chamber floor Z = maze_h) and bottom standing-face exit (`Z = 0`)
// Note on flat standing bottom: added a shallow bottom recess / side-kick notch option later so standing
// on a desk doesn't plug the hole, while keeping the single recombined exit at Z=0 for comparison!
module shared_matchbox_plenums(d_entry = 12.5, d_exit = 12.5, entry_len = 6, exit_len = 6) {
    color("#e0e0e0") {
        translate([0, 0, maze_h - entry_len])
            zcyl(h = entry_len + 2, d = d_entry, anchor = BOTTOM);
        translate([0, 0, -2])
            zcyl(h = exit_len + 2, d = d_exit, anchor = BOTTOM);
    }
}

function branch_color(i) =
    let(palette = ["#ff595e", "#ffca3a", "#8ac926", "#1982c4", "#9b5de5"])
    palette[i % len(palette)];

function path_length(pts, i = 0, acc = 0) =
    (i >= len(pts) - 1) ? acc :
    path_length(pts, i + 1, acc + norm(pts[i + 1] - pts[i]));
