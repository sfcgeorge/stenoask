// ATTEMPT 1B (REFINED HORIZONTAL HAIRPIN - STAGGERED Z-TIERS + ARC HAIRPINS):
// Fixes Attempt 1A while keeping your exact mental model (1 entry -> 4 horizontal arms
// that double back at varying lengths -> 1 bottom exit):
// - Instead of folding radially outward past the cone wall, each arm goes out to the safe
//   local cone radius and sweeps a HORIZONTAL C-ARC along the curved wall (varying arc angle:
//   35 deg, 80 deg, 125 deg, 170 deg -> huge path stagger without poking outside the cone!),
//   then drops 9 mm to a lower horizontal return tier and doubles back to the center!
// - Putting two pairs on slightly offset Z-tiers keeps center recombinations from colliding.

include <maze_common.scad>

h_cone = 48;
d_tube = 6.2;

// Arc sweep angles (deg) give clean staggered lengths without needing huge diameter!
sweep_degs = [30, 62, 95, 130];

usable_cone_ghost(h = h_cone);
shared_plenums(h = h_cone);

function arc_pts(r, a0, a1, z, steps = 8) =
    [for (s = [0 : steps])
        let(a = a0 + (a1 - a0) * s / steps)
        [r * cos(a), r * sin(a), z]];

for (i = [0 : 3]) {
    base_ang = i * 90;
    // Slight Z-stagger between even/odd pairs gives extra breathing room near center shaft
    z_hi = (i % 2 == 0) ? 37 : 33;
    z_lo = (i % 2 == 0) ? 21 : 16;
    // Safe radius inside the tapered cone at each Z height
    r_hi = 10 + (z_hi / h_cone) * 10.5; // ~17-18 mm
    r_lo = 7.5 + (z_lo / h_cone) * 9.5; // ~11-12 mm
    sw   = sweep_degs[i];

    pts = concat(
        [[0, 0, h_cone - 5], [0, 0, z_hi]],
        // Outward radial spoke + horizontal arc sweep
        arc_pts(r_hi, base_ang, base_ang + sw, z_hi, 7),
        // Vertical drop at outer wall + horizontal DOUBLE-BACK arc in reverse!
        arc_pts(r_lo, base_ang + sw, base_ang + 12, z_lo, 7),
        // Turn 90 deg inward & down into single central exit plenum
        [[0, 0, z_lo - 4], [0, 0, 5]]
    );

    echo(str("1B branch ", i, " (sweep=", sw, " deg): length = ", round(path_length(pts)), " mm"));

    color(branch_color(i))
        rod_path(pts, d = d_tube);
}
