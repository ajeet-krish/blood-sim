#!/usr/bin/env python3
"""Integration checks for the Crucible v2 CLI (run through scripts/verify.sh)."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "build" / "crucible"

def run(args, stdin=None, expect=0, allow=None):
    p = subprocess.run([str(BIN)] + args, input=stdin, text=True, capture_output=True, cwd=ROOT)
    ok = (p.returncode == expect) if allow is None else (p.returncode in allow)
    if not ok:
        raise AssertionError(f"cmd {args} exit {p.returncode} expected {expect}/{allow}\nstdout: {p.stdout}\nstderr: {p.stderr}")
    return p

def jrun(args, expect=0, allow=None, stdin=None):
    p = run(args, expect=expect, allow=allow, stdin=stdin)
    try:
        return json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {}
    except Exception as e:
        raise AssertionError(f"bad json from {args}: {p.stdout[:500]}")

def main():
    tmp = Path(tempfile.mkdtemp(prefix="crucible-verify-"))
    try:
        v = jrun(["version"])
        assert v["schema"] == "crucible.version.v2" and v["contract"] == "crucible-contract-v2", v
        caps = jrun(["capabilities"])
        assert caps["analyses"][0]["id"] == "static_linear" and len(caps["analyses"]) >= 2
        assert len(json.dumps(caps)) <= 4096
        vv = jrun(["vv", "--run"])
        assert vv["passed"] >= 2 and vv["failed"] == 0, vv

        insp = jrun(["inspect", "examples/meshes/plate.msh", "--scaffold"])
        assert insp["counts"].get("Q4") == 1 and "case_template" in insp and insp["case_template"]
        assert insp["sets"][0]["kind"] in ("surface", "volume", "edge")

        # static reference case
        out_a = tmp / "plate_a"
        s = jrun(["run", "examples/cases/plate_static.json", "--out", str(out_a)])
        assert s["verdict"] == "verified" and s["acceptance_outcome"] == "pass", s
        assert abs(s["metrics"]["max_von_mises_pa"] - 100.0) < 1e-6, s["metrics"]
        assert s["reused"] is False
        assert (out_a / "result.json").exists() and (out_a / "signoff.json").exists()
        assert (out_a / "fields.vtu").exists() and (out_a / "plots" / "von_mises.png").exists()
        assert (out_a / "report.html").exists() and (out_a / "report.md").exists()
        res_full = json.loads(run(["result", str(out_a), "--full"]).stdout)
        assert res_full["schema"] == "crucible.result.v2" and len(res_full["checks"]) == 10
        assert all(c["status"] == "pass" for c in res_full["checks"]), res_full["checks"]
        run(["check", str(out_a)])
        rep = jrun(["report", str(out_a)])
        assert "report.html" in rep["written"]

        # reuse
        s2 = jrun(["run", "examples/cases/plate_static.json", "--out", str(out_a)])
        assert s2["reused"] is True and s2["fields_hash"] == s["fields_hash"]

        # determinism across thread flags
        out_b = tmp / "plate_b"
        sb = jrun(["run", "examples/cases/plate_static.json", "--out", str(out_b), "--threads", "1"])
        assert sb["fields_hash"] == s["fields_hash"], (sb["fields_hash"], s["fields_hash"])

        # overwrite refusal and explicit approval flow
        err = jrun(["run", "examples/cases/plate_static.json", "--out", str(out_a), "--threads", "2"], expect=4)
        assert err["error"]["code"] == "output_exists", err
        plan = jrun(["plan", "examples/cases/plate_static.json", "--out", str(out_a), "--threads", "2", "--overwrite"])
        assert plan["approval"] == "confirm" and "overwrite_requested" in plan["approval_reasons"], plan
        err = jrun(["run", "examples/cases/plate_static.json", "--out", str(out_a), "--threads", "2", "--overwrite"], expect=4)
        assert err["error"]["code"] == "approval_required", err
        ok = jrun(["run", "examples/cases/plate_static.json", "--out", str(out_a), "--threads", "2", "--overwrite", "--approve", plan["plan_hash"]])
        assert ok["verdict"] == "verified", ok

        # approval mismatch
        err = jrun(["run", "examples/cases/plate_static.json", "--out", str(tmp / "plane_mismatch"), "--approve", "deadbeef"], expect=4)
        assert err["error"]["code"] == "approval_mismatch", err

        # confirm mode for budget above balanced default
        out_c = tmp / "plate_big"
        err = jrun(["run", "examples/cases/plate_static.json", "--out", str(out_c), "--memory-mb", "8192"], expect=4)
        assert err["error"]["code"] == "approval_required", err
        plan_c = jrun(["plan", "examples/cases/plate_static.json", "--out", str(out_c), "--memory-mb", "8192"])
        assert plan_c["approval"] == "confirm" and "resources_above_balanced_default" in plan_c["approval_reasons"], plan_c
        okc = jrun(["run", "examples/cases/plate_static.json", "--out", str(out_c), "--memory-mb", "8192", "--approve", plan_c["plan_hash"]])
        assert okc["verdict"] == "verified"

        # blocked confirmation: units omitted
        bad_units = tmp / "no_units.json"
        case = json.loads((ROOT / "examples/cases/plate_static.json").read_text())
        del case["units"]
        case["mesh"]["path"] = str(ROOT / "examples/meshes/plate.msh")
        bad_units.write_text(json.dumps(case))
        chk = jrun(["check", str(bad_units)])
        assert any(c["id"] == "units_defaulted" for c in chk["confirmations_needed"]), chk
        plan_b = jrun(["plan", str(bad_units)])
        assert plan_b["approval"] == "blocked", plan_b
        err = jrun(["run", str(bad_units)], expect=4)
        assert err["error"]["code"] == "confirmation_required", err

        # invalid case -> schema/validation exit 2
        invalid = json.loads((ROOT / "examples/cases/plate_static.json").read_text())
        invalid["analysis"]["type"] = "modal"
        invalid["mesh"]["path"] = str(ROOT / "examples/meshes/plate.msh")
        inv_path = tmp / "invalid.json"
        inv_path.write_text(json.dumps(invalid))
        err = jrun(["run", str(inv_path)], expect=2)
        assert err["error"]["code"] == "not_supported", err

        # tolerance loosening rejected
        tol = json.loads((ROOT / "examples/cases/plate_static.json").read_text())
        tol["mesh"]["path"] = str(ROOT / "examples/meshes/plate.msh")
        tol["tolerances"] = {"energy_balance": 0.5}
        tol_path = tmp / "tol.json"
        tol_path.write_text(json.dumps(tol))
        err = jrun(["check", str(tol_path)], expect=2)
        assert err["error"]["code"] == "validation_error", err

        # thermal case with acceptance pass
        out_t = tmp / "thermal"
        th = jrun(["run", "examples/cases/plate_thermal.json", "--out", str(out_t)])
        assert th["verdict"] == "verified" and th["acceptance_outcome"] == "pass", th
        assert abs(th["metrics"]["max_heat_flux_w_m2"] - 1000.0) < 1e-6, th["metrics"]
        tr = json.loads(run(["result", str(out_t), "--full"]).stdout)
        assert any(c["id"] == "temperature_sanity" and c["status"] == "pass" for c in tr["checks"])
        assert not any(c["id"] == "radiation_convergence" for c in tr["checks"])

        # batch: two jobs, one failing does not stop the other
        bad = json.loads((ROOT / "examples/cases/plate_static.json").read_text())
        bad["mesh"]["path"] = str(ROOT / "examples/meshes/plate.msh")
        bad["analysis"]["type"] = "modal"
        bad_path = tmp / "batch_bad.json"
        bad_path.write_text(json.dumps(bad))
        man = {
            "schema": "crucible.batch.v2",
            "cases": [str(ROOT / "examples/cases/plate_static.json"), str(bad_path), str(ROOT / "examples/cases/plate_thermal.json")],
            "out_dir": str(tmp / "batch_out"),
        }
        man_path = tmp / "batch.json"
        man_path.write_text(json.dumps(man))
        bo = jrun(["batch", str(man_path)])
        assert bo["passed"] == 2 and bo["failed"] == 1, bo
        assert (tmp / "batch_out" / "batch.jsonl").exists()

        # gci manifest needs at least three levels
        gman = {"schema": "crucible.gci.v2", "metric": "max_von_mises_pa", "levels": [{"run": str(out_a), "h": 2.0}, {"run": str(out_b), "h": 1.0}]}
        gp = tmp / "gci.json"; gp.write_text(json.dumps(gman))
        err = jrun(["gci", str(gp)], expect=2)
        assert err["error"]["code"] == "validation_error", err

        # MCP smoke
        req = "\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "version", "arguments": {}}}),
            json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "vv", "arguments": {"run": True}}}),
        ]) + "\n"
        p = subprocess.run([str(BIN), "mcp"], input=req, text=True, capture_output=True, cwd=ROOT)
        lines = [json.loads(x) for x in p.stdout.strip().splitlines()]
        assert len(lines) == 4, p.stdout
        assert lines[0]["result"]["serverInfo"]["name"] == "crucible"
        assert lines[1]["result"]["tools"]
        ver = json.loads(lines[2]["result"]["content"][0]["text"])
        assert ver["product"] == "crucible"
        assert lines[3]["result"]["isError"] is False

        # blood-native case program
        env = dict(os.environ)
        env["PATH"] = os.path.expanduser("~/.blood/bin") + ":" + env.get("PATH", "")
        p = subprocess.run(["blood", "run", "blood_case.main", "--", "check"], text=True, capture_output=True, cwd=ROOT, env=env)
        assert p.returncode == 0, p.stdout + p.stderr
        assert json.loads(p.stdout.strip().splitlines()[-1])["valid"] is True

        # Phase 1: unknown keys rejected
        unk = json.loads((ROOT / "examples/cases/plate_static.json").read_text())
        unk["mesh"]["path"] = str(ROOT / "examples/meshes/plate.msh")
        unk["bogus"] = 1
        up = tmp / "unknown.json"; up.write_text(json.dumps(unk))
        err = jrun(["run", str(up)], expect=2)
        assert err["error"]["code"] == "schema_error", err
        unk2 = json.loads((ROOT / "examples/cases/plate_static.json").read_text())
        unk2["mesh"]["path"] = str(ROOT / "examples/meshes/plate.msh")
        unk2["analysis"]["extra"] = True
        up2 = tmp / "unknown2.json"; up2.write_text(json.dumps(unk2))
        err = jrun(["check", str(up2)], expect=2)
        assert err["error"]["code"] == "schema_error" and "analysis.extra" in str(err["error"].get("field")), err

        # Phase 1: exit 3 singular and exit 8 verification failure
        sing = json.loads((ROOT / "examples/cases/plate_static.json").read_text())
        sing["name"] = "plate_unconstrained"; sing["mesh"]["path"] = str(ROOT / "examples/meshes/plate.msh")
        del sing["constraints"]
        sp = tmp / "singular.json"; sp.write_text(json.dumps(sing))
        sout = tmp / "run_singular"
        err = jrun(["run", str(sp), "--out", str(sout)], expect=3)
        assert err["error"]["code"] == "singular_system", err
        assert (sout / "failure.json").exists() and not (sout / "fields.vtu").exists()

        tight = json.loads((ROOT / "examples/cases/plate_static.json").read_text())
        tight["name"] = "plate_tight"; tight["mesh"]["path"] = str(ROOT / "examples/meshes/plate.msh")
        tight["tolerances"] = {"linear_residual": 1e-30}
        tp = tmp / "tight.json"; tp.write_text(json.dumps(tight))
        tout = tmp / "run_tight"
        err = jrun(["run", str(tp), "--out", str(tout)], expect=8)
        assert err["error"]["code"] == "verification_failed", err
        trf = json.loads((tout / "result.json").read_text())
        assert trf["verdict"] == "failed" and "linear_residual" in trf["failed_checks"] and len(trf["artifacts"]) == 0
        assert not (tout / "fields.vtu").exists() and not (tout / "plots").exists() and not (tout / "report.html").exists()

        # Phase 1: mm_t_s end to end
        out_mm = tmp / "mmts"
        mm = jrun(["run", "examples/cases/plate_mmts.json", "--out", str(out_mm)])
        assert mm["verdict"] == "verified" and mm["acceptance_outcome"] == "pass", mm
        assert abs(mm["metrics"]["max_displacement_m"] - 1.0307764064044154e-4) < 1e-12
        assert abs(mm["metrics"]["max_von_mises_pa"] - 1.0e8) < 1e-3

        # Phase 1: Q8, H8 and T10 patch cases with boundary traction
        for name, expected_disp in [("plate_q8", 0.10307764064044156), ("cube_h8", 0.1060660171779821), ("cube_t10", 0.10606601717797866)]:
            out_p = tmp / name
            r = jrun(["run", f"examples/cases/{name}.json", "--out", str(out_p)])
            assert r["verdict"] == "verified" and r["acceptance_outcome"] == "pass", (name, r)
            assert abs(r["metrics"]["max_von_mises_pa"] - 100.0) < 1e-5, (name, r["metrics"])
            assert abs(r["metrics"]["max_displacement_m"] - expected_disp) < 1e-6, (name, r["metrics"])

        # Phase 1: report regenerates plots byte-identically and flags drift
        rep_out = tmp / "plate_regen"
        r = jrun(["run", "examples/cases/plate_static.json", "--out", str(rep_out)])
        res_doc = json.loads((rep_out / "result.json").read_text())
        stored = {a["path"]: a["sha256"] for a in res_doc["artifacts"]}
        shutil.rmtree(rep_out / "plots")
        rep = jrun(["report", str(rep_out)])
        assert rep["plots_regenerated"] is True and rep["stale"] is False, rep
        import hashlib
        for rel in ["plots/displacement.png", "plots/von_mises.png"]:
            h = hashlib.sha256((rep_out / rel).read_bytes()).hexdigest()
            assert h == stored[rel], (rel, h, stored[rel])
        # drift test on a copied case and mesh
        ddir = tmp / "drift"; ddir.mkdir()
        shutil.copy(ROOT / "examples/meshes/plate.msh", ddir / "plate.msh")
        dcase = json.loads((ROOT / "examples/cases/plate_static.json").read_text())
        dcase["mesh"]["path"] = "plate.msh"
        (ddir / "case.json").write_text(json.dumps(dcase))
        dout = tmp / "drift_run"
        jrun(["run", str(ddir / "case.json"), "--out", str(dout)])
        r0 = jrun(["result", str(dout)])
        assert r0["stale"] is False, r0
        mtext = (ddir / "plate.msh").read_text().replace("0 0 0\n1 0 0\n1 1 0\n0 1 0", "0 0 0\n1.001 0 0\n1 1 0\n0 1 0")
        (ddir / "plate.msh").write_text(mtext)
        r1 = jrun(["result", str(dout)])
        assert r1["stale"] is True and "mesh" in r1["drift"], r1
        rep_d = jrun(["report", str(dout)])
        assert rep_d["stale"] is True, rep_d

        # Phase 1: v1 convert produces a valid runnable case
        cdir = tmp / "conv"; (cdir / "meshes").mkdir(parents=True); (cdir / "jobs").mkdir(parents=True)
        shutil.copy(ROOT / "examples/meshes/lug_bracket.msh", cdir / "meshes/lug_bracket.msh")
        v1 = {
            "schema_version": 1, "name": "lug_conv", "mesh": "../meshes/lug_bracket.msh", "units": "SI", "analysis": "static",
            "material": {"E": 71700000000.0, "nu": 0.33, "rho": 2810.0},
            "boundary_conditions": [
                {"type": "constraint", "set": "fixed_base"},
                {"type": "force", "set": "pin_bore", "components": [0.0, -81.52173913043478, 0.0]},
            ],
            "resources": {"profile": "balanced"}, "vtk": False,
        }
        v1p = cdir / "jobs/lug.json"; v1p.write_text(json.dumps(v1))
        conv = jrun(["convert", str(v1p), "--out", str(cdir / "jobs/case.json")])
        assert conv["schema"] == "crucible.convert.v2" and conv["analysis"] == "static_linear", conv
        chk = jrun(["check", str(cdir / "jobs/case.json")])
        assert chk["valid"] is True and chk["domain_elements"] == 1478, chk
        crun = jrun(["run", str(cdir / "jobs/case.json"), "--out", str(tmp / "conv_run")])
        assert crun["verdict"] == "verified" and abs(crun["metrics"]["max_von_mises_pa"] - 1.65555e8) < 1e7, crun

        # Phase 1: case new scaffold compiles and checks
        scaffold_dir = ROOT / "examples" / "_verify_scaffold"
        if scaffold_dir.exists():
            shutil.rmtree(scaffold_dir)
        try:
            cn = jrun(["case", "new", "examples/_verify_scaffold", "--mesh", "examples/meshes/q8_plate.msh"])
            assert cn["schema"] == "crucible.case-new.v2", cn
            p = subprocess.run(["blood", "run", "case_main.main", "--", "check"], text=True, capture_output=True, cwd=scaffold_dir, env=env)
            assert p.returncode == 0, p.stdout + p.stderr
            out_chk = json.loads(p.stdout.strip().splitlines()[-1])
            assert out_chk["valid"] is True and out_chk["domain_elements"] == 1, out_chk
        finally:
            shutil.rmtree(scaffold_dir, ignore_errors=True)

        # vv now includes Q4, Q8, H8, T10, H8 bending and thermal Q4
        vv2 = jrun(["vv", "--run"])
        assert vv2["passed"] == 8 and vv2["failed"] == 0, vv2

        print(json.dumps({"verify": "pass", "checks": 28}))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
