# Blood-Sim

*Native 2D/3D Multiphysics Simulation & CAD Meshing Kernel Written in Blood*

<p align="center">
  <img src="docs/figures/00_flagships_summary.png" alt="Blood-Sim five flagship CAD meshing and multiphysics benchmark summary" width="100%">
</p>
<p align="center"><em><strong>Figure 1.</strong> Five flagship CAD assemblies meshed and solved under Blood-Sim's laptop-safe guardrails: Avionics Liquid Cold Plate, QDD Actuator Module, Humanoid Dexterous Hand, Motorsport Rear Wing, and Rocket Thrust Chamber.</em></p>

## 1. Abstract

**Blood-Sim** is a unified, agent-first engineering simulation workbench written natively in [Blood](https://blood-lang.org/) (`0.0.22`). It unifies finite element analysis (`crucible`), computational fluid dynamics and GPU lattice Boltzmann (`bloodcfd`), CAD-to-mesh generation (`anvil`), and coupled multiphysics orchestration (`blood-sim`) into four compact native binaries backed by eight shared Blood packages (`contract`, `linalg`, `mesh`, `vv`, `exchange`, `guard`, `gpu`, `sdk`).

Unlike legacy simulation stacks that wrap heavy C++ binaries in fragile Python glue and saturate workstation RAM, Blood-Sim compiles directly to lean native executables (`4.15 MB` total across all four binaries), enforces live host resource guardrails (`laptop_safe` defaults), and fails closed with exit code `8` whenever mandatory physics or mesh-quality checks fail. Engineers can drive it directly from the CLI or point any MCP-capable AI coding agent at a `.step`, `.stl`, or `.msh` file to run the full `inspect -> check -> plan -> approve -> run -> report` verification pipeline.

| Headline Metric | Value |
|---|---|
| Combined native binary footprint | `4.15 MB` (`crucible` `2.04 MB`, `bloodcfd` `0.88 MB`, `anvil` `0.80 MB`, `blood-sim` `0.43 MB`) |
| 3D Linear Static FEA (205,920 DOF) | `8.0035 s` wall time, `661.84 MB` peak RSS, `verdict: verified` (`laptop_safe` 3-thread cap) |
| Apple M5 Metal GPU LBM (WMLES D3Q19) | `603.59` to `630.62 MLUPS` (`64x64x64`, `100` steps, `79.70` to `83.8 MB` peak RSS) |
| 3D Spalart-Allmaras RANS CFD (CPU) | `0.3980 s` wall time, `10.09 MB` peak RSS (`24x12x8`, `40` steps, `verdict: verified`) |
| Laptop-safe default guardrails | `<= 50%` CPU cores, `<= 50%` concurrent RAM, `<= 35%` single-job RAM, `50 ms` GPU batch cap |
| Automated verification suite | `113/113` Blood unit/property tests, `28/28` integration checks, `8/8` `crucible vv`, `3/3` `bloodcfd vv` |
| Validation status | Solution-verified against analytical, NAFEMS/NASA benchmarks, and cross-solver parity; hardware test validation is out of scope for the solver repository |

<p align="center"><em><strong>Table 1.</strong> Summary of binary footprint, solver throughput, resource guardrails, and verification status for Blood-Sim (Wave 8).</em></p>

## 2. System Architecture and Workflow

Every simulation flows through a deterministic, contract-governed pipeline (`sim-contract-v2`). Geometry enters through `anvil`, passes mandatory Jacobian and physical-group coverage gates, and routes into `crucible` (structural/thermal FEA), `bloodcfd` (FVM/RANS/CHT/compressible/GPU LBM), or coupled FSI/CHT via `packages/exchange`. Before any compute launches, `packages/guard` probes live host memory and CPU availability and issues a scoped cross-process lease.

```mermaid
flowchart LR
  CAD["CAD / Geometry (.step, .stl, parametric)"] --> Anvil["anvil (Tet10, Hex8, Prism6 BL, MSH/SU2)"]
  Anvil --> Gate["Fail-Closed Mesh Quality Gate"]
  Gate --> Guard["packages/guard (laptop_safe / workstation leases)"]
  Guard --> Crucible["crucible (2D/3D FEA, Modal, J2, Contact)"]
  Guard --> BloodCFD["bloodcfd (3D RANS, CHT, HLLC, Metal/Vulkan LBM)"]
  Crucible <--> Exchange["packages/exchange (fsi-cht-exchange-v2 BVH + Aitken)"]
  BloodCFD <--> Exchange
  Crucible --> Verify["Mandatory Physics & Balance Checks (exit 8 on fail)"]
  BloodCFD --> Verify
  Verify --> Outputs["ParaView .vtu, PNG Plots, Sign-Off Pack, Reports"]
  Agent["Engineer or AI Agent (CLI / MCP stdio)"] -->|"inspect -> check -> plan -> approve -> run -> report"| Guard
```

<p align="center"><em><strong>Figure 2.</strong> End-to-end Blood-Sim architecture connecting CAD intake, fail-closed meshing, resource-guarded FEA/CFD/LBM solvers, multiphysics coupling, and deterministic reporting.</em></p>

| Component | Role | Key Capabilities |
|---|---|---|
| `crucible` | 2D/3D FEA binary (`2.04 MB`) | Static linear (`T10`, `H8`, `Q4`, `Q8`), steady thermal (conduction, flux, convection, radiation), `thermoelastic_3d`, `modal_3d`, `plasticity_3d` (J2), `thermal_contact_3d`, `assembly_contact_3d` (tied/frictionless/Coulomb), `nonlinear_static_3d` (Total Lagrangian), CLT, buckling, fatigue, MCP |
| `bloodcfd` | 3D CFD & LBM binary (`0.88 MB`) | 3D FVM SIMPLE, Spalart-Allmaras RANS, multi-region CHT, compressible Euler HLLC, unstructured FVM CLI, SoA Metal/Vulkan GPU D3Q19 WMLES LBM, MCP |
| `anvil` | Mesher binary (`0.80 MB`) | Pure-Blood `Hex8`/`Tet4`/`Tet10`/`Prism6` boundary-layer stacks, Stage 2 pure-Blood STEP B-Rep mesher (`--pure-blood`), MSH 4.1/2.2 & SU2 export, STL, NURBS, curvature-adaptive STEP bridge, auto physical-group tagging, MCP |
| `blood-sim` | Orchestrator binary (`0.43 MB`) | Unified multiphysics CLI, `init` one-command CAD scaffolding, `plot` 3D multi-view VTU contour PNG renderer, `doctor` host diagnostics, `fsi-cht-exchange-v2` surface mapper |
| `packages/linalg` | Linear algebra library | Direct-to-CSR two-pass assembly, sparse LDLt, BiCGSTAB/ILU(0), 3-DOF block AMG, deterministic parallel SpMV, SIMD `f64x4` PCG |
| `packages/guard` | Device safety library | Live `sysctl` RAM/CPU probe, `laptop_safe` and `workstation` budgets, cross-process lease file, RSS watchdog |
| `packages/gpu` | GPU compute shims | Coalesced SoA Metal D3Q19 WMLES kernel (`lbm_d3q19_soa_step`), GPU `.vtu` export, Linux Vulkan compute runner, CPU reference |
| `packages/contract`, `mesh`, `vv`, `exchange`, `sdk` | Core infrastructure | SHA-256 provenance, SI/`mm_t_s` unit audit, MSH/SU2 parsers, BVH, GCI, typed Blood case SDK |

<p align="center"><em><strong>Table 2.</strong> Native binaries and shared Blood packages comprising the Blood-Sim workspace.</em></p>

## 3. Why Blood? Performance, Efficiency, and Laptop Safety

1. **Zero Runtime Bloat (`4.15 MB` Total)**: Compiling pure Blood directly to native machine code eliminates Python interpreter overhead, shared-library sprawl, and multi-hundred-megabyte containers. All four Blood-Sim binaries combined (`4.15 MB`) are smaller than `vortex-cfd` alone (`4.44 MB`) and `3.8x` smaller than `SU2_CFD` (`15.75 MB`).
2. **High-Efficiency Sparse Linear Algebra (`packages/linalg`)**: Direct-to-CSR two-pass assembly (`build_csr_from_rows` + `csr_add`), SIMD `f64x4` preconditioned conjugate gradient, and 3-DOF nodal-block AMG solve a `205,920`-DOF 3D cantilever in `8.0035 s` at `661.84 MB` peak RSS under the 3-thread `laptop_safe` cap.
3. **Coalesced SoA GPU Lattice Boltzmann (`packages/gpu`)**: Replacing Array-of-Structures with a coalesced Structure-of-Arrays WMLES D3Q19 Metal kernel (`lbm_d3q19_soa_step`) lifted Apple M5 throughput from `379.66 MLUPS` to `603.59` to `630.62 MLUPS` (roughly `10x` faster than the `61.44 MLUPS` CPU `rayon` baseline) while using under `84 MB` peak RSS and exporting `.vtu` directly. A Linux Vulkan compute runner shares the same C-FFI contract.
4. **Laptop-Safe by Default (`packages/guard`)**: Running simulations on a development laptop should never freeze the OS or kill your browser. `laptop_safe` reserves `>= max(4 GB, 30%)` OS headroom, caps single-job RAM at `35%`, total concurrent sim RAM at `50%`, CPU threads at `50%` (`3` threads on a 10-core host), and GPU kernels at `50 ms` per batch, with explicit `--profile workstation` opt-in for dedicated runs.
5. **Fail-Closed Agent Contract (`sim-contract-v2`)**: Unknown JSON keys are rejected at lint time (`case_strict.blood`, `anvil/spec.blood`). Solver-owned equilibrium, energy-balance, and Jacobian gates cannot be loosened by a case file; any mandatory failure exits with code `8` and emits zero verified claims or plots.

## 4. Quick Start: Engineers and AI Coding Agents

### 4.1 Build and Install

Requires Blood `0.0.22` (pinned in `workspace.blood`):

```sh
export PATH="$HOME/.blood/bin:$PATH"
sh scripts/verify.sh                     # blood check, 103/103 Blood tests, 28 integration checks
sh scripts/build_gpu_metal.sh            # optional macOS Metal LBM library, metallib, and runner

blood build --release crucible.main -o ./build/crucible
blood build --release bloodcfd.main -o ./build/bloodcfd
blood build --release anvil.main -o ./build/anvil
blood build --release sdk.main -o ./build/blood-sim

sh packaging/install.sh                  # installs binaries to ~/.local/bin and metallib to ~/.local/share/blood-sim
```

A Homebrew formula template is also provided at [packaging/blood-sim.rb](packaging/blood-sim.rb).

### 4.2 Point Your AI Coding Agent at Blood-Sim

Register Blood-Sim's MCP servers using [packaging/mcp_servers.json](packaging/mcp_servers.json) (all three tools default to `BLOOD_SIM_GUARD_PROFILE=laptop_safe`) and give your agent [SKILL.md](SKILL.md):

```json
{
  "mcpServers": {
    "crucible-fea": { "command": "crucible", "args": ["mcp"], "env": { "BLOOD_SIM_GUARD_PROFILE": "laptop_safe" } },
    "bloodcfd":     { "command": "bloodcfd", "args": ["mcp"], "env": { "BLOOD_SIM_GUARD_PROFILE": "laptop_safe" } },
    "anvil-mesh":   { "command": "anvil",    "args": ["mcp"], "env": { "BLOOD_SIM_GUARD_PROFILE": "laptop_safe" } }
  }
}
```

Example agent prompt:

> "Inspect `bracket.step` with `anvil`, generate a verified `Tet10` mesh with physical groups, set up an Al 7075-T6 `static_linear` case in `crucible`, run `plan` and pause for my approval, then execute `run --approve <plan_hash>` and summarize peak von Mises stress and ParaView `.vtu` path."

Every agent run follows the guarded `sim-contract-v2` lifecycle:
`doctor` -> `inspect` -> `check` -> `plan` (prints `confirmations_needed`, memory estimate, and `plan_hash`) -> `run --approve <plan_hash>` -> `report`.

### 4.3 Direct CLI Usage

```sh
./build/blood-sim doctor
./build/crucible vv --run
./build/bloodcfd vv --run

# One-command cross-repo setup from any CAD STEP file + multi-view VTU plot
./build/blood-sim init path/to/part.step --physics static --material al7075 --pure-blood --out sim
./build/crucible check sim/case.json
./build/crucible plan sim/case.json --out sim/out
./build/crucible run sim/case.json --approve <plan_hash> --out sim/out
./build/blood-sim plot sim/out/fields.vtu --out sim/out/multiview.png

# Or invoke anvil directly with automatic bounding-box physical groups and body splitting
./build/anvil run path/to/part.step --tag-groups --split-bodies --out runs/part.msh

# Run 3D Spalart-Allmaras RANS and Metal GPU LBM (macOS)
./build/bloodcfd run --mode rans_sa_3d --nx 24 --ny 12 --nz 8 --steps 40
./build/blood_gpu_lbm_metal 64 64 64 100 1.2 2867 50 --obstacle --vtu runs/lbm_64.vtu
```

## 5. Simulation Capabilities and Real Engineering Use Cases

| Domain | Supported Solvers, Elements, and Physics |
|---|---|
| Structural & Thermal FEA (`crucible`) | 3D `Tet10`, `Hex8` and 2D `Quad4`, `Quad8`; linear static; steady thermal (conduction, volumetric generation, flux, convection, nonlinear radiation); `thermoelastic_3d`; lumped-mass `modal_3d`; incremental 3D J2 radial-return `plasticity_3d`; `thermal_contact_3d`; `assembly_contact_3d` (surface-to-surface tied, frictionless, Coulomb stick/slip); `nonlinear_static_3d` (Total Lagrangian finite strain + Newton-Raphson); CLT composite laminates; linear buckling; 2D axisymmetric; fatigue |
| Fluid Dynamics & Thermal Coupling (`bloodcfd`) | 3D FVM SIMPLE; 3D Spalart-Allmaras RANS; 3D multi-region liquid/solid CHT; 3D compressible Euler HLLC; unstructured FVM (`--mode unstructured_fvm`); coalesced SoA Metal & Vulkan GPU D3Q19 WMLES LBM (`lbm_3d`) |
| CAD Meshing & Interop (`anvil`) | Pure-Blood `Hex8`/`Tet4`/`Tet10` box and y+ channel meshers; `Prism6` geometric boundary-layer stack (`generate_prism_bl_stack`); Stage 2 pure-Blood STEP B-Rep parser, ear-clipping triangulator, and volume mesher (`--pure-blood`); MSH 4.1, MSH 2.2, and `SU2` export; ASCII STL reader; NURBS evaluator; curvature-adaptive `.step`/`.stp` meshing and bounding-box group tagging |

<p align="center"><em><strong>Table 3.</strong> Implemented physics solvers, element families, and mesh formats across Blood-Sim.</em></p>

To validate end-to-end CAD workflows without toy geometries, Blood-Sim was benchmarked across five real engineering CAD assemblies under `laptop_safe` caps (`scripts/run_flagships.py`, detailed in [docs/flagship-benchmarks.md](docs/flagship-benchmarks.md)):

| Flagship Assembly | CAD STEP Source | Mesh Size (Nodes / 3D Tets) | Mesh Time / Peak RSS | Physics Validated |
|---|---|---|---|---|
| 01 Avionics Liquid Cold Plate | `coldplate_v1_serpentine_fluid.step` | 6,938 / 23,074 (56,912 / 32,261 `Tet10` direct solve) | `0.72 s` / `89.05 MB` | 3D `rans_3d`, 3D CHT, thermal contact, modal, direct `Tet10` static solve (`verdict: verified`) |
| 02 QDD Actuator Module | `qdd_v2_high_cooling_light_assembly.step` | 69,308 / 195,963 | `31.60 s` / `444.48 MB` | 3D `rans_3d`, 3D CHT, modal |
| 03 Humanoid Dexterous Hand | `palm_frame_revD.step` | 5,560 / 18,481 | `0.95 s` / `88.94 MB` | `crucible` lug 3D static (`0.30 s`, `32.92 MB`), modal |
| 04 Motorsport Rear Wing | `v1_swept_baseline_cfd_wall_clean.step` | 4,346 / 12,559 | `1.30 s` / `90.55 MB` | `lbm_3d` (Metal GPU `630.62 MLUPS` with `--obstacle`), CLT composite + buckling |
| 05 Rocket Thrust Chamber | `tca_sector_30deg.step` | 49,226 / 170,772 | `9.33 s` / `328.94 MB` | `rans_3d`, compressible HLLC nozzle, CHT, J2 plasticity, fatigue |

<p align="center"><em><strong>Table 4.</strong> Five flagship CAD assemblies meshed and simulated under Blood-Sim's laptop_safe guardrails (all runs stayed under 445 MB RSS).</em></p>

| Avionics Cold Plate (CHT & FEA) | Motorsport Rear Wing (LBM & Composite) |
|---|---|
| <img src="docs/figures/01_coldplate_solver_results.png" alt="Avionics liquid cold plate solver results" width="100%"> | <img src="docs/figures/04_rear_wing_solver_results.png" alt="Motorsport rear wing solver results" width="100%"> |

<p align="center"><em><strong>Figure 3.</strong> Representative solver verification plots from Flagship #1 Avionics Liquid Cold Plate (left) and Flagship #4 Motorsport Rear Wing (right).</em></p>

## 6. Head-to-Head Benchmarks and Verification

All parity timings below were measured on Apple M5 macOS under `laptop_safe` caps using `/usr/bin/time -l` via [scripts/benchmark_market_parity.py](scripts/benchmark_market_parity.py) (full report in [docs/wave6-market-parity.md](docs/wave6-market-parity.md)).

<p align="center">
  <img src="docs/figures/wave6_market_parity.png" alt="Wave 6 head-to-head parity benchmarks comparing binary size, peak RSS, and wall time" width="100%">
</p>
<p align="center"><em><strong>Figure 4.</strong> Wave 6 head-to-head parity comparison of binary footprint, peak resident memory, and wall time across Blood-Sim, reference solvers (`crucible-fea`, `vortex-cfd`), and `SU2_CFD` on Apple M5.</em></p>

| Benchmark | Tool | Configuration | Binary (MB) | Wall Time (s) | Peak RSS (MB) | Observed Result |
|---|---|---|---:|---:|---:|---|
| 3D Linear Static FEA | `blood-sim` (`crucible`) | `benchmarks/beam_static.json`, 205,920 DOF | 2.04 | 8.0035 | 661.84 | `verdict: verified` |
| 3D Cantilever Static FEA | `crucible-fea` | `bench cantilever_3d --nx 24` | 2.08 | 0.1044 | 26.23 | `status: ok` |
| 3D Metal GPU LBM (WMLES) | `blood-sim` (`blood_gpu_lbm_metal`) | `64x64x64` (`262,144` cells), 100 steps, `--obstacle` | 0.88 (`bloodcfd`) | 0.0811 | 79.70 | `603.59 MLUPS` (`43.431 ms` kernel) |
| 3D SA RANS CFD (CPU) | `blood-sim` (`bloodcfd`) | `24x12x8` (`2,304` cells), 40 steps | 0.88 | 0.3980 | 10.09 | `verdict: verified` (`12.210`) |
| 2D CPU LBM Bench | `vortex-cfd` (`vortex`) | `64x64x1` (`4,096` cells), 300 steps (`rayon`) | 4.44 | 0.0286 | 7.20 | `61.44 MLUPS` (`20 ms`) |
| 3D Euler CFD | `SU2_CFD` (`v8.4.0`) | `10x5x5` `anvil` `.su2` box mesh, JST, 20 iters | 15.75 | 0.0661 | 10.93 | `Exit Success (SU2_CFD)` |

<p align="center"><em><strong>Table 5.</strong> Observed head-to-head parity metrics recorded by `/usr/bin/time -l` (see `docs/wave6-market-parity.md` and `docs/verification.md`).</em></p>

Verification gates run on every commit via `sh scripts/verify.sh`:
- `blood check` workspace type and effect check: **ok**
- `blood test` Blood-native unit and property suite: **113/113 passed**
- `scripts/verify.py` CLI contract, schema lint, and fail-closed exit-code `8` suite: **28/28 passed**
- Built-in solver V&V packs (`crucible vv --run`, `bloodcfd vv --run`): **8/8** FEA and **3/3** CFD verified

## 7. Repository Layout, Documentation, and License

```text
workspace.blood        workspace members and Blood 0.0.22 toolchain pin
crucible/              2D/3D FEA kernels, 3D multiphysics, verification, CLI, MCP
bloodcfd/              3D FVM/RANS/CHT, compressible HLLC, unstructured FVM, CLI, MCP
anvil/                 CAD STEP/STL bridge, NURBS, Tet10/Hex8/Prism6 meshers, gates, CLI
packages/contract      SHA-256 provenance, SI/mm_t_s units, error envelopes
packages/linalg        direct-to-CSR, sparse LDLt, BiCGSTAB, 3-DOF AMG, SIMD/parallel PCG
packages/mesh          MSH 4.1/2.2 & SU2 readers, Tet4/Tet10/Hex8/Prism6/Pyramid5, BVH
packages/guard         host prober, laptop_safe/workstation budgets, leases, RSS watchdog
packages/gpu           D3Q19 CPU reference, coalesced SoA Metal & Vulkan shims
packages/exchange      fsi-cht-exchange-v2 BVH k-NN surface mapper & Aitken coupler
packages/sdk           unified multiphysics pipeline & blood-sim orchestrator CLI
packages/vv            Grid Convergence Index (GCI) utilities
examples/              meshes, JSON cases, and typed Blood case package
benchmarks/            gmsh geometry and 205k DOF cantilever benchmark
schema/                JSON Schemas for case, plan, result, signoff, errors
scripts/               verify.py, verify.sh, build_gpu_metal.sh, benchmark_market_parity.py
packaging/             install.sh, mcp_servers.json, blood-sim.rb Homebrew formula
docs/                  architecture roadmap, contract, verification, flagship & parity reports
```

### Documentation Index

- [docs/master-architecture-roadmap.md](docs/master-architecture-roadmap.md): master architecture and phased roadmap.
- [docs/contract-v2.md](docs/contract-v2.md): signed-off Crucible v2 contract.
- [docs/verification.md](docs/verification.md): measured evidence and 205k DOF benchmark history.
- [docs/flagship-coldplate-benchmark.md](docs/flagship-coldplate-benchmark.md): Flagship #1 avionics liquid cold-plate CAD benchmark and parity report.
- [docs/flagship-benchmarks.md](docs/flagship-benchmarks.md): all 5 flagship CAD benchmarks, ParaView `.vtu` meshes, and engineering plots.
- [docs/wave5-parity-and-gpu-report.md](docs/wave5-parity-and-gpu-report.md): Wave 5 Metal GPU MLUPS, curvature-adaptive STEP meshing, and expanded V&V report.
- [docs/wave6-market-parity.md](docs/wave6-market-parity.md): Wave 6 head-to-head market parity benchmarks (`crucible-fea`, `vortex-cfd`, `SU2_CFD`).
- [docs/implementation-status.md](docs/implementation-status.md): current implemented scope and open items.
- [docs/agent-usage.md](docs/agent-usage.md): agent workflow and case format.
- [docs/limitations.md](docs/limitations.md): known limitations register.
- [SKILL.md](SKILL.md): concise skill for coding agents.

### License

MIT.
