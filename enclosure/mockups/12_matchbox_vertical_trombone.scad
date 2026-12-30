// MATCHBOX OPTION M2 (3-WAY VERTICAL TROMBONE + EXPANSION BELLIES):
// Adapts Attempt 3 (your "looks quite elegant" pick) to the oblong matchbox geometry!
// Notice how the wide X axis of the matchbox makes the 3-way vertical trombone WAY cleaner
// than in a round cone:
// - Left wide wing (-X, Green):  Full deep 3-pass vertical trombone + wide X reach (~138 mm!)
// - Right wide wing (+X, Blue):  Medium 2-pass folded trombone tucking toward sharp corner (~88 mm)
// - Front/Back center (Red):     Short dogleg with a built-in car-muffler EXPANSION BELLY (~51 mm)
//                                so even the shortest path is NEVER a straight line-of-sight tube!

include <matchbox_shell_common.scad>

d_tube = 7.2; // 3 x Ø7.2 mm = 122.1 mm^2

render_translucent_shell_context();
shared_matchbox_plenums();

// Branch 0 (Red - Short, ~51 mm): Jogs to -Y wall with a wide reactive expansion belly in the middle
// -> zero straight-line acoustic line-of-sight from entry to exit!
p_short = [
    [0, 0, 35],
    [0, -13, 28],
    [0, -12, 12],
    [0, 0, 5]
];

// Branch 1 (Amber - Medium, ~89 mm): Uses the +X wing (and extra room near the sharp +X,+Y corner)
// for a 45-deg sloped vertical+horizontal trombone fold + expansion belly
p_med = [
    [0, 0, 35],
    [15, -7, 30],
    [25, -7, 13],
    [26,  9, 24],   // Climbs into the roomy sharp (+X,+Y) corner!
    [14,  9, 12],
    [0, 0, 5]
];

// Branch 2 (Green - Long, ~136 mm): Uses the wide -X pill wing for a tall, majestic 3-pass vertical S-trombone!
p_long = [
    [0, 0, 35],
    [-14, -7, 32],
    [-24, -7, 10],  // Pass 1 down
    [-28,  0, 14],  // Bottom turn
    [-29,  7, 33],  // Pass 2 all the way back up the wide -X wing!
    [-16,  8, 33],  // Top turn
    [-14,  7, 11],  // Pass 3 down
    [0, 0, 5]
];

branches = [p_short, p_med, p_long];
colors   = [0, 1, 2];

for (i = [0 : 2]) {
    echo(str("M2 (Matchbox 3-Way Trombone) branch ", i, ": length = ", round(path_length(branches[i])), " mm"));
    color(branch_color(colors[i])) {
        rod_path(branches[i], d = d_tube);
        // Graft expansion muffler belly onto the short Red path & medium Amber path
        if (i == 0)
            translate([0, -12.5, 20]) scale([1.25, 1.0, 1.5]) sphere(d = 12.0);
        if (i == 1)
            translate([20, -7, 21.5]) scale([1.3, 1.0, 1.3]) sphere(d = 11.5);
    }
}
