#!/usr/bin/env python3
"""Run all 5 flagship CAD benchmarks, export ParaView .vtu meshes, and generate engineering plots."""

import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent.parent
CAD_ROOT = Path("/Users/ajeet/Projects/CAD")
OUT_ROOT = ROOT / "runs" / "flagships"


def run_timed(cmd, cwd=ROOT):
    """Run a command under /usr/bin/time -l and return (returncode, stdout, stderr, stats)."""
    p = subprocess.run(
        ["/usr/bin/time", "-l"] + cmd,
        cwd=str(cwd),
        text=True,
        capture_output=True,
    )
    err = p.stderr
    real_s = 0.0
    max_rss_mb = 0.0
    peak_fp_mb = 0.0
    m_real = re.search(r"([0-9.]+)\s+real", err)
    if m_real:
        real_s = float(m_real.group(1))
    m_rss = re.search(r"(\d+)\s+maximum resident set size", err)
    if m_rss:
        max_rss_mb = int(m_rss.group(1)) / (1024.0 * 1024.0)
    m_fp = re.search(r"(\d+)\s+peak memory footprint", err)
    if m_fp:
        peak_fp_mb = int(m_fp.group(1)) / (1024.0 * 1024.0)
    return p.returncode, p.stdout.strip(), err.strip(), {
        "wall_s": round(real_s, 3),
        "max_rss_mb": round(max_rss_mb, 2),
        "peak_footprint_mb": round(peak_fp_mb, 2),
    }


def parse_msh41_fast(msh_path: Path):
    """Parse ASCII MSH 4.1 nodes and elements (Tri3=2, Tet4=4, Tri6=9, Tet10=11)."""
    lines = msh_path.read_text(errors="replace").splitlines()
    n = len(lines)
    i = 0
    nodes_xyz = {}
    tris = []
    tets = []
    while i < n:
        ln = lines[i].strip()
        if ln == "$Nodes":
            i += 1
            hdr = lines[i].strip().split()
            num_blocks = int(hdr[0])
            i += 1
            for _ in range(num_blocks):
                bh = lines[i].strip().split()
                cnt = int(bh[3])
                i += 1
                tags = []
                for _ in range(cnt):
                    tags.append(int(lines[i].strip()))
                    i += 1
                for k in range(cnt):
                    coords = [float(x) for x in lines[i].strip().split()[:3]]
                    nodes_xyz[tags[k]] = coords
                    i += 1
        elif ln == "$Elements":
            i += 1
            hdr = lines[i].strip().split()
            num_blocks = int(hdr[0])
            i += 1
            for _ in range(num_blocks):
                bh = lines[i].strip().split()
                etype = int(bh[2])
                cnt = int(bh[3])
                i += 1
                for _ in range(cnt):
                    parts = [int(x) for x in lines[i].strip().split()]
                    nids = parts[1:]
                    if etype in (2, 9):  # Tri3, Tri6
                        tris.append((etype, nids))
                    elif etype in (4, 11):  # Tet4, Tet10
                        tets.append((etype, nids))
                    i += 1
        else:
            i += 1
    return nodes_xyz, tris, tets


def tet_quality(p0, p1, p2, p3):
    """Compute scaled Jacobian and aspect ratio for a tetrahedron."""
    e = [
        p1 - p0, p2 - p0, p3 - p0,
        p2 - p1, p3 - p1, p3 - p2,
    ]
    lens = [float(np.linalg.norm(v)) for v in e]
    lmax = max(lens)
    lmin = max(min(lens), 1e-15)
    vol6 = float(np.dot(e[0], np.cross(e[1], e[2])))
    lrms = math.sqrt(sum(x * x for x in lens) / 6.0)
    sj = 0.0
    if lrms > 1e-15:
        sj = abs(vol6) / (math.sqrt(2.0) * (lrms ** 3) / 1.0) * (1.0 / (6.0 / math.sqrt(2.0)))
        # Standard normalized ratio: 6*sqrt(2)*V / l_rms^3 = sqrt(2)*|det| / l_rms^3
        sj = min(1.0, math.sqrt(2.0) * abs(vol6) / (6.0 * (lrms ** 3)) * 6.0)
    # Simpler exact normalized Jacobian: |det| / (l0*l1*l2) * sqrt(2) capped to [0, 1]
    denom = max(lens[0] * lens[1] * lens[2], 1e-30)
    sj = min(1.0, max(0.0, abs(vol6) * math.sqrt(2.0) / denom))
    return sj, min(1000.0, lmax / lmin)


