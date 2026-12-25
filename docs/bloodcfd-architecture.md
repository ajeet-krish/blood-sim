# BloodCFD Architecture

Status: draft for sign-off. Date: 2026-12-24.

This document describes the package layout, data model and engineering design
for the Blood rewrite of the CFD/CHT solver as the `bloodcfd` member of the
`blood-sim` workspace. It complements `docs/bloodcfd-contract.md`, which is
the normative behavioural contract.

## 1. Workspace layout

```text
blood-sim/
  workspace.blood          workspace members and toolchain pin 0.0.22
  packages/
    contract/              SHA-256, units, error envelopes (shared, unchanged)
    linalg/                sparse CSR, dense Cholesky, PCG with IC(0)/Jacobi (shared, unchanged)
    vv/                    GCI implementation (shared, unchanged)
  bloodcfd/                CFD and CHT member
    package.blood          package manifest, entry bloodcfd.main
    main.blood             binary entry and dispatch
    registry.blood         single source of truth for capabilities and defaults
    types.blood            case, grid, BC, result and error types
    case_json.blood        strict JSON value validation, case and grid projection
    case_build.blood       typed Blood-native case builders
    validate.blood         domain validation and confirmations
    grid.blood             axis coordinates, region rasterization, faces, patches
    linear.blood           BiCGSTAB with ILU(0)/Jacobi, PCG wrappers, diagnostics
    wallfunc.blood         wall shear and wall-function helpers
    flow.blood             SIMPLE loop, Rhie-Chow, momentum and pressure correction
    turbulence.blood       Spalart-Allmaras and k-omega SST transport
    thermal.blood          conjugate energy equation and balances
    solver.blood           orchestrates flow, turbulence, CHT and result metrics
    verify.blood           mandatory checks, tolerance overrides, acceptance
    output.blood           canonical case, plan hash, field/evidence hashes, VTU
    report.blood           deterministic Markdown, HTML and plots
    png.blood              zero-dependency deterministic PNG writer
    exchange.blood         fsi-cht-exchange-v1 manifest and fields hash
    fsops.blood            staging, atomic publish and run-directory helpers
    vvbench.blood          built-in benchmark packs and manifest
    cli.blood              verbs, approval policy, batch, GCI, export
    mcp.blood              stdio JSON-RPC server with registry tools
    solver_tests.blood     solver unit and property tests
    examples/              representative JSON and Blood cases
    scripts/               integration verification script (Python or shell)
  docs/
    bloodcfd-contract.md
    bloodcfd-architecture.md
    bloodcfd-verification.md
    bloodcfd-limitations.md
  schema/
    bloodcfd-case-v2.schema.json
    bloodcfd-grid-v1.schema.json
    bloodcfd-plan-v2.schema.json
    bloodcfd-result-v2.schema.json
    bloodcfd-signoff-v2.schema.json
    bloodcfd-error-v2.schema.json
    bloodcfd-vv-manifest-v2.schema.json
    bloodcfd-exchange-v1.schema.json
```

Rules:
- Dependency direction is `contract`, `linalg` and `vv` at the bottom;
  `bloodcfd` depends on them but never on `crucible`. Shared packages are not
  modified in this engagement; any needed shared change is documented as a
  proposed diff in the final report.
- `bloodcfd` does not depend on `mesh` in this release because grid input is
  the inline Cartesian/voxel spec. The package manifest declares `contract`,
  `linalg` and `vv`.
- All source, tests, examples and scripts for the member live under
  `bloodcfd/`. Docs live under `docs/bloodcfd-*.md`; schemas under
  `schema/bloodcfd-*.json`. Nothing under `crucible/`, `packages/`,
  `examples/` (root), root docs or `schema/crucible-*` is modified.
- Toolchain is Blood 0.0.22 pinned in `workspace.blood`.

## 2. Registry and types

`registry.blood` is a single Blood value tree used to generate
`capabilities`, `mcp` schemas, validation enum sets, check defaults, metric
definitions, plot catalog and V&V pack ids. A startup validation function runs
for `capabilities`, `mcp` and `vv`; unit tests reject incomplete declarations
(every analysis declares flow models, checks, metrics, plots and supported
boundary types; every check declares comparison, unit, default and
overridability). The contract decisions are reflected in both the Blood types
and the published JSON Schemas, with a drift test verifying that every case
field has a JSON name and required status.

