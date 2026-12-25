# blood-sim Master Architecture and Phased Roadmap

Status: draft for sign-off. Date: 2026-12-24.

This document is the master architectural specification and phased execution
roadmap for the full Blood-native rewrite of `crucible-fea` (`crucible`),
`vortex-cfd` (`bloodcfd`), and `anvil-mesh` (`anvil`) inside `blood-sim`. It
captures every decision confirmed during architecture scoping and maps the
rewrite directly onto the five real-world CAD and multiphysics target
projects. It complements the per-member contracts (`docs/contract-v2.md`,
`docs/bloodcfd-contract.md`, `docs/anvil-contract.md`).

## 1. Executive Vision and Baseline

Goal: replace the existing C++20 (`crucible-fea`) and Rust (`vortex-cfd`,
`anvil-mesh`) solvers with a unified, lightweight, agent-centric, fail-closed
headless simulation suite written primarily in Blood. The suite targets
industrial-scale analyses across engines, spacecraft, robotics, and motorsport
aerodynamics on both Apple Silicon laptops (16 to 64 GB unified memory,
budget-guarded) and Linux workstations or GPU servers (64 to 256+ GB RAM,
NVIDIA/AMD GPUs).

Design principles:
- **Blood-native core first**: case modeling, validation, contracts, meshing
  logic, CPU physics kernels, linear solvers, verification, sign-off packs,
  reporting, and MCP servers live in pure Blood.
- **Fast and light**: avoid heavy third-party runtimes. Isolate optional GPU
  and linear-algebra accelerators behind tiny, auditable C-FFI seams.
- **Fail-closed verification**: mandatory solver-owned physics checks fail
  closed with exit code `8` and publish no verified claim, plots, or fields.
- **Deterministic by construction**: thread-count-independent CPU assembly,
  ordered reductions, canonical hashing, and bit-exact CI baselines.
- **Real hardware validation**: implementation order is driven by end-to-end
  real CAD assemblies rather than isolated toy patch tests.

### Current Baseline (2026-12-24)

| Member / Package | Approximate Size | Current State |
|---|---|---|
| Toolchain | Blood 0.0.22 | Pinned in `workspace.blood` |
| `packages/contract` | ~216 LOC | SHA-256, units, error envelopes, exit codes |
| `packages/linalg` | ~388 LOC | Single-threaded CSR, dense Cholesky (<= 800 DOF), PCG IC(0)/Jacobi |
| `packages/mesh` | ~412 LOC | MSH 4.1 ASCII reader (T10, H8, Q4, Q8, Tri3, Tri6, Quad4, Quad8, Line2/3) |
| `packages/vv` | ~64 LOC | ASME V&V 20 GCI helper |
| `crucible` | ~7.7k LOC | First verified slice: linear static (T10, Q4; H8/Q8 minimal), steady thermal, MCP, sign-off packs, VTU/PNG/HTML. Benchmarked at 205,632 DOF T10 in 15.52 s / 1.71 GB RSS (single-threaded) |
| `bloodcfd` | ~1.65k LOC | Contracts, schemas, registry, strict JSON parser drafted; no solver kernels yet (current draft targets Cartesian/voxel SIMPLE FVM) |
| `anvil` | ~1.2k LOC | Contracts, schemas, registry, spec builders drafted; no mesher execution yet (current draft wraps external `gmsh`) |

Reference repositories (`../crucible-fea`, `../vortex-cfd`, `../anvil-mesh`)
remain read-only baselines for parity checking and V&V cross-validation.

## 2. Locked Architectural Decisions (Decision Register)

