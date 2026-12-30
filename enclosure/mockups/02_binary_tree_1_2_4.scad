// ATTEMPT 2 (1 => 2 => 4 BINARY TREE BIFURCATION):
// Tests your question:
// "Do we go straight from 1 to 4 or go 1 => 2 => 4? Might be too cramped to split twice
//  but could attempt to mock up this option anyway"
//
// Fluid-dynamically nice (area-preserving Y-splits: 1x 12.5mm -> 2x 8.8mm -> 4x 6.2mm),
// and then 4x 6.2mm -> 2x 8.8mm -> 1x 12.5mm at the bottom!
// Let's see how much vertical height the double Y-manifolds eat up inside a 48 mm tail.

include <maze_common.scad>

h_cone = 48;
d_lvl0 = 12.5;
d_lvl1 = 8.8;  // 2 x 60.8 = 121.6 mm^2
d_lvl2 = 6.2;  // 4 x 30.2 = 120.8 mm^2

usable_cone_ghost(h = h_cone);
shared_plenums(h = h_cone, entry_len = 5, exit_len = 5);

// Level 1: 1 -> 2 primary split (along +X and -X) at Z = 43 -> 36
color("#cccccc") {
    for (sx = [-1, 1]) {
        rod_path([
            [0, 0, 43],
            [sx * 9, 0, 36]
        ], d = d_lvl1);
        // Bottom 2 -> 1 recombine at Z = 12 -> 5
        rod_path([
            [sx * 6.5, 0, 12],
            [0, 0, 5]
        ], d = d_lvl1);
    }
}

// Level 2: Each of the 2 nodes splits into 2 (total 4 channels), loops out at 4 different
// staggered excursions, and rejoins the bottom 2 -> 1 nodes!
// Notice how only Z = 36..12 (24 mm!) is left for the actual staggered acoustic delay loops.
configs = [
    // [sx, sy, extra_radial_jog, mid_z_detour, color_idx]
    [ 1,  1,  4.0, 24, 0],  // Shortest (nearly straight down between Y-manifolds)
    [ 1, -1,  9.5, 25, 1],  // Medium-short outward bow
    [-1,  1, 13.0, 28, 2],  // Medium-long wide bow + horizontal dogleg
    [-1, -1, 14.0, 31, 3]   // Longest (up-and-around horizontal loop)
];

for (i = [0 : 3]) {
    c  = configs[i];
    sx = c[0];
    sy = c[1];
    ex = c[2];
    zm = c[3];

    p_start = [sx * 9, 0, 36];
    p_end   = [sx * 6.5, 0, 12];

    pts = (i < 2) ? [
        p_start,
        [sx * (7 + ex * 0.6), sy * (6 + ex * 0.7), 31],
        [sx * (5 + ex * 0.5), sy * (7 + ex * 0.8), 20],
        p_end
    ] : (i == 2) ? [
        p_start,
        [sx * 11, sy * 12, 33],
        [sx * 3,  sy * 16, 26],
        [sx * 9,  sy * 11, 18],
        p_end
    ] : [
        p_start,
        [sx * 13, sy * 11, 34],
        [0,       sy * 17, 29],
        [-sx * 8, sy * 13, 23], // Crosses quadrant for extra length!
        [0,       sy * 11, 17],
        p_end
    ];

    echo(str("2 (1->2->4) branch ", i, ": length = ", round(path_length(pts)), " mm"));

    color(branch_color(c[4]))
        rod_path(pts, d = d_lvl2);
}
