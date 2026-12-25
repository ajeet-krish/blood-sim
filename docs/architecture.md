# Blood-sim Architecture

Status: draft for sign-off. Date: 2026-12-24.

This document describes the workspace layout and the engineering design for
the Blood rewrite of Crucible. It complements `docs/contract-v2.md`, which is
the normative behavioural contract.

## 1. Workspace layout

```text
blood-sim/
  workspace.blood            workspace members, toolchain pin, grants
  README.md
  AGENTS.md
  .gitignore
  docs/
    contract-v2.md
    architecture.md
    limitations.md
    verification.md          created with the V&V implementation
    agent-usage.md           created with the CLI implementation
  schema/                    published JSON Schemas for contract v2
  packages/
    contract/                shared contract types, canonical JSON and hashing,
                             exit and error taxonomy, units, registry vocabulary
    linalg/                  sparse matrices, ordering, direct and iterative
                             solvers, optional FFI backend seam
    mesh/                    MSH 4.1 reader, mesh model, quality and set checks
    vv/                      benchmark definitions, harness, GCI, manifest
  crucible/                  FEA library and `crucible` CLI
    case/                    typed case model and validation
    elements/                shape functions, quadrature, element kernels
    assembly/                DOF map, constraints, loads, matrix assembly
    static/                  linear static analysis
    thermal/                 steady thermal analysis
    verify/                  mandatory checks, acceptance, sign-off pack
    outputs/                 result, report, plots, VTU, PDF-free HTML
    cli/                     verbs, approval policy, run dirs, MCP, batch
    registry/                single source of truth for capabilities
    scaffold/                Blood case package templates
  blood-cfd/                 scaffold only in this release (ported from vortex-cfd later)
  anvil/                     scaffold only in this release (ported from anvil-mesh later)
  examples/                  small meshes and cases
  scripts/                   shell integration and benchmark scripts
  tests/                     workspace-level integration tests
```

Rules:
- Dependency direction is `contract` and `linalg` and `mesh` and `vv` at the
  bottom; `crucible` depends on them; shared packages never depend on
  `crucible`. `blood-cfd` and `anvil` will share `contract`, `linalg` and
  `mesh` but not depend on `crucible`.
- Members: `crucible`, `blood-cfd`, `anvil`. In this release `blood-cfd` and
  `anvil` carry only package manifests, a one-page README and the toolchain
  pin, so the workspace and naming are fixed from day one. Their code ports
  start in later rounds; `Tools/vortex-cfd` and `Tools/anvil-mesh` stay
  untouched as reference until then.
- Binary names: `crucible`, `anvil`, and `blood-cfd`.
- Toolchain: Blood 0.0.22 is installed at `~/.blood` and pinned with
  `toolchain: "0.0.22"` in `workspace.blood`. Upgrades are deliberate and
  verified by the full suite and benchmark set.
- Blood-native mechanisms are used first: structs and enums with
  `@derive(std.Json, Eq, Show)`, `std.json` encode and decode, `std.bytes` for
  canonical output, `std.tasks` scoped forks with `par_for_chunks_mut` for
  deterministic parallel assembly, `std.sync` atomics and mutexes where
  shared, services and caps for filesystem, stdio and environment access,
  `std.simd` in element kernels after profiling, `@budget` in hot-path tests,
  property tests for serialization and hashing, and `pkg/verify` for model
  checking the approval and run state machines.

## 2. Contract implementation

- `packages/contract` owns: schema identifiers, canonical JSON encoding and
  decoding, canonical byte form for hashing, SHA-256, exit and error code
  enums, units tables and conversion, the registry vocabulary (analysis ids,
  element ids, check ids, metric ids), and common result fragments.
- Registry: a Blood value tree in `crucible/registry` is the only source of
  analyses, elements, checks, metrics, plots, units, exit codes, error codes
  and MCP tool schemas. A registry validation function runs at startup of
  `capabilities`, `mcp` and `vv`, and tests reject incomplete declarations
  (for example every analysis must declare its checks, metrics, plots and
  supported formulations).
- JSON Schemas under `schema/` are generated from the Blood types or checked
  against them by a drift test that encodes a fixture set through both paths.
  The JSON case is decoded into the same Blood types as the Blood-native case
  before any validation or planning; there is no second model.
- Canonical hashing: deterministic field order, compact UTF-8 JSON, explicit
  float formatting (shortest round-trip form), lowercase hex SHA-256. Field
  arrays are hashed over mesh node and element order with fixed float
  encoding. Timings and environment data never enter canonical content.
