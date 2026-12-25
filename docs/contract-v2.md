# Crucible v2 Contract

Status: draft for sign-off. Date: 2026-12-24.

This document defines the contract for the Crucible member of the `blood-sim`
workspace. It governs the first verified slice (`static_linear` and
`steady_thermal`) and the safety spine shared by every later analysis.

No solver code exists at this revision. Implementation starts only after this
document is signed off.

Related documents:
- `docs/architecture.md`: package layout, solver pipeline and V&V design.
- `README.md`: product overview and build instructions.

## 1. Scope of this contract

In scope for the first verified release:
- Linear static structural analysis (3D solid and 2D plane stress or plane
  strain) with T10, H8, Q4 and Q8 elements.
- Steady thermal analysis (3D solid and 2D plane with thickness) with T10,
  H8, Q4 and Q8 elements, multi-material regions, volumetric heat
  generation, prescribed temperature, boundary heat flux, convection and
  radiation.
- Typed Blood-native case files as the authored input format, with a JSON
  projection for machine and external use.
- Policy-driven approval, fail-closed verification, units audit, sign-off
  pack, reports, plots, VTU export, batch, sweep, GCI, MCP, and the v1
  converter.

Out of scope for this release (declared `planned` in `capabilities` and
rejected with `not_supported`): modal, thermoelastic, buckling, nonlinear,
plasticity, contact and tied interfaces, composites, fatigue, harmonic and
transient dynamics, exchange coupling, mesh refinement generation, and every
analysis not listed above.

Planned physics order after the first release:
1. Modal and thermoelastic.
2. Buckling and geometric nonlinear.
3. Plasticity and contact (unilateral, tied and bolted, thermal contact).
4. Composites and fatigue.
5. Harmonic and transient dynamics.
6. Exchange coupling with `blood-cfd` under the workspace exchange contract.

## 2. Invariants

These invariants are solver-owned. A case may tighten a threshold; it may not
loosen one.

1. **One model, two surfaces.** The Blood-native case types are canonical. The
   JSON case is a lossless projection of the same model, validated against a
   published JSON Schema. Both surfaces run the same validation, planning,
   solver and verification code.
2. **Fail closed.** A mandatory verification check failure returns exit 8 with
   error code `verification_failed`. The result is labelled `failed`, no plots
   or field outputs are published, and the result is never described as
   verified.
3. **Deterministic evidence.** For the same case, mesh, build and platform, the
   engineering values, `fields_hash`, `plan_hash`, `evidence_hash` and report
   text are identical across thread counts. Timings and wall-clock stamps are
   excluded from hashed content.
4. **Approval is recorded.** Every run has an approval record with `mode`
   (`auto` or `explicit`), the exact `plan_hash`, and any acknowledgements.
   Auto-approval applies only to fully resolved, in-budget, in-scope runs.
5. **Units are declared and audited.** Every input quantity has a declared
   unit system. Every conversion is written to `units_audit` in the result.
   Mixed, incomplete or unsupported declarations are rejected.
6. **Outputs publish atomically.** A run directory is staged in a hidden
   sibling and published by rename. An existing published run directory is not
   overwritten without explicit approval bound to the new `plan_hash`.
7. **stdout is data.** Contract commands print compact UTF-8 JSON on stdout.
   Solver logs, progress and diagnostics go to files under the run directory
   or to stderr, never to stdout.
8. **No silent skipping.** Unsupported elements, unassigned material regions,
   unresolved selectors and skipped mandatory checks fail validation or
   verification. They are never ignored.
9. **Thresholds are not job-controlled.** Mandatory check definitions and
   limits come from the solver registry. A case can only lower the numeric
   tolerance used for comparison (tighten).
10. **Only the registry speaks.** Analyses, elements, checks, metrics, plots,
    units, exit codes, error codes and MCP tool schemas come from one Blood
    registry value. `capabilities` and `mcp` are generated from it, and tests
    reject incomplete declarations.

## 3. Authoring surfaces

### 3.1 Blood-native case (primary)

A case is a typed Blood value built with the `crucible` library. The
scaffolded layout is a Blood package:

```text
my-case/
  package.blood        // depends on the crucible package, entry "my-case.main"
  case.blood           // pub fn case() -> crucible.Case
  main.blood           // pub fn main() -> u8 { crucible.cli.case_main(case()) }
  mesh.msh             // referenced relative to the package
```

`crucible.cli.case_main(case)` implements the same verbs, flags, JSON output,
approval policy, run directory layout and exit codes as the `crucible` binary.
It is invoked through the Blood toolchain:

```sh
blood run my-case.main -- check
blood run my-case.main -- plan
blood run my-case.main -- run
blood run my-case.main -- result runs/my-case-<hash>
```

The standalone `crucible` binary serves:
- JSON cases (the secondary surface, Section 3.2);
- meshes (`inspect`), run directories (`result`, `report`, `check`),
  `capabilities`, `doctor`, `vv`, `batch`, `sweep`, `gci`, `mcp`,
  `convert` and `case new`.

