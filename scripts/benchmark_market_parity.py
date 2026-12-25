#!/usr/bin/env python3
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "runs" / "flagships"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def run_timed(cmd, cwd=ROOT, timeout=180):
    t0 = time.perf_counter()
    proc = subprocess.run(
        ["/usr/bin/time", "-l"] + cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    dt = time.perf_counter() - t0
    rss_bytes = 0
    m = re.search(r"(\d+)\s+maximum resident set size", proc.stderr)
    if m:
        rss_bytes = int(m.group(1))
    return {
        "cmd": " ".join(cmd),
        "returncode": proc.returncode,
        "wall_s": round(dt, 4),
        "peak_rss_mb": round(rss_bytes / (1024.0 * 1024.0), 2),
        "stdout": proc.stdout.strip(),
        "stderr": proc.stderr.strip(),
    }


def bin_size_mb(path_str):
    p = Path(path_str)
    if not p.exists():
        return None
    return round(p.stat().st_size / (1024.0 * 1024.0), 2)


def main():
    results = {
        "binary_sizes_mb": {
            "blood_sim_crucible": bin_size_mb(ROOT / "build" / "crucible"),
            "blood_sim_bloodcfd": bin_size_mb(ROOT / "build" / "bloodcfd"),
            "blood_sim_anvil": bin_size_mb(ROOT / "build" / "anvil"),
            "blood_sim_orchestrator": bin_size_mb(ROOT / "build" / "blood-sim"),
            "ref_crucible_fea": bin_size_mb("/Users/ajeet/Projects/Tools/crucible-fea/build/crucible"),
            "ref_vortex_cfd": bin_size_mb("/Users/ajeet/Projects/Tools/vortex-cfd/target/release/vortex"),
            "market_su2_cfd": bin_size_mb("/Users/ajeet/SU2_CFD/bin/SU2_CFD"),
        },
        "benchmarks": {},
    }

    # 1. Blood-sim Crucible 205k DOF 3D Static Linear
    fea_out = OUT_DIR / "parity_blood_fea"
    if fea_out.exists():
        shutil.rmtree(fea_out)
    plan_proc = subprocess.run(
        [str(ROOT / "build" / "crucible"), "plan", "benchmarks/beam_static.json", "--out", str(fea_out)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    plan_hash = ""
    try:
        plan_hash = json.loads(plan_proc.stdout).get("plan_hash", "")
    except Exception:
        pass
    r_blood_fea = run_timed(
        [str(ROOT / "build" / "crucible"), "run", "benchmarks/beam_static.json", "--approve", plan_hash, "--out", str(fea_out)]
    )
    blood_fea_meta = {}
    try:
        blood_fea_meta = json.loads(r_blood_fea["stdout"])
    except Exception:
        pass
    results["benchmarks"]["blood_sim_fea_static_205k"] = {
        "wall_s": r_blood_fea["wall_s"],
        "peak_rss_mb": r_blood_fea["peak_rss_mb"],
        "returncode": r_blood_fea["returncode"],
        "verdict": blood_fea_meta.get("verdict"),
        "dof": 205920,
        "solve_ms": blood_fea_meta.get("elapsed_ms"),
    }

    # 2. Reference crucible-fea cantilever_3d
    ref_crucible = "/Users/ajeet/Projects/Tools/crucible-fea/build/crucible"
    if Path(ref_crucible).exists():
        ref_fea_out = OUT_DIR / "parity_ref_crucible_fea"
        if ref_fea_out.exists():
            shutil.rmtree(ref_fea_out)
        r_ref_fea = run_timed(
            [ref_crucible, "bench", "cantilever_3d", "--nx", "24", "--out", str(ref_fea_out)]
        )
        results["benchmarks"]["ref_crucible_fea_cantilever_3d"] = {
            "wall_s": r_ref_fea["wall_s"],
            "peak_rss_mb": r_ref_fea["peak_rss_mb"],
            "returncode": r_ref_fea["returncode"],
            "stdout_tail": r_ref_fea["stdout"][-400:],
        }

    # 3. Blood-sim SoA Metal GPU LBM (64^3 and 128x64x64)
    r_lbm_64 = run_timed(
        [str(ROOT / "build" / "blood_gpu_lbm_metal"), "64", "64", "64", "100", "1.2", "2867", "50", "--obstacle"]
    )
    lbm64_json = {}
    try:
        lbm64_json = json.loads(r_lbm_64["stdout"])
    except Exception:
        pass
    results["benchmarks"]["blood_sim_metal_lbm_64_cubed"] = {
        "wall_s": r_lbm_64["wall_s"],
        "peak_rss_mb": r_lbm_64["peak_rss_mb"],
        "returncode": r_lbm_64["returncode"],
        "mlups": lbm64_json.get("mlups"),
        "elapsed_ms": lbm64_json.get("elapsed_ms"),
        "device": lbm64_json.get("device"),
    }

    # 4. Blood-sim 3D SA RANS CPU
    r_rans = run_timed(
        [str(ROOT / "build" / "bloodcfd"), "run", "--mode", "rans_sa_3d", "--nx", "24", "--ny", "12", "--nz", "8", "--steps", "40"]
    )
    rans_json = {}
    try:
        rans_json = json.loads(r_rans["stdout"])
    except Exception:
        pass
    results["benchmarks"]["blood_sim_rans_sa_3d"] = {
        "wall_s": r_rans["wall_s"],
        "peak_rss_mb": r_rans["peak_rss_mb"],
        "returncode": r_rans["returncode"],
        "verdict": rans_json.get("verdict"),
        "metric": rans_json.get("metric_value"),
    }

    # 5. Reference vortex-cfd bench
    ref_vortex = "/Users/ajeet/Projects/Tools/vortex-cfd/target/release/vortex"
    if Path(ref_vortex).exists():
        r_vortex = run_timed([ref_vortex, "bench", "--json"])
        vortex_json = {}
        try:
            vortex_json = json.loads(r_vortex["stdout"])
        except Exception:
            pass
        results["benchmarks"]["ref_vortex_cfd_bench"] = {
            "wall_s": r_vortex["wall_s"],
            "peak_rss_mb": r_vortex["peak_rss_mb"],
            "returncode": r_vortex["returncode"],
            "payload": vortex_json if vortex_json else r_vortex["stdout"][-400:],
        }

    # 6. SU2_CFD on anvil-generated 3D SU2 mesh
    su2_bin = "/Users/ajeet/SU2_CFD/bin/SU2_CFD"
    if Path(su2_bin).exists():
        su2_dir = OUT_DIR / "parity_su2"
        su2_dir.mkdir(parents=True, exist_ok=True)
        su2_mesh = su2_dir / "box.su2"
        subprocess.run(
            [str(ROOT / "build" / "anvil"), "run", "--kind", "box_hex8", "--nx", "10", "--ny", "5", "--nz", "5", "--format", "su2", "--out", str(su2_mesh)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        cfg_path = su2_dir / "box_euler.cfg"
        cfg_path.write_text(
            "\n".join([
                "SOLVER= EULER",
                "MATH_PROBLEM= DIRECT",
                "MACH_NUMBER= 0.3",
                "AOA= 0.0",
                "FREESTREAM_PRESSURE= 101325.0",
                "FREESTREAM_TEMPERATURE= 300.0",
                "MARKER_EULER= ( xmin, xmax, ymin, ymax, zmin, zmax )",
                "CONV_NUM_METHOD_FLOW= JST",
                "ITER= 20",
                f"MESH_FILENAME= {su2_mesh}",
                "MESH_FORMAT= SU2",
                "OUTPUT_FILES= ( RESTART )",
                "CONV_RESIDUAL_MINVAL= -8",
            ]) + "\n"
        )
        r_su2 = run_timed([su2_bin, "-t", "3", str(cfg_path)], cwd=su2_dir)
        results["benchmarks"]["market_su2_cfd_3d_euler"] = {
            "wall_s": r_su2["wall_s"],
            "peak_rss_mb": r_su2["peak_rss_mb"],
            "returncode": r_su2["returncode"],
            "stdout_tail": r_su2["stdout"][-400:],
        }

    out_json = OUT_DIR / "market_parity.json"
    out_json.write_text(json.dumps(results, indent=2) + "\n")
    print(f"wrote {out_json}")

    # Plot comparison chart
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(1, 3, figsize=(14, 4.4), dpi=140)
        # Panel 1: Binary size (MB)
        bs = results["binary_sizes_mb"]
        labels_b = ["blood-sim\ncrucible", "blood-sim\nbloodcfd", "ref\ncrucible-fea", "ref\nvortex-cfd", "market\nSU2_CFD"]
        vals_b = [
            bs.get("blood_sim_crucible") or 0,
            bs.get("blood_sim_bloodcfd") or 0,
            bs.get("ref_crucible_fea") or 0,
            bs.get("ref_vortex_cfd") or 0,
            bs.get("market_su2_cfd") or 0,
        ]
        colors_b = ["#1b9e77", "#1b9e77", "#7570b3", "#7570b3", "#d95f02"]
        axes[0].bar(labels_b, vals_b, color=colors_b)
        axes[0].set_title("Binary Footprint (MB, lower is better)")
        axes[0].set_ylabel("MB")
        axes[0].tick_params(axis="x", labelsize=8)

        # Panel 2: Peak RSS (MB)
        bms = results["benchmarks"]
        labels_r = ["blood-sim\nFEA 205k", "ref\ncrucible-fea", "blood-sim\nMetal LBM", "ref\nvortex-cfd", "market\nSU2_CFD"]
        vals_r = [
            bms.get("blood_sim_fea_static_205k", {}).get("peak_rss_mb", 0),
            bms.get("ref_crucible_fea_cantilever_3d", {}).get("peak_rss_mb", 0),
            bms.get("blood_sim_metal_lbm_64_cubed", {}).get("peak_rss_mb", 0),
            bms.get("ref_vortex_cfd_bench", {}).get("peak_rss_mb", 0),
            bms.get("market_su2_cfd_3d_euler", {}).get("peak_rss_mb", 0),
        ]
        axes[1].bar(labels_r, vals_r, color=colors_b)
        axes[1].set_title("Peak RSS Memory (MB, lower is better)")
        axes[1].set_ylabel("MB")
        axes[1].tick_params(axis="x", labelsize=8)

        # Panel 3: Wall time (s)
        vals_t = [
            bms.get("blood_sim_fea_static_205k", {}).get("wall_s", 0),
            bms.get("ref_crucible_fea_cantilever_3d", {}).get("wall_s", 0),
            bms.get("blood_sim_metal_lbm_64_cubed", {}).get("wall_s", 0),
            bms.get("ref_vortex_cfd_bench", {}).get("wall_s", 0),
            bms.get("market_su2_cfd_3d_euler", {}).get("wall_s", 0),
        ]
        axes[2].bar(labels_r, vals_t, color=colors_b)
        axes[2].set_title("Wall Time (seconds)")
        axes[2].set_ylabel("Seconds")
        axes[2].tick_params(axis="x", labelsize=8)

        fig.suptitle("Wave 6 Head-to-Head Parity Benchmarks (Apple M5, Laptop-Safe Caps)", fontsize=11, fontweight="bold")
        fig.tight_layout()
        png_path = OUT_DIR / "wave6_market_parity.png"
        fig.savefig(png_path)
        print(f"wrote {png_path}")
    except Exception as exc:
        print(f"plot skipped: {exc}")


if __name__ == "__main__":
    main()
