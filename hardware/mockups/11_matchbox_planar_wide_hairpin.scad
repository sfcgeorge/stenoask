// MATCHBOX OPTION M1 (YOUR WIDE-AXIS PLANAR HAIRPIN IDEA — COMPACT 26mm BASE!):
// "there will be a wide axis that the longest pipes could be routed, then the shorter 2 on
//  the other axis. This would make the bottom much shorter too."
//
// Let's test this directly! Because the matchbox bottom is MUCH wider along X (~66..74 mm)
// than along Y (~38..46 mm):
// - We ONLY need a 28 mm tall base (`maze_h = 28 mm`, total mask height = 84 mm — super compact!)
// - Branch 0 (Red, -Y narrow axis):   Short radial jog out along -Y & back (~46 mm)
// - Branch 1 (Amber, +Y narrow axis): Medium jog + sideways dogleg along +Y (~63 mm)
// - Branch 2 (Green, -X WIDE axis):   Long horizontal hairpin out to x = -27 mm & back (~88 mm)
// - Branch 3 (Blue, +X WIDE axis):    Extra-long horizontal loop out into the SQUARE (+X,+Y)
//                                     corner bonus space (x = +29, y = +14) & across to -Y before
//                                     doubling back (~114 mm)!
//
// Look at that: that 1 sharp square corner (+X, +Y) actually gives bonus internal volume for the
// longest hairpin loop! And total maze height drops from 40 mm -> 28 mm!

include <matchbox_shell_common.scad>

// Override vertical proportions to show off how SHORT Attempt 1 lets the bottom section be!
maze_h     = 28;
total_h    = 84;
xiao_pos_z = 52;

d_tube = 6.2; // 4 x Ø6.2 mm = 120.8 mm^2

render_translucent_shell_context();
shared_matchbox_plenums(entry_len = 5, exit_len = 5);

// 1. Red (-Y narrow axis): Short horizontal out-and-back (drops gently from Z=21 -> Z=9)
p_red = [
    [0, 0, 23],
    [0, -13.5, 20],
    [-6, -13.5, 14],
    [0, 0, 5]
];

// 2. Amber (+Y narrow axis): Medium horizontal hairpin sweeping sideways along the flat +Y wall
p_amber = [
    [0, 0, 23],
    [0, 14.5, 20],
    [-14, 14.5, 17],
    [-14, 7.5, 12],
    [0, 0, 5]
];

// 3. Green (-X WIDE axis): Long horizontal hairpin reaching deep into the rounded -X pill end!
p_green = [
    [0, 0, 23],
    [-27, 4.5, 20],
    [-27, -6.5, 16],
    [-9, -6.5, 11],
    [0, 0, 5]
];

// 4. Blue (+X WIDE axis + SHARP +X/+Y CORNER BONUS): Longest horizontal S-hairpin!
// Shoots out along +X into the roomy sharp (+X,+Y) corner, sweeps across the +X end to -Y,
// then doubles all the way back to the central exit!
p_blue = [
    [0, 0, 23],
    [13, 5, 21],
    [25.5, 11.5, 19], // Tucks right into the sharp (+X,+Y) matchbox corner with ~4.5mm outer wall!
    [25.5, -8.0, 15], // Sweeps across the wide +X end face (well inside rounded corner!)
    [10, -8.0, 11],   // Doubles back horizontally along -Y
    [0, 0, 5]
];

branches = [p_red, p_amber, p_green, p_blue];

for (i = [0 : 3]) {
    echo(str("M1 (Matchbox Wide-Axis Hairpin) branch ", i, ": length = ", round(path_length(branches[i])), " mm"));
    color(branch_color(i))
        rod_path(branches[i], d = d_tube);
}