New Blood cases are scaffolded with:

```sh
crucible case new <dir> --mesh <file.msh>
```

The scaffold produces a compiling Blood package with typed placeholders for
materials, regions, constraints, loads, acceptance and outputs, and a comment
block listing resolved physical sets from the mesh.

Illustrative Blood case (the field names in this document are normative; the
exact constructor helper names are locked by library tests):

```blood
pub fn case() -> crucible.Case {
    crucible.Case {
        name: "lug_bracket_pull_15kn",
        mesh: crucible.msh("mesh.msh"),
        units: .si,
        analysis: .static_linear(formulation: .solid_3d),
        materials: [
            crucible.Material.linear_elastic_isotropic(
                id: "al7075_t6", E: 71.7e9, nu: 0.33, rho: 2810.0),
        ],
        assignments: [crucible.assign_region("lug_solid", "al7075_t6")],
        constraints: [crucible.constraint_fixed(set: "base_fixed")],
        loads: [crucible.pressure(set: "bore_surface", pa: 22.0e6)],
        thermal: [],
        heat_generation: [],
        acceptance: [
            crucible.Criterion.le(
                metric: "max_von_mises_pa",
                limit: 503.0e6,
                source: "7075-T6 yield allowable, drawing note 3"),
        ],
        outputs: crucible.Outputs.standard(),
        resources: crucible.Resources.balanced(),
    }
}
```

### 3.2 JSON case (secondary machine interface)

A JSON case is the identical model encoded with `std.Json` derives and
validated by `check`. Schema identifier: `crucible.case.v2`. File:
`schema/case-v2.schema.json`.

```json
{
  "schema": "crucible.case.v2",
  "name": "lug_bracket_pull_15kn",
  "mesh": { "path": "mesh.msh", "format": "msh41" },
  "units": { "system": "si" },
  "analysis": { "type": "static_linear", "formulation": "solid_3d" },
  "materials": [
    { "id": "al7075_t6", "E": 71700000000.0, "nu": 0.33, "rho": 2810.0 }
  ],
  "assignments": [ { "set": "lug_solid", "material": "al7075_t6" } ],
  "constraints": [ { "type": "constraint", "set": "base_fixed", "dofs": "all", "value": 0.0 } ],
  "loads": [ { "type": "pressure", "set": "bore_surface", "value": 22000000.0 } ],
  "thermal": [],
  "heat_generation": [],
  "acceptance": [
    { "metric": "max_von_mises_pa", "op": "le", "limit": 503000000.0,
      "source": "7075-T6 yield allowable, drawing note 3" }
  ],
  "outputs": { "vtu": true, "report": true, "plots": true },
  "resources": { "profile": "balanced", "threads": 5, "memory_mb": 4096, "timeout_s": 600 }
}
```

Rules:
- JSON keys are fixed. Unknown keys are `schema_error` (exit 2). Missing
  required keys are `schema_error` with a `field` path and a `hint`.
- Numeric values are finite JSON numbers; strings are UTF-8; `schema` must
  equal `crucible.case.v2`.
- Paths are resolved relative to the case file (or to the case package root
  for Blood cases). Symlink and traversal rules are recorded in the planning
  record; absolute paths are permitted but only their hash enters evidence.
- The Blood case type and the JSON schema are kept aligned by a drift test:
  every field has a JSON name, unit, and required or optional status in the
  registry.

### 3.3 Case fields

Common fields:

| Field | Type | Required | Notes |
|---|---|---|---|
| `name` | string, 1 to 64 chars `[a-z0-9_]+` | yes | run directory base name when `--out` is absent |
| `mesh` | object | yes | `path`, `format` (`msh41`), optional `quality_acknowledgement` |
| `units` | object | no | defaults to `si`; omitting it raises the blocking confirmation `units_defaulted` |
| `analysis` | object | yes | `type` plus `formulation` and analysis fields |
| `materials` | array | yes | at least one; ids unique |
| `assignments` | array | yes | `{ "set": <volume physical set>, "material": <id> }`; every volume element must be assigned exactly once; overlap is a validation error |
| `constraints` | array | analysis-dependent | static only |
| `loads` | array | analysis-dependent | static only |
| `thermal` | array | analysis-dependent | thermal only |
| `heat_generation` | array | no | thermal only; `{ "set": <volume set>, "value": <W/m3> }` |
| `acceptance` | array | no | user criteria; each needs `metric`, `op`, `limit`, `source` |
| `tolerances` | object | no | optional map of check id to numeric limit; may only tighten the solver default |
| `outputs` | object | no | defaults `{ "vtu": true, "report": true, "plots": true }` |
| `resources` | object | no | defaults `{ "profile": "balanced", "threads": <half hardware>, "memory_mb": 4096, "timeout_s": 600 }`; `force` is only accepted through the CLI and forces explicit approval |

Mesh object:
- `path` is the MSH 4.1 file, resolved relative to the case file or case
  package root. `format` must be `msh41` in this release.
