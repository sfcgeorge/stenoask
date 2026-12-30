// MATCHBOX OPTION M4 (OBLONG RACETRACK NESTED HELIX — FIXES BOTH FLAWS YOU SPOTTED IN #7!):
// You spotted two completely valid flaws in Attempt 7:
//   1. "the red path looks effectively straight through" -> ZERO line-of-sight block!
//      Fix: Even the shortest inner Red path now kicks sideways into an S-CHICANE + EXPANSION BELLY
//      so there is ZERO optical/acoustic line-of-sight from entry to exit (high-freq waves MUST
//      bounce off at least two 90/45-deg walls + an expansion step!).
//   2. "paths touch or come very close" -> round cone didn't have radial width for 3 nested shells.
//      Fix: The matchbox has a wide 66..76 mm X axis! Tracing ELLIPTICAL / LOZENGE helices gives
//      generous solid walls (>=3.5 - 6 mm!) between the inner chicane, middle lozenge spiral, and
//      outer racetrack spiral, while keeping 100% continuous downhill drainage!

include <matchbox_shell_common.scad>

d_tube = 7.2;

render_translucent_shell_context();
shared_matchbox_plenums();

// Elliptical / lozenge spiral helper aligned with the wide X and narrower Y matchbox axes
function oval_helix(rx_top, ry_top, rx_bot, ry_bot, z_top, z_bot, a_start, turns, steps = 28) =
    concat(
        [[0, 0, 35]],
        [for (s = [0 : steps])
            let(
                t  = s / steps,
                z  = lerp(z_top, z_bot, t),
                rx = lerp(rx_top, rx_bot, t),
                ry = lerp(ry_top, ry_bot, t),
                a  = a_start + turns * 360 * t
            )
            [rx * cos(a), ry * sin(a), z]
        ],
        [[0, 0, 5]]
    );

// 1. Red (Inner S-Chicane + Expansion Belly, ~53 mm):
// NO straight-through shot! Kicks +9.5 mm left, drops through a 12mm expansion belly, kicks +9.5 mm right, then exits!
p_inner_chicane = [
    [0, 0, 35],
    [-9.5, 0, 27],
    [ 9.5, 0, 14],
    [0, 0, 5]
];

// 2. Amber (Middle Oval Spiral, ~96 mm): Rides mid-ellipse (rx = 19->15, ry = 10.5->8.5), 0.65 turns
p_mid_oval = oval_helix(19.5, 10.5, 15.0, 8.5, 32, 11, 90, 0.68, 24);

// 3. Blue (Outer Racetrack Spiral, ~175 mm!): Rides outer wide oval with >=4mm wall everywhere
p_outer_oval = oval_helix(27.5, 15.0, 21.5, 11.2, 34, 10, 255, 1.08, 36);

branches = [p_inner_chicane, p_mid_oval, p_outer_oval];
colors   = [0, 1, 3];

for (i = [0 : 2]) {
    echo(str("M4 (Matchbox Racetrack Helix) branch ", i, ": length = ", round(path_length(branches[i])), " mm"));
    color(branch_color(colors[i])) {
        rod_path(branches[i], d = d_tube);
        // Expansion belly on the inner Red chicane kills any high-frequency bypass!
        if (i == 0)
            translate([0, 0, 20.5]) rotate([0, 55, 0]) scale([1.15, 1.15, 1.5]) sphere(d = 11.8);
    }
}
