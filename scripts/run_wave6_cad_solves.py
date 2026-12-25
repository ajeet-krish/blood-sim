#!/usr/bin/env python3
"""Track 6.1: Direct full-geometry 3D solves on real flagship STEP meshes."""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAD_ROOT = Path("/Users/ajeet/Projects/CAD")
OUT_ROOT = ROOT / "runs" / "flagships"


def run_cmd(cmd):
    p = subprocess.run(cmd, cwd=str(ROOT), text=True, capture_output=True)
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def solve_step_3d(name, step_path, size, out_dir, material, analysis_type, load_val):
    out_dir.mkdir(parents=True, exist_ok=True)
    msh_path = out_dir / "tagged_t10.msh"
    rc, out, err = run_cmd([
        "./build/anvil", "run", str(step_path),
        "--size", str(size), "--order", "2", "--tag-groups", "--allow-low-quality",
        "--out", str(msh_path),
    ])
    if not msh_path.exists():
        raise RuntimeError(f"{name} anvil failed: rc={rc} out={out} err={err}")

    rc_i, out_i, _ = run_cmd(["./build/crucible", "inspect", str(msh_path)])
    insp = json.loads(out_i)
    sets = [s["name"] for s in insp.get("sets", [])]
    fix_set = "zmin" if "zmin" in sets else ("xmin" if "xmin" in sets else sets[0])
    load_set = "zmax" if "zmax" in sets else ("xmax" if "xmax" in sets else fix_set)

    case_obj = {
        "schema": "crucible.case.v2",
        "name": name,
        "mesh": {"path": str(msh_path), "format": "msh41", "quality_acknowledgement": {"accept": True, "reason": "direct CAD STEP mesh"}},
        "units": {"system": "si"},
        "analysis": {"type": analysis_type, "formulation": "solid_3d"},
        "materials": [material],
        "assignments": [{"set": "solid", "material": material["id"]}],
        "constraints": [{"type": "constraint", "set": fix_set, "dofs": ["all"], "value": 0.0}],
        "loads": [{"type": "pressure", "set": load_set, "value": load_val}] if analysis_type == "static_linear" else [],
        "outputs": {"vtu": True, "report": False, "plots": False, "display_units": "si"},
    }
    case_path = out_dir / "case_3d.json"
    case_path.write_text(json.dumps(case_obj, indent=2))
    solve_dir = out_dir / "solve"

    rc_p, out_p, err_p = run_cmd(["./build/crucible", "plan", str(case_path), "--out", str(solve_dir), "--overwrite"])
    if rc_p != 0:
        raise RuntimeError(f"{name} plan failed: {out_p} {err_p}")
    plan = json.loads(out_p)
    rc_r, out_r, err_r = run_cmd([
        "./build/crucible", "run", str(case_path), "--out", str(solve_dir), "--overwrite", "--approve", plan["plan_hash"],
    ])
    if rc_r != 0:
        raise RuntimeError(f"{name} run failed: {out_r} {err_r}")
    res = json.loads(out_r)
    vtu_src = solve_dir / "fields.vtu"
    if vtu_src.exists():
        (out_dir / "solved_3d_fields.vtu").write_text(vtu_src.read_text())
    print(f"{name}: nodes={insp['nodes']} T10={insp['counts'].get('T10', 0)} verdict={res['verdict']} metrics={res['metrics']}")
    return res


def main():
    solve_step_3d(
        "coldplate_fluid_static_3d",
        CAD_ROOT / "avionics-liquid-cold-plate/exports/coldplate_v1_serpentine/coldplate_v1_serpentine_fluid.step",
        3.5,
        OUT_ROOT / "01_coldplate",
        {"id": "al6061", "E": 68.9e9, "nu": 0.33, "rho": 2700.0},
        "static_linear",
        1.0e5,
    )
    rc_u, out_u, err_u = run_cmd([
        "./build/bloodcfd", "run", "--mode", "unstructured_fvm",
        "--mesh", str(OUT_ROOT / "01_coldplate/tagged_t10.msh"),
    ])
    print(f"unstructured_fvm rc={rc_u}: {out_u} {err_u}")


if __name__ == "__main__":
    main()
