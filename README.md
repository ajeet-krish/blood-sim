# blood-sim

Agent-first simulation workspace written in Blood: finite element analysis
(`crucible`), computational fluid dynamics (`bloodcfd`), CAD-to-mesh meshing
(`anvil`), and a unified orchestrator (`blood-sim`), backed by eight shared
packages (`contract`, `linalg`, `mesh`, `vv`, `exchange`, `guard`, `gpu`, `sdk`).

Status: Wave 5 industrial release verified (102/102 Blood tests, 28 integration
checks, 8/8 `crucible vv --run`, 3/3 `bloodcfd vv --run`, live Apple Silicon
Metal GPU LBM up to 379.66 MLUPS). See `docs/master-architecture-roadmap.md`
and `docs/wave5-parity-and-gpu-report.md`.

## Quick start

```sh
export PATH="$HOME/.blood/bin:$PATH"
sh scripts/verify.sh                     # build, blood test (97/97), 28 integration checks
sh scripts/build_gpu_metal.sh            # optional macOS Metal LBM library + metallib

blood build --release crucible.main -o ./build/crucible
blood build --release bloodcfd.main -o ./build/bloodcfd
blood build --release anvil.main -o ./build/anvil
blood build --release sdk.main -o ./build/blood-sim

./build/blood-sim doctor                 # host RAM/CPU, laptop_safe guardrails, solver status
./build/crucible doctor
./build/bloodcfd doctor
./build/anvil doctor

./build/crucible vv --run
./build/crucible inspect examples/meshes/lug_bracket.msh
./build/crucible check examples/cases/lug_static.json
./build/crucible plan examples/cases/lug_static.json
./build/crucible run examples/cases/lug_static.json --out runs/lug
```

Toolchain: Blood 0.0.22 pinned in `workspace.blood`.

## Key capabilities

- **Laptop-safe device guardrails (`packages/guard`)**: Probes live host RAM and
  CPU cores (`laptop_safe` default: `>= max(4 GB, 30%)` OS headroom, `<= 50%`
  concurrent sim RAM, `<= 35%` single-job RAM, `<= 50%` CPU cores, `50 ms` GPU
  batch cap), arbitrates concurrent cross-process leases, and runs RSS watchdog
  checks. Explicit `--profile workstation` opt-in is supported.
- **High-efficiency linear algebra (`packages/linalg`)**: Direct-to-CSR two-pass
  assembly (`build_csr_from_rows` + `csr_add`), sparse LDLt, parallel deterministic
  SpMV and PCG with SIMD `f64x4` kernels, IC(0), and 3-DOF nodal-block AMG.
  A 205,632 DOF T10 cantilever solves verified in **8.67 s** wall time with
  **495.5 MB peak memory footprint (2.41 KB/DOF)** and **741.0 MB max RSS** under
  `laptop_safe` (3-thread cap), down from 15.52 s and 1.71 GB (`docs/verification.md`).
- **Crucible FEA (`crucible/`)**:
  - 3D `T10`/`H8` and 2D `Q4`/`Q8` linear static and steady thermal (conduction,
    heat generation, flux, convection, nonlinear radiation).
  - 3D multiphysics (`crucible/multiphysics_3d.blood`): 3D thermoelasticity,
    lumped-mass modal eigensolver, incremental 3D J2 radial return plasticity
    with consistent tangent, and 3D bolted/dry thermal contact conductance, plus
    CLT composite laminates, linear buckling, 2D axisymmetric, and fatigue.
  - Strict JSON unknown-key linter, fail-closed checks, policy approval,
    deterministic sign-off pack, VTU, zero-dependency PNG plots, HTML/Markdown
    reports, batch/sweep/GCI, MCP stdio, and typed Blood cases.
- **BloodCFD (`bloodcfd/`)**:
  - 3D FVM SIMPLE flow (`fvm_flow.blood`), 3D Spalart-Allmaras RANS, 3D
    multi-region liquid/solid CHT (`rans_3d.blood`), 3D compressible Euler HLLC,
    and guard-budgeted Metal/CPU D3Q19 LBM (`packages/gpu`).
- **Anvil (`anvil/`)**:
  - Pure-Blood `Hex8`/`Tet4`/`Tet10` box and y+ boundary-layer channel meshers,
    MSH 4.1 / MSH 2.2 / SU2 writers, ASCII STL reader, NURBS evaluator,
    fail-closed quality gates, and Gmsh/OCCT `.step`/`.stp` 3D meshing bridge.

## Layout

```text
workspace.blood        workspace members and toolchain pin
crucible/              FEA kernels, 3D multiphysics, verification, CLI, MCP
bloodcfd/              3D FVM/RANS/CHT, compressible HLLC, CLI, MCP
anvil/                 CAD STEP/STL bridge, NURBS, 3D meshers, quality gates, CLI
packages/contract      SHA-256, units, error envelopes
packages/linalg        direct-to-CSR, sparse LDLt, BiCGSTAB, 3-DOF AMG, SIMD/parallel PCG
packages/mesh          MSH 4.1/2.2 & SU2 readers, Tet4/Tet10/Hex8/Prism6/Pyramid5, BVH
packages/guard         host capability prober, laptop_safe/workstation budgets, leases, RSS watchdog
packages/gpu           D3Q19 CPU reference, Metal/Vulkan C-FFI shims, budgeted dispatcher
packages/exchange      fsi-cht-exchange-v2 BVH k-NN surface mapper & Aitken coupler
packages/sdk           unified multiphysics pipeline & blood-sim orchestrator CLI
packages/vv            GCI implementation
examples/              meshes, JSON cases, and typed Blood case package
benchmarks/            gmsh geometry and 200k DOF cantilever case
schema/                JSON Schemas for case, plan, result, signoff, errors
scripts/               verify.py, verify.sh, build_gpu_metal.sh, benchmark_market_parity.py
packaging/             install.sh, mcp_servers.json, blood-sim.rb Homebrew formula
docs/                  roadmap, contract, verification, flagship benchmarks, status
```

## Documents

- `docs/master-architecture-roadmap.md`: master architecture and phased roadmap.
- `docs/contract-v2.md`: signed-off Crucible v2 contract.
- `docs/verification.md`: measured evidence and 205k DOF benchmark history.
- `docs/flagship-coldplate-benchmark.md`: Flagship #1 avionics liquid cold-plate CAD benchmark and parity report.
- `docs/flagship-benchmarks.md`: All 5 flagship CAD benchmarks, ParaView VTU meshes, and engineering plots.
- `docs/wave5-parity-and-gpu-report.md`: Wave 5 live Metal GPU MLUPS, curvature-adaptive STEP meshing, and expanded V&V report.
- `docs/wave6-market-parity.md`: Wave 6 head-to-head market parity benchmarks (`crucible-fea`, `vortex-cfd`, `SU2_CFD`).
- `docs/implementation-status.md`: current implemented scope and open items.
- `docs/agent-usage.md`: agent workflow and case format.
- `docs/limitations.md`: known limitations register.
- `SKILL.md`: concise skill for coding agents.

## License

MIT.