Core types:
- `Case`: name, units, analysis type, flow model, convection scheme, grid,
  fluid, materials, interfaces, flow BCs, thermal BCs, heat generation,
  turbulence config, acceptance criteria, tolerances, outputs, resources,
  audit entries, assumptions, confirmations and caveats.
- `Grid`: dimension, cell counts, per-axis node coordinates and widths,
  bounds, per-cell region id, regions with kind/material/boxes, interface
  entries, and derived cell centers and measures.
- `FlowBc` and `ThermalBc`: typed enum values with patch, optional region and
  condition parameters.
- `CheckRecord`, `Metric`, `CriterionResult`, `AcceptanceResult`: same shape
  as the Crucible safety spine, extended check ids and metric names.
- `SolverSummary`, `IterationRow`, `BalanceSummary`, `ResultJson`,
  `SignoffJson`: deterministic result and sign-off payloads.

Strict JSON decoding uses `std.json.decode_value_bytes` to build a
`std.json.Value`, then a strict key-set walker rejects unknown keys, wrong
kinds, nulls and missing required keys with field paths before the typed
`CaseJson` decode. This closes the unknown-key gap noted in Crucible's
implementation status. Errors carry `code`, `message`, `field`, `hint` and an
exit code.

## 3. Grid and finite volume geometry

The grid is structured and Cartesian. Let `nx`, `ny`, `nz` be cell counts
(`nz = 1` in 2D with thickness `dz = 1 m`). Cell linear index is
`i + nx * (j + ny * k)`. Node coordinates along each axis are computed from
the documented uniform or geometric grading formulas in the contract; cell
widths are differences of consecutive nodes, cell centers are midpoints, and
cell volume is `dx[i] * dy[j] * dz[k]`.

Regions are rasterized once during validation: each solid box marks cells
whose centers fall in the half-open box; overlapping classification, boxes
outside bounds, empty regions and area/volume errors are validation failures.
The fluid region is the complement. The grid build returns:
- `cell_region: Vec<u32>` per cell, plus region names, kinds and material ids.
- Axis width arrays, node coordinate arrays, cell centers for all cells.
- A deterministic face list in three passes (x-normal faces, y-normal faces,
  z-normal faces), each face with owner cell, neighbor cell or boundary flag,
  patch id, unit normal direction, face area, center-to-center distance and
  face center coordinates. Internal faces have owner with lower linear cell
  index; boundary faces have a patch id and adjacency to one cell.
- Face counts per patch and region pair, interface face list, boundary face
  lists used by BC assembly and export.
- Minimum cell width and validity flags.

All reduction and assembly loops traverse cells and faces in this
deterministic order. No hash map iteration enters numerical order.

## 4. Linear algebra

`linear.blood` builds on `packages/linalg` CSR types and `build_csr`,
`matvec`, `diag` and `solve_pcg`:
- Symmetric pressure correction and (for the pure conduction case) energy
  systems use `linalg.solve_pcg` with `Ic0` preconditioner and `Jacobi`
  fallback, reusing the shared implementation and reporting method, iteration
  count and relative residual.
- Non-symmetric momentum, advection-diffusion energy and turbulence systems
  use a BiCGSTAB implementation inside `bloodcfd` over `linalg.Csr`.
  Preconditioners: Jacobi baseline and ILU(0) on the CSR pattern. If ILU(0)
  breaks down (zero or non-finite pivot), the solver falls back to Jacobi and
  records the fallback in `solver` and the log. The stopping criterion is the
  relative residual of the reduced linear system and the tolerance is the
  effective `linear_residual` threshold (default `1e-8`, tightenable).
- Every solve returns method, preconditioner, iterations, relative residual,
  residual norm, convergence flag, singular flag and nonfinite flag. Non-finite
  values trigger exit 3 handling; finite but unconverged inner solves are
  handled by the outer convergence rules and fail closed at verification if
  the outer residual does not reach tolerance.
- Matrices are assembled as triplets in deterministic cell order and passed
  to `linalg.build_csr`, which sorts and merges them deterministically.

## 5. Flow solver (SIMPLE with Rhie-Chow)

The flow domain contains fluid cells only; solid cells are removed from the
flow DOF map. Active faces are fluid-fluid interior faces, fluid boundary
faces (patches) and fluid-solid wall faces.

