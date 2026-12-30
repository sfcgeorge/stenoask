#!/usr/bin/env python3
"""
Stenoask Hardware & Acoustic Breath-Maze Verification Suite.

Validates `enclosure/*.scad` against geometric, printability, acoustic-tuning,
and watertight 3D mesh invariants:
  1. Airflow cross-section & 100% monotonic gravity condensation drainage.
  2. Zero straight-through acoustic line-of-sight.
  3. Minimum solid wall thicknesses (self-intersection, cross-channel, quarter-wave
     stub, voice-cavity floor, bottom base, outer tapered shell, and USB-C shaft),
     accounting for full 45-degree teardrop roof peaks (+r * sqrt(2)).
  4. Herschel-Quincke destructive-interference frequency coverage & quarter-wave
     ear-sensitivity notch tuning (2.4 - 3.6 kHz).
  5. OpenSCAD Manifold F6 binary-STL audit: watertightness (every edge shared by
     exact 2 triangles), exact 2 disconnected shells (Body + Hatch, zero stray
     void bubbles), and >=0.20 mm slicer "Split to Objects" clearance.

Zero third-party Python dependencies (pure standard library).
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SPEED_OF_SOUND_MM_S = 343_000.0  # ~20 C dry/humid air (343 m/s)

# --- Design Rule Thresholds (mm / Hz) ---
MIN_TOTAL_FLOW_AREA_MM2 = 110.0
MIN_SELF_WALL_MM = 3.0
MIN_CROSS_CHANNEL_WALL_MM = 2.5
MIN_USB_SHAFT_WALL_MM = 2.5
MIN_CAVITY_FLOOR_GAP_MM = 6.0
MIN_BOTTOM_BASE_GAP_MM = 4.0
MIN_OUTER_SHELL_WALL_MM = 2.5
MIN_PAIRWISE_DELTA_L_MM = 10.0
MIN_MAX_DELTA_L_MM = 75.0
QWAVE_TARGET_MIN_HZ = 2400.0
QWAVE_TARGET_MAX_HZ = 3600.0
MIN_HATCH_SLICER_GAP_MM = 0.20


def find_openscad(explicit_bin: str | None) -> str | None:
    if explicit_bin:
        return explicit_bin
    env_bin = os.environ.get("OPENSCAD_BIN")
    if env_bin and shutil.which(env_bin):
        return env_bin
    which_bin = shutil.which("openscad")
    if which_bin:
        return which_bin
    mac_app = "/Applications/OpenSCAD.app/Contents/MacOS/openscad"
    if os.path.isfile(mac_app) and os.access(mac_app, os.X_OK):
        return mac_app
    return None


def build_openscad_env(hardware_dir: Path) -> dict[str, str]:
    env = os.environ.copy()
    existing = env.get("OPENSCADPATH", "")
    candidates = [
        str(hardware_dir),
        str(Path.home() / "Documents" / "OpenSCAD" / "libraries"),
        str(Path.home() / ".local" / "share" / "OpenSCAD" / "libraries"),
    ]
    parts = [p for p in ([existing] if existing else []) + candidates if p]
    env["OPENSCADPATH"] = os.pathsep.join(parts)
    return env


def probe_scad_parameters(openscad_bin: str, hardware_dir: Path) -> dict[str, Any]:
    """Use OpenSCAD itself to evaluate all live parameters & maze waypoints as JSON."""
    probe_code = """
    include <breath_maze.scad>
    include <xiao_mount.scad>
    echo("STENOASK_JSON_BEGIN",
         str("{",
             "\\"total_h\\":", total_h, ",",
             "\\"maze_h\\":", maze_h, ",",
             "\\"wall_t\\":", wall_t, ",",
             "\\"mcu_wall_extra\\":", mcu_wall_extra, ",",
             "\\"top_size\\":", top_size, ",",
             "\\"bot_size\\":", bot_size, ",",
             "\\"top_rounding\\":", top_rounding, ",",
             "\\"bot_rounding\\":", bot_rounding, ",",
             "\\"maze_tube_d\\":", maze_tube_d, ",",
             "\\"plenum_d\\":", plenum_d, ",",
             "\\"stub_tube_d\\":", stub_tube_d, ",",
             "\\"usb_shaft_w\\":", usb_shaft_w, ",",
             "\\"usb_shaft_d\\":", usb_shaft_d, ",",
             "\\"hatch_lid_t\\":", hatch_lid_t, ",",
             "\\"xiao_center_x\\":", xiao_center_x, ",",
             "\\"xiao_center_z\\":", xiao_center_z, ",",
             "\\"xiao_clear_h\\":", xiao_clear_h, ",",
             "\\"xiao_wall_tilt_deg\\":", xiao_wall_tilt_deg, ",",
             "\\"maze_channels\\":", maze_channels, ",",
             "\\"maze_qwave_stub\\":", maze_qwave_stub, ",",
             "\\"maze_expansion_bellies\\":", maze_expansion_bellies,
             "}"),
         "STENOASK_JSON_END");
    cube(1);
    """
    with tempfile.TemporaryDirectory() as tmp:
        probe_scad = Path(tmp) / "probe.scad"
        probe_echo = Path(tmp) / "probe.echo"
        probe_scad.write_text(probe_code, encoding="utf-8")
        proc = subprocess.run(
            [openscad_bin, "-o", str(probe_echo), str(probe_scad)],
            env=build_openscad_env(hardware_dir),
            capture_output=True,
            text=True,
            check=False,
        )
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
        if probe_echo.exists():
            combined = probe_echo.read_text(encoding="utf-8") + "\n" + combined
        if proc.returncode != 0:
            raise RuntimeError(f"OpenSCAD parameter probe failed:\n{combined}")

        for line in combined.splitlines():
            if "STENOASK_JSON_BEGIN" in line and "STENOASK_JSON_END" in line:
                # OpenSCAD echo format: ECHO: "STENOASK_JSON_BEGIN", "{...}", "STENOASK_JSON_END"
                start = line.find("{")
                end = line.rfind("}")
                if start != -1 and end != -1:
                    raw_json = line[start : end + 1].replace('\\"', '"')
                    return json.loads(raw_json)
        raise RuntimeError(f"Could not find STENOASK_JSON marker in OpenSCAD output:\n{combined}")


def polyline_length(pts: list[list[float]]) -> float:
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def dist_seg_seg_3d(
    p1: list[float], q1: list[float], p2: list[float], q2: list[float]
) -> tuple[float, list[float], list[float]]:
    """Exact minimum 3D Euclidean distance between two line segments [p1,q1] and [p2,q2]."""
    u = [q1[i] - p1[i] for i in range(3)]
    v = [q2[i] - p2[i] for i in range(3)]
    w = [p1[i] - p2[i] for i in range(3)]
    a = sum(x * x for x in u)
    b = sum(u[i] * v[i] for i in range(3))
    c = sum(x * x for x in v)
    d = sum(u[i] * w[i] for i in range(3))
    e = sum(v[i] * w[i] for i in range(3))
    D = a * c - b * b
    sD, tD = D, D
    eps = 1e-9

    if D < eps:
        sN, sD = 0.0, 1.0
        tN, tD = e, c
    else:
        sN = b * e - c * d
        tN = a * e - b * d
        if sN < 0.0:
            sN = 0.0
            tN = e
            tD = c
        elif sN > sD:
            sN = sD
            tN = e + b
            tD = c

    if tN < 0.0:
        tN = 0.0
        if -d < 0.0:
            sN = 0.0
        elif -d > a:
            sN = sD
        else:
            sN, sD = -d, a
    elif tN > tD:
        tN = tD
        if (-d + b) < 0.0:
            sN = 0.0
        elif (-d + b) > a:
            sN = sD
        else:
            sN, sD = (-d + b), a

    sc = 0.0 if abs(sN) < eps else sN / sD
    tc = 0.0 if abs(tN) < eps else tN / tD
    pt_a = [p1[i] + sc * u[i] for i in range(3)]
    pt_b = [p2[i] + tc * v[i] for i in range(3)]
    return math.dist(pt_a, pt_b), pt_a, pt_b


def teardrop_support(r: float, ux: float, uy: float, uz: float) -> float:
    """
    Exact support function of `teardrop_node(d = 2*r)` from `enclosure/breath_maze.scad`:
      hull() {
          sphere(r = r);
          up(r * 0.4142) zcyl(h = r, r1 = r, r2 = 0.25, anchor = BOTTOM);
      }
    """
    uxy = math.hypot(ux, uy)
    return max(
        r,
        uxy * r + uz * (0.4142 * r),
        uxy * 0.25 + uz * (1.4142 * r),
    )


def teardrop_wall_gap(pt_a: list[float], r_a: float, pt_b: list[float], r_b: float) -> float:
    """
    Conservative solid-wall clearance between two `teardrop_node` hulls using their exact
    sphere/frustum support bounds along the center-to-center direction.
    """
    center_dist = math.dist(pt_a, pt_b)
    if center_dist < 1e-9:
        return -(r_a + r_b)
    ux = (pt_b[0] - pt_a[0]) / center_dist
    uy = (pt_b[1] - pt_a[1]) / center_dist
    uz = (pt_b[2] - pt_a[2]) / center_dist
    return center_dist - teardrop_support(r_a, ux, uy, uz) - teardrop_support(r_b, -ux, -uy, -uz)


def teardrop_segment_area(d: float, p0: list[float], p1: list[float], n_samples: int = 128) -> float:
    """
    Cross-sectional area of a `teardrop_node(d)` rod segment perpendicular to its airflow axis.
    Computes the area of the 2D orthogonal projection of `teardrop_node(d)` onto the plane
    perpendicular to `(p1 - p0)` via its exact convex support points.
    """
    r = d / 2.0
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    seg_len = math.sqrt(dx * dx + dy * dy + dz * dz)
    if seg_len < 1e-9:
        return math.pi * r * r
    ax, ay, az = dx / seg_len, dy / seg_len, dz / seg_len

    # Orthonormal basis (e1, e2) in the plane perpendicular to axis (ax, ay, az)
    if abs(az) < 0.9:
        rx, ry, rz = 0.0, 0.0, 1.0
    else:
        rx, ry, rz = 1.0, 0.0, 0.0
    # e1 = normalize(axis x ref)
    e1x = ay * rz - az * ry
    e1y = az * rx - ax * rz
    e1z = ax * ry - ay * rx
    e1n = math.sqrt(e1x * e1x + e1y * e1y + e1z * e1z)
    e1x, e1y, e1z = e1x / e1n, e1y / e1n, e1z / e1n
    # e2 = axis x e1
    e2x = ay * e1z - az * e1y
    e2y = az * e1x - ax * e1z
    e2z = ax * e1y - ay * e1x

    poly: list[tuple[float, float]] = []
    for k in range(n_samples):
        phi = 2.0 * math.pi * k / n_samples
        cp, sp = math.cos(phi), math.sin(phi)
        vx = cp * e1x + sp * e2x
        vy = cp * e1y + sp * e2y
        vz = cp * e1z + sp * e2z
        vxy = math.hypot(vx, vy)
        # Support point on each of the 3 convex generators of teardrop_node
        h_sph = r
        h_bot = vxy * r + vz * (0.4142 * r)
        h_top = vxy * 0.25 + vz * (1.4142 * r)
        if h_sph >= h_bot and h_sph >= h_top:
            px, py, pz = vx * r, vy * r, vz * r
        elif h_bot >= h_top:
            if vxy > 1e-12:
                px, py, pz = (vx / vxy) * r, (vy / vxy) * r, 0.4142 * r
            else:
                px, py, pz = 0.0, 0.0, 0.4142 * r
        else:
            if vxy > 1e-12:
                px, py, pz = (vx / vxy) * 0.25, (vy / vxy) * 0.25, 1.4142 * r
            else:
                px, py, pz = 0.0, 0.0, 1.4142 * r
        poly.append((px * e1x + py * e1y + pz * e1z, px * e2x + py * e2y + pz * e2z))

    area2 = 0.0
    for k in range(n_samples):
        x0, y0 = poly[k]
        x1, y1 = poly[(k + 1) % n_samples]
        area2 += x0 * y1 - x1 * y0
    return abs(area2) * 0.5


def rot_matrix_xyz(rot_vec: list[float]) -> list[list[float]]:
    """OpenSCAD `rotate([rx, ry, rz])` rotation matrix: Rz(rz) * Ry(ry) * Rx(rx)."""
    rx, ry, rz = (math.radians(float(a)) for a in rot_vec)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = [[1.0, 0.0, 0.0], [0.0, cx, -sx], [0.0, sx, cx]]
    Ry = [[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]]
    Rz = [[cz, -sz, 0.0], [sz, cz, 0.0], [0.0, 0.0, 1.0]]

    def mm(A: list[list[float]], B: list[list[float]]) -> list[list[float]]:
        return [
            [sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)]
            for i in range(3)
        ]

    return mm(Rz, mm(Ry, Rx))


def belly_support(
    d: float, len_scale: float, rot_mat: list[list[float]], ux: float, uy: float, uz: float
) -> float:
    """
    Exact support function of `teardrop_expansion_belly(d, len_scale, rot_vec)`:
      hull() {
          rotate(rot_vec) scale([1, 1, len_scale]) sphere(d = d);
          up(d * 0.68) sphere(d = 1.6);
      }
    """
    r = d / 2.0
    # v = R^T * u
    vx = rot_mat[0][0] * ux + rot_mat[1][0] * uy + rot_mat[2][0] * uz
    vy = rot_mat[0][1] * ux + rot_mat[1][1] * uy + rot_mat[2][1] * uz
    vz = rot_mat[0][2] * ux + rot_mat[1][2] * uy + rot_mat[2][2] * uz
    h_ell = math.sqrt((vx * r) ** 2 + (vy * r) ** 2 + (vz * r * len_scale) ** 2)
    h_top = uz * (d * 0.68) + 0.8
    return max(h_ell, h_top)


def belly_surface_points(
    pos: list[float], d: float, len_scale: float, rot_mat: list[list[float]]
) -> list[list[float]]:
    """Sampled surface points on the rotated ellipsoid and top cap sphere of an expansion belly."""
    r = d / 2.0
    pts: list[list[float]] = []
    for it in range(13):
        theta = math.pi * it / 12.0
        st, ct = math.sin(theta), math.cos(theta)
        for ip in range(24):
            phi = 2.0 * math.pi * ip / 24.0
            sx = r * st * math.cos(phi)
            sy = r * st * math.sin(phi)
            sz = r * len_scale * ct
            pts.append([
                pos[0] + rot_mat[0][0] * sx + rot_mat[0][1] * sy + rot_mat[0][2] * sz,
                pos[1] + rot_mat[1][0] * sx + rot_mat[1][1] * sy + rot_mat[1][2] * sz,
                pos[2] + rot_mat[2][0] * sx + rot_mat[2][1] * sy + rot_mat[2][2] * sz,
            ])
    # Top cap sphere (d = 1.6 -> r = 0.8) centered at pos + [0, 0, d * 0.68]
    top_z = pos[2] + d * 0.68
    for it in range(5):
        theta = math.pi * it / 4.0
        st, ct = math.sin(theta), math.cos(theta)
        for ip in range(12):
            phi = 2.0 * math.pi * ip / 12.0
            pts.append([
                pos[0] + 0.8 * st * math.cos(phi),
                pos[1] + 0.8 * st * math.sin(phi),
                top_z + 0.8 * ct,
            ])
    return pts


def belly_to_teardrop_gap(
    pos: list[float],
    d: float,
    len_scale: float,
    rot_mat: list[list[float]],
    pt: list[float],
    r_tube: float,
) -> float:
    """Conservative solid-wall clearance between an expansion belly and a teardrop node."""
    center_dist = math.dist(pos, pt)
    if center_dist < 1e-9:
        return -(d * max(1.0, len_scale) / 2.0 + r_tube)
    ux = (pt[0] - pos[0]) / center_dist
    uy = (pt[1] - pos[1]) / center_dist
    uz = (pt[2] - pos[2]) / center_dist
    return (
        center_dist
        - belly_support(d, len_scale, rot_mat, ux, uy, uz)
        - teardrop_support(r_tube, -ux, -uy, -uz)
    )


def belly_to_belly_gap(
    b1: tuple[int, list[float], float, float, list[list[float]]],
    b2: tuple[int, list[float], float, float, list[list[float]]],
) -> float:
    """Conservative solid-wall clearance between two expansion bellies."""
    _, pos1, d1, ls1, rm1 = b1
    _, pos2, d2, ls2, rm2 = b2
    center_dist = math.dist(pos1, pos2)
    if center_dist < 1e-9:
        return -(d1 * max(1.0, ls1) + d2 * max(1.0, ls2)) / 2.0
    ux = (pos2[0] - pos1[0]) / center_dist
    uy = (pos2[1] - pos1[1]) / center_dist
    uz = (pos2[2] - pos1[2]) / center_dist
    return (
        center_dist
        - belly_support(d1, ls1, rm1, ux, uy, uz)
        - belly_support(d2, ls2, rm2, -ux, -uy, -uz)
    )


def dist_to_top_plenum(p: list[float], plenum_d: float, maze_h: float) -> float:
    """3D Euclidean distance from point `p` to `_plenums_geo()` top intake frustum (0 if inside)."""
    r_xy = math.hypot(p[0], p[1])
    z = p[2]
    z0, z1 = 26.5, maze_h + 1.5
    r0, r1 = plenum_d / 2.0, plenum_d / 2.0 + 1.5
    zc = max(z0, min(z1, z))
    t = (zc - z0) / (z1 - z0)
    rc = r0 + t * (r1 - r0)
    return math.hypot(max(0.0, r_xy - rc), max(0.0, z0 - z, z - z1))


def dist_to_bot_plenum(p: list[float], plenum_d: float) -> float:
    """
    Exact 3D Euclidean distance from point `p` to `_plenums_geo()` bottom recombination dome:
      down(0.5) hull() {
          zcyl(h = 10.3, d = plenum_d, anchor = BOTTOM);
          up(12.1) sphere(d = 3.0);
      }
    Axisymmetric cross-section in (r, z): cylinder z in [-0.5, 9.8], r <= R = plenum_d / 2,
    convex-hulled with sphere centered at (0, 11.6) of radius r_s = 1.5.
    """
    r_xy = math.hypot(p[0], p[1])
    z = p[2]
    r0 = plenum_d / 2.0
    z_cyl = 9.8
    z_sph = 11.6
    r_sph = 1.5

    # Exact tangent point T = (tr, tz) from cylinder rim A = (r0, z_cyl) to upper sphere arc
    dr_ca = r0
    dz_ca = z_cyl - z_sph
    dist_ca = math.hypot(dr_ca, dz_ca)
    if dist_ca <= r_sph:
        return max(0.0, math.hypot(r_xy, z - z_sph) - r_sph)
    gamma = math.atan2(dz_ca, dr_ca) + math.acos(r_sph / dist_ca)
    tr = r_sph * math.cos(gamma)
    tz = z_sph + r_sph * math.sin(gamma)

    # Inside check: below cylinder rim, inside tangent frustum, or inside top sphere
    if -0.5 <= z <= z_cyl and r_xy <= r0:
        return 0.0
    if math.hypot(r_xy, z - z_sph) <= r_sph:
        return 0.0
    if z_cyl <= z <= tz:
        # Outward normal of tangent segment A=(r0, z_cyl) -> T=(tr, tz) is (tz - z_cyl, r0 - tr)
        nx = tz - z_cyl
        nz = r0 - tr
        if (r_xy - r0) * nx + (z - z_cyl) * nz <= 0.0:
            return 0.0

    # Outside: minimum distance to cylinder body, tangent slant A->T, and top sphere
    d_cyl = math.hypot(max(0.0, r_xy - r0), max(0.0, -0.5 - z, z - z_cyl))
    vx, vz = tr - r0, tz - z_cyl
    wx, wz = r_xy - r0, z - z_cyl
    s = max(0.0, min(1.0, (wx * vx + wz * vz) / (vx * vx + vz * vz)))
    d_tan = math.hypot(r_xy - (r0 + s * vx), z - (z_cyl + s * vz))
    d_sph = max(0.0, math.hypot(r_xy, z - z_sph) - r_sph)
    return min(d_cyl, d_tan, d_sph)


def tube_intersects_top_plenum(p: list[float], r: float, plenum_d: float, maze_h: float) -> bool:
    """True iff `teardrop_node(2*r)` at `p` intersects the top intake plenum solid."""
    return (
        dist_to_top_plenum(p, plenum_d, maze_h) <= r
        or dist_to_top_plenum([p[0], p[1], p[2] + 0.4142 * r], plenum_d, maze_h) <= r
        or dist_to_top_plenum([p[0], p[1], p[2] + 1.4142 * r], plenum_d, maze_h) <= 0.25
    )


def tube_intersects_bot_plenum(p: list[float], r: float, plenum_d: float) -> bool:
    """True iff `teardrop_node(2*r)` at `p` intersects the bottom recombination plenum solid."""
    return dist_to_bot_plenum(p, plenum_d) <= r


def point_in_teardrop_node(dx: float, dy: float, dz: float, r: float) -> bool:
    """True iff local offset `(dx, dy, dz)` lies inside `teardrop_node(2*r)`."""
    if dz < -r or dz > 1.4142 * r:
        return False
    r_xy = math.hypot(dx, dy)
    if dz <= 0.0:
        return r_xy * r_xy + dz * dz <= r * r + 1e-9
    if dz <= 0.4142 * r:
        return r_xy <= r + 1e-9
    # Linear frustum from r at z=0.4142*r to 0.25 at z=1.4142*r
    t = (dz - 0.4142 * r) / r
    rc = r * (1.0 - t) + 0.25 * t
    return r_xy <= rc + 1e-9


def _quad_has_nonpos_in_interval(A: float, B: float, C: float, u_lo: float, u_hi: float) -> bool:
    """True iff `A*u^2 + B*u + C <= 0` for some `u` in `[u_lo, u_hi] ∩ [0, 1]`."""
    u_lo = max(0.0, u_lo)
    u_hi = min(1.0, u_hi)
    if u_lo > u_hi + 1e-12:
        return False
    if A * u_lo * u_lo + B * u_lo + C <= 1e-9:
        return True
    if A * u_hi * u_hi + B * u_hi + C <= 1e-9:
        return True
    if A > 1e-12:
        u_star = -B / (2.0 * A)
        if u_lo <= u_star <= u_hi and A * u_star * u_star + B * u_star + C <= 1e-9:
            return True
    return False


def _linear_interval_in_01(a: float, b: float, lo: float, hi: float) -> tuple[float, float]:
    """Return `[u_lo, u_hi] ⊆ [0, 1]` where `lo <= a + b*u <= hi` (empty if `u_lo > u_hi`)."""
    if abs(b) < 1e-12:
        return (0.0, 1.0) if (lo - 1e-9 <= a <= hi + 1e-9) else (1.0, 0.0)
    u1 = (lo - a) / b
    u2 = (hi - a) / b
    if u1 > u2:
        u1, u2 = u2, u1
    return (max(0.0, u1), min(1.0, u2))


def point_in_teardrop_segment(q: list[float], p0: list[float], p1: list[float], r: float) -> bool:
    """
    Exact analytical containment test for `hull() { translate(p0) teardrop_node; translate(p1) teardrop_node; }`.
    Solves `q - (p0 + u*(p1 - p0)) in teardrop_node(2*r)` over the full interval `u in [0, 1]`
    across all three piecewise regions (bottom hemisphere, middle cylinder, top frustum).
    """
    ax, ay, az = q[0] - p0[0], q[1] - p0[1], q[2] - p0[2]
    bx, by, bz = -(p1[0] - p0[0]), -(p1[1] - p0[1]), -(p1[2] - p0[2])
    if bx * bx + by * by + bz * bz < 1e-12:
        return point_in_teardrop_node(ax, ay, az, r)

    # 1. Bottom hemisphere: dz(u) in [-r, 0], dx^2 + dy^2 + dz^2 <= r^2
    u_lo, u_hi = _linear_interval_in_01(az, bz, -r, 0.0)
    A_xy = bx * bx + by * by
    B_xy = 2.0 * (ax * bx + ay * by)
    C_xy = ax * ax + ay * ay
    if _quad_has_nonpos_in_interval(
        A_xy + bz * bz, B_xy + 2.0 * az * bz, C_xy + az * az - r * r, u_lo, u_hi
    ):
        return True

    # 2. Middle cylinder: dz(u) in [0, 0.4142*r], dx^2 + dy^2 <= r^2
    u_lo, u_hi = _linear_interval_in_01(az, bz, 0.0, 0.4142 * r)
    if _quad_has_nonpos_in_interval(A_xy, B_xy, C_xy - r * r, u_lo, u_hi):
        return True

    # 3. Top frustum: dz(u) in [0.4142*r, 1.4142*r], dx^2 + dy^2 <= rc(u)^2
    u_lo, u_hi = _linear_interval_in_01(az, bz, 0.4142 * r, 1.4142 * r)
    slope = (0.25 - r) / r
    ra = r + slope * (az - 0.4142 * r)
    rb = slope * bz
    if _quad_has_nonpos_in_interval(
        A_xy - rb * rb, B_xy - 2.0 * ra * rb, C_xy - ra * ra, u_lo, u_hi
    ):
        return True

    return False


def _dist_to_ellipse_2d(px: float, py: float, a: float, b: float) -> float:
    """Exact Euclidean distance from `(px, py)` to the filled ellipse `(x/a)^2 + (y/b)^2 <= 1`."""
    px, py = abs(px), abs(py)
    if (px / a) ** 2 + (py / b) ** 2 <= 1.0 + 1e-12:
        return 0.0
    # Minimize squared distance to (a cos t, b sin t) over t in [0, pi/2] via golden-section search
    lo, hi = 0.0, math.pi * 0.5
    inv_phi = (math.sqrt(5.0) - 1.0) * 0.5
    c = hi - inv_phi * (hi - lo)
    d = lo + inv_phi * (hi - lo)

    def f(t: float) -> float:
        ex = a * math.cos(t) - px
        ey = b * math.sin(t) - py
        return ex * ex + ey * ey

    fc, fd = f(c), f(d)
    for _ in range(18):
        if fc < fd:
            hi, d, fd = d, c, fc
            c = hi - inv_phi * (hi - lo)
            fc = f(c)
        else:
            lo, c, fc = c, d, fd
            d = lo + inv_phi * (hi - lo)
            fd = f(d)
    return math.sqrt(min(fc, fd))


def point_in_belly(
    q: list[float], pos: list[float], d: float, len_scale: float, rot_mat: list[list[float]]
) -> bool:
    """
    Exact containment test in the full convex hull of `teardrop_expansion_belly`:
      hull() {
          rotate(rot_vec) scale([1, 1, len_scale]) sphere(d = d);
          up(d * 0.68) sphere(d = 1.6);
      }
    `x = q - pos` lies in `conv(E ∪ S)` iff `min_{lam in [0,1]} [dist(x - lam*c, (1-lam)*E) - lam*r_s] <= 0`.
    """
    dx, dy, dz = q[0] - pos[0], q[1] - pos[1], q[2] - pos[2]
    cz = d * 0.68
    r_s = 0.8
    r = d / 2.0
    r_z = r * len_scale

    # Fast check: inside top cap sphere S
    if dx * dx + dy * dy + (dz - cz) ** 2 <= r_s * r_s + 1e-9:
        return True

    # Rotate x and c = [0, 0, cz] into the axisymmetric spheroid's local frame (R^T)
    lx = rot_mat[0][0] * dx + rot_mat[1][0] * dy + rot_mat[2][0] * dz
    ly = rot_mat[0][1] * dx + rot_mat[1][1] * dy + rot_mat[2][1] * dz
    lz = rot_mat[0][2] * dx + rot_mat[1][2] * dy + rot_mat[2][2] * dz

    # Fast check: inside ellipsoid E
    if (lx / r) ** 2 + (ly / r) ** 2 + (lz / r_z) ** 2 <= 1.0 + 1e-9:
        return True

    cx = rot_mat[2][0] * cz
    cy = rot_mat[2][1] * cz
    cz_loc = rot_mat[2][2] * cz

    # Convex 1D objective over lam in [0, 1]
    def margin(lam: float) -> float:
        if lam >= 1.0 - 1e-9:
            return math.sqrt((lx - cx) ** 2 + (ly - cy) ** 2 + (lz - cz_loc) ** 2) - r_s
        inv = 1.0 / (1.0 - lam)
        px = (lx - lam * cx) * inv
        py = (ly - lam * cy) * inv
        pz = (lz - lam * cz_loc) * inv
        d_spheroid = _dist_to_ellipse_2d(math.hypot(px, py), pz, r, r_z)
        return (1.0 - lam) * d_spheroid - lam * r_s

    lo, hi = 0.0, 1.0
    inv_phi = (math.sqrt(5.0) - 1.0) * 0.5
    c_lam = hi - inv_phi * (hi - lo)
    d_lam = lo + inv_phi * (hi - lo)
    fc, fd = margin(c_lam), margin(d_lam)
    if fc <= 1e-9 or fd <= 1e-9:
        return True
    for _ in range(18):
        if fc < fd:
            hi, d_lam, fd = d_lam, c_lam, fc
            c_lam = hi - inv_phi * (hi - lo)
            fc = margin(c_lam)
            if fc <= 1e-9:
                return True
        else:
            lo, c_lam, fc = c_lam, d_lam, fd
            d_lam = lo + inv_phi * (hi - lo)
            fd = margin(d_lam)
            if fd <= 1e-9:
                return True
    return min(fc, fd) <= 1e-9


def belly_lowest_point(
    pos: list[float], d: float, len_scale: float, rot_mat: list[list[float]]
) -> list[float]:
    """Exact global minimum-Z point on the lower ellipsoid surface of `teardrop_expansion_belly`."""
    r = d / 2.0
    M = [
        [rot_mat[i][0] * r, rot_mat[i][1] * r, rot_mat[i][2] * r * len_scale]
        for i in range(3)
    ]
    # Support point in direction u = (0, 0, -1): pos + M * (M^T u) / ||M^T u||
    mtu = [-M[2][0], -M[2][1], -M[2][2]]
    nrm = math.sqrt(sum(v * v for v in mtu))
    w = [v / nrm for v in mtu]
    return [pos[i] + sum(M[i][j] * w[j] for j in range(3)) for i in range(3)]


def has_straight_through_line_of_sight(
    all_paths: list[tuple[str, list[list[float]], float, bool]],
    bellies: list[tuple[int, list[float], float, float, list[list[float]]]],
    plenum_d: float,
    maze_h: float,
) -> tuple[bool, str]:
    """
    Checks whether ANY straight line from the top intake aperture (Z = maze_h) to the bottom
    exhaust aperture (Z = 0) stays completely inside the union of all air cavities (plenums,
    channel segments, expansion bellies, and stub).
    """
    def disk_samples(z: float, rad: float) -> list[list[float]]:
        pts = [[0.0, 0.0, z]]
        for frac, count in ((0.45, 8), (0.92, 16)):
            rr = rad * frac
            for k in range(count):
                ang = 2.0 * math.pi * k / count
                pts.append([rr * math.cos(ang), rr * math.sin(ang), z])
        return pts

    top_pts = disk_samples(maze_h, plenum_d / 2.0 + 1.5)
    bot_pts = disk_samples(0.0, plenum_d / 2.0)

    # Pre-flatten segments with AABB bounds for fast rejection
    seg_records: list[tuple[list[float], list[float], float, tuple[float, float, float, float, float, float]]] = []
    for _, pts, d, _ in all_paths:
        r = d / 2.0
        for s in range(len(pts) - 1):
            p0, p1 = pts[s], pts[s + 1]
            aabb = (
                min(p0[0], p1[0]) - r,
                min(p0[1], p1[1]) - r,
                min(p0[2], p1[2]) - r,
                max(p0[0], p1[0]) + r,
                max(p0[1], p1[1]) + r,
                max(p0[2], p1[2]) + 1.4142 * r,
            )
            seg_records.append((p0, p1, r, aabb))

    def point_in_air(q: list[float]) -> bool:
        if dist_to_top_plenum(q, plenum_d, maze_h) <= 1e-6:
            return True
        if dist_to_bot_plenum(q, plenum_d) <= 1e-6:
            return True
        qx, qy, qz = q
        for p0, p1, r, bb in seg_records:
            if bb[0] <= qx <= bb[3] and bb[1] <= qy <= bb[4] and bb[2] <= qz <= bb[5]:
                if point_in_teardrop_segment(q, p0, p1, r):
                    return True
        for _, pos, d, ls, rm in bellies:
            if point_in_belly(q, pos, d, ls, rm):
                return True
        return False

    # Sample order: check mid-barrier (t=0.5) first so blocked rays reject on sample #1!
    n_steps = 76  # ~0.5 mm vertical step across 38 mm maze_h
    ts = [i / n_steps for i in range(1, n_steps)]
    ts.sort(key=lambda t: abs(t - 0.5))

    for tp in top_pts:
        for bp in bot_pts:
            unobstructed = True
            for t in ts:
                q = [bp[m] + t * (tp[m] - bp[m]) for m in range(3)]
                if not point_in_air(q):
                    unobstructed = False
                    break
            if unobstructed:
                return (
                    True,
                    f"ray ({bp[0]:.1f}, {bp[1]:.1f}, 0) -> ({tp[0]:.1f}, {tp[1]:.1f}, {maze_h:.1f})",
                )
    return False, ""


def dist_point_tri_3d(
    p: tuple[float, float, float],
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    c: tuple[float, float, float],
) -> float:
    """Exact 3D Euclidean distance from point `p` to triangle `(a, b, c)` (Ericson Voronoi regions)."""
    abx, aby, abz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    acx, acy, acz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    apx, apy, apz = p[0] - a[0], p[1] - a[1], p[2] - a[2]
    d1 = abx * apx + aby * apy + abz * apz
    d2 = acx * apx + acy * apy + acz * apz
    if d1 <= 0.0 and d2 <= 0.0:
        return math.dist(p, a)

    bpx, bpy, bpz = p[0] - b[0], p[1] - b[1], p[2] - b[2]
    d3 = abx * bpx + aby * bpy + abz * bpz
    d4 = acx * bpx + acy * bpy + acz * bpz
    if d3 >= 0.0 and d4 <= d3:
        return math.dist(p, b)

    vc = d1 * d4 - d3 * d2
    if vc <= 0.0 and d1 >= 0.0 and d3 <= 0.0:
        denom = d1 - d3
        v = d1 / denom if denom > 1e-12 else 0.0
        return math.dist(p, (a[0] + v * abx, a[1] + v * aby, a[2] + v * abz))

    cpx, cpy, cpz = p[0] - c[0], p[1] - c[1], p[2] - c[2]
    d5 = abx * cpx + aby * cpy + abz * cpz
    d6 = acx * cpx + acy * cpy + acz * cpz
    if d6 >= 0.0 and d5 <= d6:
        return math.dist(p, c)

    vb = d5 * d2 - d1 * d6
    if vb <= 0.0 and d2 >= 0.0 and d6 <= 0.0:
        denom = d2 - d6
        w = d2 / denom if denom > 1e-12 else 0.0
        return math.dist(p, (a[0] + w * acx, a[1] + w * acy, a[2] + w * acz))

    va = d3 * d6 - d5 * d4
    if va <= 0.0 and (d4 - d3) >= 0.0 and (d5 - d6) >= 0.0:
        denom = (d4 - d3) + (d5 - d6)
        w = (d4 - d3) / denom if denom > 1e-12 else 0.0
        return math.dist(p, (b[0] + w * (c[0] - b[0]), b[1] + w * (c[1] - b[1]), b[2] + w * (c[2] - b[2])))

    denom = va + vb + vc
    if denom <= 1e-12:
        return min(math.dist(p, a), math.dist(p, b), math.dist(p, c))
    v = vb / denom
    w = vc / denom
    closest = (
        a[0] + abx * v + acx * w,
        a[1] + aby * v + acy * w,
        a[2] + abz * v + acz * w,
    )
    return math.dist(p, closest)


def seg_intersects_tri_3d(
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    c: tuple[float, float, float],
) -> bool:
    """Möller–Trumbore segment-triangle intersection test."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    e1x, e1y, e1z = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    e2x, e2y, e2z = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    hx = dy * e2z - dz * e2y
    hy = dz * e2x - dx * e2z
    hz = dx * e2y - dy * e2x
    det = e1x * hx + e1y * hy + e1z * hz
    if abs(det) < 1e-12:
        return False
    inv_det = 1.0 / det
    sx, sy, sz = p0[0] - a[0], p0[1] - a[1], p0[2] - a[2]
    u = inv_det * (sx * hx + sy * hy + sz * hz)
    if u < -1e-9 or u > 1.0 + 1e-9:
        return False
    qx = sy * e1z - sz * e1y
    qy = sz * e1x - sx * e1z
    qz = sx * e1y - sy * e1x
    v = inv_det * (dx * qx + dy * qy + dz * qz)
    if v < -1e-9 or u + v > 1.0 + 1e-9:
        return False
    t = inv_det * (e2x * qx + e2y * qy + e2z * qz)
    return -1e-9 <= t <= 1.0 + 1e-9


