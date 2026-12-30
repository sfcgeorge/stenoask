// MATCHBOX OPTION M3 (HYBRID TROMBONE + EXPANSION BELLIES + UPWARD QUARTER-WAVE STUBS):
// Takes M2 (3-way matchbox trombone) and tucks TWO upward-angled blind quarter-wave stubs (Purple)
// into the unused (+Y) and (-Y/+X) pockets of the matchbox base!
// - Zero extra mask size, zero extra airflow back-pressure
// - Self-draining (stubs point UPWARD at >=45 deg from the bottom exit junction)
// - Stubs tuned to L = 25 mm (~3.4 kHz sibilance notch) and L = 34 mm (~2.5 kHz speech presence peak)

include <matchbox_shell_common.scad>

d_tube = 7.2;

render_translucent_shell_context();
shared_matchbox_plenums();

p_short = [[0,0,35], [0,-13,28], [0,-12,12], [0,0,5]];
p_med   = [[0,0,35], [15,-7,30], [25,-7,13], [26,9,24], [14,9,12], [0,0,5]];
p_long  = [[0,0,35], [-14,-7,32], [-24,-7,10], [-28,0,14], [-29,7,33], [-16,8,33], [-14,7,11], [0,0,5]];

branches = [p_short, p_med, p_long];

for (i = [0 : 2]) {
    echo(str("M3 (Matchbox Hybrid) branch ", i, ": length = ", round(path_length(branches[i])), " mm"));
    color(branch_color(i)) {
        rod_path(branches[i], d = d_tube);
        if (i == 0)
            translate([0, -12.5, 20]) scale([1.25, 1.0, 1.5]) sphere(d = 12.0);
        if (i == 1)
            translate([20, -7, 21.5]) scale([1.3, 1.0, 1.3]) sphere(d = 11.5);
    }
}

// Two upward-sloped blind quarter-wave stubs in the remaining +Y / -Y pockets!
stubs = [
    // Stub A (~34 mm -> ~2.5 kHz notch): climbs diagonally along +Y face into upper-center gap
    [[0, 0, 8], [2, 13, 21], [-9, 15, 33]],
    // Stub B (~25 mm -> ~3.4 kHz notch): climbs diagonally into (+X, -Y) lower shoulder
    [[0, 0, 8], [11, -12, 18], [14, -14, 26]]
];

for (s = [0 : 1]) {
    echo(str("M3 (Matchbox Hybrid) quarter-wave stub ", s, ": length = ", round(path_length(stubs[s])), " mm"));
    color("#9b5de5")
        rod_path(stubs[s], d = 6.0);
}
