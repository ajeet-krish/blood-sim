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

        print(json.dumps({"verify": "pass", "checks": 17}))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