def dist_tri_tri_3d(
    t1: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]],
    t2: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]],
) -> float:
    """Exact minimum 3D Euclidean distance between two triangles (face, edge, and intersection cases)."""
    a0, a1, a2 = t1
    b0, b1, b2 = t2
    # Check edge-vs-face intersections first
    for p0, p1 in ((a0, a1), (a1, a2), (a2, a0)):
        if seg_intersects_tri_3d(p0, p1, b0, b1, b2):
            return 0.0
    for p0, p1 in ((b0, b1), (b1, b2), (b2, b0)):
        if seg_intersects_tri_3d(p0, p1, a0, a1, a2):
            return 0.0

    best = min(
        dist_point_tri_3d(a0, b0, b1, b2),
        dist_point_tri_3d(a1, b0, b1, b2),
        dist_point_tri_3d(a2, b0, b1, b2),
        dist_point_tri_3d(b0, a0, a1, a2),
        dist_point_tri_3d(b1, a0, a1, a2),
        dist_point_tri_3d(b2, a0, a1, a2),
    )
    for ea0, ea1 in ((a0, a1), (a1, a2), (a2, a0)):
        for eb0, eb1 in ((b0, b1), (b1, b2), (b2, b0)):
            d, _, _ = dist_seg_seg_3d(list(ea0), list(ea1), list(eb0), list(eb1))
            if d < best:
                best = d
    return best