Initialization:
- Velocity is initialized from the first velocity inlet (or uniform normal
  velocity derived from the first mass-flow inlet), zero elsewhere.
- Pressure is initialized to the outlet pressure value when a pressure outlet
  exists, otherwise zero. Face mass flux is initialized from the inlet values
  on inlet faces, zero on walls, and zero-gradient extrapolation on outlet
  faces.
- Turbulence fields are initialized from the inlet-derived `k`, `omega` or
  `nu_tilde` values in the fluid cells; laminar runs skip turbulence modules.

SIMPLE outer loop per iteration:
1. If turbulence is active, compute `mu_t` and `mu_eff = mu + mu_t` from the
   current turbulence fields. Compute the face mass flux from the current
   velocity and pressure using Rhie-Chow interpolation to suppress pressure
   checkerboarding.
2. Momentum predictor: for each velocity component assemble the steady
   convection-diffusion equation with the current mass flux, diffusion
   using `mu_eff`, pressure force from the current pressure gradient and
   under-relaxation on the diagonal (`a_P / alpha_u`, residual correction).
   Walls use no-slip or moving tangential velocity. Velocity inlets apply the
   prescribed velocity; pressure outlets apply zero normal gradient for
   momentum; symmetry patches apply zero normal flux and zero normal gradient
   for tangential components. Solve each component with BiCGSTAB. Optional
   second-order convection uses first-order upwind implicit coefficients plus
   an explicit deferred-correction source using the previous iterate with the
   second-order upwind flux limiter chosen in the registry (documented in the
   solver policy).
3. Pressure correction: assemble the SIMPLE pressure correction equation
   with coefficients `a_P = sum_f rho A_f * d_f / d_PN` where `d_f` derives
   from the momentum diagonal and face area. Boundary conditions: zero flux
   correction at walls/symmetry, prescribed pressure correction `p' = 0` at
   pressure outlets, zero normal gradient at velocity/mass-flow inlets.
   Closed domains with no pressure outlet fix `p' = 0` at fluid cell 0 as the
   pressure datum. Solve with PCG (IC(0), Jacobi fallback).
4. Correction: update pressure `p = p + alpha_p p'`, correct cell velocities
   with the pressure correction gradient, and correct face mass fluxes with
   `mdot_f = mdot_f - rho A_f d_f (p'_N - p'_P)`. Recompute Rhie-Chow face
   velocities for the next iteration.
5. Turbulence transport (RANS only): assemble and solve the SA equation
   (`nu_tilde`) or SST equations (`k`, `omega`) with upwind convection, the
   effective diffusivity, production, destruction and wall-function boundary
   treatment; under-relax and update `mu_t`. Record turbulence residuals.
6. Residuals: normalized continuity residual from the pressure correction
   source, momentum residuals from the change or equation residual, and
   turbulence residuals from the transport equations, all normalized by
   problem scales (inlet mass flux, momentum flux and turbulence reference
   values). Track maximum residual, log an iteration row and check the
   effective `solver_convergence` threshold. Check the resource timeout
   between iterations; timeout returns exit 5.
7. Convergence and limits: stop when all active residuals are below the
   effective tolerance. If the configured iteration cap is reached with
   finite values, return a finite unconverged result so verification fails
   closed with exit 8. If any field becomes NaN or Inf, or a linear system is
   singular, return a failure code so the run exits 3 with `failure.json`.

Rhie-Chow details: face velocity is the average of adjacent cell velocities
minus the face-area-weighted pressure coupling term using the average of
cell-centered pressure gradients; mass flux uses this face velocity. The
pressure correction step uses the same `d_f` coefficient so the corrected
face flux satisfies continuity to linear solver tolerance.

Wall-function momentum treatment: on wall faces, tangential velocity is
zero or the moving-wall tangential vector. `wallfunc.blood` computes wall
shear `tau_w`, friction velocity `u_tau` and `y+` from the wall-adjacent cell
tangential speed, normal distance, density and laminar viscosity with an
implicit viscous-sublayer/log-law wall function. The wall shear sink is
applied to the wall-adjacent momentum equation; laminar runs use molecular
viscosity directly.

## 6. Turbulence models

`turbulence.blood` implements both models with wall functions and explicit
transport equations.

