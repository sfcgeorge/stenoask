// ATTEMPT 4 (WACKY #1: ASYMMETRIC CONICAL MULTI-HELIX / VORTEX SCREW):
// What if there are NO sharp 90-deg or 180-deg elbows at all (zero breath back-pressure turbulence),
// and ZERO horizontal overhangs anywhere?
// - 1 central entry splits at 45 deg into 4 helical flutes running down the tapered cone wall.
// - How do you get DIFFERENT path lengths in a helix without tubes colliding?
//   1. Branch 0 (Red) drops down an INNER steep core spiral (small radius r = 5..3 mm, 0.35 turns -> ~52 mm)!
//   2. Branches 1, 2, 3 ride the OUTER tapered cone shell, starting 120 deg apart, but wrapping
//      different total revolution angles by spiraling at slightly staggered radial/axial schedules,
//      OR even cleaner: 3 outer helices + 1 central straight/gentle core bypass!
//   Wait — let's test if 1 inner steep core + 3 outer helices of DIFFERENT wrap angles collide!
//   (Spoiler: if 3 helices share the exact same radius r(z) with different d_theta/dz, faster-wrapping
//   helices WILL cross slower helices! To avoid collision, each path gets its own radial shell OR
//   switches direction via a helical switchback in its own 90-deg / 120-deg sector!)
//
// Here we do a TRUE collision-free "Sector Switchback Helix": each of 4 channels stays near its own
// quadrant/half but does 0, 1, 2, or 3 helical zig-zag sweeps as it descends at >=45 deg!

include <maze_common.scad>

h_cone = 48;
d_tube = 6.2;

usable_cone_ghost(h = h_cone);
shared_plenums(h = h_cone);

// Generate a descending zig-zag conical wave confined to an angular sector [a_center +/- a_amp]
// More oscillations (waves) = much longer 3D helical path while NEVER crossing neighbor sectors!
function sector_wave_pts(a_center, a_amp, waves, steps = 28) =
    concat(
        [[0, 0, 43]],
        [for (s = [0 : steps])
            let(
                t = s / steps,                  // 0 (top) -> 1 (bottom)
                z = 39 - t * 29,                // Z = 39 down to 10
                r = (7.2 + (1 - t) * 10.5)      // Follows cone taper: r = 17.7 mm at top -> 7.2 mm at bottom
                    * (waves == 0 ? 0.55 : 1.0),// Shortest channel hugs inner radius for even shorter path!
                ang = a_center + a_amp * sin(t * waves * 180)
            )
            [r * cos(ang), r * sin(ang), z]
        ],
        [[0, 0, 5]]
    );

// 4 quadrants, each with 0, 1, 2, or 3 half-waves of conical wiggle!
wave_counts = [0, 1.0, 2.0, 3.0];
ang_amps    = [0, 32,  34,  35]; // Stays strictly inside its +/-45 deg quadrant -> zero collisions!

for (i = [0 : 3]) {
    pts = sector_wave_pts(i * 90, ang_amps[i], wave_counts[i], 26);
    echo(str("4 (Conical Sector Wave-Helix) branch ", i, " (waves=", wave_counts[i], "): length = ", round(path_length(pts)), " mm"));
    color(branch_color(i))
        rod_path(pts, d = d_tube);
}
