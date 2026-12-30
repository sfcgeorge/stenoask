// =============================================================================
// Stenoask XIAO nRF52840 Sense Dry Pocket, Bottom-Exit USB-C Tunnel, and Solid Hatch
// =============================================================================
// - Routes an internal 12.6 x 6.8 mm vertical USB-C pass-through shaft inside the
//   +Y wall straight from the bottom of the XIAO pocket all the way out the flat
//   bottom face (Z = 0) of the mask!
//   Assembly: push the USB-C plug up through the bottom hole into the open dry pocket,
//   plug it into the XIAO Sense, seat the XIAO, and screw on the 100% solid flush hatch!
// - Matches the true XIAO Sense component profile (both the 3.2 mm USB-C shell and
//   1.0 mm MEMS PDM mic sit on the inward -Y face of the 1.6 mm PCB), with a stepped
//   upper mic shelf + 1.2 mm deep circular seat for a 2-3 mm EVA craft-foam gasket.

include <BOSL2/std.scad>
include <params.scad>

// Wall slope angle & outer Y coordinate along the flat +Y face
xiao_wall_tilt_deg = atan2((top_size.y - bot_size.y) / 2, total_h);
function flat_wall_outer_y(z) = lerp(bot_size.y, top_size.y, z / total_h) / 2;

hatch_w = xiao_clear_w + 15.0;
hatch_h = xiao_clear_h + 6.0;
hatch_screw_dx = (hatch_w / 2) - 4.4;

module xiao_wall_frame() {
    wy = flat_wall_outer_y(xiao_center_z);
    translate([xiao_center_x, wy, xiao_center_z])
        xrot(-xiao_wall_tilt_deg)
            children();
}

// Internal vertical USB-C pass-through shaft running parallel to the +Y outer wall
// from the bottom of the XIAO PCB (`Z_local = -9 mm`) all the way through `Z = 0`!
// Centerline in local wall frame sits at `Y_local = -hatch_lid_t - 3.2 = -5.2 mm`
// (leaving a solid 1.8 mm unbroken exterior skin below the hatch, and aligning dead-center
// with the XIAO's USB-C receptacle tongue!).
module usb_bottom_shaft_volume() {
    shaft_len = xiao_center_z + 10.0; // Reaches cleanly below Z = 0 bottom face for crisp subtraction
    xiao_wall_frame() {
        translate([0, -hatch_lid_t - 3.2, -xiao_clear_h / 2 - shaft_len / 2 + 4.0])
            cuboid([usb_shaft_w, usb_shaft_d, shaft_len], rounding = 2.6, edges = "Z");
    }
}

// Negative CSG cutouts subtracted from the main mask body
module xiao_pocket_cutouts() {
    // 1. Full-height bottom-exit USB-C pass-through shaft (exits out flat bottom Z = 0!)
    usb_bottom_shaft_volume();

    xiao_wall_frame() {
        // 2. Outer flush rabbet / seat for the 100% solid screw-on hatch lid
        translate([0, -hatch_lid_t / 2 + 1.0, 0])
            cuboid([hatch_w + 2 * hatch_fit_tol, hatch_lid_t + 2.0, hatch_h + 2 * hatch_fit_tol],
                   rounding = 3.2, edges = "Y");

        // 3. Dry PCB cavity for the XIAO nRF52840 Sense:
        //    - Full depth (`xiao_pocket_depth = 5.0 mm`) in the lower half for the 3.2 mm USB-C shell + 1.6 mm PCB
        //    - Upper mic half (`z_local > -1.0 mm`) has a 1.2 mm shallower shelf (`depth = 3.8 mm`) so the
        //      shorter 1.0 mm MEMS mic sits right near the wall, with a 1.2 mm deep x Ø9 mm EVA foam gasket cup!
        //    - Top edge has a 45-deg bevel so printing upright needs zero supports!
        difference() {
            hull() {
                translate([0, -hatch_lid_t - xiao_pocket_depth / 2, 0])
                    cuboid([xiao_clear_w, xiao_pocket_depth + 0.2, xiao_clear_h],
                           rounding = 1.6, edges = "Y");
                translate([0, -hatch_lid_t - xiao_pocket_depth / 2, xiao_clear_h / 2 + xiao_pocket_depth * 0.45])
                    cuboid([xiao_clear_w - 2.0, 0.4, 0.4]);
            }
            // Leave a 1.2 mm support shelf behind the upper half of the XIAO (`z_local > -0.5 mm`)
            // so the PCB sits flat parallel to the wall without tilting onto the shorter MEMS mic!
            translate([0, -hatch_lid_t - xiao_pocket_depth + 0.6, xiao_clear_h / 4 + 2.0])
                cuboid([xiao_clear_w + 1.0, 1.2, xiao_clear_h / 2 + 5.0]);
        }

        // 4. Circular alignment cup (`Ø9.0 x 1.2 mm deep` into that upper shelf) for a 2-3 mm EVA craft-foam ring!
        //    Gives ~2.2 mm space between XIAO PCB face and cup floor -> 2.5-3mm foam compresses ~0.5mm airtight!
        translate([0, -hatch_lid_t - xiao_pocket_depth + 1.2 - foam_gasket_depth / 2 + 0.05, xiao_mic_z_offset])
            ycyl(d = foam_gasket_od, h = foam_gasket_depth + 0.1);

        // 5. Ø2.6 mm Acoustic Microphone Port piercing completely into the inner voice chamber!
        translate([0, -hatch_lid_t - xiao_pocket_depth - 3.0, xiao_mic_z_offset])
            ycyl(d = mic_port_d, h = 10.0);

        // 6. Two Heat-Set Brass Insert blind holes (left & right wings of hatch seat)
        for (sx = [-1, 1]) {
            translate([sx * hatch_screw_dx, -hatch_lid_t - insert_hole_depth / 2 + 0.1, 0])
                ycyl(d = insert_hole_d, h = insert_hole_depth + 0.2);
        }
    }
}

