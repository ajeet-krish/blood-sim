---
name: crucible
description: Run verified linear static and steady thermal finite element analyses with the Blood Crucible CLI or MCP server on Gmsh MSH 4.1 meshes (T10, H8, Q4, Q8). Use for compact JSON evidence, fail-closed mandatory checks, approval policy, sign-off packs, VTU fields, reports and V&V benchmarks.
---

# Crucible (v2 slice)

Binary: `build/crucible` (build with `blood build crucible.main -o ./build/crucible`).
Contract: `docs/contract-v2.md`, schema `schema/case-v2.schema.json`.

## Flow

```sh
build/crucible capabilities
build/crucible inspect mesh.msh [--scaffold]
build/crucible check case.json
build/crucible plan case.json
build/crucible run case.json --out runs/<name> [--approve <plan_hash>]
build/crucible result runs/<name> [--full]
build/crucible check runs/<name>        # acceptance: exit 0 only on pass
build/crucible report runs/<name>
```

Never guess set names, fields or metrics: `capabilities`, `inspect`, the
schema and `docs/agent-usage.md` are authoritative.

## `blood-sim` Orchestrator & Thermo / Plot / Parity Verbs

Binary: `build/blood-sim` (build with `BLOOD_TOOLCHAIN=local blood build --release sdk.main -o ./build/blood-sim`).

```sh
build/blood-sim doctor
build/blood-sim init part.step --physics static --material al7075 --pure-blood --out sim
build/blood-sim plot fields.vtu --out multiview.png
build/blood-sim plot2d spec.json --out chart.png [--svg chart.svg]
build/blood-sim figure spec.json --out fig.png
build/blood-sim parity actual1.json [actual2.json ...] --spec gates.json --out parity_dir
build/blood-sim thermo-ch4 --p-bar 80 --t-k 120
build/blood-sim thermo-sweep --p-bar 80 --t-min 115 --t-max 700 --n 120 --out sweep.json --plot-png ch4.png --plot-svg ch4.svg
build/blood-sim nozzle-basis [spec.json] --out basis.json --plot-png nozzle.png --plot-svg nozzle.svg
build/anvil step-audit part.step [--out audit.json]
build/anvil step-sections channel.step [--n-channels 60] [--t-wall 1.0] [--w-scale 1.0] [--h-scale 1.0] --out geom.json [--csv geom.csv]
build/anvil sector-mesh spec.json --out mesh.msh [--vtu mesh.vtu] [--report report.json]
build/bloodcfd axisym-nozzle spec.json --out res.json [--bc-csv wall_bc.csv] [--vtu field.vtu] [--plot-png plot.png] [--plot-svg plot.svg]
build/bloodcfd axisym-plume spec.json --out res.json [--vtu field.vtu] [--plot-png plot.png] [--plot-svg plot.svg]
build/bloodcfd regen-1d spec.json --out res.json [--csv march.csv] [--plot-png plot.png] [--plot-svg plot.svg]
build/crucible regen-cht spec.json --out res.json [--vtu temp.vtu] [--temp-json temp.json]
build/crucible tca-fea spec.json --out res.json [--vtu field.vtu]
```

- `packages/thermo`: Pure-Blood Setzmann–Wagner (1991) supercritical $\text{CH}_4$ Helmholtz EOS (`state_pt`, `state_ph`, `pseudocritical_t_k`, viscosity, conductivity) and 1D isentropic nozzle + Rao contour evaluator.
- `packages/plot`: Pure-Blood 2D SVG & PNG chart renderer (`ChartSpec`, dual-y-axis, log scale, horizontal limit lines, line & bar charts).
- `blood-sim parity` exits `8` (fail-closed) whenever any metric exceeds `rel_tol` and `abs_tol`, writing `parity.json`, `report.md`, and `report.html`.

## Rules

- stdout is one compact JSON object; logs are in `logs/solver.log`.
- Read `verdict`, `failed_checks`, `acceptance.outcome` and `caveats` before relaying numbers. `failed` (exit 8) must never be reported as verified.
- `plan.approval`: `auto` runs headlessly; `confirm` needs `--approve <plan_hash>`; `blocked` needs the case fixed (confirmations) and cannot be bypassed by approval.
- Existing output directory with a different plan needs `--overwrite`, which itself needs explicit approval.
- Cases may only tighten tolerances (`linear_residual`, `reaction_balance`, `equilibrium`, `energy_balance`).
- Supported: static_linear (solid_3d, plane_stress, plane_strain) and steady_thermal (solid_3d, plane). Units si or mm_t_s (static only). Thermal SI only.
- MCP: `build/crucible mcp` exposes the same verbs as JSON-RPC tools.
- Scope limits: docs/limitations.md. Implementation deltas: docs/implementation-status.md.