| ID | Area | Locked Decision | Key Rationale and Constraints |
|---|---|---|---|
| D-01 | Compute Model | Pure Blood CPU core (multi-threaded via `std.tasks` + `std.simd`) for all solvers and meshing, plus a thin GPU compute seam dedicated to 3D LBM/WMLES and explicit/SpMV CFD | CPU wins on irregular indirect indexing, sparse direct factorization, contact branching, and B-Rep meshing. GPU delivers 10x to 50x speedups on regular-stencil LBM and strong gains on explicit compressible CFD. Pure-Blood CPU fallback is always preserved for CI and bit-exact verification. |
| D-02 | GPU Compute Seam | Direct **Metal (macOS) + Vulkan Compute (Linux)** via thin C-FFI shims (~100 KB), zero Rust/`wgpu` runtime | Lightweight binary footprint, vendor-neutral Linux GPU support (NVIDIA, AMD, Intel), zero-copy `StorageModeShared` unified memory on Apple Silicon, and native `f64` compute on Linux Vulkan GPUs. Metal hardware is `f32`-only, so Apple Silicon GPU paths use `f32` or mixed-precision compensated accumulation while reserving `f64` for CPU and Linux Vulkan. |
| D-03 | Optional CPU Linear Algebra FFI | Optional seam for Accelerate BLAS/LAPACK, CHOLMOD, and MUMPS behind `LinearBackend` | Pure-Blood sparse LDLt and aggregation AMG are mandatory verified paths; optional libraries accelerate dense/direct large-scale runs when present. |
| D-04 | `bloodcfd` Engines | All four engines: (1) unstructured 3D FVM RANS/CHT, (2) structured Cartesian/IB FVM, (3) GPU 3D LBM/WMLES, (4) compressible/high-speed 2D axisym + 3D FVM | Required to fully replace `vortex-cfd` and cover cold plates, actuators, rear wings, and rocket thrust chambers/plumes. |
| D-05 | `crucible` Physics Scope | Full multiphysics suite: linear/modal/harmonic/transient dynamics, steady/transient thermal, thermoelastic, T-dependent materials, contact/bolted/thermal contact, large strain, J2 plasticity, buckling, fatigue, shells/beams/axisym/composites, and native 1-way & 2-way FSI/CHT | Required to surpass `crucible-fea` and cover all five flagship CAD assemblies. |
| D-06 | `anvil` Strategy | Staged Blood-native: Stage 1 builds Blood-native STL/analytic + tet/hex/poly/BL mesher (with optional external OCCT only for STEP/BREP import); Stage 2 builds full Blood-native STEP AP214/AP242 B-Rep + NURBS kernel and retires external OCCT/gmsh completely | Delivers fast, Blood-native industrial meshing for Wave 1 without blocking the entire solver suite on NURBS trimming, while still targeting zero external CAD/mesh dependencies at completion. |
| D-07 | Hardware Envelopes | Both profiles supported as first-class targets: Apple Silicon laptop (16 to 64 GB, budget-guarded: 1M to 10M DOF / 5M to 50M cells) and Linux workstation/GPU server (64 to 256+ GB RAM + GPU: 10M to 100M+ DOF/cells) | Resource estimator, approval gates, and memory budgets scale per profile via `doctor` and `plan`. |
| D-08 | Agent Contract & DX | Keep strict `sim-contract-v2` (fail-closed exit `8`, `plan_hash` approval, compact JSON <= 2 KB, sign-off packs, MCP stdio, V&V packs, GCI) plus a first-class Blood/Python Study SDK and unified multiphysics pipeline driver | Preserves trust and reproducibility for autonomous engineering agents while making parametric sweeps and coupled studies ergonomic. |
| D-09 | Toolchain Policy | Deliberately pin Blood releases (starting at `0.0.22` in `workspace.blood`); isolate compiler/stdlib workarounds in small adapter modules; upgrade only on full suite + V&V + benchmark gates | Balances stability on a pre-alpha compiler against steady adoption of future Blood SIMD, allocator, and FFI improvements. |
| D-10 | Delivery Sequencing | Drive implementation order from real flagship projects: (1) cold plate + QDD actuator + humanoid hand, (2) motorsport rear wing, (3) rocket thrust chamber, (4) full Blood-native CAD kernel, SDK, and workstation scale | Front-loads the shared HPC spine and highest-reuse multiphysics blocks before specialized GPU LBM, composites, and compressible shock-capturing. |
| D-11 | System & Device Safety Guardrails | Shared `packages/guard` budget & multi-simulation lease manager (`LaptopSafe` vs `Workstation` profiles) with OS RAM headroom, CPU thread caps, unified-memory GPU accounting, Metal/Vulkan batch time caps (`50 ms` on laptop), and RSS watchdog | Prevents single or concurrent simulations from exhausting RAM, CPU, or GPU memory and freezing the laptop while browsing or coding; fails closed before allocation. |

## 3. Target Workspace and Shared Package Architecture