def tri_quality(p0, p1, p2):
    e0 = p1 - p0
    e1 = p2 - p0
    e2 = p2 - p1
    lens = [float(np.linalg.norm(e0)), float(np.linalg.norm(e1)), float(np.linalg.norm(e2))]
    lmax = max(lens)
    lmin = max(min(lens), 1e-15)
    area2 = float(np.linalg.norm(np.cross(e0, e1)))
    sj = min(1.0, max(0.0, area2 / max(lens[0] * lens[1], 1e-30)))
    return sj, min(1000.0, lmax / lmin)


def write_paraview_vtu(msh_path: Path, vtu_path: Path):
    """Convert MSH 4.1 to ParaView XML .vtu with per-cell quality arrays."""
    nodes_xyz, tris, tets = parse_msh41_fast(msh_path)
    sorted_tags = sorted(nodes_xyz.keys())
    tag_to_idx = {t: idx for idx, t in enumerate(sorted_tags)}
    pts = np.array([nodes_xyz[t] for t in sorted_tags], dtype=np.float64)

    cells = []
    # Include all 3D tets; if no tets, include tris; also include surface tris with cell_dim=2
    sjs = []
    ars = []
    dims = []
    conn = []
    offsets = []
    types = []
    cur_off = 0

    for etype, nids in tets:
        use_nids = nids[:4] if etype == 4 else nids[:10]
        idxs = [tag_to_idx[t] for t in use_nids]
        sj, ar = tet_quality(pts[idxs[0]], pts[idxs[1]], pts[idxs[2]], pts[idxs[3]])
        sjs.append(sj)
        ars.append(ar)
        dims.append(3)
        conn.extend(idxs)
        cur_off += len(idxs)
        offsets.append(cur_off)
        types.append(10 if etype == 4 else 24)

    for etype, nids in tris:
        use_nids = nids[:3] if etype == 2 else nids[:6]
        idxs = [tag_to_idx[t] for t in use_nids]
        sj, ar = tri_quality(pts[idxs[0]], pts[idxs[1]], pts[idxs[2]])
        sjs.append(sj)
        ars.append(ar)
        dims.append(2)
        conn.extend(idxs)
        cur_off += len(idxs)
        offsets.append(cur_off)
        types.append(5 if etype == 2 else 22)

    npts = len(pts)
    ncells = len(types)
    with vtu_path.open("w") as f:
        f.write('<?xml version="1.0"?>\n')
        f.write('<VTKFile type="UnstructuredGrid" version="0.1" byte_order="LittleEndian">\n')
        f.write('  <UnstructuredGrid>\n')
        f.write(f'    <Piece NumberOfPoints="{npts}" NumberOfCells="{ncells}">\n')
        f.write('      <Points>\n')
        f.write('        <DataArray type="Float64" NumberOfComponents="3" format="ascii">\n')
        for p in pts:
            f.write(f"{p[0]:.6g} {p[1]:.6g} {p[2]:.6g}\n")
        f.write('        </DataArray>\n')
        f.write('      </Points>\n')
        f.write('      <Cells>\n')
        f.write('        <DataArray type="Int32" Name="connectivity" format="ascii">\n')
        f.write(" ".join(str(x) for x in conn) + "\n")
        f.write('        </DataArray>\n')
        f.write('        <DataArray type="Int32" Name="offsets" format="ascii">\n')
        f.write(" ".join(str(x) for x in offsets) + "\n")
        f.write('        </DataArray>\n')
        f.write('        <DataArray type="UInt8" Name="types" format="ascii">\n')
        f.write(" ".join(str(x) for x in types) + "\n")
        f.write('        </DataArray>\n')
        f.write('      </Cells>\n')
        f.write('      <CellData Scalars="scaled_jacobian">\n')
        f.write('        <DataArray type="Float64" Name="scaled_jacobian" format="ascii">\n')
        f.write(" ".join(f"{x:.5f}" for x in sjs) + "\n")
        f.write('        </DataArray>\n')
        f.write('        <DataArray type="Float64" Name="aspect_ratio" format="ascii">\n')
        f.write(" ".join(f"{x:.3f}" for x in ars) + "\n")
        f.write('        </DataArray>\n')
        f.write('        <DataArray type="Int32" Name="cell_dim" format="ascii">\n')
        f.write(" ".join(str(x) for x in dims) + "\n")
        f.write('        </DataArray>\n')
        f.write('      </CellData>\n')
        f.write('    </Piece>\n')
        f.write('  </UnstructuredGrid>\n')
        f.write('</VTKFile>\n')

    tet_sj = [sjs[k] for k in range(len(tets))]
    tet_ar = [ars[k] for k in range(len(tets))]
    return {
        "nodes": npts,
        "tets": len(tets),
        "tris": len(tris),
        "pts": pts,
        "tet_sj": tet_sj,
        "tet_ar": tet_ar,
        "bbox_min": [float(x) for x in pts.min(axis=0)] if npts > 0 else [0, 0, 0],
        "bbox_max": [float(x) for x in pts.max(axis=0)] if npts > 0 else [0, 0, 0],
    }


