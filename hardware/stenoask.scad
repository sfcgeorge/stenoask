// =============================================================================
// Stenoask Main Parametric Enclosure Assembly (OpenSCAD + BOSL2)
// =============================================================================
// Automatic Preview vs Render behavior (`render_mode = "auto"` in `params.scad`):
//   - F5 Preview (`$preview == true`):
//       Fast tessellation, translucent shell, blue voice cavity, color-coded 4-channel
//       teardrop maze, XIAO Sense MCU + USB-C plug & cord visual exiting the bottom, and hatch.
//   - F6 Render / STL Export (`$preview == false`):
//       Smart tessellation (`$fa=1, $fs=0.8` exterior; `maze_fn=28` internal tubes),
//       printable solid body with maze/cavity/dry-pocket/bottom-USB-shaft subtracted,
//       MCU hidden, and non-touching solid hatch lid in place ready to "Split to Objects".

include <BOSL2/std.scad>
include <params.scad>
include <breath_maze.scad>
include <xiao_mount.scad>

// 2D cross-section helper supporting uniform `inset` on -X, +X, -Y (with concentric `r - inset`
// corner radii for true constant wall thickness around curves!) plus optional `extra_pos_y` inset
// applied ONLY to the +Y electronics/USB wall.
function stenoask_profile_2d(t, inset = 0, extra_pos_y = 0, n_segs = undef, uniform = false) =
    let(
        outer_sz = lerp(bot_size, top_size, t),
        sz       = [outer_sz.x - 2 * inset, outer_sz.y - 2 * inset - extra_pos_y],
        max_r    = min(sz.x, sz.y) / 2 - 0.5,
        // True concentric offset (`r - inset`) keeps rounded corners the exact same thickness as flat walls!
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

// Inner voice chamber VNF (`Z = maze_h .. total_h + 0.2`):
// Uniform `wall_t` (8.5 mm) on left (-X), right (+X), opposite wall (-Y), and all rounded corners;
// `wall_t + mcu_wall_extra` (11.0 mm) ONLY on the +Y electronics/USB wall!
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
                            // Keep inner +Y wall smooth behind the entire XIAO pocket & USB-C shaft column
                            // (guarantees uniform >=2.3mm solid barrier wall & flat landing pad for ePTFE sticker!)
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

module stenoask_printable_body() {
    difference() {
        vnf_polyhedron(stenoask_outer_vnf());
        vnf_polyhedron(stenoask_voice_cavity_vnf());
        breath_maze_negative(colorize = false);
        xiao_pocket_cutouts();
    }
}

assert(handedness == "left" || handedness == "right",
       "handedness must be \"left\" or \"right\"");

effective_mode = (render_mode == "auto")
    ? ($preview ? "preview_xray" : "render_printable")
    : render_mode;

module stenoask_assembly() {
    if (effective_mode == "render_printable") {
        stenoask_printable_body();
        xiao_hatch_lid_solid(in_place = true);

    } else if (effective_mode == "print_body") {
        stenoask_printable_body();

    } else if (effective_mode == "print_hatch") {
        xiao_hatch_lid_solid(in_place = false);

    } else if (effective_mode == "cutaway_usb") {
        // Slices right down X = xiao_center_x (+11 mm, or -11 mm when mirrored) to inspect the
        // XIAO pocket, stepped mic gasket cup, solid inner barrier wall, and vertical USB-C tunnel!
        difference() {
            union() {
                color("#5c677d") stenoask_printable_body();
                color("#adb5bd") xiao_hatch_lid_solid(in_place = true);
            }
            translate([xiao_center_x + 100, 0, total_h / 2])
                cuboid([200, 200, total_h + 10]);
        }
        if ($preview) xiao_reference_visual();

    } else if (effective_mode == "cutaway_y") {
        difference() {
            union() {
                color("#5c677d") stenoask_printable_body();
                color("#adb5bd") xiao_hatch_lid_solid(in_place = true);
            }
            translate([0, -50, total_h / 2])
                cuboid([200, 100, total_h + 10]);
        }
        if ($preview) xiao_reference_visual();

    } else if (effective_mode == "cutaway_z") {
        difference() {
            color("#5c677d") stenoask_printable_body();
            up(19.0 + total_h / 2)
                cuboid([200, 200, total_h]);
        }

    } else {
        // F5 Preview ("preview_xray")
        %stenoask_printable_body();
        color([0.45, 0.72, 1.0, 0.22])
            vnf_polyhedron(stenoask_voice_cavity_vnf());
        breath_maze_negative(colorize = true);
        xiao_reference_visual();
        color([0.85, 0.88, 0.92, 0.45])
            xiao_hatch_lid_solid(in_place = true);
    }
}

if (handedness == "right") {
    mirror([1, 0, 0]) stenoask_assembly();
} else {
    stenoask_assembly();
}
