# Continuum

*Multiphysics Analysis Toolkit for Mechanical Design*

<p align="center">
  <img src="docs/figures/00_flagships_summary.png" alt="Continuum five flagship CAD meshing and multiphysics benchmark summary" width="100%">
</p>
<p align="center"><em><strong>Figure 1.</strong> Five flagship hardware assemblies meshed and solved locally with Continuum: Avionics Liquid Cold Plate, QDD Actuator Module, Humanoid Dexterous Hand, Motorsport Rear Wing, and Rocket Thrust Chamber.</em></p>

**Contents:** [1. Overview](#1-overview) · [2. How I Use Continuum in Mechanical Design](#2-how-i-use-continuum-in-mechanical-design) · [3. Engineering Capabilities and Systems Architecture](#3-engineering-capabilities-and-systems-architecture) · [4. Hardware Case Studies and Visual Results](#4-hardware-case-studies-and-visual-results) · [5. Verification, Validation, and Guardrails](#5-verification-validation-and-guardrails) · [6. Quick Start and Technical Reference](#6-quick-start-and-technical-reference)

## 1. Overview

**Continuum** is a verification-first multiphysics analysis toolkit for mechanical design. It integrates structural and thermal finite element analysis (FEA), computational fluid dynamics (CFD) and conjugate heat transfer (CHT), rocket propulsion thermodynamics, robotics multibody dynamics, and CAD-to-mesh generation into one self-contained engineering workflow.

Designed to bring commercial-grade physics verification to local laptop workflows without license bottlenecks or black-box failures, Continuum unifies five core engineering modules: `crucible` (structural and thermal FEA), `bloodcfd` (CFD and GPU lattice Boltzmann), `anvil` (CAD intake and meshing), `kinema` (multibody dynamics and controls), and `thermo` (propulsion and regenerative cooling). Every solve runs under strict host resource limits and fails closed whenever mandatory equilibrium, energy balance, or mesh-quality checks are violated.

| Dimension | Summary |
|---|---|
| Disciplines Covered | Structural & thermal FEA, 3D RANS/CHT/GPU LBM CFD, rocket propulsion & thermo, robotics dynamics & control, CAD meshing |
| CAD & Data Interop | Direct `.step` and `.stl` intake; MSH 4.1/2.2 and SU2 mesh export; ParaView `.vtu` fields and 2D/3D PNG engineering plots |
| Hardware Benchmarks | 5 real mechanical CAD assemblies meshed and solved locally under `445 MB` peak RAM |
| Verification Standard | Fail-closed global equilibrium, energy balance, and element Jacobian gates; NAFEMS, NASA, JPL, and Lame V&V + GCI |
| Laptop-Safe Guardrails | `<= 50%` CPU cores, `<= 50%` concurrent RAM, `<= 35%` single-job RAM, `50 ms` GPU batch cap by default |

## 2. How I Use Continuum in Mechanical Design

- **Design-Stage Sizing & Trade Studies Before CAD Freeze**: Rapidly evaluate cooling channel geometries, actuator gear and housing loads, composite wing layups, and nozzle contours before locking CAD or machining hardware.
- **Automated CAD-to-Simulation Verification**: Feed native `.step` assemblies directly through conformal meshing, Jacobian quality gates, solver execution, and automated engineering plots/reports with reproducible SHA-256 provenance.
- **Coupled Multiphysics Analysis**: Verify interacting physics in one environment, including conjugate heat transfer (CHT), thermo-structural stress, fluid-structure interaction (FSI), and robotic dynamics with actuator and controller models.
- **Fast Local Iteration on a Laptop**: Run 3D FEA, RANS CFD, and GPU Lattice Boltzmann locally under strict CPU and RAM guardrails without cloud queues, workstation crashes, or commercial license delays.

## 3. Engineering Capabilities and Systems Architecture

Every analysis flows through a deterministic, three-stage pipeline from CAD intake to coupled physics solvers and fail-closed verification:

```mermaid
flowchart TB
  subgraph CAD["1. CAD Intake & Conformal Meshing (anvil)"]
    direction LR
    Geom["STEP / STL / Revolved Sectors"] --> Mesh["Tet10 / Hex8 / Prism6 BL + Quality Gate"]
  end

  subgraph PHYSICS["2. Coupled Multiphysics Solvers"]
    direction TB
    subgraph SOLVERS[" "]
      direction LR
      FEA["Structural & Thermal FEA<br/>(crucible)"]
      CFD["Fluids, CHT & GPU LBM<br/>(bloodcfd)"]
      Thermo["Propulsion & Thermo<br/>(thermo)"]
      Kinema["Robotics & Dynamics<br/>(kinema)"]
    end
    Exchange["Multiphysics Exchange (CHT / FSI / Thermo-Elastic)"]
    FEA <--> Exchange
    CFD <--> Exchange
    Thermo <--> Exchange
    Kinema <--> Exchange
  end

  subgraph VV["3. Fail-Closed Verification & Engineering Outputs"]
    direction LR
    Gate["Equilibrium, Energy Balance & GCI Gate"] --> Out["ParaView .vtu, 2D Plots & Sign-Off Report"]
  end

  CAD --> PHYSICS
  PHYSICS --> VV
```

<p align="center"><em><strong>Figure 2.</strong> End-to-end Continuum systems architecture connecting CAD meshing, coupled multiphysics solvers, and fail-closed verification.</em></p>

| Discipline | Module | Mechanical Engineering Capabilities |
|---|---|---|
| Structural & Thermal FEA | `crucible` | 2D/3D static structural (`Tet10`, `Hex8`, `Quad4`, `Quad8`), steady & transient heat transfer (conduction, flux, convection, nonlinear radiation), thermo-elasticity, lumped-mass modal vibration, 3D J2 plasticity, surface-to-surface assembly contact (tied, frictionless, Coulomb stick/slip), Total Lagrangian nonlinear static, composite laminates (CLT), linear buckling, axisymmetric fatigue, 3D regenerative CHT, shell FSI, and thrust-chamber FEA (proof, TVC, modal) |
| Fluid Dynamics & Heat Transfer | `bloodcfd` | 3D incompressible FVM (SIMPLE), Spalart-Allmaras RANS turbulence, multi-region liquid/solid CHT, GPU Lattice Boltzmann (D3Q19 WMLES), 2D/3D compressible HLLC Euler, wall-resolved RANS boundary layers, and unstructured FVM |
| Propulsion & Thermodynamics | `thermo`, `bloodcfd` | 1D isentropic rocket nozzle & Rao bell contour design, axisymmetric supersonic nozzle and external exhaust plume/shock-cell solver, Modified Bartz heat flux, and 1D supercritical methane (Setzmann-Wagner EOS) regenerative cooling march |
| Robotics & Multibody Dynamics | `kinema` | Spatial algebra, forward/inverse kinematics (FK/IK), Featherstone rigid-body dynamics, contact mechanics, actuator dynamics, parallel-wrist and tendon-driven mechanisms, and classical/decoupling controllers |
| CAD-to-Mesh & Verification | `anvil`, `vv`, `plot` | Direct `.step`/`.stl` intake, pure-Blood B-Rep & conformal revolved sector `Tet10` meshing, `Hex8`/`Tet4`/`Tet10`/`Prism6` boundary-layer stacks, automated body splitting and contact detection, teardrop channel meshing, Grid Convergence Index (GCI), and native 2D engineering plots + 3D multi-view VTU rendering |

## 4. Hardware Case Studies and Visual Results

To validate end-to-end engineering workflows beyond toy primitives, Continuum was benchmarked across five mechanical CAD assemblies locally on a 16 GB laptop under `laptop_safe` guardrails (reproducible via `python3 scripts/run_flagships.py`, detailed in [docs/flagship-benchmarks.md](docs/flagship-benchmarks.md)). Every run stayed under `445 MB` peak RSS.

| Flagship Assembly | CAD STEP Source | Mesh Size (Nodes / 3D Tets) | Mesh Time / Peak RSS | Physics Validated |
|---|---|---|---|---|
| 01 Avionics Liquid Cold Plate | `coldplate_v1_serpentine_fluid.step` | 6,938 / 23,074 (56,912 / 32,261 `Tet10` direct solve) | `0.72 s` / `89.05 MB` | 3D RANS, 3D CHT, thermal contact, modal, direct `Tet10` static |
| 02 QDD Actuator Module | `qdd_v2_high_cooling_light_assembly.step` | 69,308 / 195,963 | `31.60 s` / `444.48 MB` | 3D RANS, 3D CHT, modal |
| 03 Humanoid Dexterous Hand | `palm_frame_revD.step` | 5,560 / 18,481 | `0.95 s` / `88.94 MB` | 3D lug static (`0.30 s`, `32.92 MB`), modal |
| 04 Motorsport Rear Wing | `v1_swept_baseline_cfd_wall_clean.step` | 4,346 / 12,559 | `1.30 s` / `90.55 MB` | GPU LBM (`630.62 MLUPS`), composite CLT + buckling |
| 05 Rocket Thrust Chamber | `tca_sector_30deg.step` | 49,226 / 170,772 | `9.33 s` / `328.94 MB` | 3D RANS, compressible HLLC nozzle, CHT, J2 plasticity, fatigue |

| Avionics Cold Plate (CHT & FEA) | Motorsport Rear Wing (LBM & Composite) |
|---|---|
| <img src="docs/figures/01_coldplate_solver_results.png" alt="Avionics liquid cold plate solver results" width="100%"> | <img src="docs/figures/04_rear_wing_solver_results.png" alt="Motorsport rear wing solver results" width="100%"> |

<p align="center"><em><strong>Figure 3.</strong> Solver verification plots from Flagship #1 Avionics Liquid Cold Plate (left) and Flagship #4 Motorsport Rear Wing (right).</em></p>

## 5. Verification, Validation, and Guardrails

Continuum treats numerical verification as a hard requirement rather than a post-processing afterthought:

- **Fail-Closed Physics Gates**: Every solve checks solver-owned invariants, including global force and moment equilibrium, strain energy vs. external work balance, thermal energy balance, and element Jacobian positivity. Case files may tighten tolerances but cannot disable mandatory checks; any violation fails closed (exit code `8`) and suppresses verified claims and plots.
- **Analytical & Literature V&V**: Solvers are verified against closed-form analytical solutions, NAFEMS/NASA/JPL/Lame benchmarks, and Grid Convergence Index (GCI) mesh-refinement studies. Solution verification is automated in-repo, while physical test-stand correlation lives in each hardware project.
- **Laptop-Safe Resource Guardrails**: Before launching compute, the host guard probes live RAM and CPU cores, defaulting to `<= 50%` CPU cores, `<= 50%` concurrent RAM, `<= 35%` single-job RAM, and `50 ms` GPU batch caps (`--profile workstation` is available for dedicated runs).

| Verification Gate | Scope & Observed Result |
|---|---|
| `blood check` & `blood test` | Workspace type/effect check clean; `113/113` unit and property tests passed |
| `scripts/verify.py` | `28/28` CLI contract, unknown-key lint, determinism, and fail-closed exit-code `8` checks passed |
| Built-in solver V&V packs | `8/8` `crucible vv` FEA benchmarks and `3/3` `bloodcfd vv` CFD benchmarks verified |
| 3D Cantilever Reference (`205,920` DOF) | `8.0035 s` wall time, `661.84 MB` peak RSS, `verdict: verified` under `laptop_safe` 3-thread cap |

## 6. Quick Start and Technical Reference

### Quick Start

Requires Blood `0.0.22` (pinned in [workspace.blood](workspace.blood)):

```sh
export PATH="$HOME/.blood/bin:$PATH"
sh scripts/verify.sh                     # workspace check, unit tests, and integration checks
sh scripts/build_gpu_metal.sh            # optional macOS Metal LBM library and runner

blood build --release crucible.main -o ./build/crucible
blood build --release bloodcfd.main -o ./build/bloodcfd
blood build --release anvil.main -o ./build/anvil
blood build --release sdk.main -o ./build/blood-sim

# Run CAD-to-FEA pipeline and render multi-view VTU contours
./build/blood-sim init path/to/part.step --physics static --material al7075 --pure-blood --out sim
./build/crucible check sim/case.json
./build/crucible plan sim/case.json --out sim/out
./build/crucible run sim/case.json --approve <plan_hash> --out sim/out
./build/blood-sim plot sim/out/fields.vtu --out sim/out/multiview.png
```

Install scripts and a Homebrew formula template are provided in [packaging/install.sh](packaging/install.sh) and [packaging/blood-sim.rb](packaging/blood-sim.rb).

<details>
<summary><strong>Software Architecture, Performance & Native Implementation (Blood, Sparse Linear Algebra, GPU)</strong></summary>

1. **Zero Runtime Bloat (`4.15 MB` Total)**: Compiling pure [Blood](https://blood-lang.org/) (`0.0.22`) directly to native machine code eliminates Python runtime overhead and shared-library sprawl across all four binaries (`crucible` `2.04 MB`, `bloodcfd` `0.88 MB`, `anvil` `0.80 MB`, `blood-sim` `0.43 MB`).
2. **Sparse Linear Algebra (`packages/linalg`)**: Direct-to-CSR two-pass assembly (`build_csr_from_rows` + `csr_add`), sparse LDLt, BiCGSTAB/ILU(0), SIMD `f64x4` preconditioned conjugate gradient, and 3-DOF nodal-block AMG solve a `205,920`-DOF 3D cantilever in `8.0035 s` at `661.84 MB` peak RSS under the 3-thread `laptop_safe` cap.
3. **Coalesced SoA GPU Lattice Boltzmann (`packages/gpu`)**: A coalesced Structure-of-Arrays WMLES D3Q19 Metal kernel (`lbm_d3q19_soa_step`) achieves `603.59` to `630.62 MLUPS` (`64x64x64`, `100` steps) on Apple M5 under `84 MB` peak RSS and exports `.vtu` directly. A Linux Vulkan compute runner shares the same C-FFI contract.
4. **Strict JSON Contract (`sim-contract-v2`)**: Unknown JSON keys are rejected at lint time (`case_strict.blood`, `anvil/spec.blood`) to prevent silent configuration typos.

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
packages/thermo        Setzmann-Wagner CH4 EOS, 1D isentropic & Rao bell nozzle
packages/kinema        spatial algebra, FK/IK, Featherstone dynamics, actuators & controls
packages/plot          native 2D SVG/PNG charts, colormaps, and multi-view figure engine
packages/sdk           unified multiphysics pipeline & blood-sim orchestrator CLI
packages/vv            Grid Convergence Index (GCI) utilities
examples/              meshes, JSON cases, and typed Blood case package
benchmarks/            gmsh geometry and 205k DOF cantilever benchmark
schema/                JSON Schemas for case, plan, result, signoff, errors
scripts/               verify.py, verify.sh, build_gpu_metal.sh, benchmark_market_parity.py
packaging/             install.sh, mcp_servers.json, blood-sim.rb Homebrew formula
docs/                  architecture roadmap, contract, verification, flagship & parity reports
```

</details>

<details>
<summary><strong>AI-Agent Automation (MCP Servers & Guarded Pipeline)</strong></summary>

Register the MCP servers using [packaging/mcp_servers.json](packaging/mcp_servers.json) (all three tools default to `BLOOD_SIM_GUARD_PROFILE=laptop_safe`) and provide [SKILL.md](SKILL.md) to your coding agent:

```json
{
  "mcpServers": {
    "crucible-fea": { "command": "crucible", "args": ["mcp"], "env": { "BLOOD_SIM_GUARD_PROFILE": "laptop_safe" } },
    "bloodcfd":     { "command": "bloodcfd", "args": ["mcp"], "env": { "BLOOD_SIM_GUARD_PROFILE": "laptop_safe" } },
    "anvil-mesh":   { "command": "anvil",    "args": ["mcp"], "env": { "BLOOD_SIM_GUARD_PROFILE": "laptop_safe" } }
  }
}
```

Every automated run follows the guarded `sim-contract-v2` lifecycle:
`doctor` -> `inspect` -> `check` -> `plan` (prints `confirmations_needed`, memory estimate, and `plan_hash`) -> `run --approve <plan_hash>` -> `report`.

</details>

<details>
<summary><strong>Documentation Index, Parity Benchmarks & License</strong></summary>

- [docs/flagship-benchmarks.md](docs/flagship-benchmarks.md): all 5 flagship CAD benchmarks, ParaView `.vtu` meshes, and engineering plots.
- [docs/flagship-coldplate-benchmark.md](docs/flagship-coldplate-benchmark.md): Flagship #1 avionics liquid cold-plate CAD benchmark and parity report.
- [docs/wave6-market-parity.md](docs/wave6-market-parity.md): Wave 6 head-to-head parity benchmarks and [parity figure](docs/figures/wave6_market_parity.png).
- [docs/wave5-parity-and-gpu-report.md](docs/wave5-parity-and-gpu-report.md): Wave 5 Metal GPU MLUPS, curvature-adaptive STEP meshing, and expanded V&V report.
- [docs/verification.md](docs/verification.md): measured evidence and 205k DOF benchmark history.
- [docs/master-architecture-roadmap.md](docs/master-architecture-roadmap.md): master architecture and phased roadmap.
- [docs/contract-v2.md](docs/contract-v2.md): signed-off Crucible v2 contract.
- [docs/implementation-status.md](docs/implementation-status.md): current implemented scope and open items.
- [docs/agent-usage.md](docs/agent-usage.md): agent workflow and case format.
- [docs/limitations.md](docs/limitations.md): known limitations register.
- [SKILL.md](SKILL.md): concise skill for coding agents.

**License:** MIT.

</details>