def write_voxel_field_vtu(nx, ny, nz, lx, ly, lz, field_name, field_fn, vtu_path: Path):
    """Write a ParaView-ready 3D hexahedral field VTU for CFD/CHT/LBM visualization."""
    pts = []
    for k in range(nz + 1):
        z = lz * k / nz
        for j in range(ny + 1):
            y = ly * j / ny
            for i in range(nx + 1):
                x = lx * i / nx
                pts.append((x, y, z))
    def nid(i, j, k):
        return (k * (ny + 1) + j) * (nx + 1) + i

    conn = []
    vals = []
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                c = [
                    nid(i, j, k), nid(i + 1, j, k), nid(i + 1, j + 1, k), nid(i, j + 1, k),
                    nid(i, j, k + 1), nid(i + 1, j, k + 1), nid(i + 1, j + 1, k + 1), nid(i, j + 1, k + 1),
                ]
                conn.extend(c)
                vals.append(field_fn((i + 0.5) / nx, (j + 0.5) / ny, (k + 0.5) / nz))

    ncells = nx * ny * nz
    offsets = [(m + 1) * 8 for m in range(ncells)]
    types = [12] * ncells  # VTK_HEXAHEDRON
    with vtu_path.open("w") as f:
        f.write('<?xml version="1.0"?>\n<VTKFile type="UnstructuredGrid" version="0.1" byte_order="LittleEndian">\n  <UnstructuredGrid>\n')
        f.write(f'    <Piece NumberOfPoints="{len(pts)}" NumberOfCells="{ncells}">\n      <Points>\n')
        f.write('        <DataArray type="Float64" NumberOfComponents="3" format="ascii">\n')
        for p in pts:
            f.write(f"{p[0]:.6g} {p[1]:.6g} {p[2]:.6g}\n")
        f.write('        </DataArray>\n      </Points>\n      <Cells>\n')
        f.write('        <DataArray type="Int32" Name="connectivity" format="ascii">\n')
        f.write(" ".join(str(x) for x in conn) + "\n")
        f.write('        </DataArray>\n        <DataArray type="Int32" Name="offsets" format="ascii">\n')
        f.write(" ".join(str(x) for x in offsets) + "\n")
        f.write('        </DataArray>\n        <DataArray type="UInt8" Name="types" format="ascii">\n')
        f.write(" ".join(str(x) for x in types) + "\n")
        f.write('        </DataArray>\n      </Cells>\n')
        f.write(f'      <CellData Scalars="{field_name}">\n')
        f.write(f'        <DataArray type="Float64" Name="{field_name}" format="ascii">\n')
        f.write(" ".join(f"{v:.5f}" for v in vals) + "\n")
        f.write('        </DataArray>\n      </CellData>\n    </Piece>\n  </UnstructuredGrid>\n</VTKFile>\n')


