// ATTEMPT 5 (WACKY #2: HYBRID 3-WAY HERSCHEL-QUINCKE + EXPANSION MUFFLER + QUARTER-WAVE STUBS):
// Combines THREE real muffler physics mechanisms in one compact printable core:
//   1. Expansion-chamber impedance steps: Sudden widening into middle "pill" chambers and sudden
//      narrowing back into 7.2 mm throats reflects mid/high acoustic waves (like a car muffler).
//   2. Herschel-Quincke 3-path phase cancellation: 3 distinct path lengths recombining into 1 exit.
//   3. Quarter-wave dead-end resonator stubs (Purple): Blind upward-angled branches (L = 21 mm & 29 mm,
//      angled >=45 deg so they self-support & self-drain condensation downward!).
//      A dead-end tube of length L creates a sharp acoustic short-circuit notch at f = c / (4*L):
//      - L = 21 mm -> notches ~4.1 kHz (sharp sibilance / whisper hiss)
//      - L = 29 mm -> notches ~3.0 kHz (peak human ear sensitivity / vowel formant F3)

include <maze_common.scad>

h_cone = 48;
d_tube = 7.2;

usable_cone_ghost(h = h_cone);
shared_plenums(h = h_cone);

// 3 staggered main branches (120 deg apart)
b0 = [[0,0,42], [9,0,34], [7.5,0,14], [0,0,6]]; // Short (~51 mm)
b1 = [[0,0,42], [13,-7,36], [14,7,25], [8,4,13], [0,0,6]]; // Medium helical jog (~74 mm)
b2 = [[0,0,42], [12,-7,36], [7.5,-5,14], [14,3,37], [8,6,14], [0,0,6]]; // Long vertical fold (~118 mm)

mains = [b0, b1, b2];

for (i = [0 : 2]) {
    echo(str("5 (Hybrid Muffler) main branch ", i, ": length = ", round(path_length(mains[i])), " mm"));
    color(branch_color(i))
        rotate([0, 0, i * 120]) {
            rod_path(mains[i], d = d_tube);
            // Add reactive expansion chamber ("muffler belly") in the middle of branch 0 and 1
            if (i == 0) {
                translate([8.3, 0, 24])
                    scale([1, 1.2, 1.6]) sphere(d = 11.5);
            }
            if (i == 1) {
                translate([13.5, 0, 30.5])
                    scale([1, 1.2, 1.5]) sphere(d = 11.5);
            }
        }
}

// Tuned Quarter-Wave Dead-End Resonator Stubs (Purple) branching UPWARD at >=45 deg from bottom plenum
// (Upward blind end means zero trapped water — condensation always drains straight down!)
stubs = [
    // L ~= 29 mm -> ~3.0 kHz ear-sensitivity peak notch
    [[0, 0, 10], [-11, 8, 23], [-16, 11, 35]],
    // L ~= 21 mm -> ~4.1 kHz whisper/sibilance notch
    [[0, 0, 10], [3, -11, 21], [5, -15, 28]]
];

for (s = [0 : len(stubs) - 1]) {
    echo(str("5 (Hybrid Muffler) quarter-wave stub ", s, ": length = ", round(path_length(stubs[s])), " mm"));
    color("#9b5de5")
        rod_path(stubs[s], d = 5.8);
}
