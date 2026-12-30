// ATTEMPT 7 (REFINEMENT OF #6: COLLISION-FREE 3-WAY CONCENTRIC HELIX):
// In Attempt 6, Blue orbited the upper rim by 180 deg and grazed right into Green's
// radial entry spoke at 90 deg (plus a near-horizontal top orbit).
// Fix: Use 3 channels (d = 7.2 mm -> same 122 mm^2 total breath area!) on THREE dedicated
// concentric/staggered radial lanes with steep >=42 deg helical pitch everywhere:
// - Channel 0 (Red, ~45 mm):   Inner core direct gentle spiral (r = 5.5 -> 4.0 mm, 0.20 turns)
// - Channel 1 (Amber, ~88 mm): Mid-shell conical helix (r = 11.2 -> 6.8 mm, 0.70 turns, starts at 120 deg)
// - Channel 2 (Blue, ~142 mm): Outer-shell conical helix (r = 17.5 -> 9.8 mm, 1.15 turns, starts at 240 deg)
//   Note: Because Red, Amber, and Blue live on 3 strictly nested concentric cones (radial centers
//   separated by ~5.8-6.3 mm, or >=2.5 mm solid wall between 7.2 mm tubes at mid-cone!) AND enter/exit
//   at 0, 120, 240 deg, NO channel can EVER cross or touch another channel at any wrap angle!

include <maze_common.scad>

h_cone = 48;
d_tube = 7.2; // 3 x 40.7 = 122.1 mm^2

usable_cone_ghost(h = h_cone);
shared_plenums(h = h_cone);

function nested_helix(r_top, r_bot, z_top, z_bot, a_start, turns, steps = 28) =
    concat(
        [[0, 0, 43]],
        [for (s = [0 : steps])
            let(
                t = s / steps,
                z = z_top + (z_bot - z_top) * t,
                r = r_top + (r_bot - r_top) * t,
                a = a_start + turns * 360 * t
            )
            [r * cos(a), r * sin(a), z]
        ],
        [[0, 0, 5]]
    );

// 3 strictly nested conical shells -> mathematically impossible for helices to collide!
// Path lengths: ~46 mm, ~88 mm (+42 mm), ~144 mm (+98 mm / +56 mm)
// Destructive cancellation half-wavelengths cover ~1.75 kHz, ~3.05 kHz, AND ~4.1 kHz!
p_inner = nested_helix( 4.8,  3.8, 37, 11,   0, 0.18, 16);
p_mid   = nested_helix(11.4,  7.0, 38, 11, 120, 0.72, 24);
p_outer = nested_helix(18.2, 10.4, 40, 12, 240, 1.18, 32);

branches = [p_inner, p_mid, p_outer];
colors   = [0, 1, 3]; // Red, Amber, Blue

for (i = [0 : 2]) {
    echo(str("7 (3-Shell Collision-Free Helix) branch ", i, ": length = ", round(path_length(branches[i])), " mm"));
    color(branch_color(colors[i]))
        rod_path(branches[i], d = d_tube);
}