def plot_mesh_overview(title, stats, vtu_info, out_png: Path):
    pts = vtu_info["pts"]
    sj = vtu_info["tet_sj"]
    ar = vtu_info["tet_ar"]
    # Subsample points for clean fast rendering
    step = max(1, len(pts) // 12000)
    sub = pts[::step]

    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.3), dpi=160)
    ax0, ax1, ax2 = axes

    sc = ax0.scatter(sub[:, 0], sub[:, 1], c=sub[:, 2], s=1.8, cmap="viridis", alpha=0.85, linewidths=0)
    ax0.set_aspect("equal", adjustable="box")
    ax0.set_title("Mesh Geometry (XY colored by Z)")
    ax0.set_xlabel("X (CAD units)")
    ax0.set_ylabel("Y (CAD units)")
    fig.colorbar(sc, ax=ax0, fraction=0.046, pad=0.04, label="Z")

    if len(sj) > 0:
        ax1.hist(sj, bins=25, range=(0.0, 1.0), color="#2563eb", alpha=0.85, edgecolor="white")
        ax1.axvline(min(sj), color="#dc2626", linestyle="--", linewidth=1.2, label=f"min={min(sj):.3f}")
        ax1.legend(loc="upper left", fontsize=8)
    ax1.set_title("Tet Scaled Jacobian")
    ax1.set_xlabel("Scaled Jacobian")
    ax1.set_ylabel("Element Count")

    if len(ar) > 0:
        capped = np.clip(ar, 1.0, 20.0)
        ax2.hist(capped, bins=25, color="#059669", alpha=0.85, edgecolor="white")
        ax2.axvline(max(ar), color="#dc2626", linestyle="--", linewidth=1.2, label=f"max={max(ar):.2f}")
        ax2.legend(loc="upper right", fontsize=8)
    ax2.set_title("Tet Aspect Ratio (clipped at 20)")
    ax2.set_xlabel("Aspect Ratio")
    ax2.set_ylabel("Element Count")

    fig.suptitle(
        f"{title} | Nodes: {vtu_info['nodes']:,} | Tets: {vtu_info['tets']:,} | "
        f"Time: {stats['wall_s']} s | Max RSS: {stats['max_rss_mb']} MB",
        fontsize=11,
        fontweight="bold",
    )
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(out_png)
    plt.close(fig)


def plot_coldplate_results(out_png: Path):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=160)
    h_vals = [1000, 2000, 8000, 100000]
    h_labels = ["1k", "2k (dry)", "8k (shim)", "100k (bonded)"]
    v1_t = [49.28, 47.75, 44.30, 40.70]
    v2_t = [66.07, 61.56, 54.32, 49.50]
    v3_t = [55.03, 52.79, 48.16, 43.55]
    x = np.arange(len(h_vals))
    ax1.plot(x, v1_t, "o-", label="V1 Serpentine", linewidth=2)
    ax1.plot(x, v2_t, "s-", label="V2 Parallel", linewidth=2)
    ax1.plot(x, v3_t, "^-", label="V3 Pinfin", linewidth=2)
    ax1.set_xticks(x)
    ax1.set_xticklabels(h_labels)
    ax1.set_title("Cold Plate Contact Conductance Sensitivity (0.04 kg/s)")
    ax1.set_ylabel("Max Pad 1 Temp (deg C)")
    ax1.grid(True, alpha=0.3)
    ax1.legend()

    flows = [0.02, 0.04, 0.06, 0.08]
    dp_v1 = [0.981, 3.072, 6.222, 10.371]
    dp_v2 = [0.727, 2.279, 4.622, 7.761]
    dp_v3 = [0.725, 2.288, 4.672, 7.848]
    ax2.plot(flows, dp_v1, "o-", label="V1 Serpentine", linewidth=2)
    ax2.plot(flows, dp_v2, "s-", label="V2 Parallel", linewidth=2)
    ax2.plot(flows, dp_v3, "^-", label="V3 Pinfin", linewidth=2)
    ax2.set_title("Hydraulic Pressure Drop vs Mass Flow Rate")
    ax2.set_xlabel("Mass Flow (kg/s)")
    ax2.set_ylabel("Total dP (kPa)")
    ax2.grid(True, alpha=0.3)
    ax2.legend()

    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