```text
blood-sim/
  workspace.blood            pinned Blood toolchain and workspace members
  packages/
    contract/                canonical JSON, strict key-set validation, SHA-256,
                             units, exit/error taxonomy, confirmations, artifacts
    linalg/                  CSR/BSR, deterministic parallel assembly, AMD /
                             nested dissection, sparse LDLt, aggregation AMG,
                             PCG/BiCGSTAB/GMRES, IC(0)/ILU(0), optional CPU FFI
    mesh/                    unified 2D/3D unstructured mesh (Tet4/10, Hex8/20,
                             Prism6, Pyramid5, Tri3/6, Quad4/8, Line2/3), BL,
                             physical sets, quality gates, MSH 4.1/2.2/SU2/VTU, BVH
    exchange/                native in-memory and on-disk fsi-cht-exchange-v2
                             conservative surface/volume mapper (BVH + k-NN/RBF/mortar)
    guard/                   system/device safety guardrails: LaptopSafe & Workstation
                             budgets, cross-process lease store, RSS & GPU batch caps
    gpu/                     thin C-FFI seam: Metal (macOS) + Vulkan Compute (Linux),
                             buffer lifecycle, shader dispatch, CPU fallback
    vv/                      benchmark harness, ASME V&V 20 GCI, negative tests,
                             regression manifests
    sdk/                     typed Blood study builders, parametric sweeps,
                             coupled FSI/CHT orchestration (+ thin Python wrapper)
  crucible/                  FEA library and CLI (`crucible`)
  bloodcfd/                  CFD/CHT/LBM library and CLI (`bloodcfd`)
  anvil/                     CAD kernel and mesher library and CLI (`anvil`)
  schema/                    authoritative JSON Schemas + drift tests
  docs/                      contracts, architectures, limitations, V&V, roadmap
  examples/                  reference cases, meshes, flagship smoke fixtures
  benchmarks/                scale, performance, and V&V regression benchmarks
```

### Dependency Rules

```mermaid
flowchart TB
    CONTRACT["packages/contract"]
    LINALG["packages/linalg"]
    MESH["packages/mesh"]
    GPU["packages/gpu"]
    EXCHANGE["packages/exchange"]
    VV["packages/vv"]
    ANVIL["anvil (CAD + Mesher)"]
    BLOODCFD["bloodcfd (CFD / CHT / LBM)"]
    CRUCIBLE["crucible (FEA)"]
    SDK["packages/sdk (+ Python CLI/MCP wrapper)"]

    LINALG --> CONTRACT
    MESH --> CONTRACT
    GPU --> CONTRACT
    EXCHANGE --> CONTRACT
    EXCHANGE --> MESH
    VV --> CONTRACT

    ANVIL --> CONTRACT
    ANVIL --> MESH
    ANVIL --> VV

    BLOODCFD --> CONTRACT
    BLOODCFD --> LINALG
    BLOODCFD --> MESH
    BLOODCFD --> EXCHANGE
    BLOODCFD --> GPU
    BLOODCFD --> VV

    CRUCIBLE --> CONTRACT
    CRUCIBLE --> LINALG
    CRUCIBLE --> MESH
    CRUCIBLE --> EXCHANGE
    CRUCIBLE --> VV

    SDK --> CONTRACT
    SDK --> ANVIL
    SDK --> BLOODCFD
    SDK --> CRUCIBLE
    SDK --> EXCHANGE
```

Constraints:
- Shared packages never depend on `crucible`, `bloodcfd`, or `anvil`.
- Solver binaries never depend directly on each other; all coupling flows
  through `packages/exchange` (in-memory for unified SDK runs, on-disk
  `fsi-cht-exchange-v2` bundles for CLI/MCP runs).
- `packages/gpu` is compiled with a zero-overhead CPU stub when GPU toolchains
  are unavailable so pure-Blood builds and CI tests always succeed without
  Metal or Vulkan SDKs.
- All compiler/stdlib version workarounds live in small adapter modules inside
  `packages/contract` (for example directory rename / atomic publish helpers).

### `packages/gpu` Seam Design (Metal + Vulkan)

- Tiny C-FFI ABI exposing device discovery, capability query (`supports_f64`,
  VRAM/unified memory bytes, workgroup limits), buffer allocation/mapping,
  compute pipeline compilation, barriered kernel dispatch, and synchronized
  readback.
- **macOS (Metal)**: `StorageModeShared` buffers for zero-copy unified memory
  access from Blood CPU code. Shaders execute in `f32` with optional
  Kahan/mixed-precision accumulation for global sums and residuals.
- **Linux (Vulkan Compute)**: vendor-neutral SPIR-V compute pipelines supporting
  NVIDIA, AMD, and Intel GPUs. Native `f64` enabled where hardware supports it,
  with staged device-local buffers for discrete VRAM and host-visible buffers
  for integrated/UMA systems.
- **Shader authoring**: maintain minimal, well-tested compute kernels compiled
  ahead-of-time (SPIR-V for Vulkan, MSL for Metal; optionally generated from a
  single Slang or GLSL source during packaging). Zero runtime shader-compiler
  dependency inside shipped binaries.
