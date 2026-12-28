// ATTEMPT 1A (INTENTIONAL FAILURE / STRESS TEST):
// Naive 1 -> 4 Horizontal Planar Hairpin (all 4 branches doubling back on the SAME horizontal plane).
//
// Tests your question directly:
// "1 vertical entry hole in the middle inner, branching into 4 at 90 degrees so now
//  we're on the horizontal plane, each doubles back on itself (at varying lengths),
//  turns 90 degrees again to recombine into 1 exit hole at the bottom."
//
// What goes wrong on a single horizontal plane:
// 1. To vary path lengths radially (e.g. R = 11, 15, 19, 23 mm) inside a ~44 mm mid-cone diameter,
//    the longer arms POKE OUT of the tapered cone wall!
// 2. If you fold sideways (tangentially, U-turn in X/Y) at Z=26, a 6.2mm tube + 2.5mm wall + 6.2mm return
//    needs ~15 mm tangential width PER branch x 4 = 60 mm circumference right near the center, so
//    returning arms crash into neighboring branches near r < 10 mm, AND long flat horizontal tubes
//    create long horizontal bridge overhangs.

include <maze_common.scad>

h_cone = 48;
d_tube = 6.2; // 4 x (pi * 3.1^2) = 120.8 mm^2 total area

// Varying radial reach for Herschel-Quincke stagger: [short, med-short, med-long, long]
radii = [11, 15.5, 20, 24.5];
z_top_plane = 31;
z_bot_plane = 19; // Even dropping 12mm vertically for the return, watch the outer cone breach & center crowding!

usable_cone_ghost(h = h_cone);
shared_plenums(h = h_cone);

for (i = [0 : 3]) {
    ang = i * 90;
    r_out = radii[i];
    // Sideways U-turn offset in the horizontal plane (8.5 mm lateral jog before doubling back)
    lat = 8.5;

    pts = [
        [0, 0, h_cone - 6],         // 1. Leave central entry plenum
        [0, 0, z_top_plane],        // 2. Drop to horizontal split plane
        [r_out, 0, z_top_plane],    // 3. Shoot radially outward at 90 deg
        [r_out, lat, z_top_plane],  // 4. Horizontal hairpin turn in X/Y plane!
        [6.5, lat, z_top_plane],    // 5. Double back horizontally toward center (CRASHES / CROWDS CENTER!)
        [5.0, 3.0, z_bot_plane],    // 6. Drop toward exit
        [0, 0, 6]                   // 7. Recombine at single bottom exit
    ];

    echo(str("1A branch ", i, " (r=", r_out, "): length = ", round(path_length(pts)), " mm"));

    color(branch_color(i))
        rotate([0, 0, ang])
            rod_path(pts, d = d_tube);
}
