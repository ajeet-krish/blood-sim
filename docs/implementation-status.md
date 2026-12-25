# blood-sim Implementation Status

Date: 2026-12-25. This file records the current Wave 4 implemented and verified
scope across `crucible`, `bloodcfd`, `anvil`, and `blood-sim`.

## Implemented and verified

| Area | Status | Evidence |
|---|---|---|
| Blood workspace (`crucible`, `bloodcfd`, `anvil`, `contract`, `linalg`, `mesh`, `vv`, `exchange`, `guard`, `gpu`, `sdk`) | Implemented | `blood check`, `blood test` (102/102 pass) |
| Toolchain pin | Implemented | `workspace.blood` toolchain 0.0.22 |
| MSH 4.1, MSH 2.2, and SU2 readers, BVH, quality metrics | Implemented | `packages/mesh` tests, `verify.py` |
| Direct-to-CSR assembly (`build_csr_from_rows` + `csr_add`), sparse LDLt, BiCGSTAB/ILU0, 3-DOF block AMG, SIMD/parallel PCG | Implemented | `packages/linalg` (30/30 tests), 205k DOF beam |
| Host guardrails (`laptop_safe`/`workstation` budgets, live `sysctl` probe, lease store, RSS watchdog) | Implemented | `packages/guard` (6/6 tests), `doctor`/`plan`/`run` |
| Strict JSON unknown-key linter (`case_strict.blood`, `anvil/spec.blood`) | Implemented | `verify.py` (28 checks), `spec_unknown_key_lint` |
| Linear static & steady thermal FEA (`T10`, `H8`, `Q4`, `Q8`, convection, radiation) | Implemented | `crucible vv --run` (6/6), 205k DOF beam (8.67 s, 2.41 KB/DOF) |
| 3D multiphysics FEA (`thermoelastic_3d`, `modal_3d`, `plasticity_3d`, `thermal_contact_3d`) + CLT/buckling/axisym/fatigue | Implemented | `crucible` unit & analytical V&V tests |
| 3D CFD (`solve_rans_3d` SA, `solve_cht_3d`, `solve_compressible_3d` HLLC) & Metal/CPU D3Q19 LBM | Implemented | `bloodcfd` tests, `build_gpu_metal.sh`, `bloodcfd doctor` |
| `anvil` 3D box/channel/BL meshers, ASCII STL reader, NURBS, and Gmsh/OCCT STEP bridge | Implemented | `anvil` tests, `anvil doctor` (`gmsh_step_bridge: true`) |
| Four release binaries (`crucible`, `bloodcfd`, `anvil`, `blood-sim`) | Implemented | `blood build --release`, `doctor` smoke on all 4 |

## Remaining industrial gaps

1. End-to-end flagship CAD parity benchmarks across all 5 CAD assemblies (`avionics-liquid-cold-plate`, `qdd-actuator-module`, `humanoid-hand`, `motorsport-rear-wing`, `rocket-thrust-chamber`).
2. Stage 2 pure-Blood STEP B-Rep trimming and arbitrary-surface Delaunay meshing (removing optional `gmsh` external bridge dependency for STEP files).
3. Direct Blood `extern` C-FFI runtime invocation of compiled Metal/Vulkan kernels alongside the verified CPU D3Q19 reference path.
4. Full NAFEMS LE1/LE10 and NASA TMR validation packs inside `crucible vv --run` and `bloodcfd vv`.
