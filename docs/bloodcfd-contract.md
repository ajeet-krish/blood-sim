# BloodCFD v2 Contract

Status: draft for sign-off. Date: 2026-12-24.
Member: `bloodcfd` (`bloodsim` workspace). Naming decision: directory `bloodcfd`,
binary `bloodcfd`, docs `docs/bloodcfd-*.md`, schemas `schema/bloodcfd-*.json`,
schema identifiers `bloodcfd.*`.

This document defines the contract for the `bloodcfd` member of the `blood-sim`
workspace. It governs the first verified release: steady incompressible
laminar and RANS flow on Cartesian grids with conjugate heat transfer, and the
safety spine shared with Crucible.

No solver code exists at this revision. Implementation starts only after this
document is signed off.

Related documents:
- `docs/bloodcfd-architecture.md`: package layout, solver pipeline and V&V design.
- `docs/bloodcfd-verification.md`: measured evidence, written at delivery.
- `docs/bloodcfd-limitations.md`: known limitations register.
- `/Users/ajeet/Projects/Tools/vortex-cfd`: reference implementation (read only).

## 1. Scope of this contract

In scope for the first verified release:

- Steady incompressible Navier-Stokes finite volume solver on 2D and 3D
  Cartesian grids with uniform or geometrically graded axes.
- 2D and 3D RANS turbulence models: Spalart-Allmaras (SA) and k-omega SST,
  both with wall-function near-wall treatment. Laminar flow (`laminar`) is the
  default model choice when explicitly declared.
- SIMPLE pressure-velocity coupling with Rhie-Chow face fluxes. First-order
  upwind convection is the default; deferred-correction second-order upwind is
  selectable per case.
- Conjugate heat transfer (`steady_cht`): fluid energy transport with
  advection and effective conductivity, solid conduction, volumetric heat
  generation per region, thermal boundary conditions, and fluid-solid or
  solid-solid interface conductance with perfect contact as the default.
- Grid input is an inline documented Cartesian or voxel grid object
  (`bloodcfd.grid.v1`) with axis-aligned solid boxes rasterized to per-cell
  regions, independent of `anvil` in this release.
- Boundary conditions: velocity inlet, mass-flow inlet, pressure outlet,
  no-slip or moving tangential wall, symmetry; thermal: prescribed
  temperature, wall heat flux, convection, adiabatic. Radiation is declared
  planned and rejected as `not_supported`.
- Typed Blood-native case builders as the primary authored surface; JSON case
  with schema `bloodcfd.case.v2` as the lossless machine projection.
- Shared Crucible safety spine: compact JSON stdout, exit codes 0, 1, 2, 3, 4,
  5 and 8, structured error objects, fail-closed mandatory checks,
  solver-owned thresholds that cases may only tighten, policy-driven approval
  (`auto`, `confirm`, `blocked`), deterministic `plan_hash`, evidence and
  fields hashes, atomic output publication, sign-off pack, reports, PNG plots,
  VTU export and a stdio MCP server.
- Agent surfaces for this release: `version`, `capabilities`, `doctor`,
  `inspect`, `check`, `plan`, `run`, `result`, `report`, `vv`, `batch`, `gci`,
  `export-surface`, `help` and `mcp`.
- Surface exchange export: `export-surface <run_dir> --surface <name> --out <dir>`
  writes an exact `fsi-cht-exchange-v1` manifest with wall pressure, traction,
  heat transfer coefficient, reference temperature, surface temperature, heat
  flux and `fields_hash`.

Out of scope for this release and declared `planned` or `not_supported`:
compressible flow, buoyancy and natural convection, multiphase flow,
time-dependent stepping, LES/DES or Lattice Boltzmann solvers, low-Re
turbulence without wall functions, transition models, radiation thermal
boundary conditions, temperature-dependent properties, non-Newtonian fluids,
unstructured or body-fitted meshes, `anvil` mesh import, moving or deforming
grids, axisymmetric formulations, rotation of moving walls, solid mechanics
coupling or import from Crucible, spline or CAD geometry, and calibration of
turbulence constants to new experiments.

Explicit non-goals: experimental validation claims, certification, a GUI,
natural-language case authoring inside the solver, cluster orchestration,
checkpoint and resume from a partial field, and upgrading the pinned Blood
toolchain in this engagement.

## 2. Invariants

These invariants are solver-owned. A case may tighten a threshold; it may not
loosen one.

1. **One model, two surfaces.** The Blood-native case types are canonical. The
   JSON case is a lossless projection of the same model, validated against a
   published JSON Schema. Both surfaces run the same validation, planning,
   solver and verification code.
2. **Fail closed.** A mandatory verification check failure returns exit 8 with
   code `verification_failed`. The run is labelled `failed`, no plots or field
   outputs are published, and the result is never described as verified.
3. **Deterministic evidence.** For the same case bytes, build and platform,
   engineering values, `fields_hash`, `plan_hash`, `evidence_hash` and report
   text are identical across requested thread counts. Timings and wall-clock
   stamps are excluded from hashed content.
4. **Approval is recorded.** Every completed solve has an approval record with
   `mode` (`auto` or `explicit`), the exact `plan_hash` and any
   acknowledgements. Auto-approval applies only to fully resolved, in-budget,
   in-scope runs.
5. **Units are declared and audited.** Every input quantity has a declared
   unit system. Every conversion is written to `units_audit` in the result.
   Mixed, incomplete or unsupported declarations are rejected.
6. **Outputs publish atomically.** A run directory is staged in a hidden
   sibling and published as a complete directory. An existing published run
   directory is not overwritten without explicit approval bound to the new
   `plan_hash`.
7. **stdout is data.** Contract commands print compact UTF-8 JSON on stdout.
   Solver logs, progress and diagnostics go to files under the run directory
   or to stderr, never to stdout.
8. **No silent skipping.** Unsupported models, unassigned regions, unresolved
   patches, unused conditional fields and skipped mandatory checks fail
   validation or verification. They are never ignored.
9. **Thresholds are not job-controlled.** Mandatory check definitions and
   limits come from the solver registry. A case can only lower the numeric
   tolerance used for comparison (tighten).
10. **Only the registry speaks.** Analyses, flow models, boundary types,
    checks, metrics, plots, units, exit codes, error codes and MCP tool
    schemas come from one Blood registry value. `capabilities` and `mcp` are
    generated from it, and tests reject incomplete declarations.

## 3. Authoring surfaces

### 3.1 Blood-native case (primary)

A case is a typed Blood value built with the `bloodcfd` library. The
scaffolded layout is a Blood package depending on `bloodcfd`:

```text
my-case/
  package.blood        // depends on the bloodcfd package, entry "my-case.main"
  case.blood           // pub fn case() -> bloodcfd.case.Case
  main.blood           // pub fn main() -> u8 { bloodcfd.cli.case_main(case()) }
```

`bloodcfd.cli.case_main(case)` implements the same verbs, flags, JSON output,
approval policy, run directory layout and exit codes as the `bloodcfd` binary
and is invoked through the Blood toolchain:

```sh
blood run my-case.main -- check
blood run my-case.main -- plan
blood run my-case.main -- run
blood run my-case.main -- result runs/my-case-<hash>
```

The standalone `bloodcfd` binary serves JSON cases, run directories,
`capabilities`, `doctor`, `inspect`, `check`, `plan`, `run`, `result`,
`report`, `vv`, `batch`, `gci`, `export-surface`, `help` and `mcp`.

Illustrative Blood case. Field names in this document are normative; exact
constructor helper names are locked by library tests:

