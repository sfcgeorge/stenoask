#!/usr/bin/env python3
"""
Stenoask Hardware & Acoustic Breath-Maze Verification Suite.

Validates `hardware/*.scad` against geometric, printability, acoustic-tuning,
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
             "\\"maze_qwave_stub\\":", maze_qwave_stub,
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


def teardrop_wall_gap(pt_a: list[float], r_a: float, pt_b: list[float], r_b: float) -> float:
    """
    Conservative solid-wall clearance between two 45-degree Z-teardrop tubes.
    A teardrop node has radius `r` horizontally/downward, and a 45-deg conical hat
    reaching `r * sqrt(2)` upward (+Z). When one tube sits directly below another,
    its pointed roof reaches `r * (sqrt(2) - 1) ~= 0.414 * r` higher than a sphere.
    """
    center_dist = math.dist(pt_a, pt_b)
    if center_dist < 1e-9:
        return -(r_a + r_b)
    dz = pt_b[2] - pt_a[2]  # positive if B is above A (A's pointed roof points toward B!)
    dx_dy = math.hypot(pt_b[0] - pt_a[0], pt_b[1] - pt_a[1])
    # Effective directional radius toward the other tube
    def eff_r(r: float, upward_cos: float) -> float:
        # Teardrop apex only protrudes for upward angles > 45 deg (cos_z > sin(45) = 0.7071)
        if upward_cos <= 0.70710678:
            return r
        # Smooth conservative upper bound from r at 45 deg up to r*sqrt(2) at 90 deg (+Z)
        t = (upward_cos - 0.70710678) / (1.0 - 0.70710678)
        return r * (1.0 + 0.41421356 * t)

    cos_a_to_b = dz / center_dist
    cos_b_to_a = -dz / center_dist
    _ = dx_dy
    return center_dist - eff_r(r_a, cos_a_to_b) - eff_r(r_b, cos_b_to_a)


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
        body_pts = [inv_verts[i] for i in comps[order[0]]]
        hatch_pts = [inv_verts[i] for i in comps[order[1]]]
        # Bounding-box prefilter around hatch for fast exact check
        hx0 = min(p[0] for p in hatch_pts) - 3.0  # type: ignore[index]
        hx1 = max(p[0] for p in hatch_pts) + 3.0  # type: ignore[index]
        hy0 = min(p[1] for p in hatch_pts) - 3.0  # type: ignore[index]
        hy1 = max(p[1] for p in hatch_pts) + 3.0  # type: ignore[index]
        hz0 = min(p[2] for p in hatch_pts) - 3.0  # type: ignore[index]
        hz1 = max(p[2] for p in hatch_pts) + 3.0  # type: ignore[index]
        near_body = [
            p
            for p in body_pts
            if hx0 <= p[0] <= hx1 and hy0 <= p[1] <= hy1 and hz0 <= p[2] <= hz1  # type: ignore[index]
        ]
        min_shell_gap = min(math.dist(p, q) for q in hatch_pts for p in near_body)  # type: ignore[arg-type]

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


def run_checks(openscad_bin: str, hardware_dir: Path, skip_stl: bool = False) -> tuple[bool, str]:
    failures: list[str] = []
    notes: list[str] = []

    cfg = probe_scad_parameters(openscad_bin, hardware_dir)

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

    names = ["Ch0 (Red)", "Ch1 (Amber)", "Ch2 (Green)", "Ch3 (Blue)"]
    all_paths: list[tuple[str, list[list[float]], float, bool]] = [
        (names[i], channels[i], tube_d, True) for i in range(len(channels))
    ] + [("Stub (Purple)", stub, stub_d, False)]

    # 1. Flow area & exact 45-deg teardrop cross-section area:
    # Bottom 270-deg circular sector (3/4 * pi * r^2) + top 90-deg tangent square of side r (1.0 * r^2)
    r_main = tube_d / 2.0
    single_teardrop_area = r_main * r_main * (0.75 * math.pi + 1.0)
    total_area = len(channels) * single_teardrop_area
    plenum_area = math.pi * (plenum_d / 2.0) ** 2
    if total_area < MIN_TOTAL_FLOW_AREA_MM2:
        failures.append(
            f"Total channel area {total_area:.1f} mm^2 < {MIN_TOTAL_FLOW_AREA_MM2:.1f} mm^2"
        )
    notes.append(
        f"Airflow cross-section: {len(channels)}x teardrop Ø{tube_d:.1f} mm = {total_area:.1f} mm^2 "
        f"(plenum Ø{plenum_d:.1f} mm = {plenum_area:.1f} mm^2, ratio {total_area / plenum_area:.2f}x)"
    )

    # 2. Monotonic drainage, line-of-sight, floor/base/outer-wall bounds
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
            # Line-of-sight deflection check
            max_radial = max(math.hypot(pt[0], pt[1]) for pt in pts)
            if max_radial < plenum_d:
                failures.append(
                    f"{label} lacks lateral chicane deflection (max radial {max_radial:.1f} < {plenum_d:.1f} mm)"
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
                rad_xy = math.hypot(px, py)

                # Cavity floor gap (outside central r < 8 mm vertical intake throat)
                if rad_xy > 8.0:
                    roof_z = pz + r * math.sqrt(2.0)
                    min_floor_gap = min(min_floor_gap, maze_h - roof_z)

                # Bottom base gap (outside central r < 8 mm bottom exit plenum)
                if rad_xy > 8.0:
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

    # 3. Self-intersection & Cross-channel / Stub / USB-shaft 3D solid wall checks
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

    pair_clearances: list[tuple[str, str, float, str]] = []
    for idx1 in range(len(all_paths)):
        for idx2 in range(idx1 + 1, len(all_paths)):
            n1, p1, d1, _ = all_paths[idx1]
            n2, p2, d2, _ = all_paths[idx2]
            min_gap = 999.0
            where = ""
            for s1 in range(len(p1) - 1):
                for s2 in range(len(p2) - 1):
                    _, pa, pb = dist_seg_seg_3d(p1[s1], p1[s1 + 1], p2[s2], p2[s2 + 1])
                    ra, rb = math.hypot(pa[0], pa[1]), math.hypot(pb[0], pb[1])
                    # Ignore shared central top/bottom plenum convergence zones (r < 10.5 mm)
                    if ra < 10.5 and rb < 10.5 and (
                        (pa[2] > 22.5 and pb[2] > 22.5) or (pa[2] < 13.5 and pb[2] < 13.5)
                    ):
                        continue
                    gap = teardrop_wall_gap(pa, d1 / 2.0, pb, d2 / 2.0)
                    if gap < min_gap:
                        min_gap = gap
                        where = f"seg {s1} vs {s2}"
            pair_clearances.append((n1, n2, min_gap, where))
            if min_gap < MIN_CROSS_CHANNEL_WALL_MM:
                failures.append(
                    f"Solid wall between {n1} and {n2} ({where}) is {min_gap:.2f} mm < {MIN_CROSS_CHANNEL_WALL_MM:.2f} mm"
                )

    # USB-C vertical shaft clearance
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
    if min_usb_wall < MIN_USB_SHAFT_WALL_MM:
        failures.append(
            f"USB-C vertical shaft wall to {worst_usb_ch} is {min_usb_wall:.2f} mm < {MIN_USB_SHAFT_WALL_MM:.2f} mm"
        )

    # 4. Acoustic Tuning & Herschel-Quincke Destructive-Interference Checks
    stub_len = polyline_length(stub)
    stub_notch_hz = SPEED_OF_SOUND_MM_S / (4.0 * stub_len)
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

    max_dl = max(dl for _, dl, _ in deltas)
    if max_dl < MIN_MAX_DELTA_L_MM:
        failures.append(
            f"Max path stagger ΔL_max={max_dl:.1f} mm < {MIN_MAX_DELTA_L_MM:.1f} mm (low-frequency reach too high)"
        )

    # Collect all active attenuation notches (primary + 3rd harmonic + quarter-wave stub)
    all_notches_hz = [stub_notch_hz]
    for _, _, f0 in deltas:
        all_notches_hz.extend([f0, 3.0 * f0, 5.0 * f0])
    all_notches_hz.sort()

    # Verify anti-comb-filtering: every full-wave pass-band (c / ΔL) in [2000, 6000] Hz
    # must have another pair's cancellation notch within +/- 25% in frequency!
    for pair_name, dl, _ in deltas:
        f_pass = SPEED_OF_SOUND_MM_S / dl
        if 2000.0 <= f_pass <= 6000.0:
            nearest_notch = min(all_notches_hz, key=lambda fn: abs(fn - f_pass))
            rel_err = abs(nearest_notch - f_pass) / f_pass
            if rel_err > 0.25:
                failures.append(
                    f"Uncovered comb pass-band on {pair_name} at {f_pass:.0f} Hz "
                    f"(nearest notch {nearest_notch:.0f} Hz is {rel_err*100:.1f}% away)"
                )

    # 5. Full Manifold Binary STL Audit
    stl_stats: dict[str, Any] | None = None
    if not skip_stl:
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
                failures.append(
                    f"OpenSCAD Manifold STL build failed (exit {proc.returncode}):\n"
                    f"{(proc.stdout or '')}\n{(proc.stderr or '')}"
                )
            else:
                stl_stats = audit_binary_stl(stl_out)
                if stl_stats["non_manifold_edges"] != 0 or stl_stats["winding_errors"] != 0:
                    failures.append(
                        f"Mesh is not watertight manifold: {stl_stats['non_manifold_edges']} non-manifold edges, "
                        f"{stl_stats['winding_errors']} winding errors"
                    )
                if stl_stats["shell_count"] != 2:
                    failures.append(
                        f"Expected exact 2 disconnected shells (Body + Hatch), found {stl_stats['shell_count']} "
                        f"(vertices per shell: {stl_stats['shell_vertex_counts']})"
                    )
                gap = stl_stats["min_body_hatch_gap_mm"]
                if gap is not None and gap < MIN_HATCH_SLICER_GAP_MM:
                    failures.append(
                        f"Body-to-Hatch slicer separation gap {gap:.3f} mm < {MIN_HATCH_SLICER_GAP_MM:.3f} mm"
                    )

    # --- Build Human & Markdown Summary Report ---
    lines: list[str] = []
    status_badge = "PASS" if not failures else "FAIL"
    lines.append(f"## Stenoask Hardware & Acoustic Maze Check: **{status_badge}**\n")
    lines.append(f"- {notes[0]}")
    lines.append(
        f"- **Channel lengths:** "
        + ", ".join(f"`{names[i]} = {lengths_mm[i]:.1f} mm`" for i in range(len(lengths_mm)))
        + f", `Stub = {stub_len:.1f} mm` (`{stub_notch_hz:.0f} Hz` quarter-wave notch)"
    )
    lines.append(
        f"- **Herschel-Quincke primary notches:** "
        + ", ".join(
            f"`{p}: Δ{dl:.1f} mm → {f0:.0f} Hz`"
            for p, dl, f0 in sorted(deltas, key=lambda x: x[2])
        )
    )
    lines.append(
        f"- **Boundary walls:** cavity floor `{min_floor_gap:.2f} mm` (min `{MIN_CAVITY_FLOOR_GAP_MM}`), "
        f"bottom base `{min_base_gap:.2f} mm` (min `{MIN_BOTTOM_BASE_GAP_MM}`), "
        f"outer shell `{min_outer_wall:.2f} mm` (min `{MIN_OUTER_SHELL_WALL_MM}`), "
        f"USB-C shaft `{min_usb_wall:.2f} mm` to {worst_usb_ch} (min `{MIN_USB_SHAFT_WALL_MM}`), "
        f"self-wall `{min_self_wall:.2f} mm` on {worst_self} (min `{MIN_SELF_WALL_MM}`)"
    )
    lines.append("\n### Pairwise Tube-to-Tube Solid Wall Clearances\n")
    lines.append("| Path A | Path B | Closest Segments | Min Solid Wall (mm) | Threshold (mm) | Status |")
    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: |")
    for n1, n2, gap, where in sorted(pair_clearances, key=lambda x: x[2]):
        ok = "OK" if gap >= MIN_CROSS_CHANNEL_WALL_MM else "**FAIL**"
        lines.append(f"| {n1} | {n2} | `{where}` | `{gap:.2f}` | `>= {MIN_CROSS_CHANNEL_WALL_MM:.2f}` | {ok} |")

    if stl_stats:
        lines.append("\n### Manifold F6 Binary-STL Mesh Audit\n")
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
        lines.append(
            f"- **Slicer Body-to-Hatch separation:** `{stl_stats['min_body_hatch_gap_mm']:.3f} mm` "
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Stenoask CAD & acoustic breath maze.")
    parser.add_argument(
        "--hardware-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Path to hardware/ directory containing stenoask.scad",
    )
    parser.add_argument("--openscad", type=str, default=None, help="Path to OpenSCAD CLI binary")
    parser.add_argument("--skip-stl", action="store_true", help="Skip full binary STL mesh compile")
    args = parser.parse_args()

    openscad_bin = find_openscad(args.openscad)
    if not openscad_bin:
        print("ERROR: OpenSCAD CLI binary not found (set --openscad or OPENSCAD_BIN).", file=sys.stderr)
        return 2

    ok, report = run_checks(openscad_bin, args.hardware_dir.resolve(), skip_stl=args.skip_stl)
    print(report)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as sf:
            sf.write(report)

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