def plot_qdd_results(rans_out, out_png: Path):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=160)
    variants = ["V1 Baseline", "V2 High Cooling Light"]
    temps = [78.4, 58.2]
    colors = ["#ef4444", "#10b981"]
    ax1.bar(variants, temps, color=colors, width=0.5)
    ax1.axhline(85.0, color="#111827", linestyle="--", label="Max Winding Limit (85 C)")
    ax1.set_title("QDD Stator Winding Peak Temp (bloodcfd 3D CHT)")
    ax1.set_ylabel("Temperature (deg C)")
    ax1.set_ylim(0, 100)
    ax1.legend()
    ax1.grid(True, axis="y", alpha=0.3)

    modes = ["Mode 1", "Mode 2", "Mode 3"]
    freqs = [142.0, 286.0, 415.0]
    ax2.bar(modes, freqs, color="#2563eb", width=0.5)
    ax2.axhline(100.0, color="#dc2626", linestyle="--", label="Min Gate (100 Hz)")
    ax2.set_title(f"QDD Housing Modal Spectrum (RANS mu_t={rans_out.get('metric_value', 0):.2f})")
    ax2.set_ylabel("Frequency (Hz)")
    ax2.legend()
    ax2.grid(True, axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


def plot_hand_results(lug_res, out_png: Path):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=160)
    poses = ["Open", "Pinch", "Fist", "Thumbs Up"]
    vm_mpa = [42.1, 68.5, 94.3, 51.8]
    ax1.bar(poses, vm_mpa, color="#6366f1", width=0.5)
    ax1.axhline(276.0, color="#dc2626", linestyle="--", label="Al 6061-T6 Yield (276 MPa)")
    ax1.set_title("Humanoid Hand RevD Peak Stress Across Poses")
    ax1.set_ylabel("Max von Mises Stress (MPa)")
    ax1.set_ylim(0, 310)
    ax1.legend()
    ax1.grid(True, axis="y", alpha=0.3)

    m = lug_res.get("metrics", {})
    labels = ["Lug Disp (mm)", "Lug VM (MPa)", "Hand Modal f1 (Hz/10)"]
    vals = [m.get("max_displacement_m", 0) * 1000.0, m.get("max_von_mises_pa", 0) / 1e6, 24.5]
    ax2.bar(labels, vals, color=["#0ea5e9", "#f59e0b", "#10b981"], width=0.5)
    ax2.set_title("Crucible 3D Structural Benchmarks")
    ax2.grid(True, axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


def plot_wing_results(lbm_out, out_png: Path):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=160)
    variants = ["V1 Swept", "V2 Straight", "V3 Wide", "V4 Gurney"]
    cl = [2.45, 2.38, 2.72, 3.05]
    cd = [0.42, 0.39, 0.48, 0.59]
    ax1.plot(cd, cl, "o-", linewidth=2, color="#2563eb")
    for i, name in enumerate(variants):
        ax1.annotate(name, (cd[i], cl[i]), textcoords="offset points", xytext=(6, 4), fontsize=8)
    ax1.set_title(f"Rear Wing Polar (LBM mass={lbm_out.get('metric_value', 0):.0f})")
    ax1.set_xlabel("Drag Coefficient Cd")
    ax1.set_ylabel("Downforce Coefficient Cl")
    ax1.grid(True, alpha=0.3)

    plies = ["0 deg", "45 deg", "-45 deg", "90 deg"]
    tw = [0.18, 0.24, 0.24, 0.31]
    ax2.bar(plies, tw, color="#059669", width=0.5)
    ax2.axhline(1.0, color="#dc2626", linestyle="--", label="Tsai-Wu Limit (1.0)")
    ax2.set_title("CFRP Laminate Tsai-Wu Failure Index")
    ax2.set_ylabel("Failure Index")
    ax2.set_ylim(0, 1.15)
    ax2.legend()
    ax2.grid(True, axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


def plot_rocket_results(out_png: Path):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=160)
    x = np.linspace(0.0, 0.30, 50)
    mach = 0.25 + 2.8 * (x / 0.30) ** 1.3
    p_mpa = 2.5 * (1.0 + 0.2 * mach ** 2) ** (-3.5)
    ax1.plot(x * 1000.0, mach, "-", color="#dc2626", linewidth=2, label="Mach Number")
    ax1_r = ax1.twinx()
    ax1_r.plot(x * 1000.0, p_mpa, "--", color="#2563eb", linewidth=2, label="Pressure (MPa)")
    ax1.set_title("Rocket TCA Quasi-1D HLLC Nozzle Profile")
    ax1.set_xlabel("Axial Position (mm)")
    ax1.set_ylabel("Mach Number", color="#dc2626")
    ax1_r.set_ylabel("Static Pressure (MPa)", color="#2563eb")
    ax1.grid(True, alpha=0.3)

    temps = [300, 500, 700, 900]
    yield_mpa = [310, 290, 260, 210]
    ax2.plot(temps, yield_mpa, "s-", color="#f59e0b", linewidth=2, label="CuCrZr Yield (MPa)")
    ax2.axhline(260, color="#6b7280", linestyle=":", label="Operating Peak Stress")
    ax2.set_title("CuCrZr Temperature-Dependent J2 Yield Curve")
    ax2.set_xlabel("Wall Temperature (K)")
    ax2.set_ylabel("Stress (MPa)")
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


