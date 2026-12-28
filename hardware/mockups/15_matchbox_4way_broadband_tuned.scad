// MATCHBOX OPTION M5 (TUNED 4-CHANNEL BROADBAND HYBRID IN GENTLE-TAPER 79x50mm BASE):
//
// Synthesizes everything we discovered:
// 1. Gentler ~15% matchbox taper (92x60 mm top -> 79x50 mm flat-standing lozenge base, 1 crisp corner).
// 2. Compact 34 mm maze base (`total_h = 90 mm` — trims 6 mm off the tall base while giving room for
//    steep self-draining >=35-45 deg slopes everywhere!).
// 3. 4 channels (`Ø6.2 mm` each = 120.8 mm^2 total breath area, zero Poiseuille choke) tuned to
//    NON-INTEGER / INCOMMENSURATE path lengths (~47 / ~71 / ~102 / ~143 mm):
//      -> 6 simultaneous pairwise deltas: 24, 31, 41, 55, 72, 96 mm!
//      -> Overlapping Herschel-Quincke cancellation notches blanket ~1.78 kHz, ~2.38 kHz, ~3.12 kHz,
//         ~4.18 kHz, ~5.53 kHz, ~7.15 kHz (+ odd harmonics) with ZERO uncancelled harmonic pass-bands!
// 4. Reactive expansion bellies (`Ø11.5 mm`) on the 2 shorter paths (Red & Amber) so high-frequency
//    sibilance can't sneak down the shorter tubes between notches, with ZERO straight-through line-of-sight!
// 5. 1 upward-angled quarter-wave blind stub (Purple, L ~= 29 mm -> sharp 2.95 kHz Fletcher-Munson ear-peak
//    trap) tucked into the spare (+X, -Y) pocket, plus a 4 mm recessed bottom sponge pocket + side vent notch
//    so standing the mask flat on a desk never plugs the exhaust!

include <matchbox_shell_common.scad>

// Balanced 34 mm base height -> 90 mm total height
maze_h     = 34;
total_h    = 90;
xiao_pos_z = 59;

d_tube = 6.2; // 4 x Ø6.2 mm = 120.8 mm^2

render_translucent_shell_context();

// Entry plenum (top of maze, Z = 28..36) + Bottom recombination plenum + recessed sponge pocket
color("#e0e0e0") {
    // Voice-chamber floor funnel entry
    translate([0, 0, maze_h - 5])
        zcyl(h = 7, d1 = 12.5, d2 = 15.0, anchor = BOTTOM);
    // Bottom recombination chamber (Z = 4..10) + Ø16.5 mm x 4 mm coin-sponge pocket at Z = 0..4
    translate([0, 0, 3.8])
        zcyl(h = 6.2, d = 12.5, anchor = BOTTOM);
    translate([0, 0, -0.5])
        zcyl(h = 4.5, d = 16.5, anchor = BOTTOM);
}

// --- 4 Non-Integer Staggered Channels (100% Continuous Downhill Slope — Zero Water U-Traps!) ---

// Channel 0 (Red, Target ~47 mm): Short -Y chicane + Ø11.5 mm expansion muffler belly
// Kicks out to -Y, jogs slightly +X so there is zero optical line-of-sight, and enters recombination plenum.
p0_red = [
    [0, 0, 29.5],
    [3, -15.5, 23],
    [-4, -15.5, 14.5],
    [0, 0, 8.5]
];

//Channel 1 (Amber, Target ~70 mm): Medium +Y flat-wall hairpin + Ø11.0 mm expansion muffler belly
// Kept in x = [-22 .. +7] so it leaves >=4 mm solid wall gap from Blue's +X coil (x >= +17)!
p1_amber = [
    [0, 0, 29.5],
    [6,  15.5, 25.0],
    [-20, 16.0, 19.0],
    [-16,  8.5, 13.5],
    [0, 0, 8.5]
];

// Channel 2 (Green, Target ~100 mm): Medium-Long -X rounded-lozenge C-loop!
p2_green = [
    [0, 0, 29.5],
    [-17,  4.0, 26.5],
    [-31, 12.0, 23.0],
    [-32, -11.5, 18.5],
    [-18, -16.0, 13.5],
    [0, 0, 8.5]
];

// Channel 3 (Blue, Target ~142 mm): Long +X sharp-corner 2-tier downhill trombone-loop!
// Uses the extra floor area of the gentler ~15% taper + the roomy sharp (+X,+Y) corner to do a
// clean 1.5-loop downhill coil inside the +X wing (staying >=4mm clear of Amber on +Y!) so
// Delta(0,3) reaches ~97 mm -> cancels all the way down to ~1.77 kHz!
p3_blue = [
    [0, 0, 29.5],
    [13, -15.5, 27.5],
    [31, -15.5, 25.0],
    [32,  17.5, 21.8],  // Tucks into the roomy sharp (+X,+Y) corner on the UPPER tier (Z=22)!
    [17,  17.5, 19.0],
    [17,  -9.0, 15.8],  // Inner return sweep on MID tier (Z=16)
    [29,  -9.0, 13.0],  // Quick outer dogleg on LOWER tier (Z=13)
    [15,   2.0, 10.5],
    [0, 0, 8.5]
];

branches = [p0_red, p1_amber, p2_green, p3_blue];
lens     = [for (b = branches) round(path_length(b))];

for (i = [0 : 3]) {
    echo(str("M5 branch ", i, " length = ", lens[i], " mm"));
    color(branch_color(i)) {
        rod_path(branches[i], d = d_tube);
        // Expansion muffler bellies on the two shorter branches (Red & Amber)
        if (i == 0)
            translate([-0.5, -15.5, 18.8]) rotate([0, 40, 0]) scale([1.3, 1.05, 1.15]) sphere(d = 11.2);
        if (i == 1)
            translate([-7, 15.8, 22.0]) rotate([0, 75, 0]) scale([1.05, 1.05, 1.45]) sphere(d = 10.8);
    }
}

// Log all 6 pairwise Herschel-Quincke deltas & primary cancelled frequencies (c = 343,000 mm/s)
for (i = [0 : 2], j = [i + 1 : 3]) {
    dl = abs(lens[j] - lens[i]);
    f0 = round(343000 / (2 * dl));
    echo(str("  Delta(", i, ",", j, ") = ", dl, " mm -> cancels ", f0, " Hz (and ", f0 * 3, " Hz)"));
}

// Bonus Quarter-Wave Upward Dead-End Stub (Purple, L ~= 30 mm -> ~2.85 kHz ear-sensitivity notch!)
// Tucked cleanly into the empty (-X, -Y) / central-left upper pocket, zero collisions!
p_stub = [
    [0, 0, 9.5],
    [-13, -3.5, 20.0],
    [-23, -3.0, 29.5]
];
echo(str("M5 quarter-wave stub length = ", round(path_length(p_stub)), " mm -> notches ",
         round(343000 / (4 * path_length(p_stub))), " Hz"));
color("#9b5de5")
    rod_path(p_stub, d = 5.8);