Spalart-Allmaras:
- One scalar `nu_tilde` field; eddy viscosity computed from standard SA
  functions `fv1`, `fv2`, `fv3`, strain/vorticity `S_tilde` and SA constants
  (`sigma = 2/3`, `cb1 = 0.1355`, `cb2 = 0.622`, `kappa = 0.41`,
  `cw1 = cb1/kappa^2 + (1+cb2)/sigma`, `cw2 = 0.3`, `cw3 = 2`,
  `cv1 = 7.1`).
- Wall-function treatment: wall shear from the momentum wall function; near
  wall `nu_tilde` uses a zero wall value and the production/destruction terms
  use wall-function-consistent strain and `f_v1` clamping. Symmetry has zero
  normal gradient. Inlet uses `nu_tilde = r_v nu` with `r_v = 5`.
- Transport solved with upwind convection and diffusion using
  `(nu + nu_tilde)/sigma`, source terms treated with under-relaxation.
  Constants and equations are recorded in the explanation and V&V manifest.

Menter k-omega SST:
- Two scalar fields `k` and `omega`, standard SST blending functions `F1`,
  `F2`, production limiter, destruction, cross-diffusion and eddy viscosity
  `mu_t = rho a1 k / max(a1 omega, S F2)` with `a1 = 0.31`, `beta* = 0.09`,
  `sigma_k1 = 0.85`, `sigma_k2 = 1.0`, `sigma_omega1 = 0.5`,
  `sigma_omega2 = 0.856`, `beta1 = 0.075`, `beta2 = 0.0828`, `gamma1 = 5/9`,
  `gamma2 = 0.44`, `kappa = 0.41`.
- Wall-function treatment: wall shear and `u_tau` from the momentum wall
  function; wall-adjacent equilibrium values `k_w = u_tau^2 / sqrt(beta*)`
  and `omega_w = u_tau / (sqrt(beta*) kappa y_w)` are applied as wall-face
  values in the transport boundary terms; `y_w` is the wall-adjacent cell
  normal distance. Symmetry uses zero normal gradient. Inlet values follow the
  contract turbulence formulas.
- Both models use wall-function only; no low-Re blending below y+ 11. The
  solver logs minimum, mean and maximum y+ and wall-adjacent turbulence
  ranges.

Heat coupling for CHT: `k_eff = k + cp * mu_t / Pr_t` with fixed
`Pr_t = 0.85`. On wall-adjacent fluid faces, the wall-function effective
viscosity provides the wall-side fluid thermal conductance term in the
interface series resistance; otherwise cell conductivities are used.

## 7. Conjugate heat transfer

`thermal.blood` solves the steady energy equation over all cells (fluid and
solid) after the flow solution is available.

- Advection: face mass flux from the converged flow solution, zero on
  fluid-solid, solid-solid and wall faces; upwind (or deferred-correction
  second order when selected) on fluid-fluid faces.
- Diffusion: face conductance uses the series resistance formula in the
  contract. Within the fluid, the effective conductivity is `k_eff`; within
  solids, the region material `k`. Between distinct regions, the resistance
  `d_a/k_a + d_b/k_b` is used, plus `1/h` when an `interfaces` entry supplies
  a contact conductance for that region pair. Harmonic/series treatment keeps
  the conservative flux continuous across faces.
- Source: volumetric heat generation per region adds `value * volume` to the
  cell RHS (positive or negative).
- Boundary conditions: per boundary face resolve the exactly-one thermal BC:
  `temperature` Dirichlet (eliminate or add large diagonal via row replacement
  with known value), `heat_flux` adds `q * area` to RHS, `convection` adds
  `h * area` to diagonal and `h * area * t_inf` to RHS, `adiabatic` adds zero.
  Dirichlet rows are handled by matrix row replacement, with the removed
  coefficients moved to the RHS, consistent with the shared package style.
- System solution: non-symmetric when any advection exists; BiCGSTAB with
  ILU(0)/Jacobi. Pure conduction still uses the same solver path for
  deterministic behavior, or symmetric path if no fluid-face mass flux; the
  policy is recorded.
- Postprocessing: face heat flux computed for all interior and boundary
  faces; global heat input/output and relative energy balance; cell-center
  temperature extrema; solid and fluid extrema; max heat flux magnitude;
  boundary/interface data cached for `export-surface`.
- `steady_flow` skips the thermal module and energy check; the result
  explanation notes thermal properties were not used.

## 8. Verification and acceptance