- Services and capabilities: filesystem writes, stdout and environment are
  reached through Blood services so tests can provide in-memory file systems
  or deterministic clocks; package manifests declare the minimum caps needed.
- MCP: a JSON-RPC stdio loop in Blood. Tool schemas and names are generated
  from the registry. Each call returns one payload in `content[0].text`. The
  server shares the same command handlers as the CLI; there is no parallel
  MCP implementation.

## 3. Case flow and run state

1. **Load.** Blood-native case: the compiled case program supplies a `Case`
   value. JSON case: decode into the same `Case` type. Resolve relative paths
   against the case root and hash the mesh file.
2. **Validate.** Schema and domain rules from the contract: units, material
   properties, assignment coverage, selectors and BC dimension, load
   presence, acceptance source, resources sanity. Errors are collected in
   stable field order; the first blocking error is reported with `field`,
   `hint` and `next`, and all errors are listed under `details` when
   `--all-errors` is used.
3. **Plan.** Resolve the model, estimate DOFs, nonzeros, solver memory and
   time from the symbolic analysis and element counts, compute confirmations
   and the approval decision, compute `plan_hash`, write `plan.json` in the
   target run staging area. Planning must not allocate the assembled system.
4. **Approve.** Apply the policy in the contract: `auto`, `confirm`, or
   `blocked`. Write `approval.json` before solving.
5. **Solve.** Assemble and factor or iterate. Log iterations and residuals to
   `logs/solver.log`.
6. **Recover.** Compute strains, stresses, von Mises, heat fluxes, reactions
   and energy terms. Evaluation order is mesh order.
7. **Verify.** Run mandatory checks and acceptance criteria. Verdict decides
   exit code and whether plots and fields may be published.
8. **Publish.** Write all artifacts to the staging directory, hash them,
   write `result.json`, `signoff.json` and `vv_manifest.json` last, then
   rename the staging directory to the run directory atomically.
9. **Reuse and drift.** A repeated run with the same `plan_hash` and a
   complete verified run directory returns `reused: true` after re-checking
   input hashes. If the case or mesh changed, `result` and `report` set the
   drift flag instead of presenting stale output.

The run and approval state machine (plan, auto, confirm, explicit, blocked,
reuse, drift, fail-closed publish) is small enough to model check with
`pkg/verify` and to property test for "never publish a verified verdict when
a mandatory check failed" and "never overwrite without a matching plan hash".

## 4. Numerics design

### 4.1 Degrees of freedom and matrices

- DOF numbering follows mesh node order and component order within a node.
- Constraint handling: prescribed values are applied by elimination of known
  DOFs from the system, with reactions recovered from the unmodified residual
  after the solve. This avoids penalty ill-conditioning and keeps reaction
  balance exact to solver precision.
- Matrices are symmetric: static stiffness and thermal conductivity are
  stored as symmetric sparse matrices; the direct solver consumes the lower
  triangle; iterative solvers apply symmetric products.
- Sparse formats: CSR or CSC with sorted indices, built by a deterministic
  merge of element triplets. Element loop order is mesh order; parallel
  assembly uses per-chunk triplet buffers with deterministic ownership and a
  final ordered merge, so the matrix bytes do not depend on thread count.

### 4.2 Direct solver (pure Blood baseline)

- Sparse LDLt for symmetric positive definite systems with fill-reducing
  ordering. The first release implements symbolic factorization and numeric
  factorization in Blood. Ordering: approximate minimum degree on the
  compressed adjacency graph; nested dissection is a later optimization for
  3D. Numeric kernels use dense block factor routines over small front blocks
  with `std.simd` when profiling shows benefit.
- Scope: small and medium systems (all 2D thermal and static meshes, small
  3D meshes), and any case where the estimated fill fits the memory budget.
- Planning runs symbolic analysis (or a conservative fill model before the
  symbolic phase exists) to estimate memory and decide direct versus
  iterative.
- Factorization health is reported: pivot magnitudes, zero or negative pivot
  detection, and a `singular_system` refusal when the matrix is not positive
  definite.

### 4.3 Iterative solver (pure Blood baseline)

- Preconditioned CG for the same symmetric systems. Preconditioners:
  Jacobi (diagnostic baseline), IC(0) (strong for 2D and moderate 3D), and an
  aggregation based AMG for large 3D elasticity and conduction.