def aabb_dist_sq(
    b1: tuple[float, float, float, float, float, float],
    b2: tuple[float, float, float, float, float, float],
) -> float:
    """Squared minimum distance between two 3D AABBs `(minx, miny, minz, maxx, maxy, maxz)`."""
    dx = max(0.0, b1[0] - b2[3], b2[0] - b1[3])
    dy = max(0.0, b1[1] - b2[4], b2[1] - b1[4])
    dz = max(0.0, b1[2] - b2[5], b2[2] - b1[5])
    return dx * dx + dy * dy + dz * dz


def signed_dist_inside_round_rect(
    x: float, y: float, size: list[float], corners_tr_tl_bl_br: list[float]
) -> float:
    """
    Minimum distance from (x, y) inside an asymmetric rounded rectangle to its outer boundary.
    BOSL2 corner order: [TR (+X,+Y), TL (-X,+Y), BL (-X,-Y), BR (+X,-Y)].
    Positive = inside by that many mm; negative = outside!
    """
    hx, hy = size[0] / 2.0, size[1] / 2.0
    if x >= 0 and y >= 0:
        r = corners_tr_tl_bl_br[0]
    elif x < 0 and y >= 0:
        r = corners_tr_tl_bl_br[1]
    elif x < 0 and y < 0:
        r = corners_tr_tl_bl_br[2]
    else:
        r = corners_tr_tl_bl_br[3]

    r = min(r, hx - 0.1, hy - 0.1)
    ax, ay = abs(x), abs(y)
    cx, cy = hx - r, hy - r
    if ax > cx and ay > cy:
        # In the rounded corner quadrant
        return r - math.hypot(ax - cx, ay - cy)
    return min(hx - ax, hy - ay)