- **Determinism contract**: CPU fallback is bit-exact across thread counts on a
  given build/platform. GPU runs record device ID, precision mode, and backend
  in `plan_hash`, `result.json`, and `signoff.json`; verification gates compare
  residuals and physical quantities identically across CPU and GPU backends.

## 4. Solver Architectures (Depth and Physics Specification)

### 4.1 `crucible` (FEA)

| Capability Group | Specification |
|---|---|
| Linear Structural | Static, modal (Lanczos / shift-invert with Sturm/mass-orthogonality checks), harmonic frequency response, transient dynamics (Newmark-beta / HHT-alpha) |
| Thermal & Coupled | Steady and transient heat conduction (consistent/lumped capacity), volumetric generation, flux, convection, local and enclosure radiation, 1-way and 2-way thermoelasticity |
| Material Models | Isotropic and orthotropic linear elastic, layered composite laminates (ABD / CLT + ply-level Tsai-Wu/Hashin), temperature-dependent tables `E(T), nu(T), k(T), cp(T), alpha(T), sigma_y(T)`, J2 von Mises plasticity (isotropic and kinematic hardening, radial return mapping) |
| Contact & Joints | Tied interfaces, bolted preload joints (pretension section + shank stiffness), node-to-surface and mortar frictionless/frictional contact (active-set / augmented Lagrangian), thermal contact conductance (e.g., dry bolted `h = 2000 W/(m^2*K)`) |
| Nonlinearity & Durability | Total/Updated Lagrangian geometric nonlinearity (large strain / large deflection), arc-length/load-stepping control, linear eigenvalue and nonlinear buckling, S-N / Goodman / Miner fatigue life estimation |
| Element Library | 3D solids: T10, H8 (with incompatible modes / EAS to prevent shear locking), H20, Prism6/Wedge, Pyramid5. 2D: Q4/Q8 (plane stress, plane strain, axisymmetric). Structural: Mindlin-Reissner / MITC4 shells, Timoshenko beams |
| Linear Solvers | Deterministic threaded sparse LDLt (AMD / nested dissection), aggregation AMG (node-block elasticity smoothers + coarse LDLt) for PCG/BiCGSTAB/GMRES, optional Accelerate/CHOLMOD/MUMPS FFI backends |
| Coupling | Native `packages/exchange` consumer/provider for wall pressure, traction, temperature, HTC, `T_ref`, heat flux, and nodal displacements (1-way and partitioned 2-way FSI/CHT) |

Mandatory checks extend the v2 baseline with modal mass-participation and
orthogonality residuals, contact penetration/slip balance, plastic consistency
and equilibrium residuals, buckling eigenpair residuals, and energy/work
conservation in transient and nonlinear steps.

### 4.2 `bloodcfd` (CFD / CHT / LBM)

All four engines share `packages/contract`, `packages/mesh`, `packages/linalg`,
`packages/exchange`, and the fail-closed verification/sign-off spine.

| Engine | Primary Use Cases | Numerical Architecture | Compute Backend |
|---|---|---|---|
| **1. Unstructured 3D FVM (RANS + CHT)** | Cold plates, actuators, internal passages, general CAD assemblies | Collocated polyhedral/tet/hex/prism FVM; Rhie-Chow SIMPLE / SIMPLEC / PISO / PIMPLE; 2nd-order upwind and TVD flux limiters (Venkatakrishnan / Barth-Jespersen); Spalart-Allmaras and Menter k-omega SST (wall functions + low-Re `y+ < 1` blending); steady & transient CHT with series interface conductance and explicit thermal contact resistance | Pure Blood CPU (threaded + SIMD); optional GPU SpMV/AMG accelerator |
| **2. Structured Cartesian / IB FVM** | Rapid design screening, voxel CHT, fast CI regressions | Graded Cartesian grids, rasterized/immersed-boundary solids, SIMPLE + Rhie-Chow, SA/SST wall functions, conjugate energy | Pure Blood CPU (threaded + SIMD) |
| **3. GPU 3D LBM / WMLES** | External aero (rear wing, vehicles, bluff bodies, large wakes) | D3Q19 / D3Q27 with MRT and cumulant collision operators; WALE and Vreman SGS turbulence; equilibrium/non-equilibrium wall modeling; bounce-back and immersed-boundary curved walls; Boussinesq thermal coupling; bit-exact `checkpoint.bin` pause/resume; force/moment/Cp integration | Primary: `packages/gpu` (Metal `f32` / Vulkan `f32` or `f64`). Baseline: pure Blood CPU |
| **4. Compressible / High-Speed FVM** | Rocket thrust chambers, nozzles, external plumes, shocks | 2D axisymmetric and 3D Euler & compressible Navier-Stokes; Roe, HLLC, and AUSM+ flux splitting; MUSCL and WENO reconstruction with TVD limiters; explicit RK and implicit LU-SGS / dual-time stepping; Sutherland viscosity, variable `cp(T)`, and real-gas EOS lookup tables; shock-capturing & wall heat flux (`q_w`, `h_g`) recovery | Pure Blood CPU (threaded + SIMD) + `packages/gpu` explicit/SpMV acceleration |

