// =============================================================================
// Stenoask Breath-Exhaust Maze Module (Self-Supporting 45-Deg Teardrop Channels)
// =============================================================================
// - Uses `maze_fn` (18 in F5 preview, 28 in F6 render) so internal hidden pipes
//   don't bloat triangle count while external surfaces stay ultra-fine ($fa=1, $fs=0.8).
// - Routed with >=2.8-3.5 mm solid walls around the vertical bottom-exit USB-C shaft
//   at `x = +11 mm, y > 16.4 mm`, and >=8.6-12.1 mm solid floor below the voice cavity.

include <BOSL2/std.scad>
include <params.scad>

module teardrop_node(d = 6.2) {
    r = d / 2;
    hull() {
        sphere(r = r, $fn = maze_fn);
        up(r * 0.4142)
            zcyl(h = r, r1 = r, r2 = 0.25, anchor = BOTTOM, $fn = maze_fn);
    }
}

module teardrop_rod_path(pts, d = 6.2) {
    for (i = [0 : len(pts) - 2]) {
        hull() {
            translate(pts[i])     teardrop_node(d = d);
            translate(pts[i + 1]) teardrop_node(d = d);
        }
    }
}

module teardrop_expansion_belly(d = 10.6, len_scale = 1.35, rot_vec = [0, 0, 0]) {
    hull() {
        rotate(rot_vec)
            scale([1, 1, len_scale])
                sphere(d = d, $fn = maze_fn);
        up(d * 0.68)
            sphere(d = 1.6, $fn = 12);
    }
}

function polyline_len(pts, i = 0, acc = 0) =
    (i >= len(pts) - 1) ? acc :
    polyline_len(pts, i + 1, acc + norm(pts[i + 1] - pts[i]));

// --- Waypoint Definitions (4 Non-Crossing Staggered Channels + 1 Quarter-Wave Stub) ---

// Channel 0 (Red, ~44 mm): Short -Y chicane + expansion belly
maze_ch0 = [
    [0, 0, 27.5],
    [-3, -15.5, 21.5],
    [ 4, -15.5, 14.0],
    [0, 0, 8.5]
];

// Channel 1 (Amber, ~57 mm): Medium +Y hairpin + expansion belly (kept left of x = -1.5 to clear USB shaft by 3.5mm!)
maze_ch1 = [
    [0, 0, 27.5],
    [-1.5, 15.5, 23.5],
    [-16.0, 16.0, 18.0],
    [-11.0,  8.5, 13.0],
    [0, 0, 8.5]
];

// Channel 2 (Green, ~98 mm): Medium-Long -X rounded-lozenge C-loop
maze_ch2 = [
    [0, 0, 27.5],
    [-19,  8.0, 24.5],
    [-31, 12.0, 21.5],
    [-32, -12.0, 17.5],
    [-18, -16.0, 13.0],
    [0, 0, 8.5]
];

// Channel 3 (Blue, ~135 mm): Non-crossing planar-serpentine S-fold in +X wing (kept right of x = 23.2 on +Y to clear USB shaft!)
maze_ch3 = [
    [0, 0, 27.5],
    [15.0, -15.5, 25.0],
    [31.5, -16.0, 22.8],
    [32.5,  17.5, 19.5],
    [23.2,  17.5, 17.2],
    [23.2,  -7.5, 14.2],
    [12.0,   2.5, 11.2],
    [0, 0, 8.5]
];

maze_channels = [maze_ch0, maze_ch1, maze_ch2, maze_ch3];

// Quarter-Wave Upward Blind Resonator Stub (~28 mm -> ~3.05 kHz ear-sensitivity notch)
maze_qwave_stub = [
    [0, 0, 9.5],
    [-14, -2.5, 16.5],
    [-24, -1.5, 22.5]
];

module _plenums_geo() {
    // Vertical intake shaft from voice floor (Z = maze_h) down to branch hub (Z = 26.5)
    up(26.5)
        zcyl(h = (maze_h - 26.5) + 1.5, d1 = plenum_d, d2 = plenum_d + 3.0, anchor = BOTTOM, $fn = maze_fn + 8);
    // Bottom recombination chamber + self-supporting 45-deg ceiling dome
    up(sponge_recess_h - 0.2)
        hull() {
            zcyl(h = 6.0, d = plenum_d, anchor = BOTTOM, $fn = maze_fn + 8);
            up(7.8) sphere(d = 3.0, $fn = 16);
        }
    // Visible exterior bottom coin-sponge recess uses full exterior $fa/$fs resolution!
    down(0.5)
        zcyl(h = sponge_recess_h + 0.5, d = sponge_recess_d, anchor = BOTTOM);
}

module breath_maze_negative(colorize = false) {
    palette = ["#ff595e", "#ffca3a", "#8ac926", "#1982c4"];

    if (colorize) color("#e0e0e0") _plenums_geo();
    else _plenums_geo();

    for (i = [0 : 3]) {
        if (colorize) {
            color(palette[i]) {
                teardrop_rod_path(maze_channels[i], d = maze_tube_d);
                if (i == 0)
                    translate([0.5, -15.5, 17.8]) teardrop_expansion_belly(d = 10.8, rot_vec = [0, -42, 0]);
                if (i == 1)
                    translate([-8.8, 15.8, 20.8]) teardrop_expansion_belly(d = 10.4, rot_vec = [0, 72, 0]);
            }
        } else {
            teardrop_rod_path(maze_channels[i], d = maze_tube_d);
            if (i == 0)
                translate([0.5, -15.5, 17.8]) teardrop_expansion_belly(d = 10.8, rot_vec = [0, -42, 0]);
            if (i == 1)
                translate([-8.8, 15.8, 20.8]) teardrop_expansion_belly(d = 10.4, rot_vec = [0, 72, 0]);
        }
    }

    if (colorize) color("#9b5de5") teardrop_rod_path(maze_qwave_stub, d = stub_tube_d);
    else teardrop_rod_path(maze_qwave_stub, d = stub_tube_d);
}