```blood
pub fn case() -> bloodcfd.case.Case {
    bloodcfd.case {
        name: "channel_poiseuille",
        units: .si,
        analysis: bloodcfd.steady_flow(flow: .laminar, convection: .upwind),
        grid: bloodcfd.grid {
            dimension: 2,
            cells: [120, 20],
            bounds: { x: [0.0, 20.0], y: [0.0, 1.0] },
            grading: { y: bloodcfd.geometric(ratio: 4.0, cluster: .both) },
            regions: [
                bloodcfd.fluid_region("fluid"),
                bloodcfd.solid_region("plate", "steel",
                    boxes: [bloodcfd.box([15.0, 0.0], [20.0, 0.1])]),
            ],
        },
        fluid: bloodcfd.fluid(rho: 1.0, mu: 0.01, k: 0.6, cp: 4180.0),
        materials: [bloodcfd.solid_material("steel", k: 16.0)],
        flow_bcs: [
            bloodcfd.velocity_inlet("x_min", [0.1, 0.0]),
            bloodcfd.pressure_outlet("x_max", 0.0),
            bloodcfd.wall("y_min"),
            bloodcfd.wall("y_max"),
        ],
        thermal_bcs: [bloodcfd.temperature("y_min", 300.0)],
        acceptance: [
            bloodcfd.Criterion.le(
                metric: "max_velocity_m_s",
                limit: 0.2,
                source: "channel velocity allowance"),
        ],
        outputs: bloodcfd.Outputs.standard(),
        resources: bloodcfd.Resources.balanced(),
    }
}
```

The typed builders and JSON schema are kept aligned by a drift test: each
field has a JSON name, unit, and required or optional status in the registry.

### 3.2 JSON case (secondary machine interface)

A JSON case is the identical model encoded with `std.Json` derives and
validated by `check`. Schema identifier: `bloodcfd.case.v2`. File:
`schema/bloodcfd-case-v2.schema.json`. The grid object has schema identifier
`bloodcfd.grid.v1` and is always inline.

```json
{
  "schema": "bloodcfd.case.v2",
  "name": "channel_poiseuille",
  "units": { "system": "si" },
  "analysis": {
    "type": "steady_flow",
    "flow": "laminar",
    "convection": "upwind"
  },
  "grid": {
    "schema": "bloodcfd.grid.v1",
    "dimension": 2,
    "cells": [120, 20],
    "bounds": { "x": [0.0, 20.0], "y": [0.0, 1.0] },
    "grading": { "y": { "kind": "geometric", "ratio": 4.0, "cluster": "both" } },
    "regions": [
      { "id": "fluid", "kind": "fluid" },
      {
        "id": "plate",
        "kind": "solid",
        "material": "steel",
        "boxes": [ { "min": [15.0, 0.0], "max": [20.0, 0.1] } ]
      }
    ]
  },
  "fluid": { "rho": 1.0, "mu": 0.01, "k": 0.6, "cp": 4180.0 },
  "materials": [ { "id": "steel", "k": 16.0 } ],
  "interfaces": [],
  "flow_bcs": [
    { "type": "velocity_inlet", "patch": "x_min", "velocity": [0.1, 0.0] },
    { "type": "pressure_outlet", "patch": "x_max", "pressure_pa": 0.0 },
    { "type": "wall", "patch": "y_min" },
    { "type": "wall", "patch": "y_max" }
  ],
  "thermal_bcs": [],
  "heat_generation": [],
  "acceptance": [
    { "metric": "max_velocity_m_s", "op": "le", "limit": 0.2,
      "source": "channel velocity allowance" }
  ],
  "outputs": { "vtu": true, "report": true, "plots": true },
  "resources": { "profile": "balanced", "threads": 4, "memory_mb": 4096, "timeout_s": 600 }
}
```

Rules:
- JSON keys are fixed. Unknown keys are `schema_error` (exit 2), enforced by a
  strict key-set validator before domain validation. Missing required keys are
  `schema_error` with a `field` path and a `hint`.
- Numeric values are finite JSON numbers; strings are UTF-8; booleans are JSON
  booleans. Null is not accepted for required fields and is rejected for
  optional fields.
- `schema` must equal `bloodcfd.case.v2`; `grid.schema` must equal
  `bloodcfd.grid.v1`.
- The case is self-contained because the grid is inline. There are no external
  mesh files or path resolution rules in this release. `case_sha256` is the
  SHA-256 of the canonical case JSON; `grid_sha256` is the SHA-256 of the
  canonical embedded grid JSON.

### 3.3 Case fields

Common fields:

| Field | Type | Required | Notes |
|---|---|---|---|
| `schema` | string | yes | Must be `bloodcfd.case.v2`. |
| `name` | string, 1 to 64 chars `[a-z0-9_]+` | yes | Run directory base name when `--out` is absent. |
| `units` | object | no | Defaults to `si`; omitting it raises blocking confirmation `units_defaulted`. |
| `analysis` | object | yes | See Section 3.4. |
| `grid` | object | yes | Inline `bloodcfd.grid.v1`. See Section 3.5. |
| `fluid` | object | yes | Required `rho`, `mu`, `k`, `cp`. See below. |
| `materials` | array | no | Required for each solid region; solid regions need a declared material. |
| `interfaces` | array | no | Optional thermal interface conductance overrides; `steady_cht` only. |
| `flow_bcs` | array | yes | Exactly one flow boundary condition per boundary patch. See Section 3.6. |
| `thermal_bcs` | array | no | Required for `steady_cht`, forbidden for `steady_flow`. See Section 3.8. |
| `heat_generation` | array | no | `steady_cht` only; one entry per region. |
| `turbulence` | object | analysis-dependent | Required when `analysis.flow` is `rans_sa` or `rans_sst`; forbidden for `laminar`. |
| `acceptance` | array | no | User criteria; each needs `metric`, `op`, `source`. |
| `tolerances` | object | no | Optional map of check id to numeric limit; may only tighten the solver default. |
| `outputs` | object | no | Defaults `{ "vtu": true, "report": true, "plots": true, "display_units": "si" }`. |
| `resources` | object | no | Defaults `{ "profile": "balanced", "threads": 4, "memory_mb": 4096, "timeout_s": 600 }`. |

Fluid object fields:

| Field | Constraint | Use |
|---|---|---|
| `rho` | finite, `> 0` | Density kg/m3. |
| `mu` | finite, `> 0` | Dynamic viscosity Pa s. |
| `k` | finite, `> 0` | Thermal conductivity W/(m K). Required even for `steady_flow`; thermal properties are unused by the isothermal flow solve and this is stated in the result explanation. |
| `cp` | finite, `> 0` | Specific heat J/(kg K). Same usage rule as `k`. |

Turbulence object fields (required for `rans_sa` and `rans_sst`):

| Field | Constraint | Meaning |
|---|---|---|
| `intensity` | finite, `0 < I < 1` | Inlet turbulence intensity. |
| `length_scale_m` | finite, `> 0` | Inlet turbulence length scale in metres. |

When turbulence is present the solver derives inlet values:
- k-omega SST: `k = 1.5 (U I)^2`, `omega = sqrt(k) / (C_mu^0.25 L)` with
  `C_mu = 0.09`, using the inlet speed magnitude `U`.
- Spalart-Allmaras: inlet eddy viscosity ratio `r_v = 5` fixed, giving
  `nu_tilde = r_v nu` with `nu = mu / rho`; `intensity` and `length_scale_m`
  are still required and recorded, and the flat-plate benchmark uses the same
  formulas documented in the V&V pack.

Material fields for solid regions:

| Field | Constraint | Meaning |
|---|---|---|
| `id` | non-empty, unique | Referenced by solid regions. |
| `k` | finite, `> 0` | Isotropic solid conductivity W/(m K). |

Rules:
- Analyses supported in this release: `steady_flow` and `steady_cht`. Any
  other `analysis.type` is `not_supported` (exit 2) with a hint naming the
  planned physics.