### 4.3 `anvil` (Staged Blood-Native CAD Kernel and Mesher)

`anvil` replaces external `gmsh` in two clean stages while keeping a single
versioned `anvil.mesh-spec.v2` contract and deterministic quality gates.

**Stage 1: Blood-Native Mesher Core + Optional OCCT STEP Bridge (Wave 1)**
- Inputs: native STL / OBJ / analytic CSG primitives / MSH directly in Blood.
  Optional external OCCT helper strictly isolated to STEP/BREP/IGES import and
  tessellation/face-tagging until Stage 2 completes.
- Meshing algorithms (pure Blood CPU, task-parallel where deterministic):
  - Surface remeshing (curvature- and proximity-based sizing, feature edge
    preservation, manifold validation and hole/sliver repair).
  - 3D tetrahedral generation: Delaunay / advancing-front cavity mesher
    producing Tet4 and curved high-order Tet10.
  - CFD boundary-layer extrusion: anisotropic prism/hex inflation layers with
    first-cell height targeted to requested `y+` and growth-rate controls.
  - Hex-dominant and Cartesian cut-cell / voxel meshing for rapid FVM/LBM.
- Spatial acceleration: BVH index in `packages/mesh` for ray casting, closest
  point, distance fields, proximity sizing, and contact/exchange mapping.
- Verification gates: element counts, non-positive Jacobian check (higher-order
  multi-point sampling for Tet10), scaled Jacobian, aspect ratio, skewness,
  orthogonality, manifold closure, physical group coverage (no empty groups).
- Outputs: MSH 4.1 (FEA), MSH 2.2 and `.su2` (CFD), VTU preview, and starter
  cases for both `crucible` and `bloodcfd`.

**Stage 2: Full Blood-Native CAD Kernel (Wave 4)**
- Pure Blood STEP AP214/AP242 parser and writer.
- Native B-Rep topology graph (shells, faces, loops, coedges, edges, vertices)
  with exact orientation and tolerance tracking.
- NURBS curve and surface evaluation, derivatives, inversion, and trimmed
  face tessellation.
- Analytic primitives (plane, cylinder, cone, sphere, torus) and exact
  surface area, volume, and centroid integration.
- Retires external OCCT/gmsh completely for zero external CAD/mesh runtime
  dependencies.

### 4.4 Agent Contract, Multi-Physics Exchange, and SDK

- **Strict `sim-contract-v2` parity**: every binary exposes `version`,
  `capabilities`, `doctor`, `inspect`, `check`, `plan`, `run`, `result`,
  `report`, `vv`, `batch`, `sweep`, `gci`, `export-surface`, and `mcp`.
  Compact stdout payloads remain under 2 KB; full evidence lives on disk.
- **Registry single source of truth**: all enums, defaults, check limits,
  schemas, exit codes, and MCP tool definitions derive from one Blood registry
  per member, guarded by drift tests. Unknown JSON keys are strictly rejected.
- **`packages/exchange` (`fsi-cht-exchange-v2`)**:
  - Supports both zero-copy in-memory handoff (unified SDK) and hashed on-disk
    bundles (CLI/MCP).
  - Mapping methods: BVH-accelerated k-NN IDW, RBF interpolation, and
    conservative mortar surface projection with explicit max-distance and
    force/heat conservation checks (fails closed exit `8` if residual load or
    energy mismatch exceeds tolerance).
  - Supports 1-way handoff (static pressure/traction, thermal `h`/`T_ref`/`q`)
    and partitioned 2-way FSI/CHT with under-relaxation (fixed or Aitken).
- **`packages/sdk`**:
  - Typed Blood-native study definitions for single-solver runs, parametric
    design sweeps, 3-level GCI studies, and coupled multiphysics pipelines
    (`anvil -> bloodcfd -> exchange -> crucible`).
  - Thin Python wrapper driving the same CLI/MCP contract for notebook,
    optimization, and existing project-script integration.

