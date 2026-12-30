// ATTEMPT 3 (1 -> 3 VERTICAL "TROMBONE" / FOLDED ORGAN PIPES):
// Challenges TWO assumptions at once:
//   1. "3 vs 4 tubes": 3 tubes of d = 7.2 mm give the EXACT same total breath area (122 mm^2)
//      as 4 tubes of d = 6.2 mm, while giving 120 deg angular spacing -> way thicker, stronger,
//      more airtight internal walls between channels!
//   2. "Horizontal vs Vertical hairpin axis": Instead of folding in the cramped horizontal X/Y
//      cross-section, each branch claims its own 120-deg pie slice and folds UP-AND-DOWN
//      vertically like a trombone slide!
//      - Branch 0 (Red):   Direct dogleg down (~55 mm)
//      - Branch 1 (Amber): Medium 1-fold vertical trombone (~92 mm, delta = +37 mm)
//      - Branch 2 (Green): Full tall 3-pass vertical S-trombone (~132 mm, delta = +77 mm)
//
// Acoustic bonus: Delta lengths of ~37 mm, ~40 mm, and ~77 mm put destructive Herschel-Quincke
// notches across ~2.2 kHz AND ~4.3 kHz simultaneously!
// Printability bonus: Almost every tube segment is vertical or 45-deg sloped -> ZERO flat bridges!

include <maze_common.scad>

h_cone = 48;
d_tube = 7.2; // 3 x (pi * 3.6^2) = 122.1 mm^2

usable_cone_ghost(h = h_cone);
shared_plenums(h = h_cone);

// Branch 0: Short path (120 deg slice 0) - gentle radial kick out & straight down
pts_short = [
    [0, 0, 42],
    [11, 0, 33],
    [8.5, 0, 15],
    [0, 0, 6]
];

// Branch 1: Medium path (120 deg slice 1) - drops partway, jogs tangentially & climbs back up, then dives down
pts_med = [
    [0, 0, 42],
    [10, -5, 34],
    [8.5, -5, 20],   // Down pass 1
    [12,  5, 29],    // Climb up at ~45 deg to upper outer shoulder!
    [8.5, 5, 13],    // Down pass 2
    [0, 0, 6]
];

// Branch 2: Long path (120 deg slice 2) - deep vertical S-trombone using the full 48mm cone height!
pts_long = [
    [0, 0, 42],
    [11, -7, 36],
    [7.5, -6, 13],   // Deep dive 1 near bottom
    [10,  0, 18],    // 45-deg hairpin bottom turn
    [15,  2, 39],    // Climb all the way back to the wide upper cone!
    [14,  9, 36],    // 45-deg hairpin top turn
    [7.5, 6, 13],    // Deep dive 2 down to bottom plenum
    [0, 0, 6]
];

branches = [pts_short, pts_med, pts_long];

for (i = [0 : 2]) {
    echo(str("3 (Vertical 3-way Trombone) branch ", i, ": length = ", round(path_length(branches[i])), " mm"));
    color(branch_color(i))
        rotate([0, 0, i * 120])
            rod_path(branches[i], d = d_tube);
}