- `analysis.flow` is one of `laminar`, `rans_sa`, `rans_sst`. It is required;
  there is no implicit laminar default.
- `analysis.convection` is `upwind` (default when omitted) or `second_order`.
  Omitted value is recorded in `assumptions` as `convection_defaulted_upwind`.
- `analysis.type = steady_flow` forbids `thermal_bcs`, `heat_generation`,
  `interfaces` and solid regions with nonzero temperature use? Solid regions
  are allowed as no-slip obstacles in `steady_flow`; their material is still
  required by schema if declared fluid? A solid region requires a material even
  in `steady_flow`; the material `k` is not used and this is recorded.
- `analysis.type = steady_cht` requires at least one solid region, at least one
  `thermal_bcs` entry, and requires every boundary face to be covered by
  exactly one thermal BC.

### 3.4 Units

This release supports SI only.

- `units` omitted defaults to `si` and emits blocking confirmation
  `units_defaulted`. Resolution: declare `units.system` explicitly as `si`.
- `units.system` must equal `si`. `mm_t_s` and any other value are
  `not_supported` (exit 2) with a hint that this release is SI only.
- `units.display` and `outputs.display_units` accept only `si`; `mm_t_s` is
  `not_supported`.
- All quantities are SI: metres, kilograms, seconds, kelvin, pascals, watts.
- `units_audit` contains one entry per declared input quantity (or array
  element path) with `field`, `declared_unit`, `factor_to_si` and `si_value`,
  plus `basis` (`declared_si` or `default_si`). For SI inputs `factor_to_si`
  is 1.0 and every input is listed in deterministic field order.
- 2D cases represent a slab of 1 metre depth in the out-of-plane direction.
  All integral quantities (`total_heat_input_w`, `total_heat_output_w`,
  `total_force_n`, mass flow) are totals over that 1 metre depth, and the
  result explanation states the convention.

### 3.5 Grid specification (`bloodcfd.grid.v1`)

| Field | Type | Required | Notes |
|---|---|---|---|
| `schema` | string | yes | `bloodcfd.grid.v1`. |
| `dimension` | integer | yes | `2` or `3`. |
| `cells` | integer array | yes | Length = dimension; each value `>= 1`. |
| `bounds` | object | yes | Keys `x` and `y` for 2D; `x`, `y`, `z` for 3D; each `[min, max]` finite with `min < max`. |
| `grading` | object | no | Optional per-axis grading; absent axis is uniform. Unknown axis keys rejected. |
| `regions` | array | yes | Exactly one fluid region; zero or more solid regions. |
| `boxes` | array | solid only | Arrays of axis-aligned boxes; required non-empty for solid regions. |

Grading object for an axis:

- `kind`: `uniform` or `geometric`.
- `uniform`: `ratio` and `cluster` must be absent.
- `geometric`: requires `ratio` finite `> 1` and `cluster` one of `min`,
  `max`, `both`.
- Cell widths by formula for axis length `L = max - min` and `N` cells:
  - uniform: `s_i = L / N`.
  - geometric cluster `min`: widths form a geometric sequence from fine at
    the minimum bound to coarse at the maximum bound with `s_{N-1}/s_0 = r`.
    Let `q = r^(1/(N-1))` for `N > 1`; `a = L (q - 1)/(q^N - 1)`;
    `s_i = a q^i`.
  - geometric cluster `max`: mirror of cluster `min` (reverse the width
    array).
  - geometric cluster `both`: symmetric about the axis midpoint. For
    `N = 2m` even, `q = r^(1/(m-1))` (or `q = 1` if `m = 1`) and
    `a = (L/2)(q - 1)/(q^m - 1)`, `s_j = a q^j` for `j = 0..m-1` mirrored.
    For `N = 2m + 1` odd, `q = r^(1/m)` and
    `a = L / (2 (q^m - 1)/(q - 1) + q^m)`, `s_j = a q^j` for `j = 0..m-1`
    mirrored around the centre cell `s_m = a q^m`.
  - `N = 1` with geometric grading is a validation error because a ratio
    cannot be expressed. `ratio` must be strictly greater than 1; `ratio = 1`
    is rejected with a hint to use `uniform`.
- Node coordinates are cumulative sums from the axis minimum. Cell centers
  are midpoint averages. Implementation uses the documented formulas so 2D
  and 3D benchmarks are reproducible.

Regions:

- Region object fields: `id` (string `[a-z0-9_]+`, unique), `kind` (`fluid` or
  `solid`), optional `material` (required for solid, forbidden for fluid),
  optional `boxes` (required non-empty for solid, forbidden for fluid).
- Cell classification: a cell belongs to a solid box if its center lies in
  the half-open box `min[d] <= c[d] < max[d]` for every dimension. Boxes from
  different solid regions must not classify any common cell; overlap is a
  validation error. Boxes may touch along faces.
- Every box must satisfy `min[d] < max[d]` and lie inside the grid bounds.
- The fluid region is the set of cells not classified into any solid region.
  Every cell in the grid belongs to exactly one region.
- A solid region that classifies zero cells is a validation error. A fluid
  region with zero cells is a validation error.
- Faces between two cells of different regions are internal interface faces.
  Internal faces between a fluid cell and a solid cell are no-slip walls for
  flow and conjugate coupling faces for heat transfer.

### 3.6 Flow boundary conditions

Patch names are fixed. 2D patches: `x_min`, `x_max`, `y_min`, `y_max`.
3D patches: those four plus `z_min`, `z_max`.

Every patch present in the grid dimension must have exactly one `flow_bcs`
entry. Duplicate patches, unknown patches, patches for absent dimensions and
missing patches are validation errors. Flow conditions apply to fluid boundary
faces only; solid boundary faces on the same patch do not participate in flow.

| Type | Extra fields | Meaning |
|---|---|---|
| `velocity_inlet` | `velocity`: array of length dimension (m/s) | Prescribed velocity vector on the patch. The inward normal component (`velocity · n_in`, where `n_in` points into the domain) must be strictly positive; tangential components are allowed. Solid faces are ignored. The patch must contain at least one fluid face. |
| `mass_flow_inlet` | `mass_flow_kg_s`: finite `> 0` | Total mass flow into the domain across the patch (kg/s). For 2D this is per 1 m depth. Velocity is uniform normal with `u_n = m_dot / (rho * fluid_area)`. The patch must contain at least one fluid face. |
| `pressure_outlet` | `pressure_pa`: finite (Pa) | Static pressure Dirichlet value on the patch. Velocity is zero-normal-gradient at outflow. The patch must contain at least one fluid face. Multiple outlets are allowed with their own pressures. |
| `wall` | optional `velocity`: array of length dimension (m/s) | No-slip when omitted; moving tangential wall when present. Normal component of `velocity` must be zero within `1e-12` of the vector norm; tangential velocity is imposed. The patch may contain fluid and solid boundary faces; only fluid faces are wall faces. |
| `symmetry` | none | Zero normal velocity, zero normal gradient for tangential velocity and pressure. |

Flow rules:
- At least one fluid cell is required. `steady_flow` accepts solid obstacles
  as internal no-slip walls on fluid-solid faces; `steady_cht` requires at
  least one solid region.
- A closed fluid domain with all wall or symmetry patches has no pressure
  outlet. The pressure datum is fixed at fluid cell index 0 (grid lexicographic
  index ordering, lowest k, j, i fluid cell) with `p = 0`; this is recorded in
  the result explanation and `assumptions` as `pressure_datum_cell_0`.
- Velocity inlet and mass-flow inlet boundary faces use the prescribed
  normal flux for mass conservation. Pressure outlet uses the prescribed
  pressure and extrapolates velocity; backflow through a pressure outlet is
  permitted but logged in the solver log with the minimum reverse mass flux.