## 5. Mapping to the Five Flagship Target Projects

Every flagship project acts as a concrete end-to-end acceptance gate.

| Flagship Project | `anvil` Needs | `bloodcfd` Needs | `crucible` Needs | `exchange` / Target Scale |
|---|---|---|---|---|
| **1. `avionics-liquid-cold-plate`** | Multi-region solid + fluid passage tet/prism BL mesher | Unstructured 3D RANS (SST/SA) + steady CHT, liquid properties, pressure drop & thermal resistance | Steady thermal + thermoelastic + bolted joint preload + thermal contact conductance (`h = 2000 W/(m^2*K)`) | 1-way CHT (`h, T_ref, q`) + 3-mesh GCI; ~1M to 5M cells/DOF (Wave 1) |
| **2. `qdd-actuator-module`** | Multi-part assembly meshing (housing, stator, rotor, bearings, fasteners) | Internal air/thermal CHT + convective housing cooling | Multi-material thermal/thermoelastic, tied/bolted contact, modal & bearing-load static | 1-way CHT + thermal-stress sweep; ~1M to 4M cells/DOF (Wave 1) |
| **3. `humanoid-hand`** | Multi-body dexterous assembly tet10 meshing across 3 convergence levels | Optional (lightweight thermal/cooling only) | Multi-body contact (friction + tied), modal (wrist-fixed), 10+ static load scenarios, analytical parity & 3-mesh GCI | High-reliability contact + sparse LDLt/AMG; ~500k to 5M DOF (Wave 1) |
| **4. `motorsport-rear-wing`** | External aero surface/wake prep + thin-walled composite shell prep | GPU 3D LBM / WMLES (Metal + Vulkan) with wake resolution, `C_L`/`C_D`/`C_p` at 70 m/s, checkpoint/resume | Shells (MITC), beams, orthotropic composite layups, linear/nonlinear buckling, deflection under aero load | 1-way and 2-way FSI (pressure + traction to wing skins); 10M to 50M+ LBM cells (Wave 2) |
| **5. `rocket-thrust-chamber`** | Axisymmetric 2D quad/tri + 3D 30-degree sector cooling-channel hex/prism/tet BL mesher | Compressible 2D axisym + 3D Euler/NS (HLLC/AUSM+, shock-capturing, plume shock cells, hot-gas wall heat transfer) + 3D regenerative cooling CHT | 2D axisym + 3D sector thermoelastic, T-dependent material properties, J2 plasticity / yield, large strain, transient startup/shutdown thermal, fatigue | Coupled hot-gas -> wall -> coolant CHT + thermal/pressure structural stress; ~2M to 20M cells/DOF (Wave 3) |

## 6. Phased Implementation Roadmap (Waves 0 through 4)

### Wave 0: Shared HPC Spine and Contract Hardening

Deliverables:
- `packages/contract`: shared acknowledgement, confirmation, artifact, and
  strict unknown-key JSON validator; drift tests linking Blood types to
  `schema/*.json`; single-source registry validation.
- `packages/linalg`: deterministic parallel assembly (`std.tasks` scoped
  chunks + sorted merges + compensated reductions), AMD ordering, pure-Blood
  sparse LDLt, node-block aggregation AMG, BiCGSTAB/GMRES with ILU(0)/IC(0),
  optional Accelerate/CHOLMOD/MUMPS FFI seam, BSR matrix support.
- `packages/mesh`: unify `anvil` and `crucible` MSH 4.1 readers; add Tet4,
  H20, Prism6, Pyramid5, MSH 2.2, `.su2`, quality metrics (multi-point
  Jacobian, scaled Jacobian, skewness, aspect ratio), and BVH spatial index.
- `crucible` baseline hardening: complete Q8/H8/T10 patch + bending tests,
  add NAFEMS LE1/LE10, `mm_t_s` CLI integration test, exit 3/8 end-to-end
  tests, drift detection, and `v1` case converter.

Exit gates:
- Thread-count determinism verified (`BLOOD_THREADS=1` vs default) with
  identical `fields_hash`.
- 205k+ DOF T10 benchmark materially faster and lower memory than 15.52 s /
  1.71 GB baseline; verified 1M+ DOF T10 solve inside 16 GB laptop profile.
- All Wave 0 V&V, schema-drift, and negative tests passing.

### Wave 1: Flagship Assemblies (`avionics-liquid-cold-plate`, `qdd-actuator-module`, `humanoid-hand`)