- `quality_acknowledgement` is optional. When present it must be an object
  with `accept: true` and a non-empty `reason` string. It resolves the
  blocking confirmation `mesh_quality_advisory` and is recorded in the plan,
  sign-off pack and report.

Verification tolerance overrides (`tolerances`):
- Keys must be mandatory check ids for the selected analysis; unknown check
  ids are rejected with `schema_error`.
- Only checks with numeric limits can be overridden. A new limit must be at
  least as strict as the solver default: smaller or equal for `le` and
  `abs_le`, larger or equal for `ge`. A looser or equal-to-default value is
  rejected; equal is accepted but recorded as an override. The effective
  limit and an `override: true` flag appear in the check record.
- `eq_true` checks cannot be overridden.

Analysis object:

| `analysis.type` | `formulation` | Extra fields |
|---|---|---|
| `static_linear` | `solid_3d` | none |
| `static_linear` | `plane_stress` or `plane_strain` | `thickness` (length units, > 0) |
| `steady_thermal` | `solid_3d` | none |
| `steady_thermal` | `plane` | `thickness` (length units, > 0) |

Any other `analysis.type` is `not_supported` (exit 2) in this release.
`static_linear` also accepts optional `allow_zero_load` (boolean, default
false); see the static load rule below.

Material fields:

| Field | Used by | Constraint |
|---|---|---|
| `id` | all | unique non-empty string |
| `E` | static | `E > 0` |
| `nu` | static | `-1 < nu < 0.5` |
| `rho` | optional | `rho > 0` when present; not used by the slice solvers |
| `alpha` | optional | accepted and recorded, not used by the slice solvers |
| `k` | thermal | `k > 0` |
| `cp` | optional | `> 0` when present; not used by the slice solvers |

The slice supports isotropic linear elastic and isotropic linear conduction
only. Orthotropic, temperature-dependent and plastic properties are
`not_supported`.

Static boundary conditions and loads:

| Type | Fields | Meaning |
|---|---|---|
| `constraint` | `set` or `nodes` or `all: true`, `dofs` (`"all"` or component list), optional `value` (length, default 0) | Prescribed displacement on the selected degrees of freedom. Components are `ux`, `uy`, `uz`; `uz` is rejected for 2D formulations. |
| `nodal_force` | `set` or `nodes` or `all: true`, `components` (one value per dimension, force units) | The vector is applied to each selected node. |
| `pressure` | `set` (boundary physical set), `value` (stress units) | Scalar pressure on boundary faces (3D) or edges (2D), positive into the domain, along the inward normal. |
| `traction` | `set` (boundary physical set), `vector` (one value per dimension, stress units) | Global-axis traction on boundary faces (3D) or edges (2D), positive in the axis direction. |

A static case requires at least one load vector, pressure or traction, or a
nonzero prescribed constraint value. Otherwise validation fails with
`validation_error`, code `no_load`, unless `analysis.allow_zero_load` is
`true`. A zero-load case that is allowed runs with verdict
`usable_with_caveats` and caveat `zero_load`.

Thermal boundary conditions:

| Type | Fields | Meaning |
|---|---|---|
| `temperature` | `set` or `nodes` or `all: true`, `value` (K) | Prescribed temperature. |
| `heat_flux` | `set` (boundary set), `value` (W/m2) | Heat flux into the domain per unit boundary area. For 2D, area is edge length times thickness. |
| `convection` | `set` (boundary set), `h` (W/(m2 K)), `t_inf` (K) | Robin exchange `q_into = h (T_inf - T_s)`. Both `h > 0` and `t_inf` are required; there is no default sink temperature. |
| `radiation` | `set` (boundary set), `emissivity` (0 < e <= 1), `t_surround` (K) | Nonlinear exchange `q_out = e sigma (T_s^4 - T_surround^4)`, `q_into = -q_out`. Solved by a converged Newton or Picard iteration with the iteration history in the result. |

A thermal case requires at least one `temperature`, `heat_flux` or
`heat_generation` entry. Otherwise validation fails with
`validation_error`, code `no_thermal_load`.

Selectors:
- `set` names a physical group from the mesh (volume, surface or edge set as
  appropriate for the BC type). `inspect <mesh>` lists valid names and kinds.
- `nodes` is an explicit array of node ids from the mesh.
- `all: true` selects all nodes or all boundary faces of the appropriate
  dimension.
- A selector that resolves to no nodes or faces, has the wrong dimension for
  the BC type, or overlaps illegally is a validation error, never a silent
  no-op. Pressure and traction on a volume set, or a volume assignment naming
  a surface set, are rejected with hints.

Acceptance criteria:
- `metric` must be a metric published in `capabilities` for the analysis.
- `op` is `le`, `ge`, `between` (with `low` and `high`). Values are in SI.
- `source` is a non-empty string naming the requirement basis. Missing source
  is a `schema_error`.
- Multiple criteria are all evaluated. Outcome is `pass` only if every
  criterion passes; `unknown` if a criterion metric is absent or the case has
  no criteria; `fail` otherwise.

## 4. Units

Internal computation is always SI. A case declares one system in `units`:

| Quantity | `si` | `mm_t_s` |
|---|---|---|
| length, thickness | m | mm |
| force | N | N |
| stress, modulus, pressure, traction | Pa | MPa |
| density | kg/m3 | t/mm3 |
| acceleration (later) | m/s2 | mm/s2 |
| temperature, flux, convection, generation, conductivity, specific heat | SI | not supported in this release |

Rules:
- `mm_t_s` is supported for `static_linear` only. `steady_thermal` with
  `mm_t_s` is rejected with `not_supported` (thermal requires SI in this
  release).
- `units` omitted defaults to `si` and emits the blocking confirmation
  `units_defaulted`; the plan does not auto-approve until `units` is declared
  explicitly.
- All quantities in materials, BCs, acceptance limits and resources use the
  declared system. Metric names in results and acceptance always carry their
  SI unit suffix (for example `max_displacement_m`, `max_von_mises_pa`,
  `max_temperature_k`) and values are always SI, regardless of input system.
- The result contains `units_audit`: one entry per converted input quantity
  with `field`, `declared_unit`, `factor_to_si`, and `si_value`, plus
  `mesh_coordinate_factor`. For SI inputs the audit still lists the basis
  (`declared_si` or `default_si`).
- Reports may render a `display_units` choice from `outputs` (default `si`);
  display conversion never changes result values or hashes.

## 5. Command surface

All contract commands print compact JSON on stdout when stdout is not a TTY
and also when it is, unless `--pretty` is passed. `--pretty` changes
whitespace only, never content. Logs are files. These target sizes apply to
the compact default response: `capabilities` at most 2048 bytes, and
`plan`, `run`, `result` summaries at most 2048 bytes. Full evidence stays in
files and is reachable with `--full` or by reading the run directory.

| Verb | Purpose | Default stdout |
|---|---|---|
| `version` | product, contract, schema and build identity | compact object |
| `capabilities` | registry: analyses, elements, checks, metrics, units, verbs, schemas, exit codes; `--section`, `--all` | compact object, <= 2048 bytes |
| `doctor` | host CPU, threads, memory, backend availability, resolved default budgets | compact object |
| `inspect <target>` | target is a mesh (`.msh`), JSON case, or run directory. Mesh: nodes, elements by type, physical sets and kinds, bbox, quality summary, selectors; `--scaffold` adds a JSON case template. Run: identity and status summary. | compact object |
| `check <target>` | target is a case or a run directory. Case: schema and domain validation, assumptions, confirmations_needed. Run: acceptance outcome and margins (exit 0 pass, 8 fail or unknown). | compact object |
| `plan <case>` | resolve, estimate, policy decision, `plan_hash`, confirmations_needed, assumptions. Does not solve. | compact object |
| `run <case> [--approve <plan_hash>] [--out <dir>] [--threads N] [--memory-mb N] [--timeout-s N] [--force-budget] [--overwrite] [--no-vtu]` | validate, plan, approve by policy, solve, verify, publish. Reuses a valid completed run for the same `plan_hash` (`reused: true`). | compact evidence summary |
| `result <run_dir> [--full]` | read a completed or failed run; default compact summary, `--full` the complete `result.json` | compact object |
| `report <run_dir>` | render or re-render `report.md`, `report.html`, `plots/`; deterministic from run facts; flags input drift if the case or mesh hash changed | compact object |
| `vv [--list] [--run]` | list validated scope packs and benchmarks, or run them and write `vv_manifest.json` | compact object |
| `batch <manifest.json> [--out <dir>]` | run listed cases under shared caps; failing jobs do not stop the batch; writes `batch.jsonl` | compact final object with per-job verdicts |
| `sweep <manifest.json> [--compare]` | run parameter variants of a JSON case (blood cases sweep in Blood itself); shared caps; comparison table in output | compact final object |
| `gci <manifest.json>` | ASME V&V 20 grid convergence study over 3 or more mesh levels; returns pass, fail or unknown | compact object |
| `mcp` | stdio MCP server; tools generated from the registry; one payload per call in `content[0].text` | JSON-RPC on stdio |
| `convert <job-v1.json> [--out <case.json>]` | map a sim-contract-v2 job-v1 file to `crucible.case.v2`; reports unconvertible fields with hints | compact object |
| `case new <dir> --mesh <file.msh>` | scaffold a Blood case package | compact object |

Conventions:
- `result`, `report` and `check` on a run take the run directory as a
  positional argument (`<run_dir>`); `--out` sets the run directory for
  `run`. Without `--out`, the run directory is
  `<case_dir>/runs/<name>-<first 12 chars of plan_hash>`.
- `--no-vtu` is equivalent to `outputs.vtu = false` for that run and is part
  of the `plan_hash`.
- `--threads`, `--memory-mb`, `--timeout-s` above the default balanced profile
  or above the host limits are handled by the approval policy (Section 6).
- `--overwrite` and `--force-budget` never bypass approval; they change the
  plan's approval mode to explicit consent.
- Unknown flags are `usage_error` (exit 2). A missing target file is
  `io_error` (exit 2).