- Wall faces use no-slip or moving tangential velocity. Solid obstacles are
  treated as stationary no-slip walls.

### 3.7 Turbulence

- `analysis.flow = laminar` solves the steady incompressible Navier-Stokes
  equations without a turbulence model. A `turbulence` object on a laminar
  case is a validation error (`unused_field` style hint) rather than being
  ignored.
- `rans_sa` solves Spalart-Allmaras with wall-function wall shear and
  standard SA transport coefficients (Spalart and Allmaras 1992/1994).
- `rans_sst` solves Menter k-omega SST (Menter 1994, 2003) with wall-function
  wall treatment and SST limiters.
- Both models use wall functions at all no-slip walls (domain patches and
  solid obstacles). The first near-wall cell must lie in the wall-function
  range; the solver computes wall shear using a Spalding/Launder-Spalding
  wall function consistent with the reference implementation's wall helper.
  Low-Re integration to the wall, automatic wall blending below y+ of about
  11, and transition models are not supported in this release.
- Symmetry patches impose zero normal gradient on k, omega and nu_tilde.
  Inlet patches impose derived values from the `turbulence` object. Pressure
  outlet patches impose zero normal gradient.
- Turbulent viscosity enters momentum as `mu_eff = mu + mu_t`. In CHT,
  turbulent heat flux uses a constant turbulent Prandtl number `Pr_t = 0.85`
  fixed by solver policy: `k_eff = k + cp * mu_t / Pr_t`. Boundary walls use
  wall-function effective viscosity for momentum and wall-function thermal
  resistance for energy.
- Turbulence checks are mandatory when either RANS model is selected:
  `turbulence_sanity` verifies finite non-negative `k`, `nu_tilde` and
  positive `omega`, and `solver_convergence` includes turbulence residuals.

### 3.8 Conjugate heat transfer (`steady_cht`)

Energy is solved over every grid cell (fluid and solid) with one temperature
field and a conservative face flux formulation.

- Fluid cells: steady advection-diffusion with velocity from the flow solve
  and effective conductivity `k + cp * mu_t / Pr_t` (laminar: `k`).
- Solid cells: isotropic conduction with the region material `k`; no velocity.
- Volumetric heat generation entries `{ "region": <id>, "value": <W/m3> }`
  apply to all cells of that region. Values are finite and may be positive or
  negative (heat sink). Duplicate region entries are validation errors and an
  unknown region is a validation error.
- Interface faces between distinct regions use a series resistance. For face
  area `A`, center-to-face distances `d_a = cell_width_normal/2` and `d_b`,
  conductivities `k_a`, `k_b`, and optional contact conductance `h` in
  W/(m2 K):
  - perfect contact (default): `G = A / (d_a/k_a + d_b/k_b)`.
  - with contact conductance: `G = A / (d_a/k_a + 1/h + d_b/k_b)`.
  Face flux from cell a to b is `G (T_a - T_b)`.
  The same formula applies inside each region (with no contact resistance and
  the local face conductivity), so the discretization is conservative.
- `interfaces` entries: `{ "region_a": <id>, "region_b": <id>,
  "conductance_w_m2k": <finite > 0> }`. Keys must be unordered pairs of
  distinct existing regions, must have at least one shared interface face,
  no duplicates, and at least one of the pair must be `fluid` or both solid.
  A pair without shared faces is a validation error. Absent pairs use perfect
  contact. `interfaces` in a `steady_flow` case is a validation error.

Thermal boundary conditions:

Every boundary face of the grid (on every patch present in the dimension)
must be covered by exactly one thermal BC. A thermal BC applies to a patch and
optionally restricts to one `region` by the adjacent cell region. If a patch
has multiple regions and a BC omits `region`, it applies to all regions on that
patch; overlaps (two entries matching the same boundary face) and gaps (no
entry matching a boundary face) are validation errors. Entries naming an
unknown patch or region, or a region not present on that patch, are validation
errors.

| Type | Fields | Meaning |
|---|---|---|
| `temperature` | `temperature_k`: finite `> 0` | Prescribed absolute temperature Dirichlet. |
| `heat_flux` | `heat_flux_w_m2`: finite | Heat flux into the domain at the boundary face in W/m2; positive adds heat. |
| `convection` | `h` finite `> 0`, `t_inf` finite `> 0` | Robin exchange `q_into = h (t_inf - T_s)`; adds `h A` to the diagonal and `h A t_inf` to the RHS. |
| `adiabatic` | none | Zero normal flux. |
| `radiation` | n/a | Recognized as planned physics and rejected with `not_supported` (exit 2), never silently ignored. |

Boundary flux conventions:
- Heat flux into the domain is positive for `heat_flux` and for
  `q_into = h (t_inf - T_s)`. Positive `q_into` increases temperature.
- In `total_heat_input_w`, boundary faces with positive net influx contribute
  positively; faces with negative influx (heat leaving) contribute to
  `total_heat_output_w`. Volumetric generation contributes to input when
  positive and to output when negative.
- Global energy balance: `energy_balance_rel = |sum(flux_into_domain over all
  faces) + sum(generation)| / max(total_heat_input_w, total_heat_output_w,
  1e-12)`. This uses the converged discrete flux, including Dirichlet and
  Robin boundaries.

### 3.9 Acceptance criteria and tolerances

- Acceptance criterion fields: `metric`, `op` (`le`, `ge`, `between`), `limit`
  for `le` and `ge`, `low` and `high` with `low <= high` for `between`, and
  non-empty `source`. Missing `source` or malformed criterion is
  `schema_error`.
- `metric` must be published by `capabilities` for the selected analysis and
  flow model (Section 10 metrics). Unknown metric is a validation error.
- Multiple criteria are all evaluated. Outcome is `pass` only if every
  criterion passes; `unknown` if a criterion metric is absent, if there are no
  criteria, or if evaluation cannot be performed; `fail` otherwise.
- Acceptance outcome is separate from solver verification. `run` records both;
  `check <run_dir>` returns exit 0 only for `pass` and exit 8 with
  `acceptance_failed` or `acceptance_unknown` otherwise.
- `tolerances` keys must be mandatory check ids for the selected analysis and
  flow model. Unknown check ids are `schema_error`. Only numeric `le` or `ge`
  checks are overridable; `eq_true` checks cannot be overridden. A new limit
  must be at least as strict as the solver default: smaller or equal for `le`,
  larger or equal for `ge`. A looser limit is rejected with `validation_error`;
  equal is accepted and recorded as an override. The effective limit and
  `override: true` appear in the check record and sign-off pack.
- Overridable checks in this release (all `le`): `linear_residual` default
  `1e-8`, `solver_convergence` default `1e-5`, `mass_balance` default `0.01`,
  `energy_balance` default `0.01`.

## 4. Command surface

All contract commands print compact JSON on stdout. `--pretty` changes only
whitespace, never content. Logs and progress are files or stderr. Compact
default responses for `capabilities`, `plan`, `run` and `result` stay at or
below 2048 bytes; full evidence is in run directory files and reachable with
`--full` or by reading the files.