`verify.blood` is a pure evaluation over solver output and model metadata:
- Each mandatory check function returns a `CheckRecord` with pass/fail,
  value, effective limit, comparison, unit, detail and override flag. A
  missing required input to a check fails it; there is no skip status.
- Registry holds default limits; case tolerance overrides are applied only
  after validation has accepted them as equal or tighter.
- Acceptance evaluates user criteria over the published metric map; metrics
  absent from the map are `unknown`, not pass. Outcome is written to result
  and sign-off; `check <run_dir>` maps pass to exit 0, fail to
  `acceptance_failed` exit 8, unknown to `acceptance_unknown` exit 8.
- `vvbench.blood` runs the contract benchmark cases through the same
  solver and verify entry points as `run`, computes the benchmark measures
  (centerline profile, Ghia RMS/max error, duct pressure gradient, layered
  flux, conjugate energy balance, flat-plate Cf and log-law u+), compares to
  expected values and sources, and writes `vv_manifest.json`.
- `gci` uses `vv.gci_uniform` for the three finest of at least three run
  levels, returns pass/fail/unknown with order, GCI, extrapolated value and
  notes.
- Negative tests are implemented as unit tests and as integration checks in
  `bloodcfd/scripts/verify.py`, covering the contract's negative list and
  asserting exact exit classes, error codes, failed verdicts and absence of
  plots/fields/exchange output on failure.

## 9. Hashing, outputs and publication

Canonical serialization:
- `output.blood` builds canonical case JSON from the resolved typed `Case`
  in declared units, including inline grid and effective tolerances in a
  fixed field order. `case_sha256` hashes that canonical case JSON;
  `grid_sha256` hashes the canonical grid subset.
- `plan_hash` = SHA-256 of canonical case JSON plus solver policy string,
  target output path, overwrite and force flags. Timings, host data and build
  identity are excluded; build identity enters `input_hashes` and sign-off.
- `fields_hash` = SHA-256 of a fixed-order binary-safe string encoding of all
  velocity components, pressure, temperature (CHT), heat flux components
  (CHT), eddy viscosity and model fields (RANS) in grid cell order, using
  explicit shortest float formatting. Only engineering field values enter, so
  the hash is independent of thread count and host timing.
- `evidence_hash` = SHA-256 over verdict, analysis, flow model, plan hash,
  fields hash, acceptance outcome, metric name/value pairs in deterministic
  key order, and check id/status/value/limit records.

Artifacts:
- `result.json` and `signoff.json` are built from the same deterministic
  structs; artifact hashes are computed after writing payload files and
  before writing result/sign-off, with `result.json` hash covered by signoff.
- `fields.vtu` is deterministic XML in grid/cell order with point and cell
  data arrays for active cells only in `steady_flow` and all cells in
  `steady_cht`.
- Reports are deterministic Markdown and self-contained HTML generated from
  result facts only. Plots are deterministic PNG scatter plots on a fixed
  640x420 canvas using cell centers for 2D and the mid-plane slice for 3D
  (`velocity`, `pressure`, and for CHT `temperature`, `heat_flux`), using the
  member's own PNG writer with fixed color map and no timestamps.
- Logs: `logs/solver.log` records every outer iteration row (iteration,
  continuity, momentum, turbulence residuals, max speed or temperature
  progress) and final summaries deterministically for the same build and
  inputs. `logs/timing.json` holds wall durations, requested threads,
  `threads_used: 1` and host facts; it is excluded from hashes and artifact
  lists.

Atomic publication:
- A run is staged in a hidden sibling `<out>.staging` directory (created if
  absent; staged files are written with atomic file writes where possible).
- On success, all artifacts including `result.json`, `signoff.json` and
  `vv_manifest.json` are present in staging; generation completes before
  publishing.
- Publishing uses a small `fsops` adapter that performs a directory rename
  (`rename` semantics) so the final `<run_dir>` appears complete. Because the
  pinned Blood 0.0.22 `std.sys.Fs` exposes atomic file writes but no directory
  rename, `fsops` uses the platform `/bin/mv` utility through
  `std.sys.Process` with exact argument vectors (no shell) on macOS and Linux;
  if the rename fails, publication fails with `io_error` and leaves the
  existing output untouched. No partial `<run_dir>` is published.
