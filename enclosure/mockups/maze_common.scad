// Shared utilities for Stenoask breath-exhaust maze mockups.
// Models the NEGATIVE AIR VOLUME ("solid bent rods" to be subtracted via CSG)
// inside a realistic transparent reference cone representing the lower tapered
// "reverse megaphone" nose of the stenomask.
//
// Bounding envelope assumptions (lower tapered section below mouth cavity):
// - Height: 48 mm (Z = 0 at bottom exit tip, Z = 48 at chamber floor entry)
// - Outer shell diameter tapers from ~64 mm at Z=48 down to ~34 mm at Z=0
// - Keeping >=4 mm outer shell wall means usable internal diameter tapers
//   from ~54 mm at Z=48 down to ~26 mm at Z=0.

$fn = 28;

// Sweep a rounded rod along a 3D polyline via pairwise hull() of spheres.
// Great for rapid CSG negative-volume tube mockups of arbitrary 3D curves.
module rod_path(pts, d = 6) {
    if (len(pts) >= 2) {
        for (i = [0 : len(pts) - 2]) {
            hull() {
                translate(pts[i])     sphere(d = d);
                translate(pts[i + 1]) sphere(d = d);
            }
        }
    }
}

// Ghost reference volume showing the usable interior space of the tapered bottom nose.
// If any colored rod pokes outside this ghost cone, it breaches the 4mm outer wall!
module usable_cone_ghost(h = 48, d_bottom = 26, d_top = 54) {
    %cylinder(h = h, d1 = d_bottom, d2 = d_top, center = false);
}

// Shared central entry (top, from voice chamber) and recombination exit (bottom tip).
// Keeping entry Area ~= 123 mm^2 (d = 12.5 mm) so 4x d=6.2mm (~121 mm^2) or
// 3x d=7.2mm (~122 mm^2) preserves steady breath airflow without choke points.
module shared_plenums(h = 48, d_entry = 12.5, d_exit = 12.5, entry_len = 7, exit_len = 7) {
    color("#dddddd") {
        // Top entry throat (Z = h - entry_len .. h + 3)
        translate([0, 0, h - entry_len])
            cylinder(h = entry_len + 3, d = d_entry);
        // Bottom recombination plenum & exit throat (Z = -3 .. exit_len)
        translate([0, 0, -3])
            cylinder(h = exit_len + 3, d = d_exit);
    }
}

// Distinct palette for parallel branch channels so path lengths & overlaps jump out visually
function branch_color(i) =
    let(palette = ["#ff595e", "#ffca3a", "#8ac926", "#1982c4", "#9b5de5"])
    palette[i % len(palette)];

// Approximate 3D polyline length (mm) for acoustic phase-cancellation logging
function path_length(pts, i = 0, acc = 0) =
    (i >= len(pts) - 1) ? acc :
    path_length(pts, i + 1, acc + norm(pts[i + 1] - pts[i]));