// 100% Solid Screw-On Flush Hatch Cover (zero cable holes on exterior side wall!)
module xiao_hatch_lid_solid(in_place = true) {
    if (in_place) {
        xiao_wall_frame()
            translate([0, hatch_split_gap_y, 0])
                xiao_hatch_lid_geometry();
    } else {
        up(hatch_lid_t / 2)
            xrot(-90)
                yrot(180)
                    translate([0, hatch_lid_t / 2, 0])
                        xiao_hatch_lid_geometry();
    }
}

module xiao_hatch_lid_geometry() {
    difference() {
        // Unbroken solid flush lid plate (Y = -hatch_lid_t .. 0)
        translate([0, -hatch_lid_t / 2, 0])
            cuboid([hatch_w, hatch_lid_t, hatch_h], rounding = 3.0, edges = "Y");

        // Recessed counterbores & clearance holes for 2x M2.5 / M3 screws
        for (sx = [-1, 1]) {
            translate([sx * hatch_screw_dx, -hatch_lid_t / 2, 0])
                ycyl(d = screw_clear_d, h = hatch_lid_t + 1.0);
            translate([sx * hatch_screw_dx, -screw_head_sink / 2 + 0.05, 0])
                ycyl(d = screw_head_d, h = screw_head_sink + 0.1);
        }

        // Thin 0.6 mm internal blind light-pipe dimple cut into BACK face over XIAO's RGB LED
        // (Flip X sign when mirrored for right-handed use since the physical XIAO PCB is not mirrored)
        led_x = (handedness == "right") ? 4.5 : -4.5;
        translate([led_x, -hatch_lid_t - 0.1, 6.5])
            ycyl(d = 3.5, h = (hatch_lid_t - 0.6) + 0.1, anchor = FRONT);
    }
}

// Reference visual model of XIAO Sense PCB + inward USB-C + MEMS mic + silicone USB cable going out Z=0!
// (Shown in F5 Preview ONLY; automatically hidden in F6 Render!)
module xiao_reference_visual() {
    xiao_wall_frame() {
        // Flat bare back of 1.6mm XIAO PCB sits right behind the hatch lid (`Y = -2.0 .. -3.6`)
        pcb_center_y = -hatch_lid_t - 0.9;
        color("#2ec4b6")
            translate([0, pcb_center_y, 0])
                cuboid(xiao_pcb_size, rounding = 1.2, edges = "Y", $fn = 20);

        // Both USB-C metal shell (3.2 mm tall) and MEMS mic (1.0 mm tall) sit on the INWARD (-Y) face!
        color("#ced4da")
            translate([0, pcb_center_y - 0.8 - 1.6, -8.2])
                cuboid([9.0, 3.2, 7.4], rounding = 1.1, edges = "Z", $fn = 20);

        // Overmolded USB-C plug boot + flexible silicone cord running straight down out the bottom (Z = 0)!
        color("#495057")
            translate([0, -hatch_lid_t - 3.2, -19.5])
                cuboid([11.0, 6.0, 15.5], rounding = 2.0, edges = "Z", $fn = 20);
        color("#343a40")
            translate([0, -hatch_lid_t - 3.2, -47.0])
                zcyl(d = 4.0, h = 42.0, $fn = 18);

        // Gold MEMS PDM mic can (1.0 mm off inward PCB face) + magenta acoustic port highlight
        color("#ffd166")
            translate([0, pcb_center_y - 0.8 - 0.5, xiao_mic_z_offset])
                cuboid([3.5, 1.0, 2.7]);
        color("#ff007f")
            translate([0, pcb_center_y - 0.8 - 2.6, xiao_mic_z_offset])
                ycyl(d = mic_port_d, h = 4.2, $fn = 20);
    }
}