## 6. Approval policy

`plan` classifies the run into one of three approval modes:

| Mode | Condition | `run` behavior |
|---|---|---|
| (no plan) | Validation fails. | `validate`, `plan` and `run` exit 2 with the structured error; no `plan_hash` is issued. |
| `auto` | Validation passes; no blocking confirmations; estimated resources fit the default balanced profile and host limits; output directory is absent or holds a valid completed run for the same `plan_hash`; no force or overwrite was requested; analysis and element set are `stable` and in validated scope. | Runs headlessly and records `approval: { "mode": "auto", "plan_hash": ... }`. A supplied `--approve` must match the plan hash or the run is refused with exit 4, code `approval_mismatch`. |
| `confirm` | Validation passes with no blocking confirmations, but the run needs explicit consent: estimate exceeds the default profile or host limit, `--force-budget` or `--overwrite` was requested, or a caller-supplied resource limit is above the balanced default. An existing output directory for a different `plan_hash` requires `--overwrite` first; without it `run` refuses with exit 4, code `output_exists`. | Without `--approve <plan_hash>`: exit 4, code `approval_required`, with the exact `plan_hash` and reasons. With the matching hash: runs and records `mode: "explicit"`. |
| `blocked` | One or more blocking confirmations remain unresolved. | `run` exits 4, code `confirmation_required`, lists `confirmations_needed`, and does not issue an approvable plan hash. No `--approve` value can bypass this. |

Blocking confirmations in this release:
- `units_defaulted`: `units` was omitted. Resolution: declare `units`
  explicitly.
- `mesh_quality_advisory`: the mesh passes validity (positive Jacobians,
  finite coordinates, no degenerate elements) but violates an advisory
  quality metric. Resolution: set `mesh.quality_acknowledgement` to an object
  with `accept: true` and a non-empty `reason`. The acknowledgement is
  recorded in the plan, sign-off pack and report.

Each confirmation item has: `id`, `severity` (`blocking` or `advisory`),
`field` (case path), `message`, and `resolution` (what to change). A
confirmation is never resolved by an agent guessing; it is resolved by making
the case explicit.

`plan_hash` is the SHA-256 (lowercase hex) of canonical compact UTF-8 JSON
containing: the canonical resolved case in declared units (including the
declared units system), the mesh file SHA-256, resolved outputs and resources,
the effective solver policy (backend, preconditioner and tolerances), the
target output path, and the overwrite and force flags. Timings and host load
are excluded. Any change to case, mesh, flags or target path changes the
hash.

## 7. Exit codes and errors

Unified workspace exit taxonomy:

| Exit | Code class | Meaning |
|---|---|---|
| 0 | `ok` | Completed with verdict `verified` or `usable_with_caveats`; acceptance commands only when outcome is pass |
| 1 | `error` | Internal or unexpected error (a product defect) |
| 2 | `invalid_input` | Usage, schema, validation, unsupported feature, or input/output error |
| 3 | `diverged` | No finite solution produced: singular system, divergence, or numerical break down before a usable iterate |
| 4 | `refused` | Approval or policy refusal, or output exists |
| 5 | `cancelled` | Timeout or signal interruption |
| 8 | `verification_failed` | Mandatory check failed or acceptance outcome is fail or unknown |

Structured error object, present on stdout for every non-zero exit:

```json
{
  "error": {
    "code": "validation_error",
    "message": "pressure selector 'bore_surface' matched no faces",
    "field": "loads[0].set",
    "hint": "valid surface sets: base_fixed, lug_outer, bore_surface_half",
    "exit_code": 2,
    "next": [
      { "cmd": "crucible inspect mesh.msh", "why": "list physical set names and kinds" }
    ]
  }
}
```

Error codes by class:
- Exit 2: `usage_error`, `schema_error`, `validation_error`,
  `not_supported`, `io_error`, `bad_mesh`, `bad_units`.
- Exit 3: `singular_system`, `diverged`, `nonfinite`.
- Exit 4: `confirmation_required`, `approval_required`, `approval_mismatch`,
  `over_budget`, `output_exists`, `policy_refused`.
- Exit 5: `cancelled`, `timeout`.
- Exit 8: `verification_failed`, `acceptance_failed`, `acceptance_unknown`.

Mapping rule between exit 3 and exit 8: if the solver cannot produce a
finite solution (singular matrix, NaN or Inf, or divergence before any
usable iterate), the run exits 3 and writes a minimal `failure.json` with no
verified claim and no plots. If a finite solution exists but a mandatory
check fails (including iterative solver convergence not reaching its
threshold, equilibrium, energy balance, or residual), the run exits 8 and
writes a complete `result.json` with verdict `failed`, all checks and
explanation, no plots and no field outputs.

## 8. Run directory and artifacts

Published atomically from a hidden sibling staging directory. Layout:

```text
<run_dir>/
  result.json          crucible.result.v2, deterministic
  signoff.json         crucible.signoff.v2, deterministic
  vv_manifest.json     crucible.vv-manifest.v2, scope pack and benchmark hashes
  report.md            deterministic text
  report.html          self-contained, deterministic
  plots/               PNG files, deterministic
  fields.vtu           VTK UnstructuredGrid XML, deterministic (unless vtu false)
  approval.json        approval record: mode, plan_hash, acknowledgements, policy id
  plan.json            resolved plan and estimates
  units_audit.json     conversion audit
  logs/
    solver.log         solver log, iteration history, residuals
    timing.json        wall times, threads, host (excluded from hashes)
```

`result.json` contains:
- `schema`: `crucible.result.v2`; `run_id` (case name plus 12-char plan hash);
  `case_name`; `analysis`; `maturity`; `vv_pack`.
- `verdict`: `verified`, `usable_with_caveats` or `failed`.
- `approval`: mode and plan hash.
- `metrics`: named SI metrics (Section 10).
- `checks`: every mandatory check with `id`, `status`, `value`, `limit`,
  `comparison`, `unit`, and `detail`; plus any advisory check.
- `acceptance`: `outcome`, and per criterion metric, limit, value, margin
  and source.
- `solver`: policy, backend, preconditioner, iteration count, final residual,
  convergence flag.
- `iterations`: history for nonlinear thermal radiation and any outer loops.
- `units_audit`: as Section 4.
- `fields_hash`, `evidence_hash`, `input_hashes` (mesh, case canonical,
  registry and build versions).
- `explanation`: deterministic sections (`intent`, `inputs`, `assumptions`,
  `method`, `results`, `verification`, `not_checked`,
  `prohibited_conclusions`, `acceptance`, `next_steps`, `caveats`).
- `limitations`: ids from the known limitations register in
  `docs/limitations.md`.
- `artifacts`: relative path, media type, size, SHA-256 for every published
  artifact except `timing.json` and `approval.json`.
- `drift`: absent unless input files changed since the run, in which case
  `{ "stale": true, "changes": [...] }` on later reads.

`signoff.json` contains the compact sign-off record: product and contract
versions, analysis maturity, `vv_pack` id and benchmark manifest hash, input
hashes, `plan_hash`, approval decision, units basis, solver policy, verdict,
metrics, mandatory check statuses, acceptance outcome with margins and
sources, caveats, limitations, determinism statement (`threads_used`,
`deterministic_fields_hash: true`), and artifact hashes. It is the document
an engineer signs.

`fields.vtu` contains point data (`displacement_m`, and for thermal
`temperature_k`, `heat_flux_w_m2`) and cell data (`von_mises_pa`,
`sigma_xx_pa`, `sigma_yy_pa`, `sigma_zz_pa`, `sigma_xy_pa`, `sigma_yz_pa`,
`sigma_xz_pa` for static; `heat_flux_w_m2` for thermal). Array names include
SI units. Ordering follows mesh node and element order, so the file is
byte-deterministic.

Determinism definition:
- Same case bytes, mesh bytes, build identity and platform produces identical
  `fields_hash`, `evidence_hash`, `result.json`, `signoff.json`, report files
  and `fields.vtu`, independent of thread count.
- Timings, host load, process ids and wall-clock timestamps are confined to
  `logs/timing.json` and never enter hashed content.
- Cross-platform bit identity is not claimed; the build identity and platform
  are part of the provenance record.

## 9. Verification, V&V and sign-off

Mandatory checks for `static_linear`:
- `boundary_resolution`: every boundary set used resolves; every constrained
  node belongs to the mesh; no load or constraint is empty.
- `mesh_validity`: positive element Jacobians and measures, no degenerate
  elements, finite coordinates, consistent node and element indices.
- `material_assignment`: every volume element assigned exactly once; every
  material used; required properties positive.
- `finite_values`: displacements, stresses and reactions are finite.
- `linear_residual`: relative residual of the assembled system at the
  returned solution is below the solver threshold.
- `solver_convergence`: iterative solvers reached their tolerance; direct
  solvers report a pass with factorization health.
- `reaction_balance`: applied nodal loads and moments balance reactions
  (relative tolerance 1e-6 against the applied load scale).
- `equilibrium`: internal nodal force vector balances external forces
  (relative tolerance 1e-6).
- `energy_balance`: strain energy equals one half of external work within
  relative tolerance 1e-6 (tightenable).
- `stress_sanity`: von Mises non-negative, principal stresses ordered,
  stress recovery finite at every evaluation point.

Mandatory checks for `steady_thermal`:
- `boundary_resolution`, `mesh_validity`, `material_assignment`,
  `finite_values`.
- `linear_residual`, `solver_convergence`.
- `energy_balance`: integrated boundary flux, convection exchange, radiation
  exchange and volumetric generation balance to relative tolerance 1e-6 of
  the applied thermal load scale (computed from the converged nonlinear
  state; iteration must be converged to its threshold).
- `radiation_convergence`: present only when radiation BCs exist; the outer
  iteration reached its residual threshold and iteration count limit.
- `temperature_sanity`: temperatures finite; no absolute temperature at or
  below zero; report min and max.