- Overwrite with explicit approval: the existing published directory is first
  renamed to a hidden sibling backup `<out>.replaced-<plan12>`, the staging
  directory is renamed to `<out>`, and the backup is removed by the same
  adapter (`/bin/rm -rf` with strict path guards: absolute or relative path
  must be a non-root non-empty sibling matching the run directory prefix).
  Removal failure is reported in the log but does not invalidate a published
  run. Without overwrite approval an existing directory is refused with
  `output_exists` exit 4.
- Exit 8 failed verification publishes a staged directory atomically with
  `plan.json`, `approval.json`, `result.json` (verdict `failed`, checks and
  explanation), `units_audit.json` and `logs/solver.log`, and no plots, VTU,
  reports or exchange bundle. Exit 3 failure publishes a staged directory
  with only `failure.json` and `logs/solver.log`.

## 10. CLI, approval state machine and MCP

`cli.blood` parses arguments into verb, positional arguments, value options
and boolean flags. Unknown flags produce `usage_error` exit 2. The same
handler functions serve the binary, Blood-native `case_main`, batch jobs and
MCP tool calls.

Load and validate:
- JSON case: read bytes, strict `Value` validation (unknown keys, types,
  required fields), typed projection, then domain validation producing
  assumptions and confirmations.
- Blood-native case: the compiled `Case` value goes through the same domain
  validation; its canonical case JSON is produced from the same serializer.
- Validation collects domain errors with field paths and hints; the first
  blocking error is reported with `next` steps and all errors are available
  under `--all-errors` (if implemented; otherwise first error is normative).
  Validation errors exit 2 before any allocation or staging.

Plan:
- Resolve effective tolerances, outputs, resources and solver policy;
  compute conservative memory estimate from grid cell and face counts and
  expected matrix nonzeros (per-component momentum, pressure correction,
  energy, turbulence fields); report DOF, face counts, estimated memory, and
  chosen linear methods in `plan.json`.
- Evaluate confirmations and approval mode (auto, confirm, blocked), compute
  `plan_hash`, and write `plan.json` only when running; `plan` prints plan
  summary without creating run directories.

Run:
- Validate and resolve first. Blocking confirmations refuse with
  `confirmation_required` exit 4 before solving. Existing output directory:
  if it holds a valid completed result with the same `plan_hash` and not
  failed, and overwrite/force not requested, return reuse summary with
  `reused: true`; otherwise require `--overwrite` and explicit approval.
- Approval: `--approve` must match computed `plan_hash` (else
  `approval_mismatch` exit 4); confirm plans without matching approval refuse
  with `approval_required` exit 4. Record `approval.json` before solving.
- Solve flow, then turbulence fields are updated within SIMPLE outer
  iterations, then CHT thermal when required. Wrap execution with timeout
  checks and non-finite guards. Write `logs/solver.log` during/after solve
  deterministically from the iteration history.
- Verify, apply acceptance, hash, write staged artifacts, publish atomically.
- On exit 3, write failure staging; on exit 8, write failed verification
  result staging; both print structured error envelope on stdout and return
  the mapped exit code. On success print compact result summary.

MCP:
- `mcp.blood` implements JSON-RPC 2.0 over stdin lines: initialize, ping,
  tools/list, tools/call. Tool list is generated from the registry; tool calls
  translate JSON arguments into the same CLI argument vector and call the
  same dispatch function. Each result is a single compact JSON payload in
  `content[0].text` with `isError` reflecting exit class. Unknown methods and
  invalid params return JSON-RPC errors. Closing stdin ends the server cleanly.

## 11. Threading, performance and budgets

- First release is single-threaded: assembly, solvers, hash computation and
  verification iterate in deterministic order. `--threads` is parsed,
  validated, included in `plan_hash` and recorded as `threads_requested`;
  `threads_used` is 1, so determinism across thread counts is structural.
- Performance target inside balanced profile (4096 MB, 600 s): verified 2D
  grids up to about 16k cells and 3D grids up to about 32x32x32 cells. Memory
  estimate covers grid arrays (coords, faces, cell fields), CSR matrices and
  solvers, sparse triplets from assembly, and result/history arrays, with a
  safety factor. Cases exceeding the estimated memory budget require explicit
  approval; cases above the balanced profile defaults require explicit
  approval; estimates are recorded in `plan.json` and `doctor`.