def audit_binary_stl(stl_path: Path) -> dict[str, Any]:
    """
    Topological & slicer-separation check on compiled OpenSCAD binary STL:
      - Verifies every edge is shared by exact 2 triangles (100% watertight manifold).
      - Counts disconnected vertex components (expects exact 2: Body + Hatch).
      - Computes signed volume of each shell and minimum 3D gap between Body and Hatch.
    """
    raw = stl_path.read_bytes()
    if len(raw) < 84:
        raise RuntimeError(f"STL file too small ({len(raw)} bytes)")
    n_tris = struct.unpack_from("<I", raw, 80)[0]
    if n_tris == 0:
        raise RuntimeError(f"Binary STL contains zero triangles: {stl_path.name}")
    expected_len = 84 + n_tris * 50
    if len(raw) != expected_len:
        raise RuntimeError(f"Corrupt binary STL length ({len(raw)} != {expected_len})")

    verts: dict[tuple[float, float, float], int] = {}
    tris: list[tuple[int, int, int]] = []
    directed_edges: collections.Counter[tuple[int, int]] = collections.Counter()
    undirected_edges: collections.Counter[tuple[int, int]] = collections.Counter()
    adj: dict[int, set[int]] = collections.defaultdict(set)

    offset = 84
    for _ in range(n_tris):
        vals = struct.unpack_from("<12fH", raw, offset)
        offset += 50
        p0 = (round(vals[3], 4), round(vals[4], 4), round(vals[5], 4))
        p1 = (round(vals[6], 4), round(vals[7], 4), round(vals[8], 4))
        p2 = (round(vals[9], 4), round(vals[10], 4), round(vals[11], 4))
        i0 = verts.setdefault(p0, len(verts))
        i1 = verts.setdefault(p1, len(verts))
        i2 = verts.setdefault(p2, len(verts))
        tris.append((i0, i1, i2))
        for a, b in ((i0, i1), (i1, i2), (i2, i0)):
            directed_edges[(a, b)] += 1
            undirected_edges[(min(a, b), max(a, b))] += 1
            adj[a].add(b)
            adj[b].add(a)

    non_manifold_edges = sum(1 for c in undirected_edges.values() if c != 2)
    winding_errors = sum(
        1 for (a, b), c in directed_edges.items() if c != 1 or directed_edges[(b, a)] != 1
    )

    # Connected components
    seen: set[int] = set()
    comps: list[list[int]] = []
    vert_to_comp: dict[int, int] = {}
    for v in range(len(verts)):
        if v not in seen:
            cid = len(comps)
            q = collections.deque([v])
            seen.add(v)
            comp = []
            while q:
                u = q.popleft()
                comp.append(u)
                vert_to_comp[u] = cid
                for w in adj[u]:
                    if w not in seen:
                        seen.add(w)
                        q.append(w)
            comps.append(comp)

    inv_verts = [None] * len(verts)
    for pt, idx in verts.items():
        inv_verts[idx] = pt

    comp_volumes_cm3 = [0.0] * len(comps)
    for i0, i1, i2 in tris:
        cid = vert_to_comp[i0]
        x0, y0, z0 = inv_verts[i0]  # type: ignore[misc]
        x1, y1, z1 = inv_verts[i1]  # type: ignore[misc]
        x2, y2, z2 = inv_verts[i2]  # type: ignore[misc]
        vol6 = (
            x0 * (y1 * z2 - y2 * z1)
            - y0 * (x1 * z2 - x2 * z1)
            + z0 * (x1 * y2 - x2 * y1)
        )
        comp_volumes_cm3[cid] += vol6 / 6000.0  # mm^3 -> cm^3

    # Sort shells largest-first
    order = sorted(range(len(comps)), key=lambda k: len(comps[k]), reverse=True)
    sorted_counts = [len(comps[k]) for k in order]
    sorted_vols = [comp_volumes_cm3[k] for k in order]

    min_shell_gap = None
    if len(order) >= 2:
        body_cid, hatch_cid = order[0], order[1]

        def tri_record(i0: int, i1: int, i2: int) -> tuple[
            tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]],
            tuple[float, float, float, float, float, float],
        ]:
            p0 = inv_verts[i0]  # type: ignore[assignment]
            p1 = inv_verts[i1]  # type: ignore[assignment]
            p2 = inv_verts[i2]  # type: ignore[assignment]
            bb = (
                min(p0[0], p1[0], p2[0]),
                min(p0[1], p1[1], p2[1]),
                min(p0[2], p1[2], p2[2]),
                max(p0[0], p1[0], p2[0]),
                max(p0[1], p1[1], p2[1]),
                max(p0[2], p1[2], p2[2]),
            )
            return (p0, p1, p2), bb

        body_tris = [tri_record(i0, i1, i2) for i0, i1, i2 in tris if vert_to_comp[i0] == body_cid]
        hatch_tris = [tri_record(i0, i1, i2) for i0, i1, i2 in tris if vert_to_comp[i0] == hatch_cid]

        # Hatch overall AABB for fast triangle-level prefiltering
        hatch_bb = (
            min(bb[0] for _, bb in hatch_tris),
            min(bb[1] for _, bb in hatch_tris),
            min(bb[2] for _, bb in hatch_tris),
            max(bb[3] for _, bb in hatch_tris),
            max(bb[4] for _, bb in hatch_tris),
            max(bb[5] for _, bb in hatch_tris),
        )
        # Filter body triangles whose AABB is within 3.0 mm of hatch AABB (fallback to all if none)
        prefilter_margin_sq = 3.0 * 3.0
        near_body_tris = [
            rec for rec in body_tris if aabb_dist_sq(rec[1], hatch_bb) <= prefilter_margin_sq
        ]
        if not near_body_tris:
            near_body_tris = body_tris

        # Seed upper bound with a quick vertex-to-vertex pass so AABB pruning is immediately tight
        best_sq = float("inf")
        hatch_pts = [inv_verts[i] for i in comps[hatch_cid]]
        near_body_pts = {p for tri, _ in near_body_tris for p in tri}
        for q in hatch_pts:
            for p in near_body_pts:
                dx = p[0] - q[0]  # type: ignore[index]
                dy = p[1] - q[1]  # type: ignore[index]
                dz = p[2] - q[2]  # type: ignore[index]
                d2 = dx * dx + dy * dy + dz * dz
                if d2 < best_sq:
                    best_sq = d2
        best = math.sqrt(best_sq)

        # Sort near_body_tris by distance to hatch AABB so tighter bounds are found early
        near_body_tris.sort(key=lambda rec: aabb_dist_sq(rec[1], hatch_bb))

        for tri_h, bb_h in hatch_tris:
            if aabb_dist_sq(bb_h, hatch_bb) > best_sq:
                continue
            for tri_b, bb_b in near_body_tris:
                if aabb_dist_sq(bb_h, bb_b) >= best_sq:
                    continue
                d = dist_tri_tri_3d(tri_h, tri_b)
                if d < best:
                    best = d
                    best_sq = d * d
                    if best <= 0.0:
                        break
            if best <= 0.0:
                break
        min_shell_gap = best

    return {
        "triangles": n_tris,
        "vertices": len(verts),
        "non_manifold_edges": non_manifold_edges,
        "winding_errors": winding_errors,
        "shell_count": len(comps),
        "shell_vertex_counts": sorted_counts,
        "shell_volumes_cm3": sorted_vols,
        "min_body_hatch_gap_mm": min_shell_gap,
    }