- Aggregation AMG design: strength-of-connection from the matrix graph,
  greedy aggregation on node blocks (three DOFs per node for structural,
  one for thermal), tentative prolongator with piecewise constant or block
  translations, V-cycle with symmetric Gauss-Seidel or Chebyshev smoothing,
  coarse grid solved by sparse LDLt or many-level recursion. The V-cycle is
  symmetric so CG stays valid. The first release focuses on robustness and
  determinism before speed; convergence and memory are reported in the
  solver record.
- Tolerances: default relative residual tolerance 1e-10 and a generous
  iteration cap derived from matrix size and budget; the mandatory
  `linear_residual` check enforces 1e-8 and `solver_convergence` fails closed
  when the tolerance is not reached. Planning estimates iterations from the
  mesh and preconditioner and includes them in the budget.
- Solver policy is explicit in `plan.json` and `result.json`: backend,
  preconditioner, tolerance, cap, iteration count and final residual.

### 4.4 FFI backend seam

- A `LinearBackend` value (an enum with a small vtable struct in Blood, or
  plain functions per backend) exposes: symbolic analysis and estimate,
  factorize and solve (direct), and optionally preconditioner application for
  iterative solvers.
- Pure-Blood backend is always available and is the mandatory verified path.
- Optional backends activate when their libraries are detected at build and
  runtime: macOS Accelerate BLAS/LAPACK for dense kernels, SuiteSparse
  CHOLMOD for direct factorization, MUMPS for large direct factorization.
  Detection is recorded in `doctor` and in every result and sign-off record.
- Backend identity is part of the solver policy and `plan_hash`; `fields_hash`
  determinism is claimed per backend, build and platform. Verification checks
  and mandatory thresholds are identical for every backend. Optional backends
  are not required to build or test the workspace.
- FFI declarations live in one package with a minimal allowed symbol list
  and no network or filesystem capability. The seam is exercised in tests
  only when a library is present; the pure path is what CI gates.

### 4.5 Elements

- Reference elements: Q4 and Q8 (2D, plane stress and plane strain with
  thickness), H8 and T10 (3D solid). Each element implements shape functions
  and derivatives, quadrature, strain-displacement matrix for statics,
  conductivity gradient matrix for thermal, and consistent geometric measures
  with Jacobian validity checks.
- Quadrature: Q4 2x2, Q8 3x3, H8 2x2x2, T10 4-point (degree 2) for stiffness
  and conductivity; higher-order rules are evaluated during V&V for T10
  stiffness accuracy.
- Stress recovery: stresses at Gauss points, then extrapolation or
  least-squares fit to nodes for VTU point data; cell-averaged stresses for
  cell data. Stress sanity checks run on both recovery levels.
- H8 locking: the standard trilinear hexahedron may exhibit shear locking in
  bending. The patch and cantilever benchmarks measure it; if the error gate
  fails, the next step is an incompatible-modes or enhanced-assumed-strain
  formulation, gated by the same benchmarks. This is tracked as an explicit
  open item for the element work, not hidden.
- Thermal formulation: steady conduction element matrix from conductivity
  times gradient shape products; boundary faces and edges integrated with the
  appropriate Jacobian and thickness; convection adds a Robin matrix and
  right side; radiation contributes a nonlinear boundary residual evaluated
  at the current surface temperature; volumetric generation integrates shape
  functions over the element.
- Nonlinear radiation solve: Newton iteration with the tangent
  `4 e sigma T^3` on the participating boundary; fallback to Picard on the
  sensible linearized coefficient if Newton stalls. Convergence history is a
  result artifact and a mandatory check. The outer loop shares the same
  mandatory verification gates; no separate radiation path bypasses the
  linear checks.

### 4.6 Parallelism and deterministic performance

- Element matrix computation and assembly use scoped forks with
  `par_for_chunks_mut` over deterministic chunks. Each chunk writes to
  preallocated per-chunk storage of bounded capacity estimated from the mesh.
- Reduction into the global matrix is deterministic: rows and columns are
  merged in sorted order, not by atomic append order. Reductions such as
  energy sums use fixed order or compensated deterministic summation.
- Thread count comes from resources (default: half the hardware threads,
  capped by the balanced profile). Results and hashes do not depend on it.
- First performance target: a verified static T10 case between 200k and 500k
  DOF on a 16 GB Apple Silicon laptop within the balanced profile (4096 MB
  and 600 s defaults). Measured time, memory, iterations and backend are
  recorded in the performance section of `docs/verification.md`.

## 5. Verification and V&V design