- Linear solver performance: use ILU(0) for momentum/turbulence/energy where
  needed, PCG IC(0) for pressure correction, and reuse CSR patterns per outer
  iteration when the sparsity pattern is fixed, only updating values. Sparse
  triplet capacity is pre-sized; deterministic loops avoid unnecessary
  clones. Profiling results and measured runtimes go in
  `docs/bloodcfd-verification.md`.

## 12. Testing strategy

Blood-native tests (`blood test bloodcfd`):
- Unit tests for grid grading formulas, cell classification, face topology,
  patch resolution, validation errors (unknown keys, missing fields, units,
  boxes, BC coverage), tolerance tighten-only rule, canonical JSON/hashing,
  fields/evidence determinism, status classification, acceptance semantics,
  exchange manifest schema shape and fields hash, wall-function algebra, SA
  and SST algebra (non-negative eddy viscosity, blending bounds), energy
  interface resistance formula, and linear solver convergence/breakdown.
- Property tests where useful: grade widths sum to axis length and are
  monotonic; canonical JSON round-trip of typed case values; hash changes on
  any single field change; wall-function monotonicity; unit audit factor
  identity; tolerance override ordering.
- Solver unit tests: 1D/2D conduction exactness, 1D advection-diffusion
  conservation, Poiseuille channel, cavity (small grid smoke), SA/SST
  positivity and wall shear behavior, CHT layered conduction with and without
  interface conductance.
- Built-in `vv --run` exercises the contract benchmark packs through the same
  solver and verification paths.

Integration checks (`bloodcfd/scripts/verify.py` or `.sh`):
- Build binary, run `blood check`, `blood test`, and full benchmark run.
- End-to-end `version`, `capabilities` size, `doctor`, `inspect`, `check`,
  `plan`, `run`, `result`, `report`, `export-surface`, `batch`, `gci`, `vv`,
  `help`, `mcp`.
- Approval modes: auto run, blocked units confirmation, confirm reasons
  (overbalanced resources, overwrite, force), approval mismatch, output
  exists, overwrite refusal and explicit overwrite success.
- Reuse for same plan hash; determinism across `--threads 1` and default
  (`fields_hash`, `result.json`, `signoff.json`, VTU and reports identical);
  threading recorded.
- Failure paths: exit 2 validation/unknown key/unsupported feature, exit 4
  approval/confirmation, exit 8 forced solver convergence failure with
  verdict `failed`, no plots/fields/report/exchange, exit 5 timeout if
  feasible by tiny timeout value, exit 3 failure path via unit test or a
  controlled singular case if feasible.
- Drift detection: modify the case file after a run and confirm `result` and
  `report` flag drift, and `export-surface` refuses drifted runs.
- Batch continuation past a failing or unapproved job; GCI three-level
  synthetic or real run; MCP stdio smoke for initialize, tools/list and
  tools/call across verify, plan, run, result and export-surface.

## 13. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Staggered/collocated checkerboard pressure | Rhie-Chow face interpolation on all mass flux calculations; pressure correction matrix SPD; cavity and channel benchmarks gate it |
| SIMPLE convergence on graded grids and turbulence | Under-relaxation defaults, PCG/BiCGSTAB preconditioners, residual history logging, fail closed on unconverged outer loop; benchmarks measure convergence |
| Wall-function SA/SST flat plate accuracy | Standard constants and log-law boundary values; flat-plate Cf and u+ benchmark gates; refund analysis in docs |
| CHT interface flux conservation | Single global energy field, face-based series conductance, conservative finite volume flux; layered analytic and global energy balance benchmarks |
| Blood 0.0.22 lacks directory rename in std.sys.Fs | `fsops` adapter wraps `/bin/mv` through `std.sys.Process` with no shell and strict guards; staging prevents partial publish; documented platform dependency |
| Strict JSON unknown keys with std.json | Decode to `std.json.Value`, key-set validation before typed decode; schema drift tests |
| Performance in pure Blood at 32^3 cells | Single-threaded sparse matrices, ILU(0)/IC(0), CSR pattern reuse, measured target; honest limitations if larger grids are slow |
| Scope broad (CHT plus two RANS models) | Shared FVM infrastructure, registry-driven models, incrementally verified slices with frequent commits; docs record deviations |
| Blood compiler limitations and ownership rules | Small pure functions, explicit clones where needed, tests compiled continuously with `blood check bloodcfd` |
