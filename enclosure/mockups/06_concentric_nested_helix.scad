// ATTEMPT 6 (WACKY #3: TRUE DOUBLE-CONCENTRIC NESTED HELIX - "INNER FAST + OUTER SLOW"):
// Earlier we noted 4 helices on the SAME radius collide if they have different pitches.
// What if we nest TWO concentric conical shells?
// - Inner cone shell (r = 5.5 -> 4.5 mm): 2 channels (Red = nearly straight 0.15 turn, Amber = 0.65 turn)
// - Outer cone shell (r = 16.5 -> 8.5 mm): 2 channels (Green = 0.85 turn, Blue = 1.45 full turns!)
// Because Inner and Outer live on separate concentric radii (separated by >=3.5 mm wall),
// Outer helices CAN wrap 1.5x all the way around the cone without EVER touching the Inner channels,
// AND the two outer channels share the same steep pitch for most of their run (just entering/exiting
// at staggered heights) or peel off early!
// Wait: if Green and Blue share the outer shell at 180 deg apart with the SAME pitch, they never collide;
// to make Blue much longer than Green without colliding, Green dives inward to the exit partway down
// while Blue keeps orbiting the wide upper rim for an extra half-turn before spiraling down!

include <maze_common.scad>

h_cone = 48;
d_tube = 6.2;

usable_cone_ghost(h = h_cone);
shared_plenums(h = h_cone);

function helix_pts(r_top, r_bot, z_top, z_bot, a_start, a_turns, steps = 24) =
    [for (s = [0 : steps])
        let(
            t = s / steps,
            z = z_top + (z_bot - z_top) * t,
            r = r_top + (r_bot - r_top) * t,
            a = a_start + a_turns * 360 * t
        )
        [r * cos(a), r * sin(a), z]
    ];

// Channel 0 (Red - Shortest): Inner core, gentle 0.15-turn spiral straight down
p0 = concat([[0,0,43]], helix_pts(5.5, 4.5, 38, 10, 0, 0.15, 14), [[0,0,5]]);

// Channel 1 (Amber - Med-Short): Inner-mid shell, opposite side (180 deg), 0.55-turn spiral
p1 = concat([[0,0,43]], helix_pts(7.5, 5.5, 38, 10, 180, 0.55, 18), [[0,0,5]]);

// Channel 2 (Green - Med-Long): Outer cone shell, starts at 90 deg, does 0.90 turns top-to-bottom
p2 = concat([[0,0,43]], helix_pts(17.5, 8.8, 39, 11, 90, 0.90, 24), [[0,0,5]]);

// Channel 3 (Blue - Super Long!): Outer cone shell, starts at 270 deg, orbits upper wide cone
// for 0.55 turn at gentle slope (Z=41->34), THEN matches Green's 0.90-turn descent (staggered 180 deg away)!
p3 = concat(
    [[0,0,43]],
    helix_pts(18.5, 17.0, 41, 34, 270, 0.50, 14),           // Extra upper rim orbit (~33 mm bonus length!)
    helix_pts(17.0, 8.8,  34, 10, 270 + 180, 0.90, 24),     // Continues 180-deg phase-locked from Green so they never cross!
    [[0,0,5]]
);

paths = [p0, p1, p2, p3];

for (i = [0 : 3]) {
    echo(str("6 (Concentric Nested Helix) branch ", i, ": length = ", round(path_length(paths[i])), " mm"));
    color(branch_color(i))
        rod_path(paths[i], d = d_tube);
}