def evaluate_maze_config(
    cfg: dict[str, Any],
    stl_audits: list[tuple[str, dict[str, Any]]] | None = None,
    stl_errors: list[str] | None = None,
) -> tuple[bool, str]:
    failures: list[str] = []
    notes: list[str] = []

    total_h = float(cfg["total_h"])
    maze_h = float(cfg["maze_h"])
    top_size = [float(x) for x in cfg["top_size"]]
    bot_size = [float(x) for x in cfg["bot_size"]]
    top_rnd = [float(x) for x in cfg["top_rounding"]]
    bot_rnd = [float(x) for x in cfg["bot_rounding"]]
    tube_d = float(cfg["maze_tube_d"])
    plenum_d = float(cfg["plenum_d"])
    stub_d = float(cfg["stub_tube_d"])
    channels: list[list[list[float]]] = cfg["maze_channels"]
    stub: list[list[float]] = cfg["maze_qwave_stub"]
    raw_bellies: list[Any] = cfg.get("maze_expansion_bellies", [])

    # Parse expansion bellies: [channel_idx, pos, d, len_scale, rot_vec]
    bellies: list[tuple[int, list[float], float, float, list[list[float]]]] = []
    for entry in raw_bellies:
        ch_idx = int(entry[0])
        pos = [float(x) for x in entry[1]]
        b_d = float(entry[2])
        b_ls = float(entry[3])
        b_rot = [float(x) for x in entry[4]]
        bellies.append((ch_idx, pos, b_d, b_ls, rot_matrix_xyz(b_rot)))

    names = ["Ch0 (Red)", "Ch1 (Amber)", "Ch2 (Green)", "Ch3 (Blue)"]
    all_paths: list[tuple[str, list[list[float]], float, bool]] = [
        (names[i] if i < len(names) else f"Ch{i}", channels[i], tube_d, True)
        for i in range(len(channels))
    ] + [("Stub (Purple)", stub, stub_d, False)]

    # 1. Orientation-dependent airflow cross-section:
    # For each channel, compute the minimum perpendicular cross-section across all its segments
    # using the exact `teardrop_node` geometry, then sum channel bottlenecks.
    ch_min_areas: list[float] = []
    for ch_pts in channels:
        seg_areas = [
            teardrop_segment_area(tube_d, ch_pts[k], ch_pts[k + 1])
            for k in range(len(ch_pts) - 1)
        ]
        ch_min_areas.append(min(seg_areas) if seg_areas else 0.0)
    total_area = sum(ch_min_areas)
    plenum_area = math.pi * (plenum_d / 2.0) ** 2
    if total_area < MIN_TOTAL_FLOW_AREA_MM2:
        failures.append(
            f"Total channel area {total_area:.1f} mm^2 < {MIN_TOTAL_FLOW_AREA_MM2:.1f} mm^2"
        )
    notes.append(
        f"Airflow cross-section: {len(channels)}x teardrop Ø{tube_d:.1f} mm bottleneck = {total_area:.1f} mm^2 "
        f"(plenum Ø{plenum_d:.1f} mm = {plenum_area:.1f} mm^2, ratio {total_area / plenum_area:.2f}x)"
    )

    # 2. Monotonic drainage, full-geometry line-of-sight, floor/base/outer-wall bounds
    lengths_mm: list[float] = []
    min_floor_gap = 999.0
    min_base_gap = 999.0
    min_outer_wall = 999.0

    for label, pts, d, is_main in all_paths:
        r = d / 2.0
        L = polyline_length(pts)
        if is_main:
            lengths_mm.append(L)
            # Monotonic downhill check
            for k in range(len(pts) - 1):
                if pts[k][2] <= pts[k + 1][2]:
                    failures.append(
                        f"{label} segment {k}->{k+1} does not drain downhill "
                        f"(Z {pts[k][2]:.2f} -> {pts[k+1][2]:.2f} mm)"
                    )
        else:
            # Quarter-wave blind stub must slope strictly UPWARD toward blind tip so water drains out!
            for k in range(len(pts) - 1):
                if pts[k][2] >= pts[k + 1][2]:
                    failures.append(
                        f"{label} segment {k}->{k+1} does not drain downward toward plenum "
                        f"(Z {pts[k][2]:.2f} -> {pts[k+1][2]:.2f} mm)"
                    )

        # Sample points along every segment for outer shell, cavity floor, and base bounds
        for s in range(len(pts) - 1):
            for step in range(21):
                u = step / 20.0
                px = pts[s][0] + u * (pts[s + 1][0] - pts[s][0])
                py = pts[s][1] + u * (pts[s + 1][1] - pts[s][1])
                pz = pts[s][2] + u * (pts[s + 1][2] - pts[s][2])
                pt = [px, py, pz]

                # Cavity floor gap (outside top intake plenum junction)
                if not (is_main and tube_intersects_top_plenum(pt, r, plenum_d, maze_h)):
                    roof_z = pz + 1.4142 * r
                    min_floor_gap = min(min_floor_gap, maze_h - roof_z)

                # Bottom base gap (outside bottom exit plenum junction)
                if not tube_intersects_bot_plenum(pt, r, plenum_d):
                    bot_z = pz - r
                    min_base_gap = min(min_base_gap, bot_z)

                # Tapered outer matchbox shell wall thickness
                t = max(0.0, min(1.0, pz / total_h))
                sz = [
                    bot_size[0] + t * (top_size[0] - bot_size[0]),
                    bot_size[1] + t * (top_size[1] - bot_size[1]),
                ]
                rnd = [bot_rnd[m] + t * (top_rnd[m] - bot_rnd[m]) for m in range(4)]
                shell_margin = signed_dist_inside_round_rect(px, py, sz, rnd) - r
                min_outer_wall = min(min_outer_wall, shell_margin)

    # Include expansion bellies in drainage, cavity floor, bottom base, and outer shell checks
    for b_ch, pos, b_d, b_ls, b_rm in bellies:
        low_pt = belly_lowest_point(pos, b_d, b_ls, b_rm)
        drains_cleanly = dist_to_bot_plenum(low_pt, plenum_d) <= 1e-6
        if not drains_cleanly and 0 <= b_ch < len(channels):
            ch_pts = channels[b_ch]
            drains_cleanly = any(
                point_in_teardrop_segment(low_pt, ch_pts[s], ch_pts[s + 1], tube_d / 2.0)
                for s in range(len(ch_pts) - 1)
            )
        if not drains_cleanly:
            ch_label = names[b_ch] if b_ch < len(names) else f"Ch{b_ch}"
            failures.append(
                f"{ch_label} expansion belly forms a condensate trap at "
                f"({low_pt[0]:.2f}, {low_pt[1]:.2f}, {low_pt[2]:.2f}) mm below and outside its tube sweep"
            )
        top_z = pos[2] + belly_support(b_d, b_ls, b_rm, 0.0, 0.0, 1.0)
        bot_z = pos[2] - belly_support(b_d, b_ls, b_rm, 0.0, 0.0, -1.0)
        min_floor_gap = min(min_floor_gap, maze_h - top_z)
        min_base_gap = min(min_base_gap, bot_z)
        for spt in belly_surface_points(pos, b_d, b_ls, b_rm):
            t = max(0.0, min(1.0, spt[2] / total_h))
            sz = [
                bot_size[0] + t * (top_size[0] - bot_size[0]),
                bot_size[1] + t * (top_size[1] - bot_size[1]),
            ]
            rnd = [bot_rnd[m] + t * (top_rnd[m] - bot_rnd[m]) for m in range(4)]
            min_outer_wall = min(min_outer_wall, signed_dist_inside_round_rect(spt[0], spt[1], sz, rnd))

    # Full-geometry acoustic line-of-sight check across plenums + channels + bellies + stub
    has_los, los_detail = has_straight_through_line_of_sight(all_paths, bellies, plenum_d, maze_h)
    if has_los:
        failures.append(f"Straight-through acoustic line-of-sight detected along {los_detail}")

    if min_floor_gap < MIN_CAVITY_FLOOR_GAP_MM:
        failures.append(
            f"Pipe roof-to-cavity-floor thickness {min_floor_gap:.2f} mm < {MIN_CAVITY_FLOOR_GAP_MM:.2f} mm"
        )
    if min_base_gap < MIN_BOTTOM_BASE_GAP_MM:
        failures.append(
            f"Pipe-to-bottom-base thickness {min_base_gap:.2f} mm < {MIN_BOTTOM_BASE_GAP_MM:.2f} mm"
        )
    if min_outer_wall < MIN_OUTER_SHELL_WALL_MM:
        failures.append(
            f"Pipe-to-outer-shell wall {min_outer_wall:.2f} mm < {MIN_OUTER_SHELL_WALL_MM:.2f} mm"
        )

    # 3. Self-intersection & Cross-channel / Stub / Belly / USB-shaft 3D solid wall checks
    min_self_wall = 999.0
    worst_self = ""
    for label, pts, d, _ in all_paths:
        r = d / 2.0
        for i in range(len(pts) - 1):
            for j in range(i + 2, len(pts) - 1):
                _, pa, pb = dist_seg_seg_3d(pts[i], pts[i + 1], pts[j], pts[j + 1])
                gap = teardrop_wall_gap(pa, r, pb, r)
                if gap < min_self_wall:
                    min_self_wall = gap
                    worst_self = f"{label} seg {i} vs {j}"
                if gap < MIN_SELF_WALL_MM:
                    failures.append(
                        f"Self-clearance too thin on {label} (seg {i} vs {j}): {gap:.2f} mm < {MIN_SELF_WALL_MM:.2f} mm"
                    )

    # Pre-sample each path's segments, clipping ONLY points physically inside that path's connected plenum(s)
    sampled_paths: list[list[tuple[int, list[float]]]] = []
    for _, pts, d, is_main in all_paths:
        r = d / 2.0
        path_samples: list[tuple[int, list[float]]] = []
        for s in range(len(pts) - 1):
            seg_len = math.dist(pts[s], pts[s + 1])
            n_sub = max(20, int(math.ceil(seg_len / 0.5)))
            for k in range(n_sub + 1):
                u = k / n_sub
                pt = [pts[s][m] + u * (pts[s + 1][m] - pts[s][m]) for m in range(3)]
                if tube_intersects_bot_plenum(pt, r, plenum_d):
                    continue
                if is_main and tube_intersects_top_plenum(pt, r, plenum_d, maze_h):
                    continue
                path_samples.append((s, pt))
        sampled_paths.append(path_samples)

    # Verify the blind stub (which connects ONLY to the bottom plenum) keeps full clearance from the top plenum
    min_stub_top_plenum = 999.0
    r_stub = stub_d / 2.0
    for _, pt in sampled_paths[-1]:
        d_top = min(
            dist_to_top_plenum(pt, plenum_d, maze_h) - r_stub,
            dist_to_top_plenum([pt[0], pt[1], pt[2] + 0.4142 * r_stub], plenum_d, maze_h) - r_stub,
            dist_to_top_plenum([pt[0], pt[1], pt[2] + 1.4142 * r_stub], plenum_d, maze_h) - 0.25,
        )
        if d_top < min_stub_top_plenum:
            min_stub_top_plenum = d_top
    if min_stub_top_plenum < MIN_CROSS_CHANNEL_WALL_MM:
        failures.append(
            f"Solid wall between Stub (Purple) and top intake plenum is "
            f"{min_stub_top_plenum:.2f} mm < {MIN_CROSS_CHANNEL_WALL_MM:.2f} mm"
        )

    # Pairwise clearances across all paths + their expansion bellies
    pair_clearances: list[tuple[str, str, float, str]] = []
    for idx1 in range(len(all_paths)):
        for idx2 in range(idx1 + 1, len(all_paths)):
            n1, _, d1, _ = all_paths[idx1]
            n2, _, d2, _ = all_paths[idx2]
            r1, r2 = d1 / 2.0, d2 / 2.0
            min_gap = 999.0
            where = ""
            # Tube-to-tube (clipped strictly outside shared plenums)
            for s1, pa in sampled_paths[idx1]:
                for s2, pb in sampled_paths[idx2]:
                    gap = teardrop_wall_gap(pa, r1, pb, r2)
                    if gap < min_gap:
                        min_gap = gap
                        where = f"seg {s1} vs {s2}"
            # Belly on idx1 vs tube on idx2
            for b_ch, pos, b_d, b_ls, b_rm in bellies:
                if b_ch == idx1:
                    for s2, pb in sampled_paths[idx2]:
                        gap = belly_to_teardrop_gap(pos, b_d, b_ls, b_rm, pb, r2)
                        if gap < min_gap:
                            min_gap = gap
                            where = f"belly vs seg {s2}"
                elif b_ch == idx2:
                    for s1, pa in sampled_paths[idx1]:
                        gap = belly_to_teardrop_gap(pos, b_d, b_ls, b_rm, pa, r1)
                        if gap < min_gap:
                            min_gap = gap
                            where = f"seg {s1} vs belly"
            # Belly on idx1 vs belly on idx2
            for b1 in bellies:
                if b1[0] != idx1:
                    continue
                for b2 in bellies:
                    if b2[0] != idx2:
                        continue
                    gap = belly_to_belly_gap(b1, b2)
                    if gap < min_gap:
                        min_gap = gap
                        where = "belly vs belly"

            pair_clearances.append((n1, n2, min_gap, where))
            if min_gap < MIN_CROSS_CHANNEL_WALL_MM:
                failures.append(
                    f"Solid wall between {n1} and {n2} ({where}) is {min_gap:.2f} mm < {MIN_CROSS_CHANNEL_WALL_MM:.2f} mm"
                )

    # USB-C vertical shaft clearance (tubes + expansion bellies)
    usb_x = float(cfg["xiao_center_x"])
    usb_hw = float(cfg["usb_shaft_w"]) / 2.0
    usb_hd = float(cfg["usb_shaft_d"]) / 2.0
    hatch_t = float(cfg["hatch_lid_t"])
    min_usb_wall = 999.0
    worst_usb_ch = ""
    for label, pts, d, _ in all_paths:
        r = d / 2.0
        for s in range(len(pts) - 1):
            for k in range(31):
                u = k / 30.0
                pt = [pts[s][m] + u * (pts[s + 1][m] - pts[s][m]) for m in range(3)]
                wy = 0.5 * (bot_size[1] + (top_size[1] - bot_size[1]) * (pt[2] / total_h))
                usb_yc = wy - (hatch_t + 3.2)
                dx = max(0.0, abs(pt[0] - usb_x) - usb_hw)
                dy = max(0.0, abs(pt[1] - usb_yc) - usb_hd)
                gap = math.hypot(dx, dy) - r
                if gap < min_usb_wall:
                    min_usb_wall = gap
                    worst_usb_ch = label
    for b_ch, pos, b_d, b_ls, b_rm in bellies:
        b_label = f"{names[b_ch] if b_ch < len(names) else f'Ch{b_ch}'} belly"
        for spt in belly_surface_points(pos, b_d, b_ls, b_rm):
            wy = 0.5 * (bot_size[1] + (top_size[1] - bot_size[1]) * (spt[2] / total_h))
            usb_yc = wy - (hatch_t + 3.2)
            dx = max(0.0, abs(spt[0] - usb_x) - usb_hw)
            dy = max(0.0, abs(spt[1] - usb_yc) - usb_hd)
            gap = math.hypot(dx, dy)
            if gap < min_usb_wall:
                min_usb_wall = gap
                worst_usb_ch = b_label
    if min_usb_wall < MIN_USB_SHAFT_WALL_MM:
        failures.append(
            f"USB-C vertical shaft wall to {worst_usb_ch} is {min_usb_wall:.2f} mm < {MIN_USB_SHAFT_WALL_MM:.2f} mm"
        )

    # 4. Acoustic Tuning & Herschel-Quincke Destructive-Interference Checks
    stub_len = polyline_length(stub)
    stub_notch_hz = SPEED_OF_SOUND_MM_S / (4.0 * stub_len) if stub_len > 1e-6 else 0.0
    if not (QWAVE_TARGET_MIN_HZ <= stub_notch_hz <= QWAVE_TARGET_MAX_HZ):
        failures.append(
            f"Quarter-wave stub notch {stub_notch_hz:.0f} Hz (L={stub_len:.1f} mm) outside "
            f"[{QWAVE_TARGET_MIN_HZ:.0f}, {QWAVE_TARGET_MAX_HZ:.0f}] Hz ear-sensitivity band"
        )

    deltas: list[tuple[str, float, float]] = []
    for i in range(len(lengths_mm)):
        for j in range(i + 1, len(lengths_mm)):
            dl = abs(lengths_mm[j] - lengths_mm[i])
            f0 = SPEED_OF_SOUND_MM_S / (2.0 * dl) if dl > 1e-6 else 999999.0
            deltas.append((f"Ch{i}-Ch{j}", dl, f0))
            if dl < MIN_PAIRWISE_DELTA_L_MM:
                failures.append(
                    f"Channels {i} and {j} have nearly identical lengths (ΔL={dl:.1f} mm < {MIN_PAIRWISE_DELTA_L_MM:.1f} mm)"
                )

    max_dl = max((dl for _, dl, _ in deltas), default=0.0)
    if max_dl < MIN_MAX_DELTA_L_MM:
        failures.append(
            f"Max path stagger ΔL_max={max_dl:.1f} mm < {MIN_MAX_DELTA_L_MM:.1f} mm (low-frequency reach too high)"
        )

    # Collect all active attenuation notches (primary + 3rd/5th harmonics + quarter-wave stub)
    all_notches_hz = [stub_notch_hz]
    for _, dl, f0 in deltas:
        if dl <= 1e-6:
            continue
        all_notches_hz.extend([f0, 3.0 * f0, 5.0 * f0])
    all_notches_hz.sort()

    # Verify anti-comb-filtering: every full-wave pass-band (c / ΔL) in [2000, 6000] Hz
    # must have another pair's cancellation notch within +/- 25% in frequency!
    for pair_name, dl, _ in deltas:
        if dl <= 1e-6:
            continue
        f_pass = SPEED_OF_SOUND_MM_S / dl
        if 2000.0 <= f_pass <= 6000.0:
            nearest_notch = min(all_notches_hz, key=lambda fn: abs(fn - f_pass))
            rel_err = abs(nearest_notch - f_pass) / f_pass
            if rel_err > 0.25:
                failures.append(
                    f"Uncovered comb pass-band on {pair_name} at {f_pass:.0f} Hz "
                    f"(nearest notch {nearest_notch:.0f} Hz is {rel_err*100:.1f}% away)"
                )

    # 5. Full Manifold Binary STL Audit results
    if stl_errors:
        failures.extend(stl_errors)
    for label, stl_stats in stl_audits or []:
        prefix = f"[{label}] " if stl_audits and len(stl_audits) > 1 else ""
        if stl_stats["non_manifold_edges"] != 0 or stl_stats["winding_errors"] != 0:
            failures.append(
                f"{prefix}Mesh is not watertight manifold: {stl_stats['non_manifold_edges']} non-manifold edges, "
                f"{stl_stats['winding_errors']} winding errors"
            )
        if stl_stats["shell_count"] != 2:
            failures.append(
                f"{prefix}Expected exact 2 disconnected shells (Body + Hatch), found {stl_stats['shell_count']} "
                f"(vertices per shell: {stl_stats['shell_vertex_counts']})"
            )
        gap = stl_stats["min_body_hatch_gap_mm"]
        if gap is not None and gap < MIN_HATCH_SLICER_GAP_MM:
            failures.append(
                f"{prefix}Body-to-Hatch slicer separation gap {gap:.3f} mm < {MIN_HATCH_SLICER_GAP_MM:.3f} mm"
            )

    # --- Build Human & Markdown Summary Report ---
    lines: list[str] = []
    status_badge = "PASS" if not failures else "FAIL"
    lines.append(f"## Stenoask Hardware & Acoustic Maze Check: **{status_badge}**\n")
    lines.append(f"- {notes[0]}")
    lines.append(
        f"- **Channel lengths:** "
        + ", ".join(
            f"`{names[i] if i < len(names) else f'Ch{i}'} = {lengths_mm[i]:.1f} mm`"
            for i in range(len(lengths_mm))
        )
        + f", `Stub = {stub_len:.1f} mm` (`{stub_notch_hz:.0f} Hz` quarter-wave notch)"
    )
    lines.append(
        f"- **Herschel-Quincke primary notches:** "
        + ", ".join(
            f"`{p}: Δ{dl:.1f} mm → {f0:.0f} Hz`" if dl > 1e-6 else f"`{p}: Δ0.0 mm → ∞ Hz`"
            for p, dl, f0 in sorted(deltas, key=lambda x: x[2])
        )
    )
    lines.append(
        f"- **Boundary walls:** cavity floor `{min_floor_gap:.2f} mm` (min `{MIN_CAVITY_FLOOR_GAP_MM}`), "
        f"bottom base `{min_base_gap:.2f} mm` (min `{MIN_BOTTOM_BASE_GAP_MM}`), "
        f"outer shell `{min_outer_wall:.2f} mm` (min `{MIN_OUTER_SHELL_WALL_MM}`), "
        f"USB-C shaft `{min_usb_wall:.2f} mm` to {worst_usb_ch} (min `{MIN_USB_SHAFT_WALL_MM}`), "
        f"stub-to-top-plenum `{min_stub_top_plenum:.2f} mm` (min `{MIN_CROSS_CHANNEL_WALL_MM}`), "
        f"self-wall `{min_self_wall:.2f} mm` on {worst_self} (min `{MIN_SELF_WALL_MM}`)"
    )
    lines.append("\n### Pairwise Tube-to-Tube Solid Wall Clearances\n")
    lines.append("| Path A | Path B | Closest Features | Min Solid Wall (mm) | Threshold (mm) | Status |")
    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: |")
    for n1, n2, gap, where in sorted(pair_clearances, key=lambda x: x[2]):
        ok = "OK" if gap >= MIN_CROSS_CHANNEL_WALL_MM else "**FAIL**"
        lines.append(f"| {n1} | {n2} | `{where}` | `{gap:.2f}` | `>= {MIN_CROSS_CHANNEL_WALL_MM:.2f}` | {ok} |")

    if stl_audits:
        lines.append("\n### Manifold F6 Binary-STL Mesh Audit\n")
        for label, stl_stats in stl_audits:
            if len(stl_audits) > 1:
                lines.append(f"#### `{label}`\n")
            body_vol = stl_stats["shell_volumes_cm3"][0] if stl_stats["shell_volumes_cm3"] else 0.0
            hatch_vol = stl_stats["shell_volumes_cm3"][1] if len(stl_stats["shell_volumes_cm3"]) > 1 else 0.0
            # Estimate PETG weight (~1.27 g/cm^3; typical 4-5 perimeters + 20% gyroid averages ~55% effective solid density)
            est_petg_g = (body_vol + hatch_vol) * 1.27 * 0.55
            est_solid_g = (body_vol + hatch_vol) * 1.27
            lines.append(
                f"- **Topology:** `{stl_stats['triangles']}` triangles, `{stl_stats['vertices']}` vertices, "
                f"`{stl_stats['non_manifold_edges']}` non-manifold edges, `{stl_stats['shell_count']}` shells "
                f"(`{stl_stats['shell_vertex_counts']}` vertices)"
            )
            gap = stl_stats["min_body_hatch_gap_mm"]
            gap_str = f"`{gap:.3f} mm`" if gap is not None else "`N/A` (fewer than 2 shells)"
            lines.append(
                f"- **Slicer Body-to-Hatch separation:** {gap_str} "
                f"(min `{MIN_HATCH_SLICER_GAP_MM:.2f} mm`)"
            )
            lines.append(
                f"- **Enclosed plastic volume:** `{body_vol:.1f} cm³` body + `{hatch_vol:.1f} cm³` hatch "
                f"(~`{est_petg_g:.0f} g` printed w/ perimeters+20% infill, `{est_solid_g:.0f} g` at 100% solid)"
            )

    if failures:
        lines.append("\n### Failures\n")
        for f in failures:
            lines.append(f"- ❌ {f}")

    report = "\n".join(lines) + "\n"
    return (len(failures) == 0), report


