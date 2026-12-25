# Crucible Agent Usage (v2, first verified slice)

All contract commands print one compact JSON object on stdout and use the
unified exit codes 0, 1, 2, 3, 4, 5, 8. Solver logs stay in files.

## Workflow

```sh
crucible capabilities
crucible inspect examples/meshes/lug_bracket.msh [--scaffold]
crucible check examples/cases/lug_static.json
crucible plan examples/cases/lug_static.json
crucible run examples/cases/lug_static.json --out runs/lug_static
crucible result runs/lug_static           # compact summary; --full for result.json
crucible report runs/lug_static           # deterministic report.md and report.html
crucible check runs/lug_static            # acceptance outcome; exit 0 only on pass
crucible vv --list
crucible vv --run
```

Approval policy:
- `plan` returns `approval: auto | confirm | blocked`.
- `auto` runs headlessly; `run` records `approval.mode: auto`.
- `confirm` needs the exact `plan_hash` from `plan` via `--approve <hash>`. Reasons include overwrite, force-budget, caller resources above the balanced defaults (threads <= 4, memory <= 4096 MB, timeout <= 600 s), and estimated memory above the declared budget.
- `blocked` has unresolved confirmations (for example `units_defaulted`); fix the case and re-plan. `--approve` cannot bypass it.
- An existing output directory for a different plan returns `output_exists` (exit 4) unless `--overwrite` is given, which itself makes the plan `confirm`.
- A repeated run with the same plan and a completed verified directory returns `reused: true`.

## JSON case format

See `schema/case-v2.schema.json` and `docs/contract-v2.md`. Minimal static case:

```json
{
  "schema": "crucible.case.v2",
  "name": "plate_patch",
  "mesh": { "path": "../meshes/plate.msh", "format": "msh41" },
  "units": { "system": "si" },
  "analysis": { "type": "static_linear", "formulation": "plane_stress", "thickness": 1.0 },
  "materials": [ { "id": "mat", "E": 1000.0, "nu": 0.25 } ],
  "assignments": [ { "set": "plate", "material": "mat" } ],
  "constraints": [
    { "type": "constraint", "set": "left", "dofs": ["ux"] },
    { "type": "constraint", "nodes": [1], "dofs": ["uy"] }
  ],
  "loads": [ { "type": "traction", "set": "right", "vector": [100.0, 0.0] } ],
  "acceptance": [ { "metric": "max_von_mises_pa", "op": "le", "limit": 120.0, "source": "allowance" } ]
}
```

Selectors: `set` (physical group name from inspect), `nodes` (mesh node ids),
or `all: true`. Supported static analyses: `static_linear` with `solid_3d`,
`plane_stress`, `plane_strain`; loads `nodal_force`, `pressure`, `traction`.
Supported thermal: `steady_thermal` with `solid_3d`, `plane`; thermal entries
`temperature`, `heat_flux` (W/m2), `convection` (`h`, `t_inf`),
`radiation` (`emissivity`, `t_surround`), plus `heat_generation` (W/m3) on
domain sets. Elements: T10, H8 (3D), Q4, Q8 (2D); boundary elements Tri3,
Tri6, Quad4, Quad8 (3D) and Line2, Line3 (2D).

Units: SI default; `mm_t_s` supported for static only (length mm, stress MPa,
density t/mm3, force N). Thermal requires SI. Omitting `units` raises the
blocking confirmation `units_defaulted`. Results and metrics are always SI.
Tolerances: only `linear_residual`, `reaction_balance`, `equilibrium`,
`energy_balance` (static) and `linear_residual`, `energy_balance` (thermal)
can be tightened; looser values are rejected.

## Blood-native cases

Typed cases use `crucible.case_build` constructors and
`crucible.cli.case_main`:

```blood
let c = crucible.case_build.static_case("my_case", "mesh.msh", .Solid3d, 0.0, crucible.case_build.material_static("steel", 2.0e11, 0.3), "solid")
c.constraints.push(crucible.case_build.constraint_all(crucible.case_build.target_set("fixed"), 3, 0.0))
c.loads.push(crucible.case_build.pressure("tip", 1.0e6))
c.acceptance.push(crucible.case_build.acceptance_le("max_von_mises_pa", 1.0e8, "allowable"))
crucible.cli.case_main(c)
```

Run verbs through the Blood toolchain: `blood run <package>.main -- check`,
`-- plan`, `-- run [--out dir] [--approve hash]`. A working example lives in
`examples/blood_case`.

## Exit codes and errors

| Exit | Codes |
|---|---|
| 0 | verified or usable_with_caveats solve; acceptance pass for check |
| 1 | internal error |
| 2 | usage_error, schema_error, validation_error, not_supported, io_error, bad_mesh, bad_units |
| 3 | singular_system, nonfinite (failure.json written, no verified claim) |
| 4 | confirmation_required, approval_required, approval_mismatch, output_exists, over_budget |
| 5 | cancelled, timeout (reserved) |
| 8 | verification_failed, acceptance_failed, acceptance_unknown |

Every non-zero exit prints `{"error":{"code","message","field","hint","exit_code","next"}}`.

## MCP

`crucible mcp` serves JSON-RPC 2.0 over stdio: `initialize`, `ping`,
`tools/list`, `tools/call`. Tools: version, capabilities, inspect, check,
plan, run (with optional approve/out), result (optional full), report, vv,
batch, gci. Each tool call returns one JSON payload in `content[0].text`
with `isError` set on non-zero exits. Cancellation is closing stdin or
killing the server.

## Batch and GCI

Batch manifest:

```json
{ "schema": "crucible.batch.v2", "cases": ["case_a.json", "case_b.json"], "out_dir": "batch_out" }
```

`batch` runs each case (auto-approval applies per job), continues after
failures and writes `batch.jsonl`.

GCI manifest: `{"schema":"crucible.gci.v2","metric":"max_von_mises_pa","tolerance":0.05,"levels":[{"run":"coarse_dir","h":2.0},{"run":"medium_dir","h":1.0},{"run":"fine_dir","h":0.5}]}`.
At least three levels with decreasing h are required; outcome is pass, fail
or unknown; non-pass exits 8.

## Limits of this build

Read `docs/implementation-status.md` before relying on a contract feature.
Known gaps include no v1 converter, no parameterized sweep overrides (sweep
runs explicit variants), no run-directory inspection through `inspect`, no
drift detection, and proof of the two Q4 benchmarks only.
