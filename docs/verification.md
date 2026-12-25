# Crucible Verification and Validation Evidence

Date: 2026-12-24. Build: Blood 0.0.22 default `blood build`, macOS 26.5.2 arm64.
These results are from this workspace revision; re-run the commands to reproduce.

## Automated tests

| Command | Result |
|---|---|
| `blood test` | `ok picked=26 executed=8 passed=26 failed=0 refused=0 cached=18` (all 26 tests pass) |
| `sh scripts/verify.sh` | builds binary, runs `blood test`, then `{"verify":"pass","checks":17}` |
| `./build/crucible vv --run` | `passed=2 failed=0` |

Unit tests cover:
- SHA-256 test vectors and units tables.
- Sparse CSR build and matvec, dense Cholesky, PCG with Jacobi and IC(0), singular detection.
- MSH 4.1 parsing with physical sets and unsupported format rejection.
- T10 rigid body and symmetry, Q4 patch constant strain, Q8 rigid translation, H8 heat row sums.
- T10 constant strain, distorted T10 constant strain, T10 uniform strain energy.
- Q4 static plate patch, thermal linear gradient, convection Robin analytic, nonlinear radiation.
- GCI closed-form function and non-monotonic detection.

Integration checks (scripts/verify.py) cover:
- `version`, `capabilities`, `inspect --scaffold`, `vv --run`.
- Static plate patch result: max von Mises 100 Pa within 1e-6, verdict verified, acceptance pass.
- Result artifacts: result.json, signoff.json, fields.vtu, plots, report.md and report.html.
- Reuse of a completed run (`reused: true`, same fields_hash).
- Determinism of fields_hash across `--threads 1` and default threads.
- Overwrite refusal (`output_exists`, exit 4), confirm plan with `overwrite_requested`, explicit approval flow.
- Approval mismatch (exit 4), above-balanced-default memory confirm flow (exit 4 then success with hash).
- Blocked confirmation `units_defaulted`: check reports it, plan is blocked, run exits 4.
- Invalid analysis (`not_supported`, exit 2) and tolerance loosening rejection (`validation_error`, exit 2).
- Thermal plate case with acceptance pass and no radiation check when no radiation BCs.
- Batch with two passing jobs and one failing job: `passed=2 failed=1`, batch.jsonl written.
- GCI manifest with fewer than three levels rejected (`validation_error`).
- MCP stdio smoke: initialize, tools/list, tools/call version, tools/call vv.
- Blood-native case package (`examples/blood_case`) check through `blood run blood_case.main -- check`.

## Benchmarks

Built-in `vv` benchmarks (current scope, not the full contract list):

| Id | Pack | Expected | Tolerance | Measured |
|---|---|---|---|---|
| `vv_static_q4_patch_plane_stress` | `vv-static-v2` | 100 Pa | 1e-6 Pa | 99.99999999999999 Pa |
| `vv_thermal_q4_linear_gradient` | `vv-thermal-v2` | 1000 W/m2 | 10 W/m2 | 1000.0 W/m2 |

## Solved reference cases

### Lug bracket T10 static (examples/cases/lug_static.json)

- Mesh: 2,888 nodes, 1,478 T10 solid elements, 8,664 DOF, two physical surface sets.
- Load: -81.5217 N per node on 184 pin_bore nodes (15 kN total) in -y; fixed_base constrained all.
- Result: `verdict: verified`, acceptance pass, 10/10 mandatory checks pass.
- max_displacement_m = 2.362566e-4, max_von_mises_pa = 1.65555e8, min_von_mises_pa = 6.3238e6.
- Solver: PCG IC(0), 225 iterations, relative residual 6.21e-11.
- Energy balance: strain_energy_j = 1.218639977469912, external_work_j = 1.2186399774699126.

### 200k DOF T10 cantilever bending (benchmarks/beam_static.json)

- Mesh: Gmsh MSH 4.1, 68,544 nodes, 45,771 T10 elements, 205,632 DOF (benchmarks/beam.geo, lc = 0.003).
- Geometry: 0.16 x 0.04 x 0.04 m box; steel E = 200 GPa, nu = 0.3.
- Load: transverse traction 1 MPa on the 0.04 x 0.04 m tip face (1600 N total) in -y; fixed face at x = 0.
- Command: `/usr/bin/time -l ./build/crucible run benchmarks/beam_static.json --out benchmarks/runs/beam_bend`.
- Result: `verdict: verified`, acceptance pass, 10/10 mandatory checks pass.
- Wall time: 15.52 s real (15.07 s user, 0.31 s sys), Linux/macOS max RSS 1,712,783,360 bytes (1.71 GB).
- Solver: PCG IC(0), 567 iterations, relative residual 2.16e-10.
- Wave 4B update (direct-to-CSR assembly, `solve_pcg_par_block`, `laptop_safe` guardrails capping at 3 threads): 8.67 s real (18.12 s user, 0.30 s sys), max RSS 777,011,200 bytes (741.0 MB, 3.60 KB/DOF), peak memory footprint 519,537,672 bytes (495.5 MB, 2.41 KB/DOF), 567 iterations, relative residual 2.1166e-10, `verdict: verified`, identical `fields_hash`.
- max_displacement_m = 5.3722945e-5 m. Euler-Bernoulli tip value is 5.12e-5 m; adding about 2.5e-6 m shear deflection gives 5.37e-5 m, matching the solve.
- max_von_mises_pa = 3.4475e7 (beam theory root bending stress 24 MPa; peak includes boundary constraint and load introduction effects), min_von_mises_pa = 1.3764e5.
- All ten mandatory checks pass; reaction balance and equilibrium are below 1e-9 relative.

## Determinism

- The integration suite runs the same case at `--threads 1` and the default and requires identical fields_hash.
- The current solver executes assembly and PCG sequentially, so thread-count independence is structural in this build. Parallel deterministic assembly and a threaded solver are not implemented yet (see docs/implementation-status.md).
- Timings and wall clock are not written into hashed content. result.json and signoff.json bytes are stable for the same inputs and build; plots and VTU are deterministic.

## Not yet covered (open evidence gaps)

- NAFEMS LE1 and LE10 benchmark definitions and reference values are not implemented in `vv`.
- Q8 and H8 element patch and bending solves are not in `vv`; only unit tests exist (H8/Q8 row sums, T10 constant strain and distorted tests).
- Manufactured-solution convergence order study and 3-mesh GCI on a real case are not yet automated; GCI formula has unit tests and the CLI rejects short manifests.
- No negative-test benchmark pack inside `vv`; negative cases are unit tests and integration checks.
- No experimental validation or cross-solver code-to-code comparison is claimed.
- No sparse LDLt and no aggregation AMG in this build; direct solves use dense Cholesky up to 800 free DOF and PCG with IC(0) with Jacobi fallback above that.
- No optional FFI backends (Accelerate BLAS, CHOLMOD, MUMPS) are wired in this build; capabilities reports an empty backend list.