- Mandatory checks are small pure functions over a `SolveContext` (model,
  mesh, solution, residuals, reactions, energies). They return structured
  check records with pass or fail; there is no "skip" path. A missing input
  to a check is a fail.
- Thresholds live in the registry per analysis and check. Case tolerance
  overrides may only tighten; validation rejects attempts to loosen.
- Acceptance is a separate deterministic evaluation over result metrics and
  criteria; its outcome and margins are written to result and sign-off.
- `vv` runs benchmarks through the same solver entry points used by `run`
  (no special-case solver paths), writes `vv_manifest.json` with benchmark
  ids, expected values, tolerances, measured values, pass status, sources and
  artifact hashes, and fails closed.
- Negative tests are first-class benchmarks: they assert the exact exit
  class, error code, absence of plots and fields, and the `failed` verdict
  where applicable.
- `gci` implements ASME V&V 20 grid convergence over three or more levels
  with observed order, extrapolation, GCI and monotonicity checks, and a
  synthetic function benchmark with a closed-form expected value.
- Sign-off pack assembly is deterministic from result facts and artifact
  hashes; `report` regenerates report files from the run alone and flags
  drift.

## 6. Testing strategy

- Blood unit tests in sibling `*_tests.blood` files cover elements, patch
  tests, quadrature, matrix assembly, ordering, factor and solve, iterative
  convergence, checks, units, canonical JSON and hashing.
- Property tests cover JSON round-trip of cases, canonical byte stability,
  selector validation invariants, unit conversion round-trips within
  tolerance, and hash change on any single field change.
- Model tests with `pkg/verify` cover the approval and run state transitions
  and the publish rule: a failed mandatory check never produces a verified
  claim, plots or field outputs.
- Shell integration tests drive the built binary: workflow, exit codes,
  approval modes, reuse, overwrite refusal, drift, batch continuation,
  MCP stdio smoke, determinism across `BLOOD_THREADS=1` and the default, and
  report regeneration.
- Performance and memory measurement script records the 200k+ DOF T10 case
  results in `docs/verification.md`.
- CI runs on macOS arm64 and Linux: `blood check`, `blood test`,
  `blood lint`, `blood build`, `vv --run`, integration script, and the
  install/smoke path.

## 7. Later rounds

- Physics order is fixed in the contract: modal and thermoelastic, buckling
  and nonlinear, plasticity and contact (including tied and bolted interfaces
  and thermal contact), composites and fatigue, harmonic and transient
  dynamics, exchange coupling.
- Additional elements (T4 if demanded, T20, H20, wedges, shells) enter only
  with patch tests, convergence benchmarks and registry entries.
- `blood-cfd` and `anvil` ports join the workspace using shared `contract`,
  `linalg` and `mesh`. The exchange bundle replaces the v1 surface exchange
  concept under v2 naming.
- Psychoscript study-script sandbox comes after the v2 tool surface is
  stable, exposing validate, plan, run, result, report and compare as schema
  described host functions.
- A human operator console can be built later as a Blood TUI on `pkg/tui`
  consuming the same contract; the CLI remains canonical.

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Blood is pre-alpha and changes between releases | Pin 0.0.22 in the workspace, keep dependencies to `std` and first-party packages, upgrade deliberately with the full suite and benchmarks as the gate, isolate any workaround in one adapter module |
| No mature sparse direct stack in Blood | Pure-Blood LDLt and PCG/AMG baseline with convergence gates; optional FFI backends for CHOLMOD, MUMPS and Accelerate behind one seam; planning chooses the safe path and reports it |
| 3D AMG robustness and fill-in memory | Symbolic and conservative estimates in planning, budget refusals before allocation, fallback from direct to AMG by estimate, negative tests for over-budget and singular systems |
| H8 shear locking and element accuracy | Patch tests plus cantilever and NAFEMS benchmarks as gates; incompatible modes or enhanced strain if the gate fails; honest supported element list in capabilities |
| Determinism with threads | Deterministic chunk ownership, sorted merges, ordered reductions; determinism test across thread counts is a release gate |
| NAFEMS reference values and sources | Record exact benchmark definitions, reference values, tolerances and citations in the V&V pack; do not claim a benchmark until it reproduces |
| Output token bloat for agents | Compact defaults under 2 KB, full evidence in files, no duplicate MCP payload, `--full` for detail, tests on byte sizes |
| Scope creep across eleven physics families | Slice boundaries and planned registry are explicit; `not_supported` is tested; later physics are separate rounds |