| Verb | Purpose | Default stdout |
|---|---|---|
| `version` | Product, contract, schema and build identity | compact object |
| `capabilities` | Registry: analyses, flow models, boundary types, checks, metrics, units, verbs, schemas, exit codes; `--section`, `--all` | compact object, at most 2048 bytes |
| `doctor` | Host CPU, requested defaults, solver backend, budgets, features | compact object |
| `inspect <case.json | run_dir> [--scaffold]` | Case: grid summary, cell counts per region, patch faces, interface counts, cell size ranges, selectors, optional scaffold template. Run: identity and status summary. | compact object |
| `check <case.json | run_dir>` | Case: schema and domain validation, assumptions, confirmations_needed. Run: acceptance outcome and margins (exit 0 pass, 8 fail or unknown). | compact object |
| `plan <case.json> [flags]` | Resolve, estimate memory and iterations, policy decision, `plan_hash`, confirmations, assumptions. Does not solve. | compact object |
| `run <case.json> [--approve <plan_hash>] [--out <dir>] [--threads N] [--memory-mb N] [--timeout-s N] [--force-budget] [--overwrite] [--no-vtu] [--no-plots] [--no-report]` | Validate, plan, approve by policy, solve, verify, publish. Reuses a valid completed run for the same `plan_hash` (`reused: true`). | compact evidence summary |
| `result <run_dir> [--full]` | Read a completed or failed run; default compact summary, `--full` complete `result.json`. | compact object |
| `report <run_dir>` | Render or re-render `report.md`, `report.html`, `plots/` deterministically from run facts; flags input drift. | compact object |
| `vv [--list] [--run] [--out <dir>]` | List validated scope packs and benchmarks, or run them and write `vv_manifest.json`. | compact object |
| `batch <manifest.json> [--out <dir>]` | Run listed cases under shared caps; failing jobs do not stop the batch; writes `batch.jsonl`. | compact final object with per-job verdicts |
| `gci <manifest.json>` | ASME V&V 20 grid convergence study over at least three mesh levels; returns pass, fail or unknown. | compact object |
| `export-surface <run_dir> --surface <name> --out <dir>` | Write an exact `fsi-cht-exchange-v1` `manifest.json` bundle. | compact object |
| `help [verb]` | Verb list and usage summary as JSON. | compact object |
| `mcp` | stdio JSON-RPC MCP server; tools generated from the registry; one payload per call in `content[0].text`. | JSON-RPC on stdio |

Conventions:
- `result`, `report` and `check` on a run take the run directory as positional
  argument. Without `--out`, the run directory is
  `<case_dir>/runs/<name>-<first 12 chars of plan_hash>`.
- `--no-vtu`, `--no-plots` and `--no-report` are equivalent to setting the
  corresponding `outputs` flag false for that run and are part of `plan_hash`.
- `--threads`, `--memory-mb` and `--timeout-s` above the default balanced
  profile or above host limits follow the approval policy (Section 5).
- `--overwrite` and `--force-budget` never bypass approval; they change the
  plan to require explicit consent.
- Unknown flags and unknown verbs are `usage_error` (exit 2). A missing file is
  `io_error` (exit 2). A malformed JSON file is `schema_error` (exit 2).
- `inspect` on a JSON case validates schema strictly and computes grid
  geometry without solving. `inspect --scaffold` returns a JSON case template
  using the case patches and regions.
- `export-surface` surface selectors:
  - `x_min`, `x_max`, `y_min`, `y_max`, and in 3D `z_min`, `z_max`: all grid
    boundary faces on that patch.
  - `interface:<solid_region_id>`: all internal faces between that solid
    region and any fluid region (all fluid-solid interface faces adjacent to
    the named solid region).
  - `all`: all boundary faces and all fluid-solid interface faces.
  - An unknown name or a surface with no faces is `validation_error` (exit 2).
  - `export-surface` requires a completed run with a finite field result; a
    failed or missing result is refused with exit 4 or 8 as appropriate (see
    Section 11).

## 5. Approval policy

`plan` classifies the run into one of three approval modes:

| Mode | Condition | `run` behavior |
|---|---|---|
| (no plan) | Validation fails. | `validate`, `check`, `plan` and `run` exit 2 with the structured error; no `plan_hash` is issued. |
| `auto` | Validation passes; no blocking confirmations; estimated resources fit the default balanced profile and host limits; output directory is absent or holds a valid completed run for the same `plan_hash`; no force or overwrite requested; analysis and flow model are `stable` and in validated scope. | Runs headlessly and records `approval: { "mode": "auto", "plan_hash": ... }`. A supplied `--approve` must match the plan hash or the run is refused with exit 4, code `approval_mismatch`. |
| `confirm` | Validation passes with no blocking confirmations, but the run needs explicit consent: estimate exceeds the default profile or host limit, `--force-budget` or `--overwrite` requested, or a caller-supplied resource limit above the balanced default. Existing output directory for a different `plan_hash` requires `--overwrite` first; without it `run` refuses with exit 4, code `output_exists`. | Without `--approve <plan_hash>`: exit 4, code `approval_required`, with the exact `plan_hash` and reasons. With matching hash: runs and records `mode: "explicit"`. |
| `blocked` | One or more blocking confirmations remain unresolved. | `run` exits 4, code `confirmation_required`, lists `confirmations_needed`, and does not issue an approvable plan hash. No `--approve` value can bypass this. |

Blocking confirmations in this release:
- `units_defaulted`: `units` was omitted. Resolution: declare `units.system`
  explicitly as `si`.

Each confirmation item has `id`, `severity` (`blocking`), `field`, `message`
and `resolution`. Confirmations are resolved by making the case explicit, not
by guessing.

`plan_hash` is the SHA-256 (lowercase hex) of canonical compact UTF-8 JSON
containing: the canonical resolved case in declared units (including the
inline grid, regions, materials, fluid, flow and thermal BCs, turbulence
configuration, acceptance criteria, effective tolerances, outputs and
resources), the effective solver policy (backend, linear solvers,
preconditioners, convergence thresholds, single-thread execution marker), the
target output path, and the overwrite and force flags. Timings, host load,
build identity and thread count execution schedule are excluded from the
engineering result hash; `--threads` changes the canonical resources and thus
the `plan_hash`, while results remain thread-count independent.

## 6. Exit codes and errors

Unified workspace exit taxonomy:

| Exit | Code class | Meaning |
|---|---|---|
| 0 | `ok` | Completed with verdict `verified` or `usable_with_caveats`; acceptance commands only when outcome is pass |
| 1 | `error` | Internal or unexpected error (product defect) |
| 2 | `invalid_input` | Usage, schema, validation, unsupported feature, or input/output error |
| 3 | `diverged` | No finite solution produced: singular system, numerical breakdown, NaN or Inf before any usable iterate |
| 4 | `refused` | Approval or policy refusal, or output exists |
| 5 | `cancelled` | Timeout or signal interruption |
| 8 | `verification_failed` | Mandatory check failed or acceptance outcome is fail or unknown |

Structured error object on stdout for every non-zero exit:

```json
{
  "error": {
    "code": "validation_error",
    "message": "velocity_inlet patch x_min has no fluid faces",
    "field": "flow_bcs[0].patch",
    "hint": "use a patch that intersects the fluid region",
    "exit_code": 2,
    "next": [
      { "cmd": "bloodcfd inspect case.json", "why": "list patches, regions and boundary face counts" }
    ]
  }
}
```

Error codes by class:
- Exit 2: `usage_error`, `schema_error`, `validation_error`,
  `not_supported`, `io_error`, `bad_grid`, `bad_units`.
- Exit 3: `singular_system`, `diverged`, `nonfinite`.
- Exit 4: `confirmation_required`, `approval_required`, `approval_mismatch`,
  `over_budget`, `output_exists`, `policy_refused`.
- Exit 5: `cancelled`, `timeout`.
- Exit 8: `verification_failed`, `acceptance_failed`, `acceptance_unknown`.

Mapping between exit 3 and exit 8: if the solver cannot produce a finite
solution (singular pressure or transport system, NaN or Inf, or divergence
before any usable iterate), the run exits 3 and publishes a minimal
`failure.json` with no verified claim, result, plots or field outputs. If a
finite solution exists but a mandatory check fails (including iterative solver
convergence not reaching its threshold, mass balance, energy balance,
turbulence sanity or residual checks), the run exits 8 and publishes a
complete `result.json` with verdict `failed`, all checks and explanation, no
plots, no VTU, no reports and no exchange export.