Deliverables:
- `anvil` Stage 1: Blood-native STL/analytic surface remesher, Tet4/Tet10
  Delaunay/advancing-front mesher, prism/hex CFD boundary-layer extrusion,
  manifold repair, quality gates, MSH 4.1 / MSH 2.2 / `.su2` output, starter
  case emission, and optional external OCCT helper strictly for STEP import.
- `bloodcfd`: Engine 1 (unstructured 3D RANS + CHT, SIMPLE/SIMPLEC, SA +
  k-omega SST with wall functions and low-Re blending, thermal contact
  resistance) and Engine 2 (Cartesian/IB FVM for fast screening), CPU threaded
  and SIMD.
- `crucible`: modal (Lanczos), transient thermal, 1-way/2-way thermoelastic,
  tied interfaces, bolted preload joints, thermal contact conductance,
  node-to-surface and mortar contact (frictionless + frictional), 3-mesh GCI
  CLI workflow.
- `packages/exchange`: 1-way CHT/FSI mapper (`fsi-cht-exchange-v2`) with
  BVH k-NN/RBF projection and conservation checks.

Exit gates:
- Analytical and standard V&V: Ghia cavity, turbulent flat plate SA/SST,
  backward-facing step, NAFEMS modal/thermal benchmarks, Hertz/rigid-stop
  contact.
- End-to-end headless pipelines (`anvil -> bloodcfd -> exchange -> crucible`)
  passing `verdict: verified` on representative `avionics-liquid-cold-plate`,
  `qdd-actuator-module`, and `humanoid-hand` assemblies with parity against
  reference solver outputs.

### Wave 2: GPU Acceleration and External Aero/Composites (`motorsport-rear-wing`)

Deliverables:
- `packages/gpu`: Direct Metal (macOS, `StorageModeShared`) + Vulkan Compute
  (Linux, vendor-neutral + `f64` where supported) C-FFI shims, plus pure-Blood
  CPU fallback.
- `bloodcfd`: Engine 3 (3D LBM/WMLES, D3Q19/D3Q27 MRT/cumulant, WALE/Vreman,
  wall modeling, immersed boundary, Boussinesq thermal, bit-exact
  `checkpoint.bin` resume, force/moment/Cp extraction).
- `crucible`: Mindlin-Reissner/MITC shells, Timoshenko beams, orthotropic and
  layered composite laminates (ply failure indices), linear and nonlinear
  buckling.
- `packages/exchange`: partitioned 2-way FSI coupling with Aitken relaxation
  and equilibrium verification.

Exit gates:
- 3D sphere / Ahmed body / NACA 0012 LBM benchmarks passing on CPU, Metal, and
  Vulkan backends; bit-exact checkpoint/resume verified.
- Composite plate bending/buckling and shell NAFEMS benchmarks verified.
- End-to-end `motorsport-rear-wing` 70 m/s aero + FSI + composite structural
  run verified against reference results, achieving target MLUPS on Apple
  Silicon and Linux GPUs.

### Wave 3: Compressible High-Speed Flow and Nonlinear Plasticity (`rocket-thrust-chamber`)

Deliverables:
- `bloodcfd`: Engine 4 (2D axisymmetric + 3D Euler/Navier-Stokes, Roe, HLLC,
  AUSM+, MUSCL/WENO, explicit RK and implicit LU-SGS / dual-time stepping,
  Sutherland viscosity, variable `cp(T)` / real-gas EOS tables, plume and
  nozzle heat-flux recovery, GPU explicit/SpMV acceleration).
- `crucible`: 2D axisymmetric elements, temperature-dependent material models,
  Total/Updated Lagrangian large strain, J2 von Mises plasticity (isotropic and
  kinematic hardening), S-N/Goodman/Miner fatigue evaluation.

Exit gates:
- Sod shock tube, oblique shock / Prandtl-Meyer expansion, supersonic nozzle
  analytical checks, and J2 uniaxial/cyclic plasticity + large-strain
  benchmarks passing.
- End-to-end `rocket-thrust-chamber` hot-gas compressible CFD + 3D sector
  regenerative cooling CHT + T-dependent elastoplastic thermoelastic stress
  pipeline verified against reference results.

### Wave 4: Full Blood-Native CAD Kernel, Study SDK, and Workstation Scale

Deliverables:
- `anvil` Stage 2: pure-Blood STEP AP214/AP242 parser/writer, B-Rep topology
  graph, NURBS curve/surface evaluation and trimming, analytic primitives,
  exact mass properties. Remove external OCCT/gmsh runtime dependencies.
- `packages/sdk`: mature Blood-native study SDK + thin Python wrapper covering
  parametric sweeps, optimization loops, multi-physics DAGs, and GCI studies.