Each check record: `id`, `mandatory: true`, `status` (`pass` or `fail`),
`value`, `limit`, `comparison` (`le`, `ge`, `abs_le`, `eq_true`), `unit`,
`detail`, and `override: true` when a case tolerance override supplied the
effective limit. A mandatory check cannot be marked `skipped`. If a check
cannot be evaluated, it fails with `detail`. Tolerance overrides follow the
tightening rule in Section 3.3 and are recorded in the plan and sign-off
pack.

Metrics (SI, stable names):
- Static: `max_displacement_m`, `max_von_mises_pa`, `min_von_mises_pa`,
  `max_reaction_force_n`, `strain_energy_j`, `external_work_j`.
- Thermal: `min_temperature_k`, `max_temperature_k`, `total_heat_input_w`,
  `total_heat_output_w`, `max_heat_flux_w_m2`.

Acceptance:
- Solver verification (checks and verdict) and user acceptance are separate.
  `run` records both. `check <run_dir>` returns the acceptance outcome: exit 0
  only for `pass`; exit 8 with `acceptance_failed` for `fail` and
  `acceptance_unknown` for `unknown`. Without criteria the outcome is
  `unknown`, never pass.

V&V packs in this release: `vv-static-v2` and `vv-thermal-v2`, each with
benchmark definitions stored in `packages/vv` and a manifest
(`vv_manifest.json`) with benchmark ids, expected values, tolerances,
measured values, pass or fail, solver build, and sources.

Benchmarks for the first release:
- Patch tests with exact constant strain or linear temperature fields for
  every element and formulation: T10 solid, H8 solid, Q4 plane stress and
  plane strain, Q8 plane stress and plane strain, and their thermal
  counterparts.
- Analytical static cases: 3D T10 cantilever bending, 2D Q4 and Q8
  cantilever bending with convergence comparison, thick plate or Lamé
  checks where the element set supports them, reaction balance, energy
  balance.
- NAFEMS benchmarks: LE1 (3D cantilever) and LE10 (plate with a hole), with
  the published reference values and tolerances recorded with sources in the
  V&V pack.
- Analytical thermal cases: 1D conduction bar (Q4, T10), multi-material
  series wall, uniform and graded heat generation slab with convection,
  convection fin, nonlinear radiation plate with a closed-form root, 3D T10
  linear gradient.
- Manufactured-solution test with a smooth field for at least one 3D static
  and one 3D thermal case, showing expected convergence order.
- Negative tests that must fail closed: missing set, empty selector, wrong
  selector dimension, unassigned material, unsupported element, unsupported
  analysis, bad or mixed units, mesh with a degenerate element, unconstrained
  rigid body, zero-load without opt-in, missing approval on a consent
  required plan, plan hash mismatch, overwrite refusal, attempted threshold
  loosening, forced convergence failure, tampered case after run (drift),
  and a benchmark with an intentionally injected solver error that the
  benchmark harness must catch.

Known limitations live in `docs/limitations.md` and are referenced by every
sign-off pack. Initial entries include: small-strain linear elasticity only,
isotropic materials only, steady heat conduction only, no contact, no
shells, no axisymmetric element, no body force or gravity load, no
temperature-dependent properties, no adaptive refinement, no cross-platform
bit identity claim, and no experimental validation claim.

## 10. MCP, batch, sweep and GCI

MCP:
- `crucible mcp` serves JSON-RPC over stdio. Tools are generated from the
  registry: `capabilities`, `inspect`, `check`, `plan`, `run`, `result`,
  `report`, `vv`, `batch`, `sweep`, `gci`, `convert`.
- Each call returns one compact JSON payload in `content[0].text`. No
  duplicated `structuredContent`.
- `run` blocks and accepts `approve` (string), plus the same flags as the
  CLI. Approval policy is identical to the CLI: auto, confirm, blocked.
- Cancellation is closing stdin or killing the server. No orphan child
  process and no partially published run directory.

Batch manifest (`crucible.batch.v2`):

```json
{
  "schema": "crucible.batch.v2",
  "cases": ["cases/lug.json", "cases/bracket.json"],
  "out_dir": "runs/batch-01",
  "resources": { "threads": 5, "memory_mb": 4096 }
}
```

Rules: shared total thread and memory caps; per-job timeout; a failing job
does not stop later jobs; `batch.jsonl` records one event per job
(`started`, `finished`, `failed`) and the final stdout object has counts and
per-job verdict and exit code; each job's run directory is published by the
normal run policy. Auto-approval applies per job. Cases needing confirmation
are reported as refused with their confirmation items and do not block the
rest.

Sweep manifest (`crucible.sweep.v2`): a base JSON case plus a list of
overrides keyed by case field path with typed values, a shared output
directory, and optional `acceptance` inheritance. Each variant is resolved
to a full case, hashed and run under shared caps; `compare` writes a table
of metrics and verdicts per variant. Blood cases sweep by calling the case
constructor with varying parameters and running each case through the
contract; no JSON sweep is needed for Blood cases.