## 7. Run directory and artifacts

Published atomically from a hidden sibling staging directory. Layout:

```text
<run_dir>/
  result.json          bloodcfd.result.v2, deterministic
  signoff.json         bloodcfd.signoff.v2, deterministic
  vv_manifest.json     bloodcfd.vv-manifest.v2, scope pack and benchmark hashes
  report.md            deterministic text
  report.html          self-contained, deterministic
  plots/               PNG files, deterministic
  fields.vtu           VTK UnstructuredGrid XML, deterministic (unless vtu false)
  approval.json        approval record: mode, plan_hash, acknowledgements, policy id
  plan.json            resolved plan and estimates
  units_audit.json     conversion audit
  logs/
    solver.log         solver log, outer iterations, residuals and balances
    timing.json        wall times, requested threads, threads used, host (excluded from hashes)
```

`result.json` contains:
- `schema`: `bloodcfd.result.v2`; `run_id` (case name plus 12-char plan hash);
  `case_name`; `analysis`; `flow_model`; `maturity`; `vv_pack`.
- `verdict`: `verified`, `usable_with_caveats` or `failed`.
- `approval`: mode and plan hash.
- `metrics`: named SI metrics (Section 10).
- `checks`: every mandatory check with `id`, `status`, `value`, `limit`,
  `comparison`, `unit`, `detail`, `mandatory: true`, and `override` when a
  case tolerance override supplied the effective limit.
- `acceptance`: outcome and per criterion metric, op, limit, low, high, value,
  margin, passed and source.
- `solver`: policy, backend (`pure_blood`), flow model, convection scheme,
  linear solver method, preconditioner, iteration count, final residual
  (`rel_residual`), linear residual, converged flag and turbulence model.
- `iterations`: outer iteration history rows with iteration, residuals and
  maximum speed (and turbulence residuals when applicable).
- `balances`: mass flow in, mass flow out, mass balance relative, heat input,
  heat output and energy balance relative (`energy_balance` present for
  `steady_cht`).
- `units_audit`: as Section 3.3.
- `fields_hash`, `evidence_hash`, `input_hashes` (`case_sha256`,
  `grid_sha256`, `registry`, `build`).
- `explanation`: deterministic sections (`intent`, `inputs`, `assumptions`,
  `method`, `results`, `verification`, `not_checked`,
  `prohibited_conclusions`, `acceptance`, `next_steps`, `caveats`).
- `limitations`: ids from `docs/bloodcfd-limitations.md`.
- `caveats`: list of caveat ids (for example `pressure_datum_cell_0`).
- `failed_checks`: ids of failing mandatory checks.
- `artifacts`: relative path, media type, size and SHA-256 for payload
  artifacts published with this result (`fields.vtu`, `plots/*`, `report.md`,
  `report.html`, `logs/solver.log`); `result.json` and `signoff.json` are
  excluded from their own artifact list and covered by `signoff.json`.
- `drift`: absent unless the case file at `case_path` changed after the run,
  in which case `{ "stale": true, "changes": [...] }` on later reads.
- `units_basis`: `declared_si` or `default_si`.
- `case_path`: path used at run time.

`signoff.json` contains: product and contract versions, analysis, flow model,
maturity, `vv_pack` id and manifest hash, input hashes, `plan_hash`, approval
decision, units basis, solver policy and solver summary (method, model,
iterations, residuals, converged), balances (mass and energy), verdict, metrics,
mandatory check statuses, acceptance outcome with margins and sources,
caveats, limitations, determinism statement (`threads_requested`,
`threads_used`, `deterministic_fields_hash: true`), artifact hashes (including
`result.json`, `plan.json`, `units_audit.json`), and `fields_hash`.

`fields.vtu`: deterministic VTK UnstructuredGrid XML. Geometry is the
solution cells in grid order: all cells for `steady_cht`, fluid cells only for
`steady_flow`. Point and cell data array names include SI units:
- `velocity_m_s`, `pressure_pa`, `speed_m_s`.
- For CHT: `temperature_k`, `heat_flux_w_m2`.
- For RANS: `eddy_viscosity_m2_s`, and model fields (`k_m2_s2`,
  `omega_per_s` for SST; `nu_tilde_m2_s` for SA).

Determinism definition:
- Same case bytes, build identity and platform produce identical
  `fields_hash`, `evidence_hash`, `result.json`, `signoff.json`, report files
  and `fields.vtu`, independent of requested thread count.
- The first release executes the solver and assembly single-threaded. The
  `--threads` value is recorded as requested and hashed into `plan_hash` and
  resources, but `threads_used` is 1 and results do not vary with it.
- Timings, host load, process ids and wall-clock timestamps are confined to
  `logs/timing.json` and never enter hashed content.
- Cross-platform bit identity is not claimed; the build identity and platform
  are part of provenance.

## 8. Surface exchange export

`export-surface <run_dir> --surface <name> --out <dir>` writes
`<dir>/manifest.json` conforming exactly to the reference
`schema/fsi-cht-exchange-v1.schema.json` (also published as
`schema/bloodcfd-exchange-v1.schema.json`). No extra fields are added so the
bundle stays compatible with current Crucible and FEA-studies consumers.

Manifest fields:
- `schema_version`: 1; `contract`: `fsi-cht-exchange-v1`; `units`: `SI`.
- `source_solver`: `bloodcfd`; `source_run_id`: run id; `surface_name`.
- `dimension`: 2 or 3.
- `points`: array of `[x, y, z]` in metres, unique selected face corner
  points in deterministic sorted order (x, y, z lexicographic, using exact
  grid coordinates).
- `faces`: array of distinct point index arrays in deterministic face order
  (4 indices per quad in 3D, 2 indices per line segment in 2D).
- `fields`: object with only available finite arrays:
  - `pressure_pa`: per-point wall static pressure (Pa) on fluid-adjacent
    faces; omitted when the selected surface has no fluid-adjacent face.
  - `traction_pa`: per-point `[3]` traction vector exerted by fluid on the
    wall in Pa; omitted when no fluid-adjacent face. Sign convention: let `n`
    be the unit normal pointing from the wall/solid into the fluid, and
    `sigma_fluid = -p I + mu_eff (grad u + grad u^T)`; traction is
    `sigma_fluid · n`. Viscous wall contribution uses the wall shear stress
    tangential vector.
  - `temperature_k`: per-point surface temperature in K, available for CHT:
    solid-side surface temperature for solid-adjacent faces, fluid-side wall
    surface temperature for fluid-only boundary faces.
  - `heat_flux_w_m2`: per-point scalar heat flux in W/m2 available for CHT.
    For fluid-solid interfaces it is positive from fluid into solid. For
    solid-only boundary faces it is positive from the boundary into the solid
    interior. For fluid-only boundary faces it is positive from the boundary
    into the fluid domain.
  - `htc_w_m2k`: per-point heat transfer coefficient `q / (t_ref - T_wall)`
    in W/(m2 K) on fluid-solid or fluid wall faces when `|t_ref - T_wall| >
    1e-12 K`; otherwise 0.0. Omitted for surfaces without fluid-adjacent
    faces.
  - `t_ref_k`: per-point local fluid reference temperature in K (temperature
    of the fluid cell adjacent to the face); omitted when no fluid-adjacent
    face.
- `fields_hash`: SHA-256 lowercase hex of compact UTF-8 JSON of
  `{"points":[...],"fields":{...}}` with keys in the order `points` then
  `fields`, and field keys in the order `pressure_pa`, `traction_pa`,
  `temperature_k`, `heat_flux_w_m2`, `htc_w_m2k`, `t_ref_k`, omitting absent
  fields, with shortest round-trip decimal floats and no whitespace.
