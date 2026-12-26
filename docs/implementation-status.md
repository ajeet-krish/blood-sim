# blood-sim Implementation Status

Date: 2026-12-25. This file records the current Wave 7 implemented and verified
scope across `crucible`, `bloodcfd`, `anvil`, and `blood-sim`.

## Implemented and verified

| Area | Status | Evidence |
|---|---|---|
| Blood workspace (`crucible`, `bloodcfd`, `anvil`, `contract`, `linalg`, `mesh`, `vv`, `exchange`, `guard`, `gpu`, `sdk`) | Implemented | `blood check`, `blood test` (109/109 pass) |
| Toolchain pin | Implemented | `workspace.blood` toolchain 0.0.22 |
| MSH 4.1, MSH 2.2, and SU2 readers, BVH, quality metrics | Implemented | `packages/mesh` tests, `verify.py` |
| Direct-to-CSR assembly (`build_csr_from_rows` + `csr_add`), sparse LDLt, BiCGSTAB/ILU0, 3-DOF block AMG, SIMD/parallel PCG | Implemented | `packages/linalg` (30/30 tests), 205k DOF beam |
| Host guardrails (`laptop_safe`/`workstation` budgets, live `sysctl` probe, lease store, RSS watchdog) | Implemented | `packages/guard` (6/6 tests), `doctor`/`plan`/`run` |
| Strict JSON unknown-key linter (`case_strict.blood`, `anvil/spec.blood`) | Implemented | `verify.py` (28 checks), `spec_unknown_key_lint` |
| Linear static & steady thermal FEA (`T10`, `H8`, `Q4`, `Q8`, convection, radiation) | Implemented | `crucible vv --run` (8/8), 205k DOF beam (8.00 s, 661.8 MB RSS) |
| 3D multiphysics & nonlinear FEA (`thermoelastic_3d`, `modal_3d`, `plasticity_3d`, `thermal_contact_3d`, `assembly_contact_3d`, `nonlinear_static_3d`) + CLI JSON wiring | Implemented | `crucible` unit, V&V, Coulomb stick/slip & Total Lagrangian tests |
| 3D CFD (`solve_rans_3d` SA, `solve_cht_3d`, `solve_compressible_3d` HLLC, unstructured FVM) & SoA Metal GPU D3Q19 WMLES LBM | Implemented | `bloodcfd` tests, `603-630 MLUPS` on Apple M5 (`80 MB` RSS), `docs/wave6-market-parity.md` |
| `anvil` 3D box/channel/Prism6 BL meshers, ASCII STL reader, NURBS, Stage 2 pure-Blood STEP B-Rep mesher (`--pure-blood`), curvature-adaptive STEP bridge, auto physical group tagging | Implemented | `anvil` tests (17/17), direct cold-plate STEP solves, `SU2_CFD` interoperability |
| Four release binaries + `packaging/` (`install.sh`, `mcp_servers.json`, `blood-sim.rb`) | Implemented | `blood build --release`, `docs/wave6-market-parity.md` |

## Remaining industrial gaps

1. Arbitrary trimmed NURBS surface advancing-front triangulation (beyond planar/polygonal STEP B-Rep loops) in the pure-Blood STEP mesher.
2. Native Vulkan compute CI verification on Linux workstations alongside the verified macOS Metal runner.