GCI: `gci` accepts at least three (typically three) mesh levels of the same
case with refinement ratios, computes the grid convergence index per
ASME V&V 20, and returns `pass`, `fail` or `unknown` with the observed order,
extrapolated value, GCI and criteria. It refuses fewer than three levels or
non-monotonic refinement with a structured error. Solver tests cover a
synthetic function with known closed-form GCI.

## 11. Migration from sim-contract-v2 and job-v1

`crucible convert job.json --out case.json` maps v1 fields:

| v1 job | v2 case |
|---|---|
| `schema_version`, `id` / job name | `schema: "crucible.case.v2"`, `name` (normalized to `[a-z0-9_]+`) |
| `units` (`si` or `mm-t-s`) | `units.system` (`si` or `mm_t_s`); thermal with `mm-t-s` refused with hint |
| `analysis` | `analysis.type` (`static_linear` or `steady_thermal`); unsupported v1 analyses refused as out of scope for this release |
| `mesh.path`, `mesh.format` | `mesh`; MSH 4.1 preserved; 2D JSON quad meshes refused with hint to export MSH or wait for a v2 mesh reader |
| `material` (`E`, `nu`, `rho`, `alpha`, `k`, `cp`) | `materials[0]` with id `default`; assignment from `volume_materials` or single volume set |
| `volume_materials` | `assignments` |
| BC `constraint` | `constraints` type `constraint` (same selector terms `set`, `nodes`, `all`, `dofs`, `value`) |
| BC `force` | `loads` type `nodal_force`, `components` preserved |
| BC `pressure` | `loads` type `pressure`, `value` preserved |
| BC `traction` | `loads` type `traction`, `vector` from `components` |
| BC `temperature` | `thermal` type `temperature` |
| BC `surface_flux` | `thermal` type `heat_flux` (same W/m2 meaning) |
| BC `heat_flux` (2D nodal W) | not directly convertible; hint to convert to a boundary W/m2 heat flux or wait for the legacy 2D path |
| BC `convection` (`h`, `T_inf`) | `thermal` type `convection` (`h`, `t_inf`); missing `T_inf` refused |
| BC `contact_pair`, `exchange_file`, `exchange_scale`, `exchange_max_distance_m` | out of scope for this release; refused with hint naming the later release |
| `heat_source` | `heat_generation` on the volume set, or per-volume-set entries where v1 used per-element sources; conversion reports the mapping |
| `acceptance_criteria` | `acceptance`, with `source` preserved; missing source refused |
| `resources` (`profile`, `threads`, `memory_mb`, `timeout_s`, `force`) | `resources`; `force` reported as CLI-only for v2 |
| `outputs` / plots options | `outputs` |

Exit code mapping for scripts: v1 2 to v2 2 (`usage_error`); v1 3 to v2 2
(`schema_error`); v1 4 to v2 2 (`validation_error` or `not_supported`); v1 5
to v2 4 (`over_budget`); v1 6 to v2 3 (`diverged` or `singular_system`) when
no finite solution exists, otherwise v2 8 (`verification_failed`) when the
solver produced a finite but unverified result; v1 7 to v2 2 (`io_error`) or
v2 4 (`output_exists`); v1 8 to v2 8 (`verification_failed`).

Verb mapping: v1 `validate` becomes `check`; v1 `convergence` becomes `gci`;
v1 `status` is replaced by `result <run_dir>` and reading `result.json`; all
other v1 verbs keep their names. v1 `run --summary` is the v2 default; v2
`result --full` replaces the full v1 manifest read.

FEA-studies drivers are not migrated in this engagement. They remain pinned
to crucible-fea v1.0.0 until the v2 solver passes parity benchmarks and the
workspace decides a migration round.

## 12. Decisions for sign-off

Sign-off confirms these choices:
1. Blood-native typed cases are primary; JSON case v2 is the lossless
   machine projection with published JSON Schema.
2. Verb set: `version`, `capabilities`, `doctor`, `inspect`, `check`, `plan`,
   `run`, `result`, `report`, `vv`, `batch`, `sweep`, `gci`, `mcp`,
   `convert`, `case new`.
3. Unified exit taxonomy 0, 1, 2, 3, 4, 5, 8 with the error classes and codes
   in Section 7, and the exit 3 versus exit 8 rule.
4. Policy-driven approval: `auto`, `confirm`, `blocked`, with `plan_hash`
   binding as defined in Section 6.
5. Units: `si` default; `mm_t_s` for static only; `thermal` SI only; full
   audit; SI output always.
6. First-release BC set: constraint, nodal_force, pressure, traction;
   temperature, heat_flux (W/m2), convection, radiation, volumetric
   heat_generation. No gravity or body force, no thermal contact, no
   exchange.
7. Artifacts: result JSON, sign-off pack, V&V manifest, MD and HTML report,
   PNG plots, VTU fields, approval record, plan, units audit, logs.
8. Verification checks, metrics, acceptance semantics and V&V benchmark set
   as in Section 9.
9. v1 conversion mapping as in Section 11.