- Workstation scale profiling and optimization: cache-blocked assembly, SIMD
  vectorization tuning, out-of-core / memory-capped sparse factorization
  planning, NUMA-aware thread scheduling on Linux, targeting 10M+ DOF FEA and
  100M+ cell CFD.

Exit gates:
- `anvil` Stage 2 imports and meshes all five flagship STEP assemblies with
  zero external OCCT/gmsh calls and passes all quality gates.
- Full workstation scale benchmark report committed in `docs/verification.md`.
- Feature and accuracy parity sign-off enabling retirement of `crucible-fea`,
  `vortex-cfd`, and `anvil-mesh` as active solvers.

## 7. Verification, Benchmarking, and Risk Register

### Mandatory V&V Ladder (Per Wave)

1. **Unit and property tests**: exactness of element kernels, flux limiters,
   material tangents, BVH queries, canonical hashing, strict JSON decoding,
   and state-machine transitions (`pkg/verify`).
2. **Analytical and MMS tests**: patch tests, constant-strain/linear-thermal,
   Poiseuille, Sod shock tube, Euler buckling, uniaxial yield, GCI order.
3. **Standard industrial benchmarks**: NAFEMS (LE1, LE10, modal, thermal,
   shell), NASA TMR (NACA 0012, flat plate SA/SST, 2D BFS), Ghia cavity,
   3D sphere/Ahmed body.
4. **Negative fail-closed tests**: exact exit codes (`2`, `3`, `4`, `5`, `8`),
   absent fields/plots/exchange outputs on exit `8`, approval mismatch,
   unknown JSON keys, budget refusal, singular system refusal, empty group.
5. **Flagship reference parity**: quantitative comparison against stored
   reference results for all five CAD projects before closing each wave.

### Technical Risks and Mitigations

| Risk | Severity | Mitigation |
|---|---|---|
| Blood 0.0.22 pre-alpha compiler bugs, ABI shifts, or missing stdlib APIs | High | Pin toolchain in `workspace.blood`; isolate workarounds in tiny adapter modules; gate compiler upgrades on full `blood test`, `vv`, and benchmark suite |
| Metal hardware lacks native `f64` while Linux Vulkan supports `f64` | Medium | Default LBM to `f32` with compensated/mixed-precision global reductions on Metal; allow `f64` on Linux Vulkan; tag precision mode in `plan_hash` and `signoff.json`; validate Metal vs CPU tolerance gates explicitly |
| Metal/Vulkan C-shim maintenance and cross-platform shader drift | Medium | Keep C ABI minimal and frozen; ship precompiled SPIR-V/MSL shaders; maintain mandatory CPU fallback so CI remains green without GPUs |
| Blood-native STEP/NURBS trimming kernel complexity (Stage 2) | High | Staged approach isolates risk: Stage 1 ships industrial Blood-native meshing with optional OCCT STEP import in Wave 1; Stage 2 develops full B-Rep/NURBS in Wave 4 without blocking solver delivery |
| 3D AMG and frictional contact convergence on industrial multi-part assemblies | High | Node-block rigid-body-mode aggregation AMG, symmetric smoothers, direct LDLt/CHOLMOD fallback inside memory budget, active-set stabilization, explicit solver-health diagnostics and fail-closed checks |
| Determinism across thread counts and CPU/GPU backends | Medium | Deterministic chunk ownership, sorted CSR merges, ordered/compensated reductions; automated `BLOOD_THREADS=1` vs default test in Wave 0; per-backend determinism scope stated clearly in sign-off packs |
| Scope creep across 4 CFD engines, full FEA, and full CAD kernel | High | Hard wave boundaries driven by the five flagship projects; features stay marked `planned` / `not_supported` in registries until V&V gates pass |
| Agent token bloat and slow feedback loops on large models | Low | Strict <= 2 KB compact stdout envelopes, disk-backed artifacts, `plan` memory/runtime estimation before allocation, and reuse by `plan_hash` |

## 8. Sign-Off Checklist

Before Wave 0 implementation begins, confirm:
1. Locked decisions D-01 through D-10 accurately reflect project goals.
2. Workspace package layout (`packages/exchange`, `packages/gpu`,
   `packages/sdk`) and dependency boundaries are approved.
3. Wave 0 through Wave 4 sequencing and flagship acceptance gates are
   approved.
4. Existing `docs/bloodcfd-architecture.md` and `docs/anvil-architecture.md`
   drafts will be updated in their respective waves to align with Engines 1
   through 4 and staged Blood-native meshing.