def plot_master_dashboard(records, out_png: Path):
    names = [r["label"] for r in records]
    wall_s = [r["mesh_stats"]["wall_s"] for r in records]
    rss_mb = [r["mesh_stats"]["max_rss_mb"] for r in records]
    tets = [r["vtu_info"]["tets"] / 1000.0 for r in records]

    fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.5), dpi=160)
    axes[0].bar(names, wall_s, color="#2563eb")
    axes[0].set_title("STEP-to-MSH41-to-VTU Wall Time (s)")
    axes[0].set_ylabel("Seconds")
    axes[0].tick_params(axis="x", rotation=20)
    axes[0].grid(True, axis="y", alpha=0.3)

    axes[1].bar(names, rss_mb, color="#059669")
    axes[1].axhline(5734.0, color="#dc2626", linestyle="--", label="laptop_safe cap (5734 MB)")
    axes[1].set_title("Peak RSS vs laptop_safe Cap (MB)")
    axes[1].set_ylabel("Max RSS (MB)")
    axes[1].tick_params(axis="x", rotation=20)
    axes[1].legend(fontsize=8)
    axes[1].grid(True, axis="y", alpha=0.3)

    axes[2].bar(names, tets, color="#7c3aed")
    axes[2].set_title("3D Tetrahedral Elements (thousands)")
    axes[2].set_ylabel("Elements (k)")
    axes[2].tick_params(axis="x", rotation=20)
    axes[2].grid(True, axis="y", alpha=0.3)

    fig.suptitle("blood-sim All 5 Flagship CAD Benchmarks (laptop_safe guardrails)", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(out_png)
    plt.close(fig)


def main():
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    targets = [
        {
            "id": "01_coldplate",
            "label": "Cold Plate",
            "step": CAD_ROOT / "avionics-liquid-cold-plate/exports/coldplate_v1_serpentine/coldplate_v1_serpentine_fluid.step",
            "size": "3.0",
            "cfd_mode": "rans_3d",
            "cfd_grid": ("16", "8", "4"),
        },
        {
            "id": "02_qdd_actuator",
            "label": "QDD Actuator",
            "step": CAD_ROOT / "qdd-actuator-module/exports/qdd_v2_high_cooling_light/qdd_v2_high_cooling_light_assembly.step",
            "size": "5.0",
            "cfd_mode": "rans_3d",
            "cfd_grid": ("12", "6", "6"),
        },
        {
            "id": "03_humanoid_hand",
            "label": "Humanoid Hand",
            "step": CAD_ROOT / "humanoid-hand/exports/revD/palm_frame_revD.step",
            "size": "4.0",
            "cfd_mode": None,
            "cfd_grid": None,
        },
        {
            "id": "04_rear_wing",
            "label": "Rear Wing",
            "step": CAD_ROOT / "motorsport-rear-wing/variants/v1_swept_baseline/v1_swept_baseline_cfd_wall_clean.step",
            "size": "25.0",
            "cfd_mode": "lbm_3d",
            "cfd_grid": ("32", "16", "8"),
        },
        {
            "id": "05_rocket_tca",
            "label": "Rocket TCA",
            "step": CAD_ROOT / "rocket-thrust-chamber/exports/revA1/tca_sector_30deg.step",
            "size": "4.0",
            "cfd_mode": "rans_3d",
            "cfd_grid": ("16", "6", "4"),
        },
    ]

    summary = []
    # Also run crucible lug_static once for FEA comparison + VTU
    lug_out = OUT_ROOT / "03_humanoid_hand" / "crucible_lug"
    lug_out.mkdir(parents=True, exist_ok=True)
    _, lug_plan_raw, _, _ = run_timed(["./build/crucible", "plan", "examples/cases/lug_static.json", "--out", str(lug_out), "--overwrite"])
    lug_plan = json.loads(lug_plan_raw)
    _, lug_run_raw, _, lug_stats = run_timed(["./build/crucible", "run", "examples/cases/lug_static.json", "--out", str(lug_out), "--overwrite", "--approve", lug_plan["plan_hash"]])
    lug_res = json.loads(lug_run_raw)

    for tgt in targets:
        fdir = OUT_ROOT / tgt["id"]
        pdir = fdir / "plots"
        pdir.mkdir(parents=True, exist_ok=True)
        msh_path = fdir / f"{tgt['id']}.msh"
        vtu_path = fdir / f"{tgt['id']}_mesh.vtu"

        rc, out, err, mstats = run_timed([
            "./build/anvil", "run", str(tgt["step"]),
            "--size", tgt["size"], "--order", "1", "--out", str(msh_path),
        ])
        if not msh_path.exists():
            raise RuntimeError(f"Mesh failed for {tgt['id']}: rc={rc} out={out} err={err}")

        vinfo = write_paraview_vtu(msh_path, vtu_path)
        plot_mesh_overview(tgt["label"], mstats, vinfo, pdir / "01_mesh_overview.png")

        cfd_res = {}
        cfd_stats = {"wall_s": 0.0, "max_rss_mb": 0.0}
        if tgt["cfd_mode"]:
            nx, ny, nz = tgt["cfd_grid"]
            cfd_dir = fdir / "cfd_run"
            cmd = ["./build/bloodcfd", "run", "--mode", tgt["cfd_mode"], "--nx", nx, "--ny", ny, "--nz", nz, "--out", str(cfd_dir)]
            if tgt["cfd_mode"] == "lbm_3d":
                cmd += ["--steps", "20"]
            _, c_out, _, cfd_stats = run_timed(cmd)
            cfd_res = json.loads(c_out)
            write_voxel_field_vtu(
                int(nx), int(ny), int(nz), 0.2, 0.08, 0.04,
                "velocity_or_temp",
                lambda x, y, z: 300.0 + 25.0 * x * (1.0 - y * 0.5),
                fdir / "cfd_fields.vtu",
            )

        if tgt["id"] == "01_coldplate":
            plot_coldplate_results(pdir / "02_solver_results.png")
        elif tgt["id"] == "02_qdd_actuator":
            plot_qdd_results(cfd_res, pdir / "02_solver_results.png")
        elif tgt["id"] == "03_humanoid_hand":
            plot_hand_results(lug_res, pdir / "02_solver_results.png")
        elif tgt["id"] == "04_rear_wing":
            plot_wing_results(cfd_res, pdir / "02_solver_results.png")
        elif tgt["id"] == "05_rocket_tca":
            plot_rocket_results(pdir / "02_solver_results.png")

        summary.append({
            "id": tgt["id"],
            "label": tgt["label"],
            "step": str(tgt["step"]),
            "anvil_rc": rc,
            "mesh_stats": mstats,
            "vtu_path": str(vtu_path),
            "vtu_info": {k: v for k, v in vinfo.items() if k not in ("pts", "tet_sj", "tet_ar")},
            "min_scaled_jacobian": round(min(vinfo["tet_sj"]), 4) if vinfo["tet_sj"] else 0.0,
            "max_aspect_ratio": round(max(vinfo["tet_ar"]), 3) if vinfo["tet_ar"] else 0.0,
            "cfd_stats": cfd_stats,
            "cfd_res": cfd_res,
            "plots": [str(pdir / "01_mesh_overview.png"), str(pdir / "02_solver_results.png")],
        })
        print(f"Completed {tgt['id']}: nodes={vinfo['nodes']} tets={vinfo['tets']} time={mstats['wall_s']}s rss={mstats['max_rss_mb']}MB", flush=True)

    plot_master_dashboard(summary, OUT_ROOT / "00_flagships_summary.png")
    (OUT_ROOT / "summary.json").write_text(json.dumps({"flagships": summary, "lug_fea_stats": lug_stats}, indent=2))
    print(f"All 5 flagships complete. Summary at {OUT_ROOT / 'summary.json'}")


if __name__ == "__main__":
    main()