def run_checks(
    openscad_bin: str,
    hardware_dir: Path,
    skip_stl: bool = False,
    stl_paths: list[Path] | None = None,
) -> tuple[bool, str]:
    cfg = probe_scad_parameters(openscad_bin, hardware_dir)
    stl_audits: list[tuple[str, dict[str, Any]]] = []
    stl_errors: list[str] = []
    if not skip_stl:
        if stl_paths:
            for stl_path in stl_paths:
                if not stl_path.is_file():
                    stl_errors.append(f"Pre-rendered STL file not found: {stl_path}")
                    continue
                try:
                    stl_audits.append((stl_path.name, audit_binary_stl(stl_path)))
                except RuntimeError as exc:
                    stl_errors.append(f"[{stl_path.name}] {exc}")
        else:
            with tempfile.TemporaryDirectory() as tmp:
                stl_out = Path(tmp) / "stenoask_audit.stl"
                scad_main = hardware_dir / "stenoask.scad"
                proc = subprocess.run(
                    [
                        openscad_bin,
                        "--backend=Manifold",
                        "--export-format=binstl",
                        "-o",
                        str(stl_out),
                        str(scad_main),
                    ],
                    env=build_openscad_env(hardware_dir),
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if proc.returncode != 0 or not stl_out.exists():
                    stl_errors.append(
                        f"OpenSCAD Manifold STL build failed (exit {proc.returncode}):\n"
                        f"{(proc.stdout or '')}\n{(proc.stderr or '')}"
                    )
                else:
                    try:
                        stl_audits.append((stl_out.name, audit_binary_stl(stl_out)))
                    except RuntimeError as exc:
                        stl_errors.append(str(exc))

    return evaluate_maze_config(cfg, stl_audits=stl_audits, stl_errors=stl_errors)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Stenoask CAD & acoustic breath maze.")
    parser.add_argument(
        "--hardware-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Path to enclosure/ directory containing stenoask.scad",
    )
    parser.add_argument("--openscad", type=str, default=None, help="Path to OpenSCAD CLI binary")
    parser.add_argument("--skip-stl", action="store_true", help="Skip full binary STL mesh compile")
    parser.add_argument(
        "--stl",
        dest="stl_paths",
        action="append",
        type=Path,
        default=None,
        help="Pre-rendered binary STL file to audit instead of compiling a temporary STL (repeatable)",
    )
    args = parser.parse_args()

    openscad_bin = find_openscad(args.openscad)
    if not openscad_bin:
        print("ERROR: OpenSCAD CLI binary not found (set --openscad or OPENSCAD_BIN).", file=sys.stderr)
        return 2

    ok, report = run_checks(
        openscad_bin,
        args.hardware_dir.resolve(),
        skip_stl=args.skip_stl,
        stl_paths=args.stl_paths,
    )
    print(report)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as sf:
            sf.write(report)

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