- `metadata`: `{ "analysis": "steady" or "cht", "surface_area_m2":
  <sum face areas>, "total_force_n": [fx, fy, fz] <integral of traction over
  surface, zero for absent traction>, "total_heat_rate_w": <integral of
  heat_flux_w_m2 over surface, zero when absent> }`. `analysis` is `cht` for
  `steady_cht` and `steady` for `steady_flow` to match existing exchange
  consumers.

The command prints a compact summary with `schema_version: "2"`, `contract`,
`manifest_path`, `source_run_id`, `surface_name`, `points`, `fields_hash`.
It refuses a failed run, a missing result, a non-finite field, or an unknown
surface before writing the bundle. A failed export never leaves a partial
`manifest.json` in the target directory; publication uses atomic file write.

## 9. Verification, V&V and sign-off

Mandatory checks for `steady_flow`:
- `grid_validity`: positive finite cell widths, bounds and face measures; at
  least one fluid cell per connected domain? (At least one fluid cell is
  enforced; disconnected fluid pockets are allowed but logged.) `value` is the
  minimum cell width in metres, limit `1e-12` with comparison `ge`; grid
  schema and region geometry validity failures fail with exit 2 before solve.
- `boundary_resolution`: every patch has exactly one flow BC; every inlet has
  fluid faces; every pressure outlet has fluid faces; wall patch faces resolve
  to fluid boundary faces or solid boundary faces; no empty selector.
- `region_assignment`: every cell belongs to exactly one region; solid regions
  have a declared material and at least one cell; interfaces resolve to shared
  faces.
- `finite_values`: all velocity components, pressure, turbulence fields and
  metrics are finite.
- `linear_residual`: maximum relative residual of the final linear solves is
  at or below the effective threshold (default `1e-8`).
- `solver_convergence`: outer SIMPLE and turbulence iteration reached the
  effective normalized residual threshold (default `1e-5`) before the solver
  iteration cap; record includes method, iterations and final residual.
- `mass_balance`: relative global mass imbalance is at or below effective
  threshold (default `0.01`, tightenable).
- `velocity_sanity`: speed finite and non-negative, `max_velocity_m_s`
  computed from cell-center velocities, no NaN; value is max speed in m/s and
  comparison `ge` limit `0`? Implement as `eq_true` flag with value 1/0 and
  detail containing speeds.
- `turbulence_sanity` (RANS only): `k >= 0`, `omega > 0` or `nu_tilde >= 0`,
  eddy viscosity finite and non-negative; `eq_true`.

Mandatory checks for `steady_cht` include all flow checks plus:
- `energy_balance`: relative global energy balance at or below effective
  threshold (default `0.01`, tightenable).
- `temperature_sanity`: temperatures finite and above absolute zero
  (`min_temperature_k > 0`); `eq_true`; detail reports min and max.

Check record fields are as Section 7. A mandatory check cannot be skipped; a
check that cannot be evaluated fails with detail. Tolerance overrides follow
Section 3.9 and appear in plan, result and sign-off.

Metrics (SI, stable names):
- Flow: `max_velocity_m_s`, `mass_flow_in_kg_s`, `mass_flow_out_kg_s`,
  `mass_balance_rel`, `pressure_drop_pa`, `max_pressure_pa`,
  `min_pressure_pa`, `max_wall_shear_pa`, `final_residual`.
- CHT adds: `min_temperature_k`, `max_temperature_k`, `max_solid_temperature_k`,
  `max_fluid_temperature_k`, `total_heat_input_w`, `total_heat_output_w`,
  `energy_balance_rel`, `max_heat_flux_w_m2`.
- RANS adds: `max_eddy_viscosity_ratio`, `max_y_plus`, `max_turbulence_production`.

Metric definitions:
- `mass_flow_in_kg_s`: sum of positive mass fluxes into the domain across
  inlet and pressure outlet boundary faces (pressure outlet backflow counts as
  inflow). For 2D it is the total over 1 m depth.
- `mass_flow_out_kg_s`: sum of positive outgoing mass fluxes across all
  boundary faces.
- `mass_balance_rel = |mass_in - mass_out| / max(mass_in, mass_out, 1e-12)`.
- `pressure_drop_pa`: area-weighted mean static pressure at inlet patches
  (velocity inlets and mass-flow inlets) minus area-weighted mean static
  pressure at pressure outlet patches; 0 when there is no inlet or no outlet
  and recorded in explanation as not applicable? The metric is still present
  with value 0 and explanation states closed domain has no defined pressure
  drop.
  Simpler definition in implementation: compute `pressure_drop_pa` as
  `p_in_mean - p_out_mean` when both exist, else 0.0; metric always present.
- `max_pressure_pa` and `min_pressure_pa`: extrema over fluid cell centers.
- `max_wall_shear_pa`: maximum wall shear stress magnitude over wall faces
  (domain walls and solid obstacles), using the momentum wall model.
- `final_residual`: final normalized outer residual (max of continuity and
  momentum, and turbulence when active).
- Temperature extrema are cell-center values over all cells or over cells of
  the named region kind.
- `max_heat_flux_w_m2`: maximum magnitude of face heat flux density over
  interior and boundary faces.
- `max_eddy_viscosity_ratio`: max over fluid cells of `mu_t / mu`.
- `max_y_plus`: maximum computed y+ over wall-adjacent fluid cells.
- `max_turbulence_production`: maximum production term over fluid cells in
  model units (documented in result explanation).

Verdicts:
- `verified`: finite solution, all mandatory checks pass, no caveats.
- `usable_with_caveats`: finite solution, all mandatory checks pass, one or
  more caveats recorded (for example `pressure_datum_cell_0`).
- `failed`: finite solution exists but one or more mandatory checks fail.
- Exit 3 failure (no finite solution) publishes `failure.json` only.

V&V packs in this release (manifest `bloodcfd.vv-manifest.v2`):
1. `vv-cfd-laminar-flow-v2`:
   - `vv_channel_poiseuille`: 2D channel, analytic centerline velocity and
     pressure gradient for plane Poiseuille flow. Reference: fully developed
     plane Poiseuille solution `u_max = 1.5 U_mean`,
     `dp/dx = -12 mu U_mean / H^2` (White, Fluid Mechanics; Schlichting,
     Boundary-Layer Theory). Acceptance: centerline velocity within 3% and
     downstream pressure gradient within 5% on the documented grid, mass
     balance below 1%, solver convergence.
   - `vv_cavity_ghia_re100`: 2D lid-driven cavity at Re=100 on a uniform
     64x64 grid with second-order upwind; compare centerline u at the 17
     vertical stations and centerline v at the 17 horizontal stations from
     Ghia, Ghia and Shin (1982), Tables I and II. Acceptance: RMS error at
     most 0.02 and maximum absolute error at most 0.05 in units of lid speed.
   - `vv_duct_friction`: 3D square duct laminar flow, analytic Darcy friction
     factor `f = 56.92 / Re_Dh` and pressure gradient
     `dp/dx = -28.46 mu U / D_h^2` (Shah and London, Laminar Flow Forced
     Convection in Ducts; White). Acceptance: pressure gradient within 5%,
     mass balance below 1%, and wall balance checks.
2. `vv-cfd-cht-v2`:
   - `vv_cht_layered_conduction`: 1D multi-layer series wall with solid and
     fluid layers and one interface conductance `h`; analytic flux
     `q = delta_T / (sum L_i/k_i + 1/h)`. Acceptance: flux within 1%,
     energy balance below 1e-4 relative.
   - `vv_cht_conjugate_channel`: 2D channel with a heat-generating solid wall
     region; verify energy balance below 1%, outlet mixed mean temperature
     rise against `Q / (mdot cp)` within 1%, and temperature sanity.
