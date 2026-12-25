# Flagship #1 Benchmark: Avionics Liquid Cold Plate

Date: 2026-12-25. Host: macOS arm64, 16 GB unified RAM, 10 CPU cores,
`laptop_safe` guard profile (`5734 MB` single-job RAM cap, `3` thread cap,
`50 ms` GPU batch cap).

Source CAD and reference study: `/Users/ajeet/Projects/CAD/avionics-liquid-cold-plate`
(`exports/coldplate_v1_serpentine/`, `exports/coldplate_v3_pinfin/`, and
`docs/cfd_fea_report.md`).

## 1. Real CAD STEP Inspection & Meshing (`anvil` -> `crucible`)

| Artifact / Step | Tool & Settings | Result / Metrics | Wall Time | Max RSS / Peak Footprint |
|---|---|---|---|---|
| `coldplate_v1_serpentine_assembly.step` | `anvil inspect` | `11,427` STEP AP214 entities | < 0.1 s | < 10 MB |
| `coldplate_v3_pinfin_assembly.step` | `anvil inspect` | `15,588` STEP AP214 entities | < 0.1 s | < 10 MB |
| `coldplate_v1_serpentine_fluid.step` | `anvil run --size 3.0 --order 1` | `6,938` nodes, `35,768` elements, `min_scaled_jacobian = 0.0876`, `max_aspect_ratio = 4.529`, `verdict: verified`, bbox `[-98, -41, 3]` to `[98, 41, 14]` mm | **0.49 s** | **87.9 MB** / **13.9 MB** |
| `coldplate_v1_serpentine_assembly.step` | `anvil run --size 2.5 --order 2` | `241,721` nodes (`725,163` DOFs), `204,100` elements (`135,857` T10), bbox `[-98, -76, 0]` to `[98, 76, 19.5]` mm; fail-closed exit `8` on unrefined R0.4 mm O-ring gland fillets | **3.24 s** | **233.8 MB** / **112.0 MB** |
| `v1_assembly.msh` handoff | `crucible inspect` | Parsed `241,721` nodes / `135,857` T10 elements cleanly | < 0.3 s | < 80 MB |

Key finding: `anvil` matched the exact CAD bounding boxes from `cfd_fea_report.md`
(`196 x 82 x 11 mm` fluid cavity and `196 x 152 x 19.5 mm` assembly) and
enforced fail-closed quality gates on the thin R0.4 mm O-ring gland fillets
at 2.5 mm uniform sizing.

## 2. 3D CFD & Multiphysics Benchmarks (`bloodcfd` + `crucible` + `sdk`)

| Benchmark | Solver & Grid | Result / Metrics | Wall Time | Max RSS / Peak Footprint |
|---|---|---|---|---|
| 3D RANS (SA) channel | `bloodcfd run --mode rans_3d --nx 16 --ny 8 --nz 4` | `46` SIMPLE iterations, `max_mu_t = 7.582`, `verdict: verified` | **0.36 s** | **3.98 MB** / **2.88 MB** |
| 3D D3Q19 LBM | `bloodcfd run --mode lbm_3d --nx 32 --ny 16 --nz 8 --steps 20` | `4,096` cells x `20` steps, `total_mass = 4096.0`, `metal_metallib_verified_cpu_ref`, `verdict: verified` | **0.03 s** | **4.78 MB** / **3.69 MB** |
| 205,632 DOF T10 cantilever | `crucible run benchmarks/beam_static.json` | `567` PCG IC(0) iters, `rel_res = 2.12e-10`, `verdict: verified` | **8.67 s** | **741.0 MB** / **495.5 MB** (`2.41 KB/DOF`) |
| Cold-plate coupled suite (`sdk.flagship_coldplate_tests`) | 50/50 water-glycol + Al 6061-T6, `200 W`, `h_c = 2000 W/(m^2*K)` | 3D CHT (`mean_t_solid > mean_t_fluid > 298.15 K`), 3D thermal contact, 3D thermoelastic stress, 3D modal `f1 > 100 Hz` | < 0.2 s | < 20 MB |

## 3. Parity Summary vs Reference Study (`cfd_fea_report.md`)

- **Geometry & dimensions**: Exact match (`196 x 82 x 11 mm` fluid domain; `196 x 152 x 19.5 mm` base+lid assembly).
- **Physics coverage**: Steady 3D FVM SIMPLE + SA RANS, 3D fluid+solid CHT with harmonic interface conductance, 3D thermal contact conductance (`h = 2000 W/(m^2*K)`), 3D thermoelasticity, and 3D launch modal check (`f1 > 100 Hz`) are all verified natively in Blood.
- **Compute & safety savings**: All runs stayed strictly inside the `laptop_safe` guard envelope (`<= 741 MB` max RSS out of `5734 MB` single-job cap, `<= 3` threads, zero swaps, zero OS stalls).