3. `vv-cfd-rans-sa-v2` and `vv-cfd-rans-sst-v2`:
   - `vv_flat_plate_sa` and `vv_flat_plate_sst`: 2D zero-pressure-gradient
     flat plate at `Re_x = 5e6` at `x = 1.0 m` (inlet velocity 10 m/s,
     density 1 kg/m3, viscosity 2e-6 Pa s), wall functions enabled, grid
     clustered at the wall. Reference: local skin friction coefficient
     `Cf = 0.0592 Re_x^{-1/5}` (Schlichting) and log-law
     `u+ = (1/0.41) ln y+ + 5.0` near y+ = 100 (White; Launder and Spalding
     1974). Acceptance: `Cf` within 12% relative at `x = 1.0 m`, log-law u+
     within 12% at the wall-adjacent sample nearest y+ = 100, mass balance
     below 1%, and `turbulence_sanity`.

Every benchmark stores its expected value, tolerance, source, grid, case
parameters, measured value, pass status and build identity in
`vv_manifest.json`. `vv --run` executes through the same solver entry points
as `run` and fails closed with exit 8 when any benchmark fails.

Mesh convergence helper `gci`:
- Manifest schema `bloodcfd.gci.v2`: `{ "schema": "bloodcfd.gci.v2",
  "metric": "<metric>", "tolerance": <optional positive>,
  "levels": [ { "run": "<run_dir>", "h": <positive> }, ... ] }` with at least
  three levels ordered coarse to fine (strictly decreasing h).
- Uses the shared `vv.gci_uniform` formula (ASME V&V 20 safety factor 1.25)
  for the three finest levels; extra coarser levels are reported as unused.
- Returns `pass`/`fail`/`unknown`, order, fine GCI, extrapolated value,
  observed values and note; fewer than three levels or non-monotonic h is
  exit 2 `validation_error`; non-convergent data or non-positive order is
  `unknown` with exit 8.

Negative tests that must fail closed:
- unknown schema, unknown JSON key, missing required field, wrong type,
  non-finite numeric value, negative or zero fluid properties;
- unsupported analysis (transient, compressible, buoyancy), unsupported
  boundary type, radiation `not_supported`, units `mm_t_s` `not_supported`;
- units omitted blocking confirmation, missing flow BC for a patch, duplicate
  flow BC, missing thermal BC coverage, overlapping thermal BC coverage;
- solid box outside bounds, overlapping solid boxes, empty solid region,
  all-solid grid, interface pair without shared faces, interface in
  `steady_flow`, turbulence config missing or supplied for laminar;
- malformed tolerance key or loosening tolerance value;
- acceptance missing source or unknown metric;
- approval mismatch, missing approval on confirm plan, overwrite refusal,
  blocked confirmation cannot be approved;
- forced mandatory verification failure (for example an unattainably tight
  `solver_convergence` override on a capped case) exits 8 with verdict
  `failed`, no plots, no fields.vtu and no exchange export;
- export-surface of failed run or unknown surface refused;
- GCI manifest with fewer than three levels or non-monotonic h refused.

## 10. MCP, batch, sweep and GCI

MCP:
- `bloodcfd mcp` serves JSON-RPC over stdio. Tools are generated from the
  registry: `version`, `doctor`, `capabilities`, `inspect`, `check`, `plan`,
  `run`, `result`, `report`, `vv`, `batch`, `gci`, `export-surface`, `help`.
- Each call returns one compact JSON payload in `content[0].text` and no
  duplicated `structuredContent`.
- `run` blocks and accepts `approve` (string), plus the same flags as the CLI.
  Approval policy is identical to the CLI: auto, confirm, blocked.
- Cancellation is closing stdin or killing the server. No orphan child
  process and no partially published run directory.

Batch manifest (`bloodcfd.batch.v2`):

```json
{
  "schema": "bloodcfd.batch.v2",
  "cases": ["cases/channel.json", "cases/cold_plate.json"],
  "out_dir": "runs/batch-01",
  "resources": { "threads": 4, "memory_mb": 4096, "timeout_s": 600 }
}
```

Rules: shared total thread and memory caps; per-job timeout; a failing job
does not stop later jobs; `batch.jsonl` records one event per job (started,
finished, failed) and final stdout has counts, per-job verdict and exit code.
Each job's run directory is published by the normal run policy. Auto-approval
applies per job. Cases needing confirmation are reported as refused with their
confirmation items and do not block the rest.

`gci` is defined in Section 9. `sweep` is not part of the first-release agent
surface list and is not provided.

## 11. Export refusal rules

`export-surface` behavior by run state:
- Missing run directory or `result.json`: exit 2 `io_error`.
- Run verdict `failed` or missing `fields_hash`: exit 8 `verification_failed`
  with hint to inspect result checks; no bundle written.
- Run unresolved input drift (case file hash changed since run): export is
  still permitted from stored fields but the compact output includes
  `drift: true` and the manifest metadata analysis is unchanged; document in
  report? For first release refusal is safer: exit 4 `policy_refused` with
  hint to re-run. This matches "no stale output" safety spine. The contract
  states export refuses drifted runs with exit 4.
- Unknown surface or empty selected faces: exit 2 `validation_error`.
- Non-finite computed field: exit 3 `nonfinite`? Fractional export error class
  is input/output? Use exit 2 `io_error` or exit 3? Choose exit 2
  `validation_error` for unknown surface and exit 3 `nonfinite` for a
  non-finite field because numerical integrity failed. No partial manifest.

## 12. Decisions for sign-off

Sign-off confirms these choices:
1. Naming `bloodcfd` for directory, binary, docs, schemas and identifiers.
2. First-release physics: steady incompressible laminar and RANS (SA and
   k-omega SST with wall functions) on 2D and 3D Cartesian grids; CHT with
   fluid energy, solid conduction, volumetric generation and interface
   conductance; steady only; SI only; no radiation, buoyancy, compressible,
   transient or multiphase.
3. Grid input: inline `bloodcfd.grid.v1`, uniform or geometric graded axes,
   regions from axis-aligned solid boxes with materials, optional interface
   conductance entries.
4. Boundary sets: velocity inlet, mass-flow inlet, pressure outlet, wall
   (stationary or moving tangential), symmetry; temperature, heat flux,
   convection, adiabatic; radiation rejected as planned.
5. Discretization: SIMPLE with Rhie-Chow, first-order upwind default with
   optional deferred-correction second-order upwind, single-threaded solver
   with thread-count-independent results recorded in evidence.
6. Agent surfaces: `version`, `capabilities`, `doctor`, `inspect`, `check`,
   `plan`, `run`, `result`, `report`, `vv`, `batch`, `gci`, `export-surface`,
   `help`, `mcp`.
7. Safety spine: exit taxonomy 0, 1, 2, 3, 4, 5, 8; fail-closed mandatory
   checks; solver-owned thresholds tightened only by cases; approval policy
   auto, confirm, blocked; deterministic `plan_hash`, `fields_hash`,
   `evidence_hash`; atomic publication; sign-off pack; reports; plots; VTU;
   strict JSON schema with unknown keys rejected.
8. Exchange: exact `fsi-cht-exchange-v1` manifest via `export-surface`, with
   the field and sign conventions in Section 8.
9. Verification benchmarks as in Section 9: Poiseuille channel, Ghia Re=100
   cavity, 3D square duct friction and pressure drop, CHT layered conduction
   and conjugate channel energy balance, SA and SST turbulent flat plate, plus
   negative tests and GCI.
10. Deliverables: implementation in `bloodcfd/`, schemas under `schema/`,
    docs `docs/bloodcfd-contract.md`, `docs/bloodcfd-architecture.md`,
    `docs/bloodcfd-verification.md`, `docs/bloodcfd-limitations.md`.
